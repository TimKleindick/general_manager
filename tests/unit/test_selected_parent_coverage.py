"""Only an exact, observed parent key can exclude an unrelated missing child list."""

from dataclasses import replace
import pytest
from general_manager.chat.planned.models import CalculationBinding
from tests.unit.test_chat_group_actions_r26 import (
    _action,
    _setup,
    _execute,
    _calculations,
)

BINDING = CalculationBinding(
    ("query",),
    ("hours", "*", "value"),
    (("hours", "*", "period"), ("section", "code"), ("hours", "*", "source")),
    ("hours", "*", "unit"),
    selected_groups=(("june", "red", "P"), ("june", "blue", "P")),
    combine_groups=True,
)


def item(label, value):
    return {
        "section": {"code": label},
        "hours": [
            {"period": "may", "source": "P", "unit": "hour", "value": 12},
            {"period": "june", "source": "P", "unit": "hour", "value": value},
        ],
    }


@pytest.mark.parametrize("absent", [None, []])
@pytest.mark.parametrize(
    "variant", ["straight", "reverse", "duplicate", "grouped", "rollup", "year"]
)
def test_declared_subset_preserves_original_indices_and_only_selected_hours(
    monkeypatch, absent, variant
):
    rows = [
        item("red", 40),
        dict(section={"code": "green"}, hours=absent),
        item("blue", 8),
    ]
    binding = BINDING
    if variant == "reverse":
        rows.reverse()
    if variant == "duplicate":
        rows.append(item("blue", 2))
    if variant == "grouped":
        binding = replace(binding, combine_groups=False)
    if variant == "rollup":
        binding = replace(binding, combine_groups=False, rollup_prefix=1)
    if variant == "year":
        for i, row in enumerate(rows):
            row["date"] = "2031-02-26" if i == 1 else "2030-07-14"
        binding = replace(
            binding,
            group_by=(("hours", "*", "period"),),
            utc_year_by=(("date",),),
            selected_groups=(("june", 2030),),
        )
    runner = _setup(rows=rows, binding=binding)
    result = _execute(runner, monkeypatch, _action())
    assert result is None
    calculations = [x.payload() for x in _calculations(runner)]
    assert len(calculations) == (2 if variant == "grouped" else 1)
    assert sum(x["value"] for x in calculations) == (
        50 if variant == "duplicate" else 48
    )
    paths = [p for x in calculations for p in x["scope"]["leaf_paths"]]
    assert sorted(p[1] for p in paths) == (
        [0, 2, 3] if variant == "duplicate" else [0, 2]
    )
    assert all(p[2:] == ["hours", 1, "value"] for p in paths)
    assert all(x["scope"]["unit"] == "hour" for x in calculations)


@pytest.mark.parametrize(
    "case",
    [
        "same_id",
        "included",
        "no_parent",
        "all",
        "invalid_value",
        "missing_key",
        "null_key",
        "mixed_type",
        "missing_list",
        "mixed_units",
        "partial",
        "malformed",
        "unknown_child",
    ],
)
def test_unknown_parents_or_gaps_in_the_selected_membership_never_qualify(
    monkeypatch, case
):
    rows = [
        item("red", 40),
        dict(section={"code": "green"}, hours=None),
        item("blue", 8),
    ]
    binding = BINDING
    if case == "same_id":
        rows[1]["section"]["code"] = "red"
    if case == "included":
        binding = replace(
            binding, selected_groups=(*binding.selected_groups, ("june", "green", "P"))
        )
    if case == "no_parent":
        binding = replace(
            binding, group_by=(("hours", "*", "period"),), selected_groups=(("june",),)
        )
    if case == "all":
        binding = replace(binding, combine_groups=False, selected_groups=())
    if case == "invalid_value":
        rows[-1]["hours"][-1]["value"] = None
    if case == "missing_key":
        del rows[1]["section"]["code"]
    if case == "null_key":
        rows[1]["section"]["code"] = None
    if case == "mixed_type":
        rows[1]["section"]["code"] = 1
    if case == "missing_list":
        del rows[1]["hours"]
    if case == "mixed_units":
        rows[-1]["hours"][-1]["unit"] = "day"
    if case == "malformed":
        rows[1]["hours"] = "n/a"
    if case == "unknown_child":
        rows[1]["hours"] = [{"period": None, "value": 7, "unit": "hour", "source": "P"}]
    runner = _setup(
        rows=rows,
        binding=binding,
        payload_updates={"complete": False, "has_more": True}
        if case == "partial"
        else None,
    )
    records = runner.evidence.records
    assert _execute(runner, monkeypatch, _action()) == "provider_failed"
    assert runner.evidence.records == records and not _calculations(runner)
