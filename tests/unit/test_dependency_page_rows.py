"""A dependency can repeat a schema already rendered as ordered page rows."""

from copy import deepcopy
import json

import pytest

from experiments.siwc_eval.provider import payload
from general_manager.chat.planned import schema_projection as codec
from tests.unit.test_executor_page_rows import overview, with_history


def dependent(count=300, *, change="", actor="viewer"):
    schema = json.loads(json.dumps(overview(count), sort_keys=True))
    history = with_history([schema], actor=actor)
    root = json.loads(history.content.split("=", 1)[1])
    if change == "snapshot":
        schema["snapshot"] = "b" * 64
    if change == "different visibility":
        schema["fields"] = []
    if change == "invalid version":
        schema["contract_version"] = 91
    if change == "order":
        schema["relations"].reverse()
    metadata = {
        "kind": "schema",
        "task_id": "resolve",
        "evidence_id": "resolve:schema:3",
        "call_identity": '{"args":{"manager":"Bookings"},"name":"get_manager_schema"}',
        "provenance": {
            "kind": "schema",
            "tool": "get_manager_schema",
            "manager": schema["manager"],
            "schema_view": "overview",
            "snapshot": schema["snapshot"],
        },
    }
    if change == "unverified origin":
        metadata["provenance"]["manager"] = "Other"
    slot = codec.SchemaSlot(
        ("dependency_evidence", 0, "payload"),
        "dependency_schema",
        json.dumps(metadata, sort_keys=True),
    )
    if change == "different binding":
        metadata["task_id"] = "other"
    root["dependency_evidence"] = [
        dict(metadata, payload=schema),
        {
            "kind": "query",
            "task_id": "resolve",
            "evidence_id": "resolve:query:4",
            "provenance": {"scope": "visible", "period": "2029-04"},
            "payload": {"areas": [None, 0, 11], "unit": "m²", "$gm_pages": [1]},
        },
    ]
    return codec.reference_message(
        root, (*history.schema_slots, slot), reference_scope="executor"
    )


def test_repeated_overview_preserves_distinct_history_and_dependency_authority():
    msg = dependent()
    (wire,) = codec.compact_messages([msg])
    projection = codec.transport_projection(wire.content)
    assert len(json.dumps(payload("fake", [wire], []))) < 200_000
    assert projection["format"] == "gm.reference-data/7"
    assert codec.logical_messages([wire]) == [msg]
    _, past, current = projection["occurrences"]
    assert past["sha256"] == current["sha256"]
    assert past["source"] == "history_schema"
    assert current["source"] == "dependency_schema"
    assert current["binding"] != past["binding"]
    assert json.loads(current["binding"])["evidence_id"] == "resolve:schema:3"
    root = json.loads(msg.content.split("=", 1)[1])
    other = dependent(actor="different")
    assert other.content == msg.content
    altered = deepcopy(projection)
    altered["occurrences"][-1]["binding"] = past["binding"]
    changed_query = json.loads(
        codec._dump(projection).replace("resolve:query:4", "resolve:query:5")
    )
    assert changed_query != projection
    for variant, authority in [
        (changed_query, msg),
        (projection, other),
        (altered, msg),
        (dict(projection, instruction="changed"), msg),
        (dict(projection, format=codec.HISTORY_PAGE_VERSION), msg),
    ]:
        with pytest.raises(ValueError, match="invalid_schema_projection"):
            codec.expand_reference(
                variant,
                root,
                authority.schema_slots,
                reference_binding=authority.reference_binding,
            )


@pytest.mark.parametrize(
    "change",
    [
        "snapshot",
        "different visibility",
        "order",
        "invalid version",
        "unverified origin",
        "different binding",
    ],
)
def test_nonidentical_or_unbound_schema_does_not_share_page_table(change):
    msg = dependent(count=4, change=change)
    root = json.loads(msg.content.split("=", 1)[1])
    projection = codec.project_reference(
        root, msg.schema_slots, reference_binding=msg.reference_binding, _pages=True
    )
    assert projection["format"] == codec.HISTORY_PAGE_VERSION
    assert codec._dump(
        codec.expand_reference(
            projection,
            root,
            msg.schema_slots,
            reference_binding=msg.reference_binding,
        )
    ) == codec._dump(root)


def test_small_repeated_schema_skips_large_payload_path():
    msg = dependent(count=2)
    (wire,) = codec.compact_messages([msg])
    assert codec.logical_messages([wire]) == [msg]
    assert "gm.reference-data/7" not in wire.content


def test_literal_page_marker_in_another_dependency_keeps_legacy_encoding():
    msg = dependent(count=4)
    root = json.loads(msg.content.split("=", 1)[1])
    other = deepcopy(root["dependency_evidence"][0])
    other["evidence_id"] = "resolve:schema:5"
    other["payload"]["relations"] = {"$gm_pages": [["literal"]]}
    root["dependency_evidence"].append(other)
    slot = codec.SchemaSlot(
        ("dependency_evidence", 2, "payload"),
        "dependency_schema",
        json.dumps({k: v for k, v in other.items() if k != "payload"}, sort_keys=True),
    )
    combined = codec.reference_message(
        root, (*msg.schema_slots, slot), reference_scope="executor"
    )
    projection = codec.project_reference(
        root,
        combined.schema_slots,
        reference_binding=combined.reference_binding,
        _pages=True,
    )
    assert projection["format"] == codec.HISTORY_PAGE_VERSION
    assert (
        codec.expand_reference(
            projection,
            root,
            combined.schema_slots,
            reference_binding=combined.reference_binding,
        )
        == root
    )


def test_exact_current_task_duplicate_without_history_keeps_separate_ids():
    msg = dependent(count=4)
    root = json.loads(msg.content.split("=", 1)[1])
    root.pop("conversation_context")
    dep = root["dependency_evidence"][0]
    target = dict(dep, task_id="reports", evidence_id="reports:schema:1")
    root["task_evidence"].append(target)
    slot = codec.SchemaSlot(
        ("task_evidence", 0, "payload"),
        "task_schema",
        json.dumps(
            {k: v for k, v in target.items() if k not in {"payload", "kind"}},
            sort_keys=True,
        ),
    )
    current = codec.reference_message(
        root, (slot, msg.schema_slots[-1]), reference_scope="executor"
    )
    projection = codec.project_reference(
        root,
        current.schema_slots,
        reference_binding=current.reference_binding,
        _pages=True,
    )
    assert projection["format"] == codec.DEPENDENCY_PAGE_VERSION
    expanded = codec.expand_reference(
        projection,
        root,
        current.schema_slots,
        reference_binding=current.reference_binding,
    )
    assert codec._dump(expanded) == codec._dump(root)
    assert expanded["task_evidence"][0]["evidence_id"] == "reports:schema:1"
    assert expanded["dependency_evidence"][0]["evidence_id"] == "resolve:schema:3"
