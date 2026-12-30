"""A project subtotal cannot satisfy a bound customer/year aggregate."""

from dataclasses import replace
import pytest
from general_manager.chat.planned.models import CalculationBinding, EvidenceRequirement
from general_manager.chat.planned.calculations import (
    CalculationOperand as Operand,
    CalculationError,
    calculate_evidence,
)
from general_manager.chat.planned.evidence import (
    EvidenceStore,
    EvidenceRecord,
    canonical_call_identity,
)


def fixture(complete=True, unit="pieces"):
    rows = [
        {
            "customer": "C01",
            "year": year,
            "project": project,
            "quantity": quantity,
            "unit": unit,
        }
        for year, quantity in [(2023, 50), (2024, 60)]
        for project in ["P01", "P02"]
    ]
    store = EvidenceStore()
    query = EvidenceRecord.create(
        "q",
        "t",
        "query",
        canonical_call_identity(
            "query", {"manager": "Shipment", "filters": {"customer": "C01"}}
        ),
        {},
        {"data": rows, "total_count": 4, "has_more": False, "complete": complete},
    )
    store.add(
        query,
        requirement=EvidenceRequirement("actuals", "query", "customer actuals", None),
    )
    binding = CalculationBinding(("actuals",), ("quantity",), (("year",),), ("unit",))
    return store, binding


def total(store, binding, name, indices):
    result = calculate_evidence(
        name,
        "t",
        "sum",
        [Operand("q", ("data", i, "quantity")) for i in indices],
        store,
        require_linked=True,
        binding=binding,
    )
    store.add(
        result,
        requirement=EvidenceRequirement(
            "annual", "calculation", "annual totals", "sum", binding
        ),
    )
    return result


def test_complete_group_chain_gives_customer_delta_twenty():
    store, binding = fixture()
    total(store, binding, "old", [0, 1])
    total(store, binding, "new", [2, 3])
    derived = CalculationBinding(("annual",), None, (), None)
    delta = calculate_evidence(
        "delta",
        "t",
        "difference",
        [Operand("new", ("value",)), Operand("old", ("value",))],
        store,
        require_linked=True,
        binding=derived,
    )
    assert delta.payload()["value"] == 20
    assert delta.payload()["scope"]["unit"] == "pieces"
    assert delta.payload()["scope"]["query_evidence_id"] == "q"


@pytest.mark.parametrize("indices", [[0], [0, 0], [0, 2], [0, 1, 2, 3]])
def test_group_requires_exact_complete_set_of_contributing_rows(indices):
    store, binding = fixture()
    with pytest.raises(CalculationError):
        total(store, binding, "bad", indices)


def test_individual_project_difference_cannot_satisfy_annual_total_binding():
    store, binding = fixture()
    total(store, binding, "old", [0, 1])
    with pytest.raises(CalculationError):
        calculate_evidence(
            "bad",
            "t",
            "difference",
            [
                Operand("q", ("data", 2, "quantity")),
                Operand("q", ("data", 0, "quantity")),
            ],
            store,
            require_linked=True,
            binding=CalculationBinding(("annual",), None, (), None),
        )


def test_incomplete_population_cannot_be_aggregated():
    store, binding = fixture(complete=False)
    with pytest.raises(CalculationError):
        total(store, binding, "bad", [0, 1])


def test_scope_metadata_is_recomputed_not_trusted():
    store, binding = fixture()
    valid = total(store, binding, "old", [0, 1])
    payload = valid.payload()
    payload["scope"]["unit"] = "EUR"
    forged = EvidenceRecord.create(
        "forged", "t", "calculation", valid.call_identity, valid.provenance, payload
    )
    store.add(
        forged,
        requirement=EvidenceRequirement(
            "annual", "calculation", "annual", "sum", binding
        ),
    )
    with pytest.raises(CalculationError):
        calculate_evidence(
            "bad",
            "t",
            "sum",
            [Operand("forged", ("value",))],
            store,
            require_linked=True,
        )


def test_unknown_unit_stays_unknown_without_guessing_field_names():
    store, binding = fixture()
    result = total(store, replace(binding, unit_path=None), "total", [0, 1])
    assert result.payload()["scope"]["unit"] is None


