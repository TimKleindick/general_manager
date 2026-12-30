"""Follow-up population criteria and explicit selections have distinct authority."""

import json

import pytest

from general_manager.chat.planned import synthesis
from general_manager.chat.providers.base import Message
from tests.unit.test_synthesis_visible_scope import reading


@pytest.mark.parametrize(
    "request_text,regions,statuses,sites",
    [
        ("Include closed yards too.", ["West"], ["open", "closed"], [7, 9, 12]),
        ("Now only the closed yards.", ["West"], ["closed"], [12]),
        ("List those same two again.", ["West"], ["open"], [7, 9]),
        (
            "Include closed yards only at these two sites.",
            ["West"],
            ["open", "closed"],
            [7, 9],
        ),
    ],
)
def test_held_out_membership_changes_do_not_rewrite_queries(
    request_text, regions, statuses, sites
):
    # The plan and authenticated query supply the filters, never the prior prose.
    filters = {"region_In": regions, "year_Exact": 2031, "status_In": statuses}
    if request_text.endswith("two sites."):
        filters["siteId_In"] = [7, 9]
    source = reading(
        "Yard",
        ["siteId", "status"],
        filters,
        [{"siteId": i, "status": "closed" if i == 12 else "open"} for i in sites],
        1,
    )
    prior = [
        Message("user", "Which sites have open yards in West for 2031?"),
        Message("assistant", "Sites 7 and 9."),
    ]
    rule, data = synthesis._messages(
        request_text, (source,), {}, conversation_context=prior
    )
    ref = json.loads(data.content.split("=", 1)[1])
    assert ref["original_request"] == request_text
    assert [m["content"] for m in ref["conversation_context"]] == [
        m.content for m in prior
    ]
    assert ref["resolved_evidence"] == synthesis._evidence_data((source,))
    assert (
        json.loads(ref["resolved_evidence"][0]["call_identity"])["args"]["filters"]
        == filters
    )
    assert "prior assistant claims are not record evidence" in rule.content
    assert "widens or narrows" in rule.content
    assert "independent user restrictions" in rule.content
    assert "re-evaluate membership" in rule.content
    assert "uniquely corroborates" in rule.content
    assert "West" not in rule.content


def test_total_after_change_keeps_current_evidence_and_excludes_foreign_proof():
    history = [
        Message("user", "Include all contract types."),
        Message("assistant", "Only the previous two are listed."),
    ]
    source = reading("Vendor", ["id"], {}, [{"id": j} for j in (4, 7, 8)], 1)
    rule, data = synthesis._messages(
        "How many now?", (source,), {}, conversation_context=history
    )
    ref = json.loads(data.content.split("=", 1)[1])
    assert ref["resolved_evidence"][0]["payload"]["total_count"] == 3
    with pytest.raises(ValueError, match="ineligible"):
        synthesis._parse_result(
            json.dumps({"answer": "Three", "evidence_ids": ["foreign:query:1"]}),
            frozenset((source.evidence_id,)),
        )
    assert "Carry the revised scope into subsequent totals" in rule.content
    assert "matching complete calculation" in rule.content


def test_partial_scope_cannot_prove_a_complete_population():
    partial = reading("Yard", ["siteId"], {}, [{"siteId": 5}], 1, complete=False)
    rule, data = synthesis._messages(
        "Now include all statuses.",
        (partial,),
        {},
        conversation_context=[Message("assistant", "Site 5.")],
    )
    page = json.loads(data.content.split("=", 1)[1])["resolved_evidence"][0]["payload"]
    assert page["has_more"] and not page["complete"]
    assert "A partial page, null or error cannot establish absence" in rule.content
    assert "disclose incomplete coverage" in rule.content
