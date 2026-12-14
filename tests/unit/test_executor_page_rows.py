"""Exact compression of authorized GraphQL page families."""

from copy import deepcopy
import json

import pytest

from experiments.siwc_eval.provider import payload
from general_manager.chat.planned import schema_projection as codec


def overview(count):
    fields = {}
    types = {}
    manifest = {}
    relations = []
    for index in reversed(range(count)):
        name = f"bookedArea{index:04}List"
        target = f"RegionalBookingCalendar{index:04}"
        args = {
            "exclude": {"type": target + "FilterTypeDepth2"},
            "filter": {"type": target + "FilterTypeDepth2"},
            "orderBy": {"type": f"[{target}RelationOrderBy!]"},
            "page": {"type": "Int"},
            "pageSize": {"type": "Int"},
        }
        if index % 2:
            args["parameters"] = {
                "type": target + "Parameters",
                "description": "Include the date and units.",
            }
            manifest[target + "Parameters"] = {"kind": "input"}
        fields[name] = {
            "arguments": args,
            "description": f"Area {index}, in m². Keep local expiry.",
            "type": target + "TypePage",
        }
        types[name] = [f"[{target}Type]!"]
        manifest[target + "FilterTypeDepth2"] = {"kind": "input"}
        manifest[target + "RelationOrderBy"] = {"kind": "input"}
        manifest[target + "Type"] = {"kind": "reference", "manager": target}
        manifest[target + "TypePage"] = {"kind": "object"}
        relations.append({"name": name, "path": [name, "items"], "target": target})
    return dict(
        contract_version=2,
        inspection_version=3,
        manager="Bookings",
        schema_view="overview",
        snapshot="d" * 64,
        relations=relations,
        output_fields=dict(sorted(fields.items())),
        relation_types=dict(sorted(types.items())),
        type_manifest=dict(sorted(manifest.items())),
        fields=["area"],
        schema_complete=False,
    )


def context(schema):
    original = {
        "task": {"task_id": "reports"},
        "task_evidence": [
            {
                "evidence_id": "schema-x",
                "kind": "schema",
                "payload": schema,
                "requirement_ids": [],
            },
            {
                "evidence_id": "reading",
                "kind": "query",
                "payload": {"rows": [None, 0, {"$gm_pages": [["not a schema"]]}]},
                "requirement_ids": ["reading"],
            },
        ],
    }
    slot = codec.SchemaSlot(
        ("task_evidence", 0, "payload"), "task_schema", '{"owner":"reports"}'
    )
    return codec.reference_message(original, (slot,), reference_scope="executor")


def test_large_pages_survive_round_trip_and_tampering_is_rejected():
    msg = context(overview(280))
    (wire,) = codec.compact_messages([msg])
    projection = codec.transport_projection(wire.content)
    assert projection["format"] == codec.PAGE_REFERENCE_VERSION
    assert codec.logical_messages([wire]) == [msg]
    assert len(json.dumps(payload("fake", [wire], []))) < 200000
    assert "$gm_pages" in wire.content
    altered = deepcopy(projection)
    original = json.loads(msg.content.split("=", 1)[1])
    broken = json.loads(json.dumps(altered).replace("Area 123,", "Area 999,", 1))
    assert altered != broken
    for target in (broken, dict(altered, instruction="other")):
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            codec.expand_reference(
                target,
                original,
                msg.schema_slots,
                reference_binding=msg.reference_binding,
            )


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate",
        "mixed",
        "path",
        "manifest",
        "ordering",
        "literal",
        "extra",
        "version",
        "view",
        "partial",
    ],
)
def test_mixed_and_ambiguous_pages_keep_default_representation(mutation):
    schema = overview(3)
    name = "bookedArea0000List"
    if mutation == "duplicate":
        schema["relations"].append(schema["relations"][0])
    elif mutation == "mixed":
        schema["output_fields"][name]["arguments"]["orderBy"]["type"] = "Different"
    elif mutation == "path":
        schema["relations"][0]["path"].append("nested")
    elif mutation == "manifest":
        schema["type_manifest"].popitem()
    elif mutation == "ordering":
        schema["relation_types"] = dict(
            reversed(list(schema["relation_types"].items()))
        )
    elif mutation == "literal":
        schema["relations"] = {"$gm_pages": []}
    elif mutation == "extra":
        schema["output_fields"][name]["visible"] = False
    elif mutation == "version":
        schema["inspection_version"] = 4
    elif mutation == "view":
        schema["schema_view"] = "detail"
    elif mutation == "partial":
        del schema["output_fields"][name]
    assert codec._page_rows(schema) is None
    msg = context(schema)
    (wire,) = codec.compact_messages([msg])
    assert codec.PAGE_REFERENCE_VERSION not in wire.content
    assert codec.logical_messages([wire]) == [msg]


def test_small_pages_and_non_schema_data_are_not_reinterpreted():
    schema = overview(4)
    msg = context(schema)
    (small,) = codec.compact_messages([msg])
    assert codec.PAGE_REFERENCE_VERSION not in small.content
    assert codec.logical_messages([small]) == [msg]
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        codec.reference_message(
            json.loads(msg.content.split("=", 1)[1]),
            (codec.SchemaSlot(("task_evidence", 1, "payload"), "task_schema", "{}"),),
            reference_scope="executor",
        )


