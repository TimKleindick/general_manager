"""Query retrieval and coverage of the population in a question are distinct."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.planned.evidence import EvidenceRecord


def reading(manager, fields, filters, rows, idx, *, complete=True):
    return EvidenceRecord.create(
        f"lookup:query:{idx}",
        "lookup",
        "query",
        json.dumps(
            {
                "name": "query",
                "args": {"manager": manager, "fields": fields, "filters": filters},
            },
            sort_keys=True,
        ),
        {"kind": "query", "tool": "query", "manager": manager},
        {
            "complete": complete,
            "has_more": not complete,
            "total_count": len(rows) if complete else len(rows) + 1,
            "data": rows,
        },
    )


def messages(question, *records):
    rule, raw = synthesis._messages(
        question, records, {"resolved": 1, "total": 1, "unresolved": []}
    )
    data = json.loads(raw.content.split("=", 1)[1])
    assert data["original_request"] == question
    assert data["resolved_evidence"] == synthesis._evidence_data(records)
    assert data["required_json_schema"] == synthesis._response_schema(records, None)
    assert question not in rule.content
    return rule.content


def test_successful_traversal_and_complete_pages_do_not_establish_global_coverage():
    part = reading(
        "Component",
        ["id", "code"],
        {"code_Exact": "L-4"},
        [{"id": "8", "code": "L-4"}],
        1,
    )
    usage = reading(
        "AssemblyLine",
        ["id", "projectId"],
        {"componentId_Exact": "8"},
        [{"id": "52", "projectId": "6"}],
        2,
    )
    project = reading(
        "Project", ["id", "name"], {"id_Exact": "6"}, [{"id": "6", "name": "Aster"}], 3
    )
    rule = messages("Where is L-4 used?", part, usage, project)
    assert "open-ended searches" in rule
    assert "visible data" in rule
    assert "complete query" in rule and "filtered result" in rule
    assert "never infer hidden records or denied access" in rule
    assert "Aster" not in rule and "L-4" not in rule


@pytest.mark.parametrize("complete", [True, False])
def test_warehouse_search_evidence_does_not_prove_an_access_denial(complete):
    result = reading(
        "Stock",
        ["depot"],
        {"sku_Exact": "83"},
        [{"depot": "East"}],
        1,
        complete=complete,
    )
    rule = messages("Which depots stock item 83?", result)
    assert (
        "visible data" in rule and "never infer hidden records or denied access" in rule
    )
    assert "East" not in rule


def test_exact_depot_list_is_a_verified_population_with_no_mandatory_disclaimer():
    requested = ["East", "West"]
    result = reading(
        "Stock",
        ["depot", "units"],
        {"depot_In": requested, "sku_Exact": "83"},
        [{"depot": "West", "units": 0}, {"depot": "East", "units": 4}],
        1,
    )
    data = result.payload()
    assert data["complete"] and sorted(x["depot"] for x in data["data"]) == requested
    rule = messages("For item 83, give units at East and West only.", result)
    assert "fully covered requested set" in rule and "omit this qualification" in rule
    assert "single-record facts" in rule


def test_no_search_guidance_without_query_evidence():
    rule = messages(
        "Explain the field.",
        EvidenceRecord.create(
            "lookup:schema:1", "lookup", "schema", "schema", {}, {"manager": "Stock"}
        ),
    )
    assert "open-ended searches" not in rule


def test_only_current_native_read_can_supply_the_search_boundary():
    native = reading("Stock", ["depot"], {}, [{"depot": "West"}], 1)
    other = EvidenceRecord.create(
        "other:query:1",
        "other",
        "query",
        "external",
        {},
        {"data": [{"depot": "East"}], "complete": True},
    )
    eligible = synthesis._eligible_records(
        (native, other), {"resolved_task_ids": ["other"]}
    )
    assert eligible == (other,)
    assert "open-ended searches" not in messages("List supplied estimates.", *eligible)


def test_follow_up_with_a_closed_empty_lookup_has_a_positive_scope_boundary():
    lookup = reading("Site", ["id", "name"], {"name_Icontains": "South"}, [], 1)
    result = synthesis._messages(
        "And the same for South?",
        (lookup,),
        {
            "resolved": 1,
            "total": 2,
            "unresolved": [{"task_id": "details", "reason": "dependency_blocked"}],
        },
    )
    rule = result[0].content
    assert "visible in the current context" in rule
    assert "no match in the visible data" in rule
    assert "follow-ups" in rule
    assert "nonexistence" in rule and "zero" in rule
    assert "South" not in rule and "Site" not in rule
    evidence = json.loads(result[-1].content.split("=", 1)[1])
    assert evidence["coverage"]["unresolved"][0]["reason"] == "dependency_blocked"
    assert evidence["resolved_evidence"][0]["payload"] == lookup.payload()


@pytest.mark.parametrize(
    "rows,total,complete,more",
    [
        ([], 4, False, True),
        (None, None, False, None),
        ([], None, False, None),
        ([], 1, True, False),
        ([], 0, True, True),
        ([], False, True, False),
    ],
)
def test_missing_or_inconsistent_read_is_not_a_closed_empty_search(
    rows, total, complete, more
):
    base = reading("Invoice", ["number"], {}, [], 1)
    rec = EvidenceRecord.create(
        base.evidence_id,
        base.task_id,
        "query",
        base.call_identity,
        base.provenance,
        dict(data=rows, total_count=total, complete=complete, has_more=more),
    )
    rule = messages("Any invoices?", rec)
    assert "no match in the visible data" not in rule
    if rows is not None:
        assert "cannot establish absence" in rule


def test_confirmed_measurements_can_differ_including_zero():
    rows = [{"region": "Central", "deviation": 0}, {"region": "North", "deviation": -3}]
    rec = reading(
        "Survey", ["region", "deviation"], {"region_In": ["Central", "North"]}, rows, 1
    )
    rule = messages("Give the recorded deviations for Central and North.", rec)
    assert "fully covered requested set" in rule
    assert "no match in the visible data" not in rule
    assert "Central" not in rule and "North" not in rule
    assert rec.payload()["data"] == rows


def test_empty_alternative_cannot_override_a_matching_source():
    one = reading("Course", ["id"], {"code_Exact": "Q"}, [], 1)
    two = reading("Course", ["id"], {"label_Exact": "Q"}, [{"id": "a"}], 2)
    rule = messages("Which courses match Q?", one, two)
    assert "open-ended searches" in rule and "no match in the visible data" in rule
    assert "only if the relevant search is complete and empty" in rule
    assert "Preserve supported matches" in rule


@pytest.mark.parametrize("code", ["provider_error", "database_error"])
def test_failed_operation_is_not_a_negative_receipt(code):
    from general_manager.chat.planned.scheduler import _Runner

    failure = {
        "status": "error",
        "code": code,
        "data": [],
        "total_count": 0,
        "complete": True,
        "has_more": False,
    }
    assert not _Runner._valid_tool_evidence("query", failure)
    assert "no match in the visible data" not in messages("Which invoices?")
