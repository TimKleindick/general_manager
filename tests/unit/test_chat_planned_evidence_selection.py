"""Explicit completion selection controls downstream evidence visibility."""

import asyncio
from dataclasses import replace
import pytest
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.calculations import (
    CalculationOperand,
    calculate_evidence,
)
from general_manager.chat.planned.models import EvidenceRequirement
from general_manager.chat.planned.synthesis import _evidence_data
from tests.unit.test_chat_planned_tool_feedback import (
    _runner,
    _record_rounds,
    _reference,
)
from tests.unit.test_chat_planned_scheduler import _task


def query(runner, task_id, evidence_id, customer):
    record = EvidenceRecord.create(
        evidence_id,
        task_id,
        "query",
        canonical_call_identity(
            "query", {"manager": "Customer", "filters": {"code": customer}}
        ),
        {"manager": "Customer", "tool": "query"},
        {"data": [{"code": customer, "id": 314}], "complete": True},
    )
    runner.evidence.add(
        record, requirement=runner.runtimes[task_id].task.requirements[0]
    )
    return record


def test_complete_selection_excludes_earlier_different_scope(monkeypatch):
    runner = _runner(lambda *_: pytest.fail("no tools"))
    query(runner, "task_1", "old", "C02")
    selected = query(runner, "task_1", "selected", "C01")
    _record_rounds(monkeypatch, [{"action": "complete", "evidence_ids": ["selected"]}])
    asyncio.run(runner._execute_one_pass(runner.runtimes["task_1"], ()))
    assert runner.result().selected_evidence_ids == {"task_1": ("selected",)}
    assert runner.synthesis_evidence() == (selected,)
    assert len(runner.evidence.records) == 2
    assert _evidence_data((selected,))[0]["call_identity"] == selected.call_identity


def test_dependent_executor_sees_only_selected_declared_successful_predecessor(
    monkeypatch,
):
    first = _task("first")
    dependent = replace(
        _task("dependent"), depends_on=("first",), routing_features=("has_dependency",)
    )
    unrelated = _task("unrelated")
    runner = _runner(
        lambda *_: pytest.fail("no tools"), tasks=[first, dependent, unrelated]
    )
    query(runner, "first", "old", "C02")
    query(runner, "first", "chosen", "C01")
    query(runner, "unrelated", "private", "C03")
    calls = _record_rounds(
        monkeypatch,
        [
            {"action": "complete", "evidence_ids": ["chosen"]},
            {"action": "block", "reason": "manager_unresolved"},
        ],
    )
    asyncio.run(runner._execute_one_pass(runner.runtimes["first"], ()))
    asyncio.run(runner._execute_one_pass(runner.runtimes["dependent"], ()))
    reference = _reference(calls[1][1])
    assert reference["task_evidence"] == []
    assert [item["evidence_id"] for item in reference["dependency_evidence"]] == [
        "chosen"
    ]
    assert reference["dependency_evidence"][0]["task_id"] == "first"
    assert reference["dependency_evidence"][0]["payload"]["data"][0]["id"] == 314
    assert "call_identity" in reference["dependency_evidence"][0]


def test_selected_calculation_includes_exact_transitive_sources(monkeypatch):
    base = _task("task_1")
    calc_req = EvidenceRequirement("sum", "calculation", "sum", "sum")
    task = replace(
        base,
        requirements=(*base.requirements, calc_req),
        completion_criteria=(*base.completion_criteria, "sum"),
        routing_features=("requires_calculation",),
    )
    runner = _runner(lambda *_: None, tasks=[task])
    query(runner, "task_1", "old", "C02")
    query(runner, "task_1", "chosen", "C01")
    calc = calculate_evidence(
        "sum",
        "task_1",
        "sum",
        [CalculationOperand("chosen", ("data", 0, "id"))],
        runner.evidence,
        require_linked=True,
    )
    runner.evidence.add(calc, requirement=calc_req)
    _record_rounds(monkeypatch, [{"action": "complete", "evidence_ids": ["sum"]}])
    asyncio.run(runner._execute_one_pass(runner.runtimes["task_1"], ()))
    assert runner.runtimes["task_1"].status == "resolved"
    assert {r.evidence_id for r in runner.synthesis_evidence()} == {"sum", "chosen"}


def test_selection_must_cover_every_declared_requirement(monkeypatch):
    base = _task("task_1")
    schema = EvidenceRequirement("schema", "schema", "schema", None)
    task = replace(
        base,
        requirements=(*base.requirements, schema),
        completion_criteria=(*base.completion_criteria, "schema"),
    )
    runner = _runner(lambda *_: None, tasks=[task])
    query(runner, "task_1", "q", "C01")
    runner.evidence.add(
        EvidenceRecord.create("schema", "task_1", "schema", "schema", {}, {}),
        requirement=schema,
    )
    _record_rounds(monkeypatch, [{"action": "complete", "evidence_ids": ["q"]}])
    asyncio.run(runner._execute_one_pass(runner.runtimes["task_1"], ()))
    assert runner.runtimes["task_1"].status == "running"
    assert (
        runner.runtimes["task_1"].action_validation_error["code"]
        == "unsatisfied_requirements"
    )