@pytest.mark.parametrize(
    ("date_value", "expected_year"),
    [
        ("2023-01-02", 2023),
        ("2023-12-31T23:30:00-02:00", 2024),
        ("2024-01-01T01:00:00+02:00", 2023),
    ],
)
def test_explicit_utc_year_grouping_respects_timestamp_offsets(
    date_value, expected_year
):
    from general_manager.chat.planned.calculation_scope import group_key

    binding = CalculationBinding(("q",), ("quantity",), utc_year_by=(("shippedAt",),))
    assert group_key({"shippedAt": date_value}, binding) == [expected_year]
    assert CalculationBinding.from_mapping(binding.as_mapping()) == binding


@pytest.mark.parametrize(
    "date_value",
    [
        "2023",
        "next year",
        "2023-02-30",
        "2023-01-01T12:00:00",
        "0001-01-01T00:00:00+01:00",
        2023,
        None,
    ],
)
def test_year_grouping_rejects_ambiguous_or_invalid_dates(date_value):
    from general_manager.chat.planned.calculation_scope import group_key

    binding = CalculationBinding(("q",), ("quantity",), utc_year_by=(("shippedAt",),))
    with pytest.raises(CalculationError):
        group_key({"shippedAt": date_value}, binding)


def _dated_rows(rows):
    store = EvidenceStore()
    query = EvidenceRecord.create(
        "q",
        "t",
        "query",
        canonical_call_identity("query", {"manager": "Shipment"}),
        {},
        {"data": rows, "total_count": len(rows), "has_more": False, "complete": True},
    )
    store.add(query, requirement=EvidenceRequirement("actuals", "query", "read", None))
    return store


def test_distinct_days_in_same_year_form_one_complete_group():
    rows = [
        {"shippedAt": "2023-01-01", "quantity": 50, "unit": "pieces"},
        {"shippedAt": "2023-11-30", "quantity": 50, "unit": "pieces"},
        {"shippedAt": "2024-01-01", "quantity": 120, "unit": "pieces"},
    ]
    binding = CalculationBinding(
        ("actuals",), ("quantity",), (), ("unit",), (("shippedAt",),)
    )
    store = _dated_rows(rows)
    assert total(store, binding, "annual2023", [0, 1]).payload()["value"] == 100
    with pytest.raises(CalculationError):
        total(store, binding, "partial", [0])


def test_explicit_mixed_units_in_one_group_are_rejected():
    rows = [
        {"year": 2023, "quantity": 50, "unit": "pieces"},
        {"year": 2023, "quantity": 50, "unit": "kg"},
    ]
    binding = CalculationBinding(("actuals",), ("quantity",), (("year",),), ("unit",))
    with pytest.raises(CalculationError):
        total(_dated_rows(rows), binding, "mixed", [0, 1])


def test_shared_ancestry_does_not_multiply_scope_metadata():
    store, binding = fixture()
    previous = total(store, binding, "base", [0, 1])
    source_requirement = "annual"
    for index in range(8):
        derived = CalculationBinding((source_requirement,), None)
        record = calculate_evidence(
            f"delta{index}",
            "t",
            "difference",
            [
                Operand(previous.evidence_id, ("value",)),
                Operand(previous.evidence_id, ("value",)),
            ],
            store,
            require_linked=True,
            binding=derived,
        )
        assert record.payload()["value"] == 0
        assert record.payload()["scope"]["leaf_paths"] == [
            ["data", 0, "quantity"],
            ["data", 1, "quantity"],
        ]
        assert record.payload()["scope"]["groups"] == [[2023]]
        source_requirement = f"delta{index}"
        store.add(
            record,
            requirement=EvidenceRequirement(
                source_requirement, "calculation", "difference", "difference", derived
            ),
        )
        previous = record


def _nested_fixture(
    partial: bool = False, unit: str = "EUR"
) -> tuple[EvidenceStore, CalculationBinding]:
    rows = [
        {"location": "N", "periods": [{"value": "1.25", "unit": "EUR"}]},
        {
            "location": "N",
            "periods": [{"value": "2.75", "unit": unit}, {"value": "6", "unit": "EUR"}],
        },
        {"location": "S", "periods": [{"value": "20", "unit": "EUR"}]},
    ]
    if partial:
        for index, row in enumerate(rows):
            items = row["periods"]
            row["periods"] = {
                "items": items,
                "pageInfo": {"totalCount": len(items) + (index == 0)},
            }
    store = EvidenceStore()
    query = EvidenceRecord.create(
        "q",
        "t",
        "query",
        canonical_call_identity("query", {"manager": "Ledger"}),
        {},
        {"data": rows, "total_count": 3, "has_more": False, "complete": True},
    )
    store.add(
        query,
        requirement=EvidenceRequirement(
            "records", "query", "same-source ledger rows", None
        ),
    )
    base = ("periods", "items") if partial else ("periods",)
    return store, CalculationBinding(
        ("records",), (*base, "*", "value"), (("location",),), (*base, "*", "unit")
    )


