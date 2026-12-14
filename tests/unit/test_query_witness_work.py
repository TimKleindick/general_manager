"""Snapshot proofs must stay fresh without exporting the entire contract graph."""

import asyncio
from dataclasses import replace

import pytest

from general_manager.chat import graphql_contract as contract
from general_manager.chat.planned.cross_query import capture_query_schema_witness
from general_manager.chat.planned.models import EvidenceRequirement, PlannedTask
from tests.unit.test_compiled_read_contract_r29 import generation as _generation
from tests.unit.test_chat_planned_calculation_scope import fixture, total
from tests.unit.test_chat_planned_tool_feedback import _runner, _record_rounds

generation = _generation


def test_singular_witness_keeps_two_passes_without_mutable_export(
    generation, monkeypatch
):
    expected = {m: contract.capture_manager_contract(m)[1] for m in ("Part", "Other")}
    calls = []
    original = contract.compile_read_contract

    def observed(schema):
        calls.append(schema)
        return original(schema)

    def unexpected(*args, **kwargs):
        pytest.fail("Read-only query witnesses must not copy full manager contracts")

    monkeypatch.setattr(contract, "compile_read_contract", observed)
    monkeypatch.setattr(contract, "_export_public", unexpected)
    assert capture_query_schema_witness("Part") == expected
    assert calls == [generation[0]] * 4
    assert capture_query_schema_witness("Unpublished") == {}


def test_witness_aborts_if_generation_changes_during_recheck(generation, monkeypatch):
    before = capture_query_schema_witness("Part")
    assert set(before) == {"Part", "Other"}
    original = contract.compile_read_contract
    calls = []

    def rebuild(schema):
        calls.append(schema)
        if len(calls) == len(before) + 1:
            contract.clear_contract_cache()
        return original(schema)

    monkeypatch.setattr(contract, "compile_read_contract", rebuild)
    assert capture_query_schema_witness("Part") == {}
    after = capture_query_schema_witness("Part")
    assert after.keys() == before.keys()
    assert all(after[name] != before[name] for name in after)


def test_witness_rechecks_visibility_and_returns_detached_snapshots(
    generation, monkeypatch
):
    _, managers = generation
    current = capture_query_schema_witness("Part")
    current.clear()
    assert set(capture_query_schema_witness("Part")) == {"Part", "Other"}
    monkeypatch.setattr(managers["Other"], "chat_exposed", False)
    contract.clear_contract_cache()
    assert set(capture_query_schema_witness("Part")) == {"Part"}
    assert capture_query_schema_witness("Other") == {}


@pytest.mark.parametrize(
    "case", ["valid", "missing", "partial", "ambiguous", "foreign"]
)
def test_group_results_still_require_explicit_complete_selection(monkeypatch, case):
    store, binding = fixture()
    total(store, binding, "early", [0, 1])
    total(store, binding, "late", [2, 3])
    requirements = (
        EvidenceRequirement("actuals", "query", "Customer actuals", None),
        EvidenceRequirement("annual", "calculation", "Annual totals", "sum", binding),
    )
    task = PlannedTask(
        "t",
        "Report each annual total",
        (),
        requirements,
        ("actuals", "annual"),
        ("requires_calculation",),
    )
    runner = _runner(lambda *_: None, tasks=[task])
    runner.evidence = store
    runtime = runner.runtimes["t"]
    ids = ["early", "late"]
    if case == "missing":
        ids = ["q"]
    if case == "partial":
        ids = ["early"]
    if case == "ambiguous":
        total(store, binding, "duplicate", [2, 3])
        ids.append("duplicate")
    if case == "foreign":
        # A real linked result with identical values owned by another task.
        foreign = replace(store.get("q"), task_id="other", evidence_id="other:query:1")
        store.add(foreign, requirement=requirements[0])
        ids.append(foreign.evidence_id)
    assert runner.requirements_satisfied(runtime)
    assert runtime.status == "running" and not runtime.selected_evidence_ids
    calls = _record_rounds(monkeypatch, [dict(action="complete", evidence_ids=ids)])
    asyncio.run(runner._execute_one_pass(runtime, ()))
    assert len(calls) == 1
    if case == "valid":
        assert runtime.status == "resolved"
        assert runtime.selected_evidence_ids == tuple(ids)
    else:
        assert runtime.status != "resolved" and not runtime.selected_evidence_ids
        assert runtime.action_validation_error is not None
