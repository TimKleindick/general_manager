"""Verify source-bound reductions and scope reuse within one calculation."""

from dataclasses import replace
from unittest.mock import patch

import pytest

from general_manager.chat.planned import calculation_scope as scope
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
from tests.unit.test_deferred_group_percentage import bind
from tests.unit.test_selected_population_share import all_subtotals, source, subtotal

QUERY = EvidenceRequirement("source", "query", "measured loads", None)


def _records(rows: list[dict[str, object]]) -> EvidenceStore:
    store = EvidenceStore()
    store.add(
        EvidenceRecord.create(
            "q",
            "t",
            "query",
            canonical_call_identity("query", {"manager": "Load"}),
            {},
            {
                "data": rows,
                "complete": True,
                "has_more": False,
                "total_count": len(rows),
            },
        ),
        requirement=QUERY,
    )
    return store


def _task(*requirements: EvidenceRequirement) -> PlannedTask:
    return PlannedTask(
        "t",
        "Compute verified totals",
        (),
        (QUERY, *requirements),
        tuple(r.requirement_id for r in (QUERY, *requirements)),
        (),
    )


@pytest.mark.parametrize("nested", [False, True])
def test_prebound_reduction_must_end_at_scalar_leaves(nested: bool) -> None:
    store = _records(
        [{"team": "N", "values": [2, 3], "points": [{"values": [2, 3]}], "unit": "h"}]
    )
    binding = CalculationBinding(
        ("source",),
        ("points", "*", "values") if nested else ("values",),
        (("team",),),
        ("unit",),
        selected_groups=(("N",),),
        combine_groups=not nested,
    )
    path = ("points", 0, "values") if nested else ("values",)
    with pytest.raises(CalculationError, match="scalar"):
        calculate_evidence(
            "sum",
            "t",
            "sum",
            [CalculationOperand("q", ("data", 0, *path))],
            store,
            binding=binding,
        )


def test_combined_sum_must_be_representable_before_binding() -> None:
    store = _records(
        [
            {"team": "N", "hours": "1e1500", "unit": "h"},
            {"team": "S", "hours": "1e-3000", "unit": "h"},
        ]
    )
    binding = CalculationBinding(
        ("source",),
        ("hours",),
        (("team",),),
        ("unit",),
        selected_groups=(("N",), ("S",)),
        combine_groups=True,
    )
    task = _task(EvidenceRequirement("result", "calculation", "total", "sum", binding))
    with pytest.raises(CalculationError, match="precision"):
        scope.validate_calculation_binding_evidence(task, "result", binding, store)


def test_nested_years_roll_up_by_parent_across_utc_boundary() -> None:
    rows = [
        {
            "site": "X",
            "points": [
                {"day": "2032-01-01T00:01:00+02:00", "value": 2},
                {"day": "2032-01-01", "value": 5},
            ],
        }
    ]
    binding = CalculationBinding(
        ("source",),
        ("points", "*", "value"),
        (("site",),),
        utc_year_by=(("points", "*", "day"),),
        selected_groups=(("X", 2031), ("X", 2032)),
        rollup_prefix=1,
    )
    result = calculate_evidence(
        "total",
        "t",
        "sum",
        [CalculationOperand("q", ("data", 0, "points", i, "value")) for i in range(2)],
        _records(rows),
        binding=binding,
    ).payload()
    assert result["value"] == 7
    assert result["scope"]["groups"] == [["X", 2031], ["X", 2032]]


def test_child_index_is_built_once_per_rollup(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        {"site": s, "points": [{"period": i, "value": i} for i in range(4)]}
        for s in ("X", "Y", "X")
    ]
    binding = CalculationBinding(
        ("source",),
        ("points", "*", "value"),
        (("site",), ("points", "*", "period")),
        selected_groups=tuple((s, i) for s in ("X", "Y") for i in range(4)),
        rollup_prefix=1,
    )
    from tests.unit.test_chat_group_actions_r26 import (
        _setup,
        _action,
        _execute,
        _calculations,
    )

    runner = _setup(
        rows=rows, binding=replace(binding, source_requirement_ids=("query",))
    )
    with patch.object(
        scope, "observed_child_groups", wraps=scope.observed_child_groups
    ) as scan:
        assert _execute(runner, monkeypatch, _action()) is None
        assert [
            len(item.payload()["scope"]["leaf_paths"]) for item in _calculations(runner)
        ] == [8, 4]
        assert scan.call_count == 1


def test_full_snapshot_is_decoded_once_for_many_leaves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _records([{"n": i} for i in range(50)])
    original = EvidenceRecord.payload
    reads = 0

    def counted(self: EvidenceRecord) -> object:
        nonlocal reads
        if self.kind == "query":
            reads += 1
        return original(self)

    monkeypatch.setattr(EvidenceRecord, "payload", counted)
    output = calculate_evidence(
        "total",
        "t",
        "sum",
        [CalculationOperand("q", ("data", i, "n")) for i in range(50)],
        store,
        binding=CalculationBinding(("source",), ("n",)),
    )
    assert output.payload()["value"] == 1225
    assert reads == 1