def test_explicit_child_collection_requires_every_leaf_of_the_selected_group():
    store, binding = _nested_fixture()
    paths = [
        ("data", 0, "periods", 0, "value"),
        ("data", 1, "periods", 0, "value"),
        ("data", 1, "periods", 1, "value"),
    ]
    result = calculate_evidence(
        "north",
        "t",
        "sum",
        [Operand("q", path) for path in paths],
        store,
        require_linked=True,
        binding=binding,
    )
    assert result.payload()["value"] == 10
    assert result.payload()["scope"]["unit"] == "EUR"
    for invalid in [
        paths[:-1],
        [paths[0], paths[1], paths[1]],
        [*paths, ("data", 2, "periods", 0, "value")],
    ]:
        with pytest.raises(CalculationError):
            calculate_evidence(
                "invalid",
                "t",
                "sum",
                [Operand("q", path) for path in invalid],
                store,
                require_linked=True,
                binding=binding,
            )


@pytest.mark.parametrize("partial,unit", [(True, "EUR"), (False, "USD")])
def test_child_collection_rejects_partial_pages_or_mixed_units(partial, unit):
    store, binding = _nested_fixture(partial=partial, unit=unit)
    paths = [
        ("data", 0, "periods", *(("items",) if partial else ()), 0, "value"),
        ("data", 1, "periods", *(("items",) if partial else ()), 0, "value"),
        ("data", 1, "periods", *(("items",) if partial else ()), 1, "value"),
    ]
    with pytest.raises(
        CalculationError,
        match="complete child collections"
        if partial
        else "incompatible explicit units",
    ):
        calculate_evidence(
            "invalid",
            "t",
            "sum",
            [Operand("q", path) for path in paths],
            store,
            require_linked=True,
            binding=binding,
        )


def test_child_reduction_group_anchor_is_expanded_to_auditable_leaf_paths():
    store, binding = _nested_fixture()
    result = calculate_evidence(
        "north",
        "t",
        "sum",
        [Operand("q", ("data", 0))],
        store,
        require_linked=True,
        binding=binding,
    )
    assert result.payload()["value"] == 10
    assert result.payload()["scope"]["leaf_paths"] == [
        ["data", 0, "periods", 0, "value"],
        ["data", 1, "periods", 0, "value"],
        ["data", 1, "periods", 1, "value"],
    ]
    assert len(result.payload()["operands"]) == 3


def test_group_batch_can_reduce_complete_child_lists():
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    store, binding = _nested_fixture()
    task = replace(
        _task("t"),
        requirements=(
            EvidenceRequirement("records", "query", "same-source ledger rows", None),
            EvidenceRequirement(
                "total", "calculation", "total by location", "sum", binding
            ),
        ),
        completion_criteria=("records", "total"),
        routing_features=("requires_calculation",),
    )
    actions = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    values = []
    for _, action in actions:
        result = calculate_evidence(
            "amount",
            task.task_id,
            action["operation"],
            [
                Operand(item["evidence_id"], tuple(item["path"]))
                for item in action["operands"]
            ],
            store,
            require_linked=True,
            binding=binding,
        )
        values.append(result.payload()["value"])
    assert values == [10, 20]


def _monthly_child_fixture(
    *, missing: bool = False, other_unit: bool = False
) -> tuple[EvidenceStore, CalculationBinding]:
    rows = [
        {
            "location": "N",
            "periods": [
                {"month": 6, "year": 2027, "value": "3", "unit": "kg"},
                {"month": 7, "year": 2027, "value": "40", "unit": "kg"},
            ],
        },
        {
            "location": "N",
            "periods": [
                {"month": 7, "year": 2027, "value": "10", "unit": "kg"},
                {"month": 6, "year": 2027, "value": "7", "unit": "kg"},
            ],
        },
    ]
    if missing:
        rows[1]["periods"].pop()
    if other_unit:
        rows[1]["periods"][1]["unit"] = "pcs"
    source = EvidenceRequirement("records", "query", "same-source monthly rows", None)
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
    binding = CalculationBinding(
        ("records",),
        ("periods", "*", "value"),
        (("location",), ("periods", "*", "year"), ("periods", "*", "month")),
        ("periods", "*", "unit"),
    )
    return store, binding


