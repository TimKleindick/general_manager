"""One explicitly selected group against the complete, same-query sum."""

from decimal import Decimal
import pytest
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from general_manager.chat.planned.calculations import (
    CalculationError,
    CalculationOperand,
    calculate_evidence,
)
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    EvidenceStore,
    canonical_call_identity,
)


def source(store, key, *, zero=False, unit="h"):
    rows = [
        {"team": team, "hours": 0 if zero else value, "unit": unit, "other": value}
        for team, value in [("A", 11), ("B", 48), ("A", 5), ("C", 0)]
    ]
    q = EvidenceRecord.create(
        key,
        "t",
        "query",
        canonical_call_identity("query", {"manager": "Load", "filters": {"site": key}}),
        {},
        dict(data=rows, complete=True, has_more=False, total_count=len(rows)),
    )
    store.add(q, requirement=EvidenceRequirement("source", "query", "loads", None))


def subtotal(
    store, key, team=None, *, field="hours", q="q", unit_path=("unit",), op="sum"
):
    b = CalculationBinding(
        ("source",),
        (field,),
        (("team",),) if team else (),
        unit_path,
        selected_groups=((team,),) if team else (),
    )
    rows = store.get(q).payload()["data"]
    operands = [
        CalculationOperand(q, ("data", i, field))
        for i, v in enumerate(rows)
        if not team or v["team"] == team
    ]
    rec = calculate_evidence(
        key, "t", op, operands, store, require_linked=True, binding=b
    )
    store.add(rec, requirement=EvidenceRequirement(key, "calculation", key, op, b))


def ratio(store, *, reverse=False, op="percentage"):
    names = ("part", "whole")
    return calculate_evidence(
        "share",
        "t",
        op,
        [
            CalculationOperand(n, ("value",))
            for n in (names[::-1] if reverse else names)
        ],
        store,
        require_linked=True,
        binding=CalculationBinding(names, None),
    )


@pytest.mark.parametrize(
    "team,value,indices", [("A", 25, [0, 2]), ("B", 75, [1]), ("C", 0, [3])]
)
def test_proved_subset(team, value, indices):
    s = EvidenceStore()
    source(s, "q")
    subtotal(s, "part", team)
    subtotal(s, "whole")
    result = ratio(s).payload()
    assert Decimal(result["value"]) == value
    scope = result["scope"]
    assert scope["unit"] == "%" and scope["population_complete"]
    assert scope["percentage_sources"] == {
        "numerator": "part",
        "denominator": "whole",
        "numerator_paths": [["data", i, "hours"] for i in indices],
        "denominator_paths": [["data", i, "hours"] for i in range(4)],
        "unit": "h",
    }
    assert scope["groups"] == [[team]]


@pytest.mark.parametrize(
    "kind",
    [
        "reverse",
        "field",
        "foreign",
        "unknown_unit",
        "max",
        "zero",
        "sum",
        "difference",
        "ratio",
    ],
)
def test_otherwise_reject(kind):
    s = EvidenceStore()
    source(s, "q", zero=kind == "zero")
    source(s, "other")
    unit = None if kind == "unknown_unit" else ("unit",)
    subtotal(s, "part", "A", unit_path=unit)
    subtotal(
        s,
        "whole",
        field="other" if kind == "field" else "hours",
        q="other" if kind == "foreign" else "q",
        unit_path=unit,
        op="maximum" if kind == "max" else "sum",
    )
    with pytest.raises(CalculationError):
        ratio(
            s,
            reverse=kind == "reverse",
            op=kind if kind in ("difference", "sum", "ratio") else "percentage",
        )


def all_subtotals(store, order, chosen, *, selected=()):
    binding = CalculationBinding(
        ("source",), ("hours",), (("team",),), ("unit",), selected_groups=selected
    )
    rows = store.get("q").payload()["data"]
    requirement = EvidenceRequirement("part", "calculation", "teams", "sum", binding)
    for team in order:
        operands = [
            CalculationOperand("q", ("data", i, "hours"))
            for i, row in enumerate(rows)
            if row["team"] == team
        ]
        record = calculate_evidence(
            "part" if team == chosen else "team-" + team,
            "t",
            "sum",
            operands,
            store,
            require_linked=True,
            binding=binding,
        )
        store.add(record, requirement=requirement)


@pytest.mark.parametrize("order", ["ABC", "CBA"])
@pytest.mark.parametrize("team,expected", [("A", 25), ("B", 75), ("C", 0)])
def test_select_one_completed_sum_by_operand(order, team, expected):
    store = EvidenceStore()
    source(store, "q")
    all_subtotals(store, order, team)
    subtotal(store, "whole")
    result = ratio(store).payload()
    assert result["value"] == expected
    assert result["scope"]["groups"] == [[team]]
    assert result["scope"]["percentage_sources"]["numerator"] == "part"
    assert "selected_groups" not in store.get("part").payload()["binding"]


@pytest.mark.parametrize(
    "kind", ["reverse", "foreign", "field", "multiple", "zero", "unknown"]
)
def test_late_selection_still_requires_exact_scope(kind):
    store = EvidenceStore()
    source(store, "q", zero=kind == "zero")
    source(store, "other")
    all_subtotals(
        store,
        "ABC",
        "Z" if kind == "unknown" else "B",
        selected=(("A",), ("B",), ("C",)) if kind == "multiple" else (),
    )
    subtotal(
        store,
        "whole",
        q="other" if kind == "foreign" else "q",
        field="other" if kind == "field" else "hours",
    )
    with pytest.raises(CalculationError):
        ratio(store, reverse=kind == "reverse")