@pytest.mark.parametrize("proposal", ["part", "whole"])
def test_share_checks_both_immutable_binding_directions(proposal: str) -> None:
    store = EvidenceStore()
    source(store, "q")
    part = CalculationBinding(("source",), ("hours",), (("team",),), ("unit",))
    whole = CalculationBinding(("source",), ("other",), (), ("unit",))
    task = _task(
        EvidenceRequirement("part", "calculation", "group", "sum", part),
        EvidenceRequirement("whole", "calculation", "all", "sum", whole),
        EvidenceRequirement(
            "share",
            "calculation",
            "share",
            "percentage",
            CalculationBinding(("part", "whole"), None),
        ),
    )
    with pytest.raises(CalculationError, match="parent group"):
        scope.validate_calculation_binding_evidence(
            task, proposal, part if proposal == "part" else whole, store
        )


def test_corrected_query_can_have_its_own_total() -> None:
    store = EvidenceStore()
    source(store, "old")
    subtotal(store, "old_sum", q="old")
    store.add(
        replace(store.get("old_sum"), evidence_id="old_total"),
        requirement=EvidenceRequirement("whole", "calculation", "total", "sum"),
    )
    source(store, "q")
    subtotal(store, "part", "A")
    subtotal(store, "whole")
    bind(store)


def test_group_share_checks_the_common_denominator_once() -> None:
    from general_manager.chat.planned import calculations

    store = EvidenceStore()
    source(store, "q")
    all_subtotals(store, "ABC", "A")
    subtotal(store, "whole")
    with patch.object(
        calculations, "calculate", wraps=calculations.calculate
    ) as operation:
        bind(store)
        assert (
            sum(
                name == "sum" and len(values) == 4
                for (name, values), _ in operation.call_args_list
            )
            == 1
        )


@pytest.mark.parametrize("other_total", [False, True])
def test_difference_between_verified_shares_retains_both_sources(
    other_total: bool,
) -> None:
    store = EvidenceStore()
    source(store, "q")
    subtotal(store, "whole")
    if other_total:
        subtotal(store, "different")
    for team in ("B", "A"):
        subtotal(store, team, team)
        total = "different" if other_total and team == "A" else "whole"
        binding = CalculationBinding((team, total), None)
        item = calculate_evidence(
            "share-" + team,
            "t",
            "percentage",
            [CalculationOperand(n, ("value",)) for n in (team, total)],
            store,
            binding=binding,
        )
        store.add(
            item,
            requirement=EvidenceRequirement(
                item.evidence_id, "calculation", "share", "percentage", binding
            ),
        )
    ids = ("share-B", "share-A")
    gap = CalculationBinding(ids, None)
    task = _task(
        *(EvidenceRequirement(n, "calculation", "share", "percentage") for n in ids),
        EvidenceRequirement("gap", "calculation", "gap", "difference", gap),
    )
    operands = [CalculationOperand(n, ("value",)) for n in ids]
    if other_total:
        with pytest.raises(CalculationError):
            calculate_evidence("gap", "t", "difference", operands, store, binding=gap)
        return
    scope.validate_calculation_binding_evidence(task, "gap", gap, store)
    result = calculate_evidence(
        "gap", "t", "difference", operands, store, binding=gap
    ).payload()
    assert result["value"] == 50
    assert result["scope"]["unit"] == "percentage points"
    assert [s["numerator"] for s in result["scope"]["share_difference_sources"]] == [
        "B",
        "A",
    ]


def test_rebased_percentage_cannot_be_subtracted_as_an_original_share() -> None:
    store = EvidenceStore()
    source(store, "q")
    subtotal(store, "whole")

    def derive(key, op, *inputs):
        binding = CalculationBinding(tuple(dict.fromkeys(inputs)), None)
        item = calculate_evidence(
            key,
            "t",
            op,
            [CalculationOperand(n, ("value",)) for n in inputs],
            store,
            binding=binding,
        )
        store.add(
            item, requirement=EvidenceRequirement(key, "calculation", key, op, binding)
        )
        return item.payload()

    for team in ("A", "B"):
        subtotal(store, team, team)
        derive("share-" + team, "percentage", team, "whole")
    rebased = derive("new", "percentage", "share-A", "share-A")
    assert rebased["value"] == 100
    assert "percentage_sources" not in rebased["scope"]
    with pytest.raises(CalculationError):
        derive("false-gap", "difference", "new", "share-B")
    for op in ("average", "maximum", "sum"):
        carried = derive(op, op, "share-B")
        assert carried["value"] == 75
        assert "percentage_sources" not in carried["scope"]
        with pytest.raises(CalculationError):
            derive("false-indirect-gap", "difference", "new", op)
    direct = derive("true-gap", "difference", "share-A", "share-B")
    assert direct["value"] == -50
    assert direct["scope"]["unit"] == "percentage points"
    relative = derive("relative", "ratio", "true-gap", "true-gap")
    assert "share_difference_sources" not in relative["scope"]
