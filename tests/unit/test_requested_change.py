"""Planner guidance and independent checks of the existing ordered evidence path."""

from dataclasses import replace
from typing import Any

import pytest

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
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from general_manager.chat.planned.planner import _request_messages


@pytest.mark.parametrize("correction", [False, True])
def test_requested_change_is_planned_before_synthesis(correction: bool) -> None:
    instruction = _request_messages(
        "Compare the two readings", [], {}, correction=correction
    )[0].content
    assert "quantitative comparison of two states" in instruction
    assert "difference (target minus baseline)" in instruction
    assert "explicit direction" in instruction and "chronology" in instruction
    assert "same complete query" in instruction
    assert "qualitative or values-only" in instruction
    assert "missing is not zero" in instruction


def _stock(order: list[tuple[str, int]], *, fault: str | None = None) -> EvidenceStore:
    store = EvidenceStore()
    source = EvidenceRequirement("read", "query", "Stock observations", None)
    binding = CalculationBinding(
        ("read",), ("balance", "value"), (("period",),), ("balance", "unit")
    )
    rows = [
        dict(
            period=k,
            balance=dict(value=v, unit="pieces"),
            allocated=dict(value=v, unit="pieces"),
        )
        for k, v in order
    ]
    close = next(r for r in rows if r["period"] == "end")
    if fault == "missing":
        close["balance"]["value"] = None
    if fault == "unit":
        close["balance"]["unit"] = "boxes"
    for site in ("east", "west") if fault == "source" else ("east",):
        store.add(
            EvidenceRecord.create(
                site,
                "task",
                "query",
                canonical_call_identity(
                    "query", dict(manager="Stock", filters=dict(site=site))
                ),
                {},
                dict(
                    data=rows,
                    total_count=len(rows),
                    complete=fault != "partial",
                    has_more=fault == "partial",
                ),
            ),
            requirement=source,
        )
    for index, row in enumerate(rows):
        key = row["period"]
        b = binding
        if fault == "basis" and key == "end":
            b = replace(
                binding,
                value_path=("allocated", "value"),
                unit_path=("allocated", "unit"),
            )
        site = "west" if fault == "source" and key == "end" else "east"
        level = calculate_evidence(
            key,
            "task",
            "sum",
            [CalculationOperand(site, ("data", index, *b.value_path))],
            store,
            require_linked=True,
            binding=b,
        )
        store.add(
            level,
            requirement=EvidenceRequirement(
                "levels", "calculation", "Stock per period", "sum", b
            ),
        )
    return store


def _delta(store: EvidenceStore, target: str, baseline: str) -> dict[str, Any]:
    return calculate_evidence(
        "delta",
        "task",
        "difference",
        [CalculationOperand(key, ("value",)) for key in (target, baseline)],
        store,
        require_linked=True,
        binding=CalculationBinding(("levels",), None),
    ).payload()


@pytest.mark.parametrize("reverse_rows", [False, True])
def test_signed_stock_change_uses_operand_order_and_retains_measured_zero(
    reverse_rows: bool,
) -> None:
    rows = [("start", 17), ("end", 0)]
    store = _stock(rows[::-1] if reverse_rows else rows)
    assert _delta(store, "end", "start")["value"] == -17
    assert _delta(store, "start", "end")["value"] == 17
    assert _delta(store, "start", "end")["scope"]["unit"] == "pieces"


@pytest.mark.parametrize("fault", ["missing", "unit", "partial", "source", "basis"])
def test_incomparable_stock_change_cannot_be_certified(fault: str) -> None:
    with pytest.raises(CalculationError):
        _delta(_stock([("start", 17), ("end", 0)], fault=fault), "end", "start")
