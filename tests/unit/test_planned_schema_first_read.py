"""Avoid an executor round that can only rediscover an explicit overview."""

import asyncio
from dataclasses import replace

import pytest

from general_manager.chat.planned.models import EvidenceRequirement, SchemaBinding
from general_manager.chat.planned.schema_projection import logical_messages
from general_manager.chat.providers.base import DoneEvent, TokenUsage, ToolCallEvent
from tests.unit.test_chat_planned_action_feedback import _reference, _runner, _task
from tests.unit.test_chat_planned_error_cycles import _text
from tests.unit.test_chat_planned_multi_tool import _BatchProvider

MANAGER = "PartManager"
CATALOG = {"contract_version": 2, "schema": {MANAGER: {"type": "Part", "roots": []}}}
OVERVIEW = SchemaBinding(MANAGER, "overview", (), "current")


def first_read(
    monkeypatch, *, binding=OVERVIEW, catalog=CATALOG, error=None, later=False
):
    """Use a real scheduler and a provider with just a query and a completion."""
    schema = EvidenceRequirement(
        "shape", "schema", "Read the fields", None, schema=binding
    )
    task = _task()
    requirements = (schema, *task.requirements)
    if later:
        requirements = requirements[::-1]
    task = replace(
        task, requirements=requirements, completion_criteria=("shape", "query")
    )
    runner = _runner(task)
    runner.prepared.catalog_summary = catalog
    calls = []

    def tool(name, args, scope):
        calls.append((name, args, scope))
        if name == "get_manager_schema":
            if error is not None:
                return error
            return {
                "manager": binding.manager,
                "schema_view": "overview",
                "schema_complete": False,
                "snapshot": "9" * 64,
                "output_fields": {"code": {"type": "String"}},
            }
        return {"status": "success", "data": [{"code": "Q"}]}

    runner.callbacks = replace(runner.callbacks, execute_tool=tool)
    provider = _BatchProvider(
        [
            [
                ToolCallEvent(
                    "read", "query", {"manager": binding.manager, "fields": ["code"]}
                ),
                DoneEvent(TokenUsage(4, 1)),
            ],
            _text(
                {
                    "action": "complete",
                    "evidence_ids": ["root:schema:1", "root:query:2"],
                }
            ),
        ]
    )
    monkeypatch.setattr(
        "general_manager.chat.planned.scheduler.build_profile_provider",
        lambda _: provider,
    )
    return runner, provider, calls, schema


@pytest.mark.parametrize("name", [MANAGER, "VehicleInspection"])
def test_first_executor_receives_current_overview_before_query(monkeypatch, name):
    """The same path works for an unrelated manager and preserves the two proofs."""
    runner, provider, calls, schema = first_read(
        monkeypatch,
        binding=replace(OVERVIEW, manager=name),
        catalog={
            "contract_version": 2,
            "schema": {name: {"type": name, "roots": ["list"]}},
        },
    )
    runtime = runner.runtimes["root"]
    asyncio.run(runner.run_task(runtime))
    assert [(k, a) for k, a, _ in calls] == [
        ("get_manager_schema", {"manager": name, "view": "overview"}),
        ("query", {"manager": name, "fields": ["code"]}),
    ]
    assert runtime.status == "resolved"
    assert len(provider.seen) == runner.prepared.budget.subtree_count("root") == 2
    records = runner.evidence.for_requirement("root", schema)
    assert [record.evidence_id for record in records] == ["root:schema:1"]
    ref = _reference(logical_messages(provider.seen[0]))
    assert "root:schema:1" in str(ref)
    assert "root:query:2" not in str(ref)
    assert records[0].payload()["snapshot"] == "9" * 64
    assert runtime.selected_evidence_ids == ("root:schema:1", "root:query:2")


@pytest.mark.parametrize(
    "arguments",
    [
        {"catalog": None},
        {"catalog": {"contract_version": 2, "schema": {"Hidden": {}}}},
        {"binding": replace(OVERVIEW, snapshot="2" * 64)},
        {"binding": replace(OVERVIEW, view="full")},
        {"binding": replace(OVERVIEW, view="detail", types=("Part",))},
        {"later": True},
    ],
)
def test_never_infer_a_selector_or_change_order(monkeypatch, arguments):
    runner, provider, calls, schema = first_read(monkeypatch, **arguments)
    provider.rounds[:] = [_text({"action": "blocked", "reason": "manager_unresolved"})]
    asyncio.run(runner.run_task(runner.runtimes["root"]))
    assert not calls
    assert not runner.evidence.for_requirement("root", schema)


def test_failed_overview_does_not_authorize_completion_or_retry_by_itself(monkeypatch):
    runner, provider, calls, schema = first_read(
        monkeypatch, error={"status": "error", "code": "unavailable"}
    )
    provider.rounds[:] = [_text({"action": "blocked", "reason": "manager_unresolved"})]
    asyncio.run(runner.run_task(runner.runtimes["root"]))
    assert [item[0] for item in calls] == ["get_manager_schema"]
    assert not runner.evidence.for_requirement("root", schema)
    assert runner.runtimes["root"].status == "blocked"


def test_expired_request_never_starts_schema_or_model(monkeypatch):
    runner, provider, calls, _ = first_read(monkeypatch)
    runner.deadline = 0.0
    asyncio.run(runner.run_task(runner.runtimes["root"]))
    assert not calls and not provider.seen
    assert runner.runtimes["root"].reason == "deadline_exceeded"


@pytest.mark.parametrize("reason", ["rate_limited", "budget_exhausted"])
def test_opening_overview_cannot_bypass_admission_or_budget(monkeypatch, reason):
    runner, provider, calls, _ = first_read(monkeypatch)
    if reason == "rate_limited":
        runner.callbacks = replace(
            runner.callbacks,
            enforce_rate_limit=lambda *_args, **_kwargs: {"retry_after_seconds": 10},
        )
    else:
        runner.prepared.budget.global_limit = 0
    asyncio.run(runner.run())
    assert runner.runtimes["root"].reason == reason
    assert not calls and not provider.seen
    assert not runner.evidence.records
    assert runner.prepared.budget.global_count == 0


def test_overviews_that_can_share_a_request_remain_batched(monkeypatch):
    runner, provider, calls, shape = first_read(monkeypatch)
    rt = runner.runtimes["root"]
    second = replace(
        shape, requirement_id="second", schema=replace(OVERVIEW, manager="Detail")
    )
    rt.task = replace(
        rt.task,
        requirements=(shape, second, rt.task.requirements[-1]),
        completion_criteria=("shape", "second", "query"),
    )
    runner.prepared.catalog_summary = {
        "contract_version": 2,
        "schema": {MANAGER: {}, "Detail": {}},
    }
    provider.rounds[:] = [_text({"action": "blocked", "reason": "manager_unresolved"})]
    asyncio.run(runner.run_task(rt))
    assert not calls
    assert not runner.evidence.records
    assert provider.seen


def test_server_generated_overview_uses_short_opaque_tool_id(monkeypatch):
    runner, provider, _, _ = first_read(monkeypatch)
    asyncio.run(runner.run())
    pairs = [m for m in logical_messages(provider.seen[0]) if m.role == "tool"]
    assert len(pairs) == 1
    assert pairs[0].tool_name == "get_manager_schema"
    assert 0 < len(pairs[0].tool_call_id) <= 64
    assert "root" not in pairs[0].tool_call_id