def test_child_period_group_joins_the_same_month_not_the_same_index():
    store, binding = _monthly_child_fixture()
    result = calculate_evidence(
        "june",
        "t",
        "sum",
        [Operand("q", ("data", 0, "periods", 0))],
        store,
        require_linked=True,
        binding=binding,
    )
    assert result.payload()["value"] == 10
    assert result.payload()["scope"]["groups"] == [["N", 2027, 6]]
    assert result.payload()["scope"]["leaf_paths"] == [
        ["data", 0, "periods", 0, "value"],
        ["data", 1, "periods", 1, "value"],
    ]


@pytest.mark.parametrize("reason", ["missing", "unit", "different_list", "duplicate"])
def test_child_period_group_rejects_unproven_selection(reason):
    store, binding = _monthly_child_fixture(
        missing=reason == "missing", other_unit=reason == "unit"
    )
    operands = [Operand("q", ("data", 0, "periods", 0))]
    if reason == "different_list":
        binding = replace(binding, group_by=(("otherList", "*", "month"),))
    if reason == "duplicate":
        leaf = Operand("q", ("data", 0, "periods", 0, "value"))
        operands = [leaf, leaf, Operand("q", ("data", 1, "periods", 1, "value"))]
    with pytest.raises(CalculationError):
        calculate_evidence(
            "invalid", "t", "sum", operands, store, require_linked=True, binding=binding
        )


def test_batch_child_period_groups_keep_june_and_july_separate():
    from general_manager.chat.planned.calculation_scope import (
        validate_calculation_binding_evidence,
    )
    from general_manager.chat.planned.evidence_selection import covers_requirement
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    store, binding = _monthly_child_fixture()
    task = replace(
        _task("t"),
        requirements=(
            EvidenceRequirement("records", "query", "monthly values", None),
            EvidenceRequirement(
                "total", "calculation", "total by month", "sum", binding
            ),
        ),
        completion_criteria=("records", "total"),
        routing_features=("requires_calculation",),
    )
    validate_calculation_binding_evidence(task, "total", binding, store)
    actions = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    actual = []
    records = []
    requirement = task.requirements[1]
    for index, (_, action) in enumerate(actions):
        evidence = calculate_evidence(
            f"amount-{index}",
            "t",
            "sum",
            [
                Operand(item["evidence_id"], tuple(item["path"]))
                for item in action["operands"]
            ],
            store,
            require_linked=True,
            binding=binding,
        )
        store.add(evidence, requirement=requirement)
        records.append(evidence)
        result = evidence.payload()
        actual.append((result["scope"]["groups"], result["value"]))
    assert actual == [([["N", 2027, 6]], 10), ([["N", 2027, 7]], 50)]
    assert not covers_requirement(store, "t", requirement, records[:1])
    assert covers_requirement(store, "t", requirement, records)


def test_explicit_child_group_subset_preserves_complete_requested_period():
    from general_manager.chat.planned.calculation_scope import (
        validate_calculation_binding_evidence,
    )
    from general_manager.chat.planned.evidence_selection import covers_requirement
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    store, original = _monthly_child_fixture()
    binding = CalculationBinding.from_mapping(
        {**original.as_mapping(), "selected_groups": [["N", 2027, 6]]}
    )
    assert binding.as_mapping()["selected_groups"] == [["N", 2027, 6]]
    requirement = EvidenceRequirement(
        "total", "calculation", "total by month", "sum", binding
    )
    task = replace(
        _task("t"),
        requirements=(
            EvidenceRequirement("records", "query", "monthly values", None),
            requirement,
        ),
    )
    validate_calculation_binding_evidence(task, "total", binding, store)
    [(_, action)] = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    evidence = calculate_evidence(
        "selected",
        "t",
        "sum",
        [Operand("q", tuple(item["path"])) for item in action["operands"]],
        store,
        require_linked=True,
        binding=binding,
    )
    store.add(evidence, requirement=requirement)
    assert evidence.payload()["value"] == 10
    assert covers_requirement(store, "t", requirement, [evidence])
    with pytest.raises(CalculationError, match="declared selection"):
        calculate_evidence(
            "outside",
            "t",
            "sum",
            [Operand("q", ("data", 0, "periods", 1))],
            store,
            require_linked=True,
            binding=binding,
        )