def test_child_calculation_is_recomputed_with_parent_owned_sources():
    from general_manager.chat.planned.models import CalculationBinding
    from general_manager.chat.planned.scheduler import _TaskRuntime
    from general_manager.chat.planned.evidence_selection import selected_evidence

    binding = CalculationBinding(("query",), ("value",), (), None)
    requirements = (
        EvidenceRequirement("query", "query", "rows", None),
        EvidenceRequirement("sum", "calculation", "sum", "sum", binding),
    )
    root = replace(
        _task("root"),
        requirements=requirements,
        completion_criteria=("query", "sum"),
        routing_features=("requires_calculation",),
    )
    child = replace(root, task_id="child", parent_id="root")
    runner = _runner(lambda *_: None, tasks=[root])
    runtime = _TaskRuntime(
        child, "root", status="resolved", selected_evidence_ids=("child:sum",)
    )
    runner.runtimes["child"] = runtime
    source = EvidenceRecord.create(
        "child:q",
        "child",
        "query",
        "query",
        {},
        {"data": [{"value": 3}], "complete": True, "total_count": 1, "has_more": False},
    )
    runner.evidence.add(source, requirement=requirements[0])
    result = calculate_evidence(
        "child:sum",
        "child",
        "sum",
        [CalculationOperand("child:q", ("data", 0, "value"))],
        runner.evidence,
        require_linked=True,
        binding=binding,
    )
    runner.evidence.add(result, requirement=requirements[1])
    runner._adopt_child_evidence(runner.runtimes["root"], runtime)
    parent = runner.evidence.for_requirement("root", requirements[1])[0]
    assert parent.payload()["value"] == 3
    assert parent.payload()["operands"][0]["evidence_id"] == "root:child:child:q"
    assert {
        record.task_id
        for record in selected_evidence(runner.evidence, "root", [parent.evidence_id])
    } == {"root"}
    assert runner.evidence.get("child:sum") is result


def test_child_query_is_matched_to_the_compatible_parent_criterion():
    from general_manager.chat.planned.models import QueryFieldBinding
    from general_manager.chat.planned.scheduler import _TaskRuntime

    def required(name, field):
        return EvidenceRequirement(
            name,
            "query",
            f"Read {field}",
            None,
            query_field=QueryFieldBinding("Project", field, "DESC"),
        )

    date = required("creation", "createdAt")
    identity = required("identity", "id")
    parent = replace(
        _task("parent"),
        requirements=(date, identity),
        completion_criteria=(date.requirement_id, identity.requirement_id),
    )
    # The shared requirement ID must not take priority over the actual field.
    child_req = replace(date, query_field=None)
    child_task = replace(
        _task("child"),
        parent_id="parent",
        requirements=(child_req,),
        completion_criteria=(child_req.requirement_id,),
    )
    record = EvidenceRecord.create(
        "child:query:1",
        "child",
        "query",
        canonical_call_identity(
            "query",
            {
                "manager": "Project",
                "fields": ["id"],
                "arguments": {"orderBy": [{"field": "id", "direction": "DESC"}]},
            },
        ),
        {"tool": "query", "manager": "Project"},
        {"data": [{"id": 5}]},
    )
    runner = _runner(lambda *_: pytest.fail("no tools"), tasks=[parent])
    child = _TaskRuntime(
        child_task,
        "parent",
        status="resolved",
        selected_evidence_ids=(record.evidence_id,),
    )
    runner.runtimes["child"] = child
    runner.evidence.add(record, requirement=child_req)
    runner._adopt_child_evidence(runner.runtimes["parent"], child)

    assert runner.evidence.for_requirement("parent", date) == ()
    (adopted,) = runner.evidence.for_requirement("parent", identity)
    assert adopted.evidence_id == "parent:child:child:query:1"
    assert adopted.payload() == record.payload()


@pytest.mark.parametrize("after_validation", [99.0, 100.0, 101.0])
def test_completion_rechecks_deadline_after_real_coverage_validation(
    monkeypatch, after_validation
):
    from general_manager.chat.planned import scheduler

    runner = _runner(lambda *_: pytest.fail("no tools"))
    runtime = runner.runtimes["task_1"]
    query(runner, "task_1", "selected", "C01")
    original = scheduler.covers_requirement
    checked = []

    def validate(*args):
        result = original(*args)
        checked.append(result)
        runner.clock = lambda: after_validation
        return result

    monkeypatch.setattr(scheduler, "covers_requirement", validate)
    _record_rounds(monkeypatch, [{"action": "complete", "evidence_ids": ["selected"]}])
    assert asyncio.run(runner._execute_one_pass(runtime, ())) is None
    assert checked == [True]
    if after_validation >= runner.deadline:
        assert runtime.status == "blocked"
        assert runtime.reason == "deadline_exceeded"
        assert runtime.selected_evidence_ids == ()
        assert runner.synthesis_evidence() == ()
    else:
        assert runtime.status == "resolved"
        assert runtime.selected_evidence_ids == ("selected",)


