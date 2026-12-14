"""The dated scalar must belong to the same observed child as the numeric value."""

from dataclasses import replace

import pytest

from general_manager.chat.planned.calculation_scope import (
    validate_calculation_binding_evidence,
)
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
from general_manager.chat.planned.evidence_selection import covers_requirement
from general_manager.chat.planned.group_actions import expand_group_calculations
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from tests.unit.test_chat_planned_scheduler import _task


def _source(rows, binding):
    source = EvidenceRequirement("rows", "query", "observed rows", None)
    total = EvidenceRequirement("total", "calculation", "year totals", "sum", binding)
    task = replace(
        _task("t"),
        requirements=(source, total),
        completion_criteria=("rows", "total"),
        routing_features=("requires_calculation",),
    )
    store = EvidenceStore()
    store.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity("query", {"manager": "Ledger"}),
            {},
            {
                "data": rows,
                "total_count": len(rows),
                "has_more": False,
                "complete": True,
            },
        ),
        requirement=source,
    )
    return task, store


def _totals(rows, binding):
    task, store = _source(rows, binding)
    validate_calculation_binding_evidence(task, "total", binding, store)
    actions = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    records = []
    results = {}
    requirement = task.requirements[1]
    for index, (_, action) in enumerate(actions):
        record = calculate_evidence(
            f"sum-{index}",
            "t",
            "sum",
            [
                CalculationOperand(item["evidence_id"], tuple(item["path"]))
                for item in action["operands"]
            ],
            store,
            require_linked=True,
            binding=binding,
        )
        store.add(record, requirement=requirement)
        records.append(record)
        payload = record.payload()
        scope = payload["scope"]
        assert scope["population_complete"] and scope["query_evidence_id"] == "q"
        assert scope["utc_year_by"] == [list(p) for p in binding.utc_year_by]
        (key,) = scope["groups"]
        results[tuple(key)] = (payload["value"], scope["unit"], scope["leaf_paths"])
    assert covers_requirement(store, "t", requirement, records)
    assert not covers_requirement(store, "t", requirement, records[:-1])
    return results


def test_group_load_and_available_hours_separately_within_asset_basis_and_utc_year():
    # Available hours here are disjoint monthly amounts, never a repeated annual figure.
    def point(day, basis, load, available):
        return dict(day=day, basis=basis, load=load, available=available, unit="h")

    rows = [
        {
            "asset": "X",
            "points": [
                point("2032-02-01", "observed", 0, 300),
                point("2031-12-01", "observed", 9, 70),
                point("2032-01-01", "approved", 100, 100),
                point("2032-01-01", "observed", 110, 100),
                point("2032-02-01", "approved", 240, 300),
            ],
        },
        {"asset": "Y", "points": [point("2032-01-01", "observed", 4, 20)]},
    ]
    load = CalculationBinding(
        ("rows",),
        ("points", "*", "load"),
        (("asset",), ("points", "*", "basis")),
        ("points", "*", "unit"),
        (("points", "*", "day"),),
    )
    available = replace(load, value_path=("points", "*", "available"))
    loads = _totals(rows, load)
    capacities = _totals(rows, available)
    assert {key: (v[0], capacities[key][0]) for key, v in loads.items()} == {
        ("X", "observed", 2031): (9, 70),
        ("X", "observed", 2032): (110, 400),
        ("X", "approved", 2032): (340, 400),
        ("Y", "observed", 2032): (4, 20),
    }
    assert loads["X", "observed", 2032][1:] == (
        "h",
        [
            ["data", 0, "points", 0, "load"],
            ["data", 0, "points", 3, "load"],
        ],
    )
    rows[0]["points"][0]["load"] = None
    with pytest.raises(CalculationError):
        _totals(rows, load)
    assert (
        _totals(rows, replace(load, selected_groups=(("X", "approved", 2032),)))[
            "X", "approved", 2032
        ][0]
        == 340
    )