@pytest.mark.parametrize(
    "selection", [[["N", 2027, 5]], [["N", 2027, 6], ["N", 2027, 7]]]
)
def test_explicit_period_claim_never_fills_missing_groups_or_rows(selection):
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    store, original = _monthly_child_fixture(missing=True)
    binding = CalculationBinding.from_mapping(
        {**original.as_mapping(), "selected_groups": selection}
    )
    requirement = EvidenceRequirement(
        "total", "calculation", "total by month", "sum", binding
    )
    task = replace(
        _task("t"),
        requirements=(
            EvidenceRequirement("records", "query", "monthly values", None),
            requirement,
        ),
    )
    if selection[0][-1] == 5:
        with pytest.raises(CalculationError, match="absent"):
            expand_group_calculations(
                task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
            )
    else:
        with pytest.raises(CalculationError, match="missing from"):
            calculate_evidence(
                "incomplete",
                "t",
                "sum",
                [Operand("q", ("data", 0, "periods", 0))],
                store,
                require_linked=True,
                binding=binding,
            )


def test_one_complete_window_subtotal_contains_all_selected_periods_once():
    from general_manager.chat.planned.calculation_scope import (
        validate_calculation_binding_evidence,
    )
    from general_manager.chat.planned.evidence_selection import covers_requirement
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    store, original = _monthly_child_fixture()
    binding = CalculationBinding.from_mapping(
        {
            **original.as_mapping(),
            "selected_groups": [["N", 2027, 6], ["N", 2027, 7]],
            "combine_groups": True,
        }
    )
    requirement = EvidenceRequirement(
        "total", "calculation", "total of June and July", "sum", binding
    )
    task = replace(
        _task("t"),
        requirements=(
            EvidenceRequirement("records", "query", "monthly values", None),
            requirement,
        ),
    )
    validate_calculation_binding_evidence(task, "total", binding, store)
    [(_, action)] = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    operands = [Operand("q", tuple(item["path"])) for item in action["operands"]]
    result = calculate_evidence(
        "total", "t", "sum", operands, store, binding=binding, require_linked=True
    )
    store.add(result, requirement=requirement)
    assert result.payload()["value"] == 60
    assert result.payload()["scope"]["groups"] == [["N", 2027, 6], ["N", 2027, 7]]
    assert covers_requirement(store, "t", requirement, [result])
    with pytest.raises(CalculationError, match="every selected group"):
        calculate_evidence(
            "incomplete",
            "t",
            "sum",
            operands[:-1],
            store,
            binding=binding,
            require_linked=True,
        )


def test_period_rollup_preserves_entity_dimension_and_all_period_evidence():
    from general_manager.chat.planned.evidence_selection import covers_requirement
    from general_manager.chat.planned.group_actions import expand_group_calculations
    from tests.unit.test_chat_planned_scheduler import _task

    example, original = _monthly_child_fixture()
    original_rows = example.get("q").payload()["data"]
    rows = [
        *original_rows,
        {
            "location": "S",
            "periods": [
                {"month": 6, "year": 2027, "value": "80", "unit": "kg"},
                {"month": 7, "year": 2027, "value": "15", "unit": "kg"},
            ],
        },
    ]
    source = EvidenceRequirement("records", "query", "monthly values", None)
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
    binding = CalculationBinding.from_mapping(
        {
            **original.as_mapping(),
            "selected_groups": [
                [site, 2027, month] for site in ("N", "S") for month in (6, 7)
            ],
            "rollup_prefix": 1,
        }
    )
    requirement = EvidenceRequirement(
        "total", "calculation", "total per site", "sum", binding
    )
    task = replace(_task("t"), requirements=(source, requirement))
    actions = expand_group_calculations(
        task, [{"requirement_id": "total", "query_evidence_id": "q"}], store
    )
    totals = []
    for _, action in actions:
        result = calculate_evidence(
            f"total-{len(totals)}",
            "t",
            "sum",
            [Operand("q", tuple(item["path"])) for item in action["operands"]],
            store,
            binding=binding,
            require_linked=True,
        )
        store.add(result, requirement=requirement)
        totals.append(result)
    assert [t.payload()["value"] for t in totals] == [60, 95]
    assert covers_requirement(store, "t", requirement, totals)
    assert not covers_requirement(store, "t", requirement, totals[:1])
    delta = calculate_evidence(
        "diff",
        "t",
        "difference",
        [Operand("total-1", ("value",)), Operand("total-0", ("value",))],
        store,
        binding=CalculationBinding(("total",), None),
        require_linked=True,
    )
    assert delta.payload()["value"] == 35
