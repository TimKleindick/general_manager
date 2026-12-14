"""Explicit subtotals on complete, single-query scalar rows."""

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


def setup_case(
    *, reverse=False, quantity=0, unit="h", complete=True, keys=("north", "east")
):
    rows = [
        {"site": {"key": key}, "period": 2031, "total": {"value": value, "unit": u}}
        for key, value, u in [
            ("north", 12, "h"),
            ("south", 900, "h"),
            ("east", quantity, unit),
            ("north", 5, "h"),
        ]
    ]
    rows.append(
        {"site": {"key": "north"}, "period": 2030, "total": {"value": 998, "unit": "h"}}
    )
    if reverse:
        rows.reverse()
    store = EvidenceStore()
    query = EvidenceRequirement("seen", "query", "site totals", None)
    store.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity("query", {"manager": "Site"}),
            {},
            {
                "data": rows,
                "total_count": len(rows),
                "has_more": not complete,
                "complete": complete,
            },
        ),
        requirement=query,
    )
    b = CalculationBinding.from_mapping(
        {
            "source_requirement_ids": ["seen"],
            "value_path": ["total", "value"],
            "unit_path": ["total", "unit"],
            "group_by": [["site", "key"], ["period"]],
            "selected_groups": [[x, 2031] for x in keys],
            "combine_groups": True,
        }
    )
    total = EvidenceRequirement(
        "sum", "calculation", "selected sites combined", "sum", b
    )
    return store, replace(_task("t"), requirements=(query, total)), b


@pytest.mark.parametrize("reverse,quantity,total", [(False, 0, 17), (True, 8, 25)])
def test_complete_scalar_subtotal(reverse, quantity, total):
    store, task, b = setup_case(reverse=reverse, quantity=quantity)
    validate_calculation_binding_evidence(task, "sum", b, store)
    [(_, a)] = expand_group_calculations(
        task, [{"requirement_id": "sum", "query_evidence_id": "q"}], store
    )
    operands = [CalculationOperand("q", tuple(item["path"])) for item in a["operands"]]
    assert len(operands) == 3

    def compute(items, op="sum"):
        return calculate_evidence(
            "result", "t", op, items, store, binding=b, require_linked=True
        )

    result = compute(operands)
    assert result.payload()["value"] == total
    scope = result.payload()["scope"]
    assert scope["groups"] == [["north", 2031], ["east", 2031]]
    assert scope["unit"] == "h" and scope["population_complete"]
    assert scope["leaf_paths"] == [list(o.path) for o in operands]
    assert scope["query_evidence_id"] == "q"
    for bad in (
        operands[:-1],
        [*operands, operands[0]],
        [*operands[1:], operands[-1]],
        [
            *operands,
            CalculationOperand("q", ("data", 0 if reverse else 4, "total", "value")),
        ],
    ):
        with pytest.raises(CalculationError):
            compute(bad)
    with pytest.raises(CalculationError):
        compute(operands, "average")
    with pytest.raises(CalculationError):
        calculate_evidence(
            "bad", "other", "sum", operands, store, binding=b, require_linked=True
        )
    store.add(result, requirement=task.requirements[-1])
    assert covers_requirement(store, "t", task.requirements[-1], [result])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"keys": ("north", "absent")},
        {"quantity": None},
        {"unit": "kg"},
        {"unit": None},
        {"complete": False},
    ],
)
def test_missing_incomplete_mixed_units_rejected(kwargs):
    store, task, b = setup_case(**kwargs)
    with pytest.raises(CalculationError):
        validate_calculation_binding_evidence(task, "sum", b, store)


def test_no_implicit_scope_or_reduction():
    store, task, b = setup_case()
    for kw in (
        dict(unit_path=None),
        dict(selected_groups=()),
        dict(selected_groups=(("north", 2031),) * 2),
        dict(value_path=("points", "*", "value")),
        dict(rollup_prefix=1, combine_groups=False),
    ):
        with pytest.raises(ValueError):
            replace(b, **kw)
    ordinary = replace(b, combine_groups=False)
    task = replace(
        task,
        requirements=(
            task.requirements[0],
            replace(task.requirements[1], binding=ordinary),
        ),
    )
    assert (
        len(
            expand_group_calculations(
                task, [{"requirement_id": "sum", "query_evidence_id": "q"}], store
            )
        )
        == 2
    )
