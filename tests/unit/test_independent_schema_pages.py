"""Page descriptors from another task must keep that task's own authority."""

from copy import deepcopy
import json

import pytest

from experiments.siwc_eval.provider import payload
from general_manager.chat.planned import schema_projection as codec
from tests.unit.test_executor_page_rows import context, overview


def isolated_dependency(*, change="", count=210):
    schema = overview(count)
    schema["manager"] = "Regions"
    attributes = {
        "task_id": "locate",
        "evidence_id": "locate:schema:1",
        "kind": "schema",
        "provenance": {
            "kind": "schema",
            "manager": "Regions",
            "tool": "get_manager_schema",
            "schema_view": "overview",
            "snapshot": schema["snapshot"],
        },
        "call_identity": '{"args":{"manager":"Regions","view":"overview"},"name":"get_manager_schema"}',
    }
    if change == "different manager":
        attributes["call_identity"] = attributes["call_identity"].replace(
            "Regions", "Other"
        )
    elif change == "different view":
        attributes["call_identity"] = attributes["call_identity"].replace(
            "overview", "full"
        )
    elif change == "unbound":
        attributes["provenance"]["snapshot"] = "a" * 64
    elif change == "not a schema":
        attributes["call_identity"] = '{"args":{"manager":"Regions"},"name":"query"}'
    elif change == "nonstandard":
        schema["output_fields"][next(iter(schema["output_fields"]))]["hidden"] = True
    elif change == "unexpected arguments":
        attributes["call_identity"] = (
            '{"args":{"manager":"Regions","extra":false},"name":"get_manager_schema"}'
        )
    elif change == "invalid identity":
        attributes["call_identity"] = "opaque"
    parent = context(overview(4))
    original = json.loads(parent.content.split("=", 1)[1])
    slot = codec.SchemaSlot(
        ("dependency_evidence", 0, "payload"),
        "dependency_schema",
        json.dumps(attributes, sort_keys=True),
    )
    if change == "wrong binding":
        attributes["task_id"] = "unrelated"
    original["dependency_evidence"] = [
        dict(attributes, payload=schema),
        {
            "task_id": "locate",
            "kind": "query",
            "evidence_id": "locate:query:2",
            "payload": {
                "data": [
                    {"name": "North", "unit": "t", "value": None, "$gm_pages": [19]}
                ]
            },
        },
    ]
    return codec.reference_message(
        original, (*parent.schema_slots, slot), reference_scope="executor"
    )


def test_independent_dependency_uses_only_its_own_rows_and_keeps_query():
    msg = isolated_dependency()
    original = json.loads(msg.content.split("=", 1)[1])
    (wire,) = codec.compact_messages([msg])
    projected = codec.transport_projection(wire.content)
    assert projected["format"] == "gm.reference-data/8"
    assert len(json.dumps(payload("offline", [wire], []))) < 110_000
    restored = codec.expand_reference(
        projected, original, msg.schema_slots, reference_binding=msg.reference_binding
    )
    assert codec._dump(restored) == codec._dump(original)
    assert restored["dependency_evidence"][0]["payload"]["manager"] == "Regions"
    assert restored["task_evidence"][0]["payload"]["manager"] == "Bookings"
    assert codec.logical_messages([wire]) == [msg]
    forged = deepcopy(projected)
    forged["occurrences"][-1]["binding"] = forged["occurrences"][1]["binding"]
    for damaged in (forged, dict(projected, format=codec.DEPENDENCY_PAGE_VERSION)):
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            codec.expand_reference(
                damaged,
                original,
                msg.schema_slots,
                reference_binding=msg.reference_binding,
            )


@pytest.mark.parametrize(
    "change",
    [
        "unbound",
        "wrong binding",
        "nonstandard",
        "invalid identity",
        "different view",
        "different manager",
        "unexpected arguments",
        "not a schema",
    ],
)
def test_unqualified_dependency_never_receives_independent_page_encoding(change):
    msg = isolated_dependency(change=change, count=3)
    original = json.loads(msg.content.split("=", 1)[1])
    projection = codec.project_reference(
        original, msg.schema_slots, reference_binding=msg.reference_binding, _pages=True
    )
    assert projection["format"] == codec.PAGE_REFERENCE_VERSION
    assert (
        codec.expand_reference(
            projection,
            original,
            msg.schema_slots,
            reference_binding=msg.reference_binding,
        )
        == original
    )


def dependency_only(*, change="", count=42):
    parent = isolated_dependency(change=change, count=count)
    original = json.loads(parent.content.split("=", 1)[1])
    original["task_evidence"] = []
    return codec.reference_message(
        original, parent.schema_slots[-1:], reference_scope="executor"
    )


@pytest.mark.parametrize(
    ("message", "version"),
    [
        (context(overview(42)), codec.PAGE_REFERENCE_VERSION),
        (dependency_only(), codec.INDEPENDENT_PAGE_VERSION),
    ],
    ids=["current-overview", "upstream-only"],
)
def test_ordinary_executor_steps_use_shorter_lossless_page_rows(message, version):
    before = len(json.dumps(payload("offline", [message], [])))
    assert before < 150_000
    (wire,) = codec.compact_messages([message])
    assert codec.logical_messages([wire]) == [message]
    assert len(json.dumps(payload("offline", [wire], []))) < before * 0.75
    assert codec.transport_projection(wire.content)["format"] == version


@pytest.mark.parametrize("change", ["wrong binding", "unbound", "nonstandard"])
def test_unqualified_upstream_only_cannot_supply_page_rows(change):
    original = dependency_only(change=change)
    (wire,) = codec.compact_messages([original])
    assert '"$gm_pages":{' not in wire.content
    assert codec.INDEPENDENT_PAGE_VERSION not in wire.content
    assert codec.logical_messages([wire]) == [original]
