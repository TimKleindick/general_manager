"""Deferred selection must admit exactly the same scoped part/whole proof."""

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
from general_manager.chat.planned.models import (
    CalculationBinding,
    EvidenceRequirement,
    PlannedTask,
)
from general_manager.chat.planned.validation import (
    bind_calculation_requirement,
    expected_routing_features,
)
from tests.unit.test_selected_population_share import (
    all_subtotals,
    ratio,
    source,
    subtotal,
)


def bind(store, operation="percentage", ids=("part", "whole")):
    requirements = (
        EvidenceRequirement("source", "query", "workload", None),
        *(
            EvidenceRequirement(
                key,
                "calculation",
                key,
                "sum",
                CalculationBinding.from_mapping(store.get(key).payload()["binding"]),
            )
            for key in ("part", "whole")
        ),
        EvidenceRequirement(
            "result",
            "calculation",
            "team share",
            operation,
            None,
            binding_required=True,
        ),
    )
    binding = CalculationBinding(ids, None)
    task = PlannedTask(
        "t",
        "Calculate team share.",
        (),
        requirements,
        tuple(r.requirement_id for r in requirements),
        tuple(expected_routing_features((), (r.kind for r in requirements))),
    )
    bound = bind_calculation_requirement(task, "result", binding)
    validate_calculation_binding_evidence(bound, "result", binding, store)


@pytest.mark.parametrize("team,expected", [("A", 25), ("B", 75), ("C", 0)])
@pytest.mark.parametrize("order", ["ABC", "CBA"])
def test_binding_proves_all_candidates_without_publishing_or_choosing(
    team, expected, order
):
    store = EvidenceStore()
    source(store, "q")
    all_subtotals(store, order, team)
    subtotal(store, "whole")
    before = store.for_task("t")
    bind(store)
    assert store.for_task("t") == before
    assert ratio(store).payload()["value"] == expected


def test_one_explicit_group():
    store = EvidenceStore()
    source(store, "q")
    subtotal(store, "part", "A")
    subtotal(store, "whole")
    bind(store)
    assert ratio(store).payload()["value"] == 25


@pytest.mark.parametrize(
    "case",
    [
        "other_actor_receipt",
        "period",
        "filter",
        "unit",
        "field",
        "reverse",
        "zero",
        "ratio",
        "sum",
        "duplicate_part",
        "duplicate_total",
        "wrong_grouping",
        "extra_foreign_part",
        "unknown_unit",
    ],
)
def test_no_cross_population_or_operation_shortcut(case):
    store = EvidenceStore()
    source(store, "q", zero=case == "zero")
    same = store.get("q")
    other = same.payload()
    identity = same.call_identity
    if case == "period":
        identity = canonical_call_identity(
            "query", {"manager": "Load", "filters": {"site": "q", "year": 2032}}
        )
    if case == "filter":
        identity = canonical_call_identity(
            "query", {"manager": "Load", "filters": {"site": "different"}}
        )
    if case == "unit":
        for row in other["data"]:
            row["unit"] = "min"
    if case == "other_actor_receipt":
        other["data"].append(dict(team="restricted", hours=64, other=64, unit="h"))
        other["total_count"] += 1
    store.add(
        EvidenceRecord.create("other", "t", "query", identity, {}, other),
        requirement=EvidenceRequirement("source", "query", "hours", None),
    )
    unit_path = None if case == "unknown_unit" else ("unit",)
    subtotal(store, "part", "A", unit_path=unit_path)
    subtotal(
        store,
        "whole",
        None,
        q="other"
        if case in ("filter", "period", "unit", "other_actor_receipt")
        else "q",
        field="other" if case == "field" else "hours",
        unit_path=unit_path,
    )
    if case.startswith("duplicate") or case in ("extra_foreign_part", "wrong_grouping"):
        key = "whole" if case == "duplicate_total" else "part"
        first = store.get(key)
        if case == "extra_foreign_part":
            subtotal(store, "extra", "A", q="other")
            item = store.get("extra")
        elif case == "wrong_grouping":
            item = store.get("whole")
        else:
            item = first
        store.add(
            replace(item, evidence_id="duplicate"),
            requirement=EvidenceRequirement(key, "calculation", key, "sum"),
        )
    with pytest.raises(CalculationError):
        bind(
            store,
            case if case in ("ratio", "sum") else "percentage",
            ("whole", "part") if case == "reverse" else ("part", "whole"),
        )


@pytest.mark.parametrize("bad", ["missing", "duplicate", "incomplete", "mixed_units"])
def test_invalid_leaves_cannot_supply_a_group(bad):
    store = EvidenceStore()
    source(store, "q")
    rows = store.get("q").payload()
    if bad == "missing":
        rows["data"][2]["hours"] = None
    if bad == "incomplete":
        rows["has_more"] = True
    if bad == "mixed_units":
        rows["data"][2]["unit"] = "min"
    store.add(
        EvidenceRecord.create("rows", "t", "query", "read", {}, rows),
        requirement=EvidenceRequirement("source", "query", "work", None),
    )
    binding = CalculationBinding(("source",), ("hours",), (("team",),), ("unit",))
    with pytest.raises(CalculationError):
        calculate_evidence(
            "x",
            "t",
            "sum",
            [
                CalculationOperand("rows", ("data", i, "hours"))
                for i in ([0, 0, 2] if bad == "duplicate" else [0, 2])
            ],
            store,
            require_linked=True,
            binding=binding,
        )


@pytest.mark.parametrize("operation,expected", [("ratio", 1), ("percentage", 100)])
def test_unrelated_regular_arithmetic_keeps_its_scope(operation, expected):
    store = EvidenceStore()
    source(store, "q")
    subtotal(store, "part", "A")
    subtotal(store, "whole", "A")
    bind(store, operation)
    assert ratio(store, op=operation).payload()["value"] == expected


def test_multiple_selected_keys_cannot_impersonate_one_group():
    store = EvidenceStore()
    source(store, "q")
    all_subtotals(store, "AB", "A", selected=(("A",), ("B",)))
    subtotal(store, "whole")
    with pytest.raises(CalculationError):
        bind(store)


def test_unlinked_team_cannot_be_used_as_a_numerator():
    store = EvidenceStore()
    source(store, "q")
    subtotal(store, "part", "A")
    subtotal(store, "unrelated", "B")
    subtotal(store, "whole")
    bind(store)
    with pytest.raises(CalculationError):
        calculate_evidence(
            "result",
            "t",
            "percentage",
            [CalculationOperand(key, ("value",)) for key in ("unrelated", "whole")],
            store,
            require_linked=True,
            binding=CalculationBinding(("part", "whole"), None),
        )