def test_literal_marker_protects_adjacent_ordinary_overview():
    slots = tuple(
        codec.SchemaSlot(("task_evidence", i, "payload"), "task_schema", "{}")
        for i in range(2)
    )
    ref = {
        "task_evidence": [
            {"kind": "schema", "payload": overview(4)},
            {"kind": "schema", "payload": {"relations": {"$gm_pages": []}}},
        ]
    }
    assert not codec._can_pack_pages(ref, slots)
    assert not codec._can_pack_pages(ref, tuple())


def with_history(
    schemas,
    *,
    current=None,
    conversation="abc",
    actor="viewer",
    tool="get_manager_schema",
):
    from general_manager.chat.providers.base import Message

    items = []
    for index, schema in enumerate(schemas):
        prefix = f"Historical tool data ({tool}): "
        text = prefix + json.dumps(schema, sort_keys=True)
        items.append(
            codec.with_historical_schema(
                Message(role="assistant", content=text),
                tool_name=tool,
                tool_result=schema,
                binding={
                    "conversation_id": conversation,
                    "message_id": str(index + 1),
                    "actor": actor,
                    "tool_args": {"manager": schema["manager"]},
                },
            )
        )
    original = {
        "task": {"task_id": "reports"},
        "conversation_context": [{"role": m.role, "content": m.content} for m in items],
        "task_evidence": [],
    }
    slots = codec.history_slots(items)
    if current is not None:
        original["task_evidence"].append(
            {"kind": "schema", "payload": current, "evidence_id": "current"}
        )
        slots = (
            codec.SchemaSlot(
                ("task_evidence", 0, "payload"), "task_schema", '{"owner":"reports"}'
            ),
            *slots,
        )
    return codec.reference_message(original, slots, reference_scope="executor")


def test_history_lists_keep_original_authority_text_and_order():
    old = overview(280)
    later = overview(3)
    later["snapshot"] = "a" * 64
    later["output_fields"]["bookedArea0000List"]["description"] = "New scope in acres"
    current = overview(2)
    current["snapshot"] = "b" * 64
    # The same name does not identify a particular revision or visibility.
    msg = with_history([old, later, old], current=current)
    (wire,) = codec.compact_messages([msg])
    projection = codec.transport_projection(wire.content)
    assert projection["format"] == "gm.reference-data/5"
    assert codec.logical_messages([wire]) == [msg]
    root = json.loads(msg.content.split("=", 1)[1])
    assert len(root["task_evidence"]) == 1
    assert [m["source"] for m in projection["occurrences"]] == [
        "executor_reference",
        "task_schema",
        "history_schema",
        "history_schema",
        "history_schema",
    ]
    for change in (dict(conversation="different"), dict(actor="other")):
        other = with_history([old, later, old], current=current, **change)
        assert other.content == msg.content
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            codec.expand_reference(
                projection,
                root,
                other.schema_slots,
                reference_binding=other.reference_binding,
            )
    modified = deepcopy(projection)
    modified["occurrences"][2], modified["occurrences"][4] = (
        modified["occurrences"][4],
        modified["occurrences"][2],
    )
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        codec.expand_reference(
            modified, root, msg.schema_slots, reference_binding=msg.reference_binding
        )
    changed = json.loads(
        json.dumps(projection).replace("New scope in acres", "Substitute", 1)
    )
    assert changed != projection
    with pytest.raises(ValueError, match="invalid_schema_projection"):
        codec.expand_reference(
            changed, root, msg.schema_slots, reference_binding=msg.reference_binding
        )


@pytest.mark.parametrize(
    "change", ["version", "incomplete", "marker", "origin", "small", "literal"]
)
def test_history_list_unsupported_inputs_stay_literal_or_use_original_codec(change):
    from dataclasses import replace

    schema = overview(4 if change == "small" else 280)
    if change == "version":
        schema["inspection_version"] = 99
    if change == "incomplete":
        schema["type_manifest"].popitem()
    if change == "marker":
        schema["relations"] = {"$gm_pages": []}
    msg = with_history([schema])
    if change == "origin":
        msg = replace(msg, schema_slots=(replace(msg.schema_slots[0], binding="{}"),))
    if change == "literal":
        raw = json.loads(msg.content.split("=", 1)[1])
        raw["conversation_context"][0]["role"] = "user"
        msg = codec.reference_message(raw, (), reference_scope="executor")
    (wire,) = codec.compact_messages([msg])
    assert "gm.reference-data/5" not in wire.content
    assert codec.logical_messages([wire]) == [msg]
    if change in ("version", "incomplete", "origin", "literal"):
        assert len(json.dumps(payload("fake", [wire], []))) > 200000


def test_history_lists_mixed_detail_and_different_access_do_not_share():
    detail = overview(2)
    detail["schema_view"] = "detail"
    first = with_history([overview(280), detail])
    second = with_history([overview(4)], actor="limited")
    one, two = codec.compact_messages([first, second])
    assert codec.logical_messages([one, two]) == [first, second]
    assert (
        "gm.reference-data/5" in one.content
        and "gm.reference-data/5" not in two.content
    )
    assert "bookedArea0279List" not in two.content
