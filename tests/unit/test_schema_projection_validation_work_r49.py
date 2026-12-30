"""Repeated schema names must not repeat JSON work or weaken logical limits."""

import importlib
from copy import deepcopy

import pytest


def codec():
    return importlib.import_module("general_manager.chat.planned.schema_projection")


def test_repeated_schema_names_have_bounded_serialization_work(monkeypatch):
    api = codec()
    original = api._dump
    serialized_strings = []

    def observed(value):
        if type(value) is str:
            serialized_strings.append(value)
        return original(value)

    monkeypatch.setattr(api, "_dump", observed)
    fields = [{"field": "String", "type": "String"} for _ in range(1000)]
    api._bounded(fields)
    # Three distinct immutable strings describe all 1,000 synthetic fields.
    assert len(serialized_strings) <= 3
    assert set(serialized_strings) == {"field", "type", "String"}


@pytest.mark.parametrize("budget", ["characters", "nodes", "depth"])
def test_repeated_shared_fields_still_consume_every_logical_limit(monkeypatch, budget):
    api = codec()
    field = {"field": "String"}
    fields = [field] * 4
    # Logical size: list 6 + four dicts of (2 + key 7 + separator 2 + value 8).
    api._bounded(fields, max_chars=82)
    if budget == "characters":
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            api._bounded(fields, max_chars=81)
    elif budget == "nodes":
        monkeypatch.setattr(api, "MAX_NODES", 9)
        api._bounded(fields)
        monkeypatch.setattr(api, "MAX_NODES", 8)
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            api._bounded(fields)
    else:
        monkeypatch.setattr(api, "MAX_DEPTH", 2)
        api._bounded(fields)
        monkeypatch.setattr(api, "MAX_DEPTH", 1)
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            api._bounded(fields)


def test_each_validation_rechecks_mutated_schema_data_and_string_lengths(monkeypatch):
    api = codec()
    original = api._dump
    serialized_strings = []

    def observed(value):
        if type(value) is str:
            serialized_strings.append(value)
        return original(value)

    monkeypatch.setattr(api, "_dump", observed)
    field = {"field": "String"}
    api._bounded(field, max_chars=19)
    serialized_strings.clear()
    api._bounded(field, max_chars=19)
    assert serialized_strings == ["field", "String"]
    field["field"] = "String\n"
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        api._bounded(field, max_chars=19)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), object()])
def test_repeated_string_work_does_not_admit_unsupported_scalar_values(value):
    with pytest.raises(ValueError):
        codec()._bounded([{"field": "String"}, {"field": value}])


def test_repeated_string_work_does_not_admit_non_string_keys():
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        codec()._bounded([{"field": "String"}, {1: "String"}])


@pytest.mark.parametrize("version", ["gm.reference-data/2", "gm.reference-data/3"])
def test_string_only_pooling_does_not_serialize_containers_for_string_matching(
    monkeypatch, version
):
    api = codec()
    rows = [
        {
            "label": "common schema-type-value",
            "children": {"label": "common schema-type-value"},
        }
        for _ in range(50)
    ]
    reference = {"rows": rows}
    original = deepcopy(reference)
    source_containers = (
        {id(reference), id(rows)}
        | {id(row) for row in rows}
        | {id(row["children"]) for row in rows}
    )
    original_dump = api._dump
    encoded_source_containers = []

    def observed(value):
        if id(value) in source_containers:
            encoded_source_containers.append(value)
        return original_dump(value)

    monkeypatch.setattr(api, "_dump", observed)
    projection = {"format": version, "objects": [], "reference": reference}
    slots = (api.SchemaSlot((), "reference_data", "{}"),)
    result = api._share_small_containers(projection, slots, strings_only=True)
    assert reference == original
    assert api._transport_size(result) < api._transport_size(projection)
    # A dictionary/list JSON representation cannot equal a selected JSON string.
    assert encoded_source_containers == []


@pytest.mark.parametrize("kind", ["small", "strings", "shapes", "lists"])
def test_each_unchanged_projection_is_sized_once_per_rewrite(monkeypatch, kind):
    api = codec()
    if kind == "small":
        rows = [[{"field": word} for _ in range(13)] for word in ("common", "other")]
    elif kind == "strings":
        rows = [["~repeated label to escape"] * 15, ["a repeated label"] * 15]
    elif kind == "shapes":
        rows = [
            [
                {
                    f"long_field_name_{word}_alpha": i,
                    f"long_field_name_{word}_beta": i + 1,
                }
                for i in range(18)
            ]
            for word in ("first", "second")
        ]
    else:
        rows = []
        for count in (api.MIN_WIDE_KEYS, api.MIN_WIDE_KEYS + 11):
            entries = [
                f"list entry {j:03d} with some additional text" for j in range(count)
            ]
            rows.extend([entries, [*entries[:-1], "changed"]])

    projection = {
        "format": api.REFERENCE_VERSION,
        "objects": [],
        "reference": {"rows": rows},
    }
    original = deepcopy(projection)
    slots = (api.SchemaSlot((), "reference_data", "{}"),)
    measured = []
    real_size = api._transport_size

    def track(item):
        measured.append(api._dump(item))
        return real_size(item)

    monkeypatch.setattr(api, "_transport_size", track)
    if kind == "shapes":
        result = api._share_key_shapes(projection, slots)
    elif kind == "lists":
        result = api._share_similar_lists(projection, slots)
    else:
        result = api._share_small_containers(
            projection, slots, strings_only=kind == "strings"
        )
    assert projection == original
    assert len(result["objects"]) >= 2
    assert real_size(result) < real_size(original)
    assert len(measured) >= 3
    assert len(measured) == len(set(measured))


def test_unprofitable_input_needs_no_transport_check(monkeypatch):
    api = codec()
    slots = (api.SchemaSlot((), "reference_data", "{}"),)
    projection = {"format": api.VERSION, "objects": [], "reference": {"x": 1}}
    monkeypatch.setattr(api, "_transport_size", lambda _: pytest.fail("no candidate"))
    for rewrite in (
        api._share_small_containers,
        api._share_key_shapes,
        api._share_similar_lists,
    ):
        assert rewrite(projection, slots) is projection