def _source_records(*, change=""):
    import json
    from tests.unit.test_executor_page_rows import overview

    schema = overview(42)
    schema["output_fields"].update(
        id={"type": "ID!"},
        area={"type": "Float", "description": "Floor area in m²"},
        site={"type": "SiteType"},
    )
    schema["filter_descriptions"] = {"site": "The project site"}
    snapshot = schema["snapshot"]
    records = [
        EvidenceRecord.create(
            "source:schema:1",
            "source",
            "schema",
            canonical_call_identity(
                "get_manager_schema", {"manager": "Bookings", "view": "overview"}
            ),
            {
                "tool": "get_manager_schema",
                "manager": "Bookings",
                "kind": "schema",
                "schema_view": "overview",
                "snapshot": snapshot if change != "stale" else "0" * 64,
            },
            schema,
        )
    ]
    for n, field in enumerate(("area", "site"), 2):
        fields = ["id", field if field == "area" else {"site": ["name"]}]
        witness = {"Bookings": snapshot}
        records.append(
            EvidenceRecord.create(
                f"source:query:{n}",
                "source",
                "query",
                canonical_call_identity(
                    "query",
                    {"manager": "Bookings", "filters": {"id": n}, "fields": fields},
                ),
                {
                    "tool": "query",
                    "manager": "Bookings",
                    "kind": "query",
                    "query_schema_witness": json.dumps(
                        {
                            "version": 1,
                            "before": witness,
                            "after": witness,
                            "stable": change != "unstable",
                        }
                    ),
                },
                {
                    "data": [
                        {"id": n, field: None if field == "area" else {"name": "North"}}
                    ],
                    "complete": change != "partial",
                    "has_more": change == "partial",
                    "total_count": 1,
                },
            )
        )
    return records


def _dependent_inputs(change=""):
    from general_manager.chat.planned.models import SchemaBinding

    schema = EvidenceRequirement("overview", "schema", "load", None)

    def task(name, manager):
        template = _task(name)
        return replace(
            template,
            requirements=(
                replace(
                    schema, schema=SchemaBinding(manager, "overview", (), "current")
                ),
                *template.requirements,
            ),
            completion_criteria=("overview", "query"),
        )

    source = task("source", "Bookings")
    following = replace(
        task("next", "Bookings" if change == "same" else "Tariffs"),
        depends_on=("source",),
        routing_features=("has_dependency",),
    )
    runner = _runner(lambda *_: pytest.fail("no tools"), tasks=[source, following])
    rows = _source_records(change=change)
    runner.evidence.observe_schema("source", rows[0].payload())
    rt = runner.runtimes["source"]
    rt.status = "resolved"
    for row in rows:
        runner.evidence.add(
            row, requirement=source.requirements[0 if row.kind == "schema" else 1]
        )
    rt.selected_evidence_ids = tuple(row.evidence_id for row in rows)
    return runner, rows


def test_downstream_executor_needs_only_read_fields_of_another_manager():
    import json
    from general_manager.chat.planned.scheduler import _executor_messages
    from general_manager.chat.planned.schema_projection import (
        compact_messages,
        logical_messages,
    )

    runner, rows = _dependent_inputs()
    target = runner.runtimes["next"]
    original = rows[0].payload()
    dependencies = runner._dependency_evidence(target)
    ref, *queries = dependencies
    assert ref["kind"] == "schema_reference"
    assert ref["evidence_id"] == rows[0].evidence_id
    assert ref["provenance"] == dict(rows[0].provenance)
    assert ref["call_identity"] == rows[0].call_identity
    assert ref["payload"]["filter_descriptions"] == original["filter_descriptions"]
    assert ref["payload"]["output_fields"] == {
        k: original["output_fields"][k] for k in ("area", "id", "site")
    }
    assert [q["payload"] for q in queries] == [r.payload() for r in rows[1:]]
    assert [q["call_identity"] for q in queries] == [r.call_identity for r in rows[1:]]
    assert len(json.dumps(ref)) < len(json.dumps(original)) // 3
    messages = _executor_messages(
        "price", target.task, runner.evidence, dependency_evidence=dependencies
    )
    assert logical_messages(compact_messages(messages)) == messages
    assert "bookedArea0001List" not in messages[1].content
    assert runner.synthesis_evidence() == tuple(rows)
    assert rows[0].payload() == original


@pytest.mark.parametrize("change", ["same", "stale", "unstable", "partial"])
def test_uncertain_or_still_needed_dependency_keeps_full_schema(change):
    runner, rows = _dependent_inputs(change)
    first, *_ = runner._dependency_evidence(runner.runtimes["next"])
    assert first["kind"] == "schema"
    assert first["payload"] == rows[0].payload()