def _shipments():
    def event(when, qty):
        return {"when": {"at": when}, "qty": qty, "unit": "kg"}

    return [
        {
            "buyer": "B",
            "booked": "2031-04-01",
            "lines": [event("2032-01-01T00:10:00+01:00", 3), event("2032-08-02", 7)],
        },
        {
            "buyer": "B",
            "booked": "2031-03-01",
            "lines": [event("2031-12-31T23:40:00-02:00", 5), event("2031-10-12", 11)],
        },
    ]


SHIPMENTS = CalculationBinding(
    ("rows",),
    ("lines", "*", "qty"),
    (("buyer",),),
    ("lines", "*", "unit"),
    (("lines", "*", "when", "at"),),
)


def test_year_alone_selects_child_grain_across_reordered_shipments():
    rows = _shipments()
    result = _totals(rows, SHIPMENTS)
    assert result == {
        ("B", 2031): (
            14,
            "kg",
            [["data", 0, "lines", 0, "qty"], ["data", 1, "lines", 1, "qty"]],
        ),
        ("B", 2032): (
            12,
            "kg",
            [["data", 0, "lines", 1, "qty"], ["data", 1, "lines", 0, "qty"]],
        ),
    }
    rows[1]["lines"].pop()
    with pytest.raises(CalculationError, match="missing from at least one parent"):
        _totals(rows, replace(SHIPMENTS, selected_groups=(("B", 2031),)))


def test_root_year_is_preserved_when_distinguishing_parent_populations():
    rows = _shipments()
    root = replace(SHIPMENTS, utc_year_by=(("booked",),))
    assert _totals(rows, root)["B", 2031][:2] == (26, "kg")
    rows[1]["booked"] = "2032-01-01"
    rows[1]["lines"].pop()
    mixed = replace(root, utc_year_by=root.utc_year_by + SHIPMENTS.utc_year_by)
    assert {k: v[0] for k, v in _totals(rows, mixed).items()} == {
        ("B", 2031, 2031): 3,
        ("B", 2031, 2032): 7,
        ("B", 2032, 2032): 5,
    }


@pytest.mark.parametrize("bad", [None, "2031-02-29", "2031-01-01T01:00:00", "missing"])
def test_unproven_child_date_never_disappears_from_a_selected_year(bad):
    rows = _shipments()
    when = rows[1]["lines"][0]["when"]
    if bad == "missing":
        when.clear()
    else:
        when["at"] = bad
    with pytest.raises(CalculationError):
        _totals(rows, replace(SHIPMENTS, selected_groups=(("B", 2031),)))


@pytest.mark.parametrize(
    "path",
    [("other", "*", "at"), ("lines", "when", "at"), ("lines", "*", "when", "*", "at")],
)
def test_no_unbound_year_traversal(path):
    rows = _shipments()
    for row in rows:
        row["other"] = [{"at": "2031-05-20"}] * 2
    with pytest.raises(CalculationError):
        _totals(rows, replace(SHIPMENTS, utc_year_by=(path,)))


def test_parent_year_only_keeps_the_complete_parent_anchor():
    root = replace(SHIPMENTS, utc_year_by=(("booked",),))
    assert _totals(_shipments(), root)["B", 2031][:2] == (26, "kg")


@pytest.mark.parametrize(
    "defect", ["foreign_task", "unit", "duplicate", "parent_anchor", "cross_year"]
)
def test_nested_year_keeps_ownership_unit_and_exact_operand_checks(defect):
    rows = _shipments()
    if defect == "unit":
        rows[1]["lines"][1]["unit"] = "lb"
    _, store = _source(rows, SHIPMENTS)
    anchor = CalculationOperand("q", ("data", 0, "lines", 0))
    operands = [anchor]
    first = CalculationOperand("q", ("data", 0, "lines", 0, "qty"))
    if defect == "duplicate":
        operands = [first, first]
    if defect == "parent_anchor":
        operands = [CalculationOperand("q", ("data", 0))]
    if defect == "cross_year":
        operands = [first, CalculationOperand("q", ("data", 1, "lines", 0, "qty"))]
    with pytest.raises(CalculationError):
        calculate_evidence(
            "sum",
            "other" if defect == "foreign_task" else "t",
            "sum",
            operands,
            store,
            require_linked=True,
            binding=SHIPMENTS,
        )
