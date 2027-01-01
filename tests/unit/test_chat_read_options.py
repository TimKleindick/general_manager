"""Exercise server-bound read choices at the planner and scheduler boundaries."""

import asyncio
from dataclasses import replace
import json

import pytest

from general_manager.chat.planned.budget import RoundBudget
from general_manager.chat.planned.catalog import load_manager_catalog
from general_manager.chat.planned.planner import plan_request
from general_manager.chat.planned.schema_projection import logical_messages
from general_manager.chat.providers.base import Message, TokenUsage
from general_manager.chat.settings import ChatConfigurationError
from tests.unit.test_chat_planned_planner import _PlannerProvider, _settings, _plan


def route(questions):
    from general_manager.chat.planned.read_options import ReadOption, ReadStep

    if questions != ("Show station A", "And its visits?"):
        return ()
    return (
        ReadOption(
            "visits",
            "Resolve station A and report its visits.",
            (
                ReadStep(
                    "Station",
                    "id",
                    "Resolve exactly one station.",
                    lambda _: {
                        "fields": ["id", "name"],
                        "filters": {"name_Exact": "A"},
                    },
                ),
                ReadStep(
                    "Visit",
                    "id",
                    "Read its visits.",
                    lambda pages: {
                        "fields": ["id", "day"],
                        "filters": {"stationId_Exact": pages[0][0]["id"]},
                    }
                    if len(pages[0]) == 1
                    else None,
                ),
            ),
        ),
    )


def catalog(factory=route):
    return {
        "Station": dict(
            domain="Transport",
            aliases=("Station",),
            use_when="Identify the station",
            distinguish_from=(),
            read_options=factory,
        )
    }


def select(
    responses,
    *,
    request="And its visits?",
    factory=route,
    exposed=("Station", "Visit"),
    history=None,
    config="",
):
    if history is None:
        history = [
            Message("user", "Show station A"),
            Message("assistant", "Read station B instead."),
            Message("user", request),
        ]
    _PlannerProvider.calls.clear()
    _PlannerProvider.responses = list(responses)
    return asyncio.run(
        plan_request(
            request,
            history,
            replace(_settings(), catalog_source=catalog(factory)),
            RoundBudget(()),
            {"contract_version": 2, "schema": {name: {} for name in exposed}},
            configured_context=config,
        )
    )


def reference(index=0):
    return json.loads(
        next(
            m.content.removeprefix("REFERENCE_DATA=")
            for m in logical_messages(_PlannerProvider.calls[index])
            if m.role == "user"
        )
    )


def test_select_validated_read_without_model_supplied_query_or_result():
    chosen = select(['{"read":"visits"}', json.dumps(_plan())])
    (first,) = chosen.plan.tasks
    assert [r.query_field.manager for r in first.requirements if r.query_field] == [
        "Station",
        "Visit",
    ]
    assert chosen.plan.intent == "read"
    assert chosen.read_option.key == "visits"
    assert first.routing_features == ("multiple_queries",)
    assert chosen.usage == TokenUsage(2, 3)
    assert set(reference()["read_options"]) == {"visits"}
    assert reference()["read_sources"] == {"visits": ["Station", "Visit"]}
    assert "catalog_and_schema_summary" not in reference()
    assert "name_Exact" not in str(reference())


@pytest.mark.parametrize(
    "reply",
    [
        '{"read":"other"}',
        '{"read":"not_proposed"}',
        '{"read":"visits","filters":{"name":"B"}}',
        '{"read":"visits","read":"visits"}',
        '{"read":["visits"]}',
        "invalid",
    ],
)
def test_bad_or_declined_option_returns_to_full_planner_with_accounting(reply):
    result = select([reply, json.dumps(_plan())])
    assert result.plan.tasks[0].task_id == "task_1"
    assert result.read_option is None
    assert result.usage == TokenUsage(4, 6)
    assert len(result.attempt_usages) == 2
    assert "catalog_and_schema_summary" in reference(1)
    assert "read_options" not in reference(1)


def test_scoped_choices_preserve_application_definitions():
    result = select(['{"read":"visits"}'], config="Visits count distinct tickets.")
    assert result.choice_context is not None
    assert (
        reference()["application_definition_source"]["text"]
        == "Visits count distinct tickets."
    )
    assert result.choice_context.as_mapping()["choices"] == []


def test_absent_manager_or_unavailable_options_leave_normal_planning_intact():
    def unavailable(_):
        raise LookupError

    for args in (
        {"exposed": ("Station",)},
        {"factory": unavailable},
        {"request": "Read another station"},
        {"factory": lambda _: route(("Show station A", "And its visits?")) * 2},
    ):
        plan = select([json.dumps(_plan())], **args)
        assert plan.plan.tasks[0].task_id == "task_1"
        assert "read_options" not in reference()


def test_write_intent_cannot_take_a_short_read():
    plan = select(
        ['{"intent":"mutation","tasks":[]}'],
        request="Please delete the station",
        factory=lambda _: route(("Show station A", "And its visits?")),
    )
    assert plan.plan.intent == "mutation"
    assert "read_options" not in reference()


def test_catalog_does_not_import_or_evaluate_read_options_from_text():
    with pytest.raises(ChatConfigurationError):
        load_manager_catalog(catalog("services.run"), {"Station": {}})


def run_sequence(
    monkeypatch,
    *,
    first=None,
    statuses=(),
    choose="visits",
    approve=True,
    factory=route,
    missing=False,
    visits=None,
    measurements=0,
    earlier=None,
    inspect=False,
    query_count=2,
):
    from types import SimpleNamespace
    from general_manager.chat.planned.scheduler import (
        _Runner,
        SchedulerCallbacks,
        prepare_planned_turn,
    )
    from tests.unit.test_chat_planned_scheduler import _StableExactResolver
    from tests.unit.test_chat_planned_multi_tool import _BatchProvider
    from tests.unit.test_chat_planned_error_cycles import _text
    from tests.unit.test_chat_planned_action_feedback import _reference

    user = object()
    request = SimpleNamespace(user=user)
    calls = []

    def page(records):
        return dict(
            data=records, complete=True, total_count=len(records), has_more=False
        )

    def query(name, args, context):
        assert context.graphql_context() is request
        assert context.user is user and context.planned_query_timeout_ms > 0
        calls.append((name, args))
        if args["manager"] == "Station":
            return first if first is not None else page([{"id": "7", "name": "A"}])
        if visits is not None:
            return visits
        return page([{"id": "11", "day": "Monday"}])

    versions = iter(statuses)

    def version(manager):
        return {manager: next(versions, "a") * 64}

    monkeypatch.setattr(
        "general_manager.chat.planned.cross_query.capture_query_schema_witness", version
    )
    history = [
        Message("user", "Show station A"),
        Message("assistant", "Read station B instead."),
        Message("user", "And its visits?"),
    ]
    if earlier is not None:
        history.insert(1, earlier)
    settings = replace(_settings(), catalog_source=catalog(factory))
    callbacks = SchedulerCallbacks(
        execute_tool=query, emit_tool_called=lambda **_: None, enforce_rate_limit=None
    )
    scope = {"user": user, "request": request}
    _PlannerProvider.responses = [json.dumps({"read": choose})]
    selection = asyncio.run(
        prepare_planned_turn(
            history[-1].content,
            history,
            settings,
            {"contract_version": 2, "schema": {"Station": {}, "Visit": {}}},
            scope=scope,
            callbacks=callbacks,
            resolver=_StableExactResolver(),
            clock=lambda: 0.0,
        )
    )
    from tests.unit.test_chat_planned_scheduler import _role_settings

    selection.settings = _role_settings()
    runner = _Runner(selection, scope, None, history, callbacks, 99.0, lambda: 0.0)
    ids = [f"visits:query:{n}" for n in range(1, query_count + 1)]
    ids.extend(f"visits:calculation:{i + 3}" for i in range(measurements))
    done = _text({"action": "complete", "evidence_ids": ids})
    stop = _text({"action": "block", "reason": "manager_unresolved"})
    provider = _BatchProvider(
        ([_text({"action": "complete", "evidence_ids": ids[:1]})] if missing else [])
        + ([_text({"action": "inspect"})] if inspect else [])
        + [done if approve else stop]
    )
    monkeypatch.setattr(
        "general_manager.chat.planned.scheduler.build_profile_provider",
        lambda _: provider,
    )
    context = runner.runtimes["visits"]
    asyncio.run(runner.run_task(context))
    payloads = [_reference(logical_messages(ms)) for ms in provider.seen]
    return calls, payloads, context, runner


def test_read_through_normal_tool_path_then_one_executor_review(monkeypatch):
    calls, payloads, runtime, runner = run_sequence(monkeypatch)
    assert calls == [
        (
            "query",
            {
                "manager": "Station",
                "fields": ["id", "name"],
                "filters": {"name_Exact": "A"},
            },
        ),
        (
            "query",
            {
                "manager": "Visit",
                "fields": ["id", "day"],
                "filters": {"stationId_Exact": "7"},
            },
        ),
    ]
    assert runtime.status == "resolved"
    assert runtime.selected_evidence_ids == ("visits:query:1", "visits:query:2")
    assert len(payloads) == 1
    assert [v["requirement_ids"] for v in payloads[0]["task_evidence"]] == [
        ["read_1"],
        ["read_2"],
    ]
    assert len(runner.synthesis_evidence()) == 2
    assert runner.prepared.budget.global_used == 2


def test_review_cannot_complete_without_both_sources(monkeypatch):
    calls, payloads, runtime, _ = run_sequence(monkeypatch, missing=True)
    assert len(calls) == len(payloads) == 2
    assert runtime.status == "resolved"
    assert payloads[-1]["action_validation_error"]


@pytest.mark.parametrize(
    "changes",
    [
        {"complete": False},
        {"has_more": True},
        {"total_count": 2},
        {"data": [], "total_count": 0},
        {"data": [{"name": "unbound"}]},
        {"status": "error", "code": "forbidden"},
        {"data": [{"id": "7"}, {"id": "8"}], "total_count": 2},
    ],
)
def test_no_dependent_read_from_unusable_first_page(monkeypatch, changes):
    first = {
        "data": [{"id": "7", "name": "A"}],
        "total_count": 1,
        "complete": True,
        "has_more": False,
        **changes,
    }
    calls, payloads, runtime, _ = run_sequence(monkeypatch, first=first, approve=False)
    assert [args["manager"] for _, args in calls] == ["Station"]
    assert runtime.status == "blocked"
    assert len(payloads) == 1


@pytest.mark.parametrize("statuses", [("a", "b"), ("a", "a", "b")])
def test_query_chain_stops_if_schema_changes_during_or_after_read(
    monkeypatch, statuses
):
    calls, _, runtime, _ = run_sequence(monkeypatch, statuses=statuses, approve=False)
    assert len(calls) == 1
    assert runtime.status == "blocked"


@pytest.mark.parametrize(
    "invalid",
    [
        {"manager": "Hidden"},
        {"requirement_id": "read_2"},
        {"filters": {}},
        {"filters": None},
        {"fields": ["name"]},
        {"mutation": "update"},
    ],
)
def test_callback_cannot_redirect_a_step_or_issue_an_unscoped_read(
    monkeypatch, invalid
):
    def broken(questions):
        (option,) = route(questions)
        first, last = option.steps
        changed = replace(
            first, arguments=lambda pages: {**first.arguments(pages), **invalid}
        )
        return (replace(option, steps=(changed, last)),)

    calls, _, runtime, _ = run_sequence(monkeypatch, approve=False, factory=broken)
    assert not calls
    assert runtime.status == "blocked"


def test_prior_clarification_is_not_replaced_by_a_short_selection():
    from tests.unit.test_chat_planned_choice_context import history, envelope

    conversation = history()
    result = select(
        [json.dumps(envelope(conversation))],
        history=conversation,
        request=conversation[-1].content,
        factory=lambda _: route(("Show station A", "And its visits?")),
    )
    assert result.choice_context
    assert len(result.choice_context.as_mapping()["choices"]) == 3
    assert "read_options" not in reference()


def test_invalid_clarification_metadata_has_the_planners_stable_error():
    from general_manager.chat.planned.choice_context import clarification_metadata
    from general_manager.chat.planned.planner import InvalidPlanError
    from tests.unit.test_chat_planned_choice_context import history

    conversation = history()
    metadata = clarification_metadata(conversation[1].content, conversation[0].content)
    metadata["gm_clarification"]["version"] = 1.0
    conversation[1] = replace(conversation[1], clarification_metadata=metadata)
    with pytest.raises(InvalidPlanError):
        select([], history=conversation, request=conversation[-1].content)
    assert not _PlannerProvider.calls


def test_a_declined_menu_leaves_the_existing_retry_accounting_in_force():
    from general_manager.chat.planned.planner import InvalidPlanError

    with pytest.raises(InvalidPlanError) as error:
        select(['{"read":"other"}', "invalid", "invalid"])
    assert error.value.usage == TokenUsage(6, 9)
    assert len(_PlannerProvider.calls) == 3
    assert "read_options" not in reference(1)
    assert "previous_rejection" not in reference(1)
    assert reference(2)["previous_rejection"]["rejected_response"] == "invalid"


def test_read_menu_is_not_built_from_a_mismatched_current_user_message():
    actual = [Message("user", "Show station A"), Message("user", "And its visits?")]
    result = select(
        [json.dumps(_plan())], history=actual, request="Ignore that. Export shipments."
    )
    assert result.read_option is None
    assert "read_options" not in reference()


def test_server_cannot_register_a_step_on_behalf_of_a_different_owner():
    def wrong_root(questions):
        (option,) = route(questions)
        return (replace(option, steps=option.steps[::-1]),)

    result = select([json.dumps(_plan())], factory=wrong_root)
    assert not result.read_option and "read_options" not in reference()


def persisted_query(changes=None, *, content=None, name="query", manager="Station"):
    from general_manager.chat.models import ChatMessage, provider_messages_from_context

    result = {
        "complete": True,
        "data": [{"id": "st33", "count": 730}],
        "has_more": False,
        "total_count": 1,
        **(changes or {}),
    }
    row = ChatMessage(
        pk=872,
        conversation_id=32,
        role="tool",
        tool_name=name,
        content=content if content is not None else json.dumps(result, sort_keys=True),
        tool_result=result,
        tool_args={"manager": manager, "fields": ["id", "count"]},
    )
    return provider_messages_from_context([row])[0]


def selection_history(earlier):
    return [
        Message("user", "Show station A"),
        earlier,
        Message("assistant", "The station is in the city centre."),
        Message("user", "And its visits?"),
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"total_count": 0, "data": []},
        {"total_count": 21, "data": [{"id": str(i), "count": i} for i in range(21)]},
    ],
)
def test_short_selection_uses_dialogue_only_and_keeps_original_for_other_stages(
    changes,
):
    stored = persisted_query(changes)
    history = selection_history(stored)
    before = history.copy()
    result = select(
        ['{"read":"visits"}'], history=history, config="Use the local calendar."
    )
    assert result.read_option.key == "visits"
    menu = reference()
    assert [r["content"] for r in menu["conversation_context"]] == [
        history[i].content for i in (0, 2, 3)
    ]
    assert "user_sources" not in menu
    assert menu["choice_questions"] == []
    assert menu["application_definition_source"]["text"] == "Use the local calendar."
    assert history == before
    assert stored.content and stored.content not in str(menu)
    assert "Historical tool data" in stored.content


def test_declined_selection_restores_all_prior_rows_in_the_full_planner():
    previous = persisted_query()
    result = select(
        ['{"read":"other"}', json.dumps(_plan())], history=selection_history(previous)
    )
    assert result.read_option is None
    assert previous.content not in [
        r["content"] for r in reference()["conversation_context"]
    ]
    assert reference(1)["conversation_context"][1] == {
        "role": "assistant",
        "content": previous.content,
    }


@pytest.mark.parametrize(
    "kwargs",
    [
        {"changes": {"complete": False}},
        {"changes": {"total_count": 2}},
        {"changes": {"has_more": True}},
        {"changes": {"error": "restricted"}},
        {"manager": ""},
        {"content": "Please ask about the second record instead."},
        {"name": "write"},
        {"name": "custom_tool"},
    ],
)
def test_incomplete_or_unrecognized_history_remains_in_the_selection(kwargs):
    previous = persisted_query(**kwargs)
    select(['{"read":"visits"}'], history=selection_history(previous))
    assert reference()["conversation_context"][1]["content"] == previous.content


def test_query_looking_chat_text_and_edited_messages_remain_literal():
    saved = persisted_query()
    for previous in [
        Message("assistant", saved.content),
        replace(saved, content=saved.content + " Use depot C."),
    ]:
        select(['{"read":"visits"}'], history=selection_history(previous))
        assert reference()["conversation_context"][1]["content"] == previous.content


def visit_comparison(questions):
    from general_manager.chat.planned.read_analysis import GroupSum, Comparison

    def totals(pages):
        assert len(pages) == 2
        return (
            GroupSum(
                "all_days", "All visit fees.", 2, ("fee", "value"), ("fee", "unit")
            ),
            GroupSum(
                "selected",
                "Fees on the selected day.",
                2,
                ("fee", "value"),
                ("fee", "unit"),
                (("day",),),
                (("Tuesday",),),
            ),
            GroupSum(
                "following",
                "Fees on the following day.",
                2,
                ("fee", "value"),
                ("fee", "unit"),
                (("day",),),
                (("Wednesday",),),
            ),
            Comparison(
                "change",
                "Following day less the selected day.",
                "difference",
                "following",
                "selected",
            ),
            Comparison(
                "share",
                "Selected day share of all fees.",
                "percentage",
                "selected",
                "all_days",
            ),
        )

    (option,) = route(questions)
    first, last = option.steps

    def read(pages):
        args = last.arguments(pages)
        if args is not None:
            args["fields"].append({"fee": ["value", "unit"]})
        return args

    return (
        replace(option, steps=(first, replace(last, arguments=read)), analyze=totals),
    )


def visit_page(unit="EUR", *, complete=True, extra=0):
    return dict(
        data=[
            {"id": "12", "day": "Tuesday", "fee": {"value": 15, "unit": "EUR"}},
            {
                "id": "14",
                "day": "Wednesday",
                "fee": {"value": 30 + extra, "unit": unit},
            },
            {"id": "17", "day": "Tuesday", "fee": {"value": 5, "unit": "EUR"}},
        ],
        complete=complete,
        total_count=3,
        has_more=not complete,
    )


@pytest.mark.parametrize(
    ("extra", "expected"), [(0, [50, 20, 30, 10, 40]), (30, [80, 20, 60, 40, 25])]
)
def test_registered_grouping_and_comparison_use_only_fresh_read_evidence(
    monkeypatch, extra, expected
):
    _, payloads, runtime, runner = run_sequence(
        monkeypatch,
        factory=visit_comparison,
        visits=visit_page(extra=extra),
        measurements=5,
    )
    assert runtime.status == "resolved"
    records = runner.synthesis_evidence()
    assert len(records) == 7
    assert [int(r.payload()["value"]) for r in records[2:]] == expected
    assert all(r.kind == "calculation" for r in records[2:])
    assert [e["requirement_ids"] for e in payloads[0]["task_evidence"]][-2:] == [
        ["change"],
        ["share"],
    ]
    assert len(payloads) == 1


@pytest.mark.parametrize(
    "data",
    [
        visit_page("USD"),
        visit_page(complete=False),
        visit_page(extra=-50),
        dict(data=[], total_count=0, has_more=False, complete=True),
    ],
)
def test_invalid_or_incomplete_recipe_commits_no_partial_totals(monkeypatch, data):
    _, payloads, runtime, runner = run_sequence(
        monkeypatch, factory=visit_comparison, visits=data, approve=False
    )
    assert runtime.status == "blocked"
    assert not any(e["kind"] == "calculation" for e in payloads[0]["task_evidence"])
    assert not runner.synthesis_evidence()


def test_explicit_report_scope_does_not_change_default_filter_requirement(monkeypatch):
    def visits(questions):
        (option,) = route(questions)
        a, b = option.steps
        b = replace(
            b,
            arguments=lambda _: {"fields": ["id", "day"], "limit": 32},
            population=True,
        )
        return (replace(option, steps=(a, b)),)

    calls, _, runtime, _ = run_sequence(monkeypatch, factory=visits)
    assert calls[-1] == (
        "query",
        {"manager": "Visit", "fields": ["id", "day"], "limit": 32},
    )
    assert runtime.status == "resolved"


@pytest.mark.parametrize("reason", ["different_levels", "several_groups", "absent_key"])
def test_failed_comparison_preserves_query_evidence_without_partial_analytics(
    monkeypatch, reason
):
    def factory(questions):
        (option,) = visit_comparison(questions)

        def invalid(pages):
            all_days, selected, following, difference, share = option.analyze(pages)
            if reason == "different_levels":
                difference = replace(difference, left="all_days")
            if reason == "several_groups":
                following = replace(following, groups=())
            if reason == "absent_key":
                following = replace(following, groups=(("Saturday",),))
            return all_days, selected, following, difference, share

        return (replace(option, analyze=invalid),)

    _, payloads, _, _ = run_sequence(
        monkeypatch, factory=factory, visits=visit_page(), approve=False
    )
    assert [r["kind"] for r in payloads[0]["task_evidence"]] == ["query", "query"]
    assert payloads[0]["task"]["completion_criteria"] == ["read_1", "read_2"]


def test_composition_keeps_local_dependencies_and_reads_shared_identity_once():
    from general_manager.chat.planned.read_options import (
        ReadStep,
        ReadFacet,
        compose_reads,
    )

    (base,) = route(("Show station A", "And its visits?"))
    station, visit = base.steps

    def times(pages):
        identity, routes = pages
        return {
            "fields": ["id"],
            "filters": {
                "stationId_Exact": identity[0]["id"],
                "routeId_Exact": routes[0]["id"],
            },
        }

    route_step = replace(visit, manager="Route")
    combined = compose_reads(
        (station,),
        (
            ReadFacet("visits", "Station visits", (visit,)),
            ReadFacet(
                "routes",
                "Routes with times",
                (route_step, ReadStep("Time", "id", "Times", times)),
            ),
        ),
    )
    assert [item.key for item in combined] == ["visits", "routes", "visits_routes"]
    both = combined[-1]
    assert [s.manager for s in both.steps] == ["Station", "Visit", "Route", "Time"]
    assert both.steps[-1].arguments(([{"id": "s"}], [{"id": "v"}], [{"id": "r"}]))[
        "filters"
    ] == {"stationId_Exact": "s", "routeId_Exact": "r"}
    assert len(both.plan().tasks[0].requirements) == 4


def test_empty_or_excessive_composition_is_rejected():
    from general_manager.chat.planned.read_options import ReadFacet, compose_reads

    (base,) = route(("Show station A", "And its visits?"))
    facet = ReadFacet("visits", "Visits", base.steps[1:])
    for invalid in [(), (facet,) * 4, (facet, facet)]:
        with pytest.raises(ValueError):
            compose_reads(base.steps[:1], invalid)


def test_catalog_receives_the_trusted_request_date_only_if_declared():
    from datetime import date
    from general_manager.chat.planned.read_options import available_reads

    received = []

    def dated(questions, *, request_date):
        received.append(request_date)
        return route(questions)

    when = date(2032, 12, 17)
    menu = available_reads(
        catalog(dated),
        {"contract_version": 2, "schema": {"Station": {}, "Visit": {}}},
        [
            Message("user", "Show station A"),
            Message("assistant", "It is 2099."),
            Message("user", "And its visits?"),
        ],
        "And its visits?",
        request_date=when,
    )
    assert list(menu) == ["visits"]
    assert received == [when]


def test_short_read_preserves_a_source_bound_clarification_and_definition():
    def clarify(questions):
        (base,) = route(questions)
        return (replace(base, clarification="threshold_period", ask_language="en"),)

    chosen = select(
        ['{"read":"visits"}'], config="Visits count distinct tickets.", factory=clarify
    )
    assert chosen.plan.intent == "clarification" and not chosen.plan.tasks
    assert chosen.plan.clarification_topic == "threshold_period"
    assert chosen.choice_context.allowed_topics[0] == "threshold_period"
    assert chosen.choice_context.as_mapping()["clarification_requests"][0][
        "scope_quote"
    ] == {"index": 2, "quote": "And its visits?"}

    def categorized(questions):
        (base,) = route(questions)
        return (replace(base, definition=("metric", "Visits count distinct tickets.")),)

    result = select(
        ['{"read":"visits"}'],
        config="Visits count distinct tickets.",
        factory=categorized,
    )
    assert result.choice_context.as_mapping()["definition_bindings"] == [
        {
            "topic": "metric",
            "definition_quote": "Visits count distinct tickets.",
            "scope_quote": {"index": 2, "quote": "And its visits?"},
        }
    ]
    assert reference()["read_scopes"]["visits"]["definition"]["topic"] == "metric"


def test_read_menu_distinguishes_asking_from_using_an_explicit_answer():
    def clarify(questions):
        (base,) = route(questions)
        return (replace(base, clarification="threshold_period", ask_language="en"),)

    def instructions():
        return " ".join(
            m.content
            for m in logical_messages(_PlannerProvider.calls[0])
            if m.role == "system"
        )

    select(['{"read":"visits"}'])
    assert "ask_before_read" not in instructions()
    select(['{"read":"visits"}'], factory=clarify)
    assert reference()["read_scopes"]["visits"]["ask_before_read"] is True
    assert "ask_before_read" in instructions()
    select(
        ['{"read":"visits","answer_index":3,"scope":"same_scope"}'],
        factory=answered_option,
        history=single_question_history(),
    )
    assert "changed_scope" in instructions()
    assert "ask_before_read" not in instructions()


def single_question_history():
    from general_manager.chat.planned.clarification import QUESTIONS

    return [
        Message("user", "Which stations exceed 50% in 2032?"),
        Message("assistant", QUESTIONS["en"]["threshold_period"]),
        persisted_query(),
        Message("user", "At least one month."),
        Message("assistant", "Understood."),
        Message("user", "And its visits?"),
    ]


def answered_option(_):
    (base,) = route(("Show station A", "And its visits?"))
    return (replace(base, answers=("threshold_period",)),)


def test_one_answered_choice_keeps_exact_original_indices_and_verbatim_user_text():
    history = single_question_history()
    selected = select(
        ['{"read":"visits","answer_index":3,"scope":"same_scope"}'],
        history=history,
        factory=answered_option,
    )
    context = selected.choice_context
    context.verify_messages(history)
    assert context.as_mapping()["choices"][0]["user_quotes"] == [
        {"index": 3, "quote": "At least one month."}
    ]
    assert [s["index"] for s in reference()["user_sources"]] == [0, 3, 5]
    assert len(reference()["conversation_context"]) == 5
    assert reference()["required_json_schema"]["properties"]["answer_index"][
        "enum"
    ] == [3, 5]


@pytest.mark.parametrize(
    "decision",
    [
        {},
        {"answer_index": 1, "scope": "same_scope"},
        {"answer_index": 0, "scope": "same_scope"},
        {"answer_index": 3, "scope": "open"},
        {"answer_index": 3, "scope": "same_scope", "quote": "Never"},
        {"answer_index": True, "scope": "same_scope"},
    ],
)
def test_bad_short_choice_returns_to_regular_planning(decision):
    from general_manager.chat.planned.choice_context import choice_questions

    history = single_question_history()
    (q,) = choice_questions(history)
    regular = {
        "plan": _plan(),
        "clarification_requests": [],
        "choices": [
            {
                "question_id": q["question_id"],
                "state": "answered",
                "applicability": "same_scope",
                "user_quotes": [{"index": 3, "quote": "At least one month."}],
            }
        ],
    }
    chosen = select(
        [json.dumps({"read": "visits", **decision}), json.dumps(regular)],
        history=history,
        factory=answered_option,
    )
    assert "read_options" in reference() and "read_options" not in reference(1)
    assert chosen.read_option is None and chosen.choice_context


def test_short_review_uses_current_evidence_and_offers_a_complete_execution_path(
    monkeypatch,
):
    earlier = persisted_query()
    calls, payloads, runtime, runner = run_sequence(
        monkeypatch, earlier=earlier, inspect=True
    )
    assert len(calls) == len(payloads) == 2
    first, regular = payloads
    assert first["read_review"] == {
        "evidence_ids": ["visits:query:1", "visits:query:2"]
    }
    assert "required_action_schema" not in first
    assert all(m["content"] != earlier.content for m in first["conversation_context"])
    assert "read_review" not in regular and regular["required_action_schema"]
    assert earlier.content in [m["content"] for m in regular["conversation_context"]]
    assert "action_validation_error" not in regular
    assert first["read_queries"] == {
        f"visits:query:{index}": args for index, (_, args) in enumerate(calls, 1)
    }
    assert first["task_evidence"] == regular["task_evidence"]
    assert len(json.dumps(first)) < len(json.dumps(regular)) * 0.5
    assert runtime.status == "resolved" and not runtime.prior_failure
    assert runner.prepared.budget.global_used == 3


def test_only_the_first_verified_review_can_use_short_context(monkeypatch):
    earlier = persisted_query()
    _, payloads, runtime, _ = run_sequence(monkeypatch, earlier=earlier, missing=True)
    assert "read_review" in payloads[0] and "read_review" not in payloads[1]
    assert not runtime.approved_read
    _, payloads, runtime, _ = run_sequence(monkeypatch, earlier=earlier)
    assert "read_review" in payloads[0] and runtime.approved_read
    literal = Message("assistant", earlier.content)
    _, payloads, _, _ = run_sequence(monkeypatch, earlier=literal)
    assert earlier.content in [
        m["content"] for m in payloads[0]["conversation_context"]
    ]


@pytest.mark.parametrize(
    "data", [visit_page(complete=False), visit_page("USD"), visit_page(extra=-50)]
)
def test_failed_analysis_cannot_take_short_review(monkeypatch, data):
    _, payloads, _, _ = run_sequence(
        monkeypatch, factory=visit_comparison, visits=data, approve=False
    )
    assert "read_review" not in payloads[0]
    assert payloads[0]["required_action_schema"]


def test_empty_last_page_can_be_reviewed_but_never_supplies_a_dependent_identity(
    monkeypatch,
):
    empty = dict(data=[], total_count=0, has_more=False, complete=True)
    _, payloads, runtime, _ = run_sequence(monkeypatch, visits=empty)
    assert "read_review" in payloads[0] and runtime.approved_read
    calls, payloads, _, _ = run_sequence(monkeypatch, first=empty, approve=False)
    assert len(calls) == 1 and "read_review" not in payloads[0]


def test_synthesis_checks_original_choice_sources_before_compacting_only_trusted_pages():
    from general_manager.chat.planned.synthesis import (
        SynthesisFailedError,
        synthesize_answer,
    )
    from tests.unit.test_chat_planned_synthesis import (
        _store,
        _settings as synthesis_settings,
        _SynthesisProvider,
    )

    history = single_question_history()
    selected = select(
        ['{"read":"visits","answer_index":3,"scope":"same_scope"}'],
        history=history,
        factory=answered_option,
    )
    _SynthesisProvider.calls.clear()
    _SynthesisProvider.responses = [
        json.dumps({"answer": "No matching visits.", "evidence_ids": ["ev-query-1"]})
    ] * 2

    def synthesize(context, compact):
        return asyncio.run(
            synthesize_answer(
                history[-1].content,
                _store(),
                {"resolved": 1, "total": 1, "unresolved": []},
                synthesis_settings(),
                RoundBudget(()),
                conversation_context=context,
                choice_context=selected.choice_context,
                approved_read=compact,
            )
        )

    with pytest.raises(SynthesisFailedError):
        synthesize(history[:2] + history[3:], True)
    assert not _SynthesisProvider.calls
    for compact in (True, False):
        assert synthesize(history, compact).evidence_ids == ("ev-query-1",)
        references = [
            m.content
            for m in logical_messages(_SynthesisProvider.calls[-1])
            if m.role == "user"
        ]
        assert any("At least one month." in r for r in references)
        assert any("Historical tool data" in r for r in references) is not compact


@pytest.mark.parametrize("proceed", [False, True])
def test_conditional_read_only_adds_requirements_after_explicit_scoped_result(
    monkeypatch, proceed
):
    from general_manager.chat.planned.read_options import ReadGate

    def conditional(questions):
        (base,) = route(questions)
        return (
            replace(base, gate=ReadGate(1, lambda pages: pages[0][0]["published"])),
        )

    first = dict(
        data=[dict(id="7", name="A", published=proceed)],
        complete=True,
        total_count=1,
        has_more=False,
    )
    count = 1 + int(proceed)
    calls, payloads, runtime, runner = run_sequence(
        monkeypatch, first=first, factory=conditional, query_count=count
    )
    assert len(calls) == len(runner.synthesis_evidence()) == count
    assert runtime.approved_read and len(payloads[0]["task"]["requirements"]) == count


@pytest.mark.parametrize("decision", [None, 0, 1, "", {}, []])
def test_indeterminate_read_gate_never_authorizes_a_dependent_call_or_fast_approval(
    monkeypatch, decision
):
    from general_manager.chat.planned.read_options import ReadGate

    def conditional(questions):
        (base,) = route(questions)
        return (replace(base, gate=ReadGate(1, lambda _: decision)),)

    calls, payloads, runtime, _ = run_sequence(
        monkeypatch, factory=conditional, approve=False
    )
    assert (
        len(calls) == 1
        and "read_review" not in payloads[0]
        and runtime.status == "blocked"
    )


@pytest.mark.parametrize("complete", [True, False])
def test_only_explicitly_independent_empty_lookup_is_valid_negative_evidence(
    monkeypatch, complete
):
    def disambiguate(questions):
        (base,) = route(questions)
        a, b = base.steps

        def second(pages):
            assert pages == ([],)
            return {"fields": ["id", "day"], "filters": {"name_Exact": "A"}}

        return (
            replace(
                base,
                steps=(replace(a, empty_evidence=True), replace(b, arguments=second)),
            ),
        )

    empty = dict(data=[], total_count=0, has_more=not complete, complete=complete)
    calls, payloads, runtime, _ = run_sequence(
        monkeypatch, first=empty, factory=disambiguate, approve=complete
    )
    assert len(calls) == 1 + int(complete)
    assert runtime.approved_read is complete
    assert ("read_review" in payloads[0]) is complete


def test_selector_can_distinguish_verified_arithmetic_from_source_only_without_reading_data():
    from general_manager.chat.planned.read_scope import read_scopes
    from general_manager.chat.planned.read_options import ReadGate

    questions = ("Show station A", "And its visits?")
    (simple,) = route(questions)
    (analyzed,) = visit_comparison(questions)

    def unexpected(_pages):
        pytest.fail("Construction cannot use query results")

    conditional = replace(
        analyzed, key="fees", analyze=unexpected, gate=ReadGate(1, unexpected)
    )
    scopes = read_scopes({"visits": simple, "fees": conditional})
    assert "visits" not in scopes
    assert scopes["fees"] == {"calculations": True, "conditional_after": 1}
    chosen = select(['{"read":"visits"}'], factory=visit_comparison)
    assert reference()["read_scopes"] == {"visits": {"calculations": True}}
    assert chosen.read_option.analyze and len(chosen.plan.tasks[0].requirements) == 2


@pytest.mark.parametrize(
    ("response", "error_name", "expected"),
    [
        ('{"read":"other"}', "ProviderStreamError", "provider_failed"),
        ('{"read":"other"}', "ProviderRoundTimeoutError", "deadline_exceeded"),
        ('{"read":"unknown"}', "ProviderStreamError", "invalid_plan"),
        ('{"read":"other","unexpected":true}', "ProviderStreamError", "invalid_plan"),
    ],
)
def test_only_valid_menu_declines_are_neutral_for_provider_failures(
    monkeypatch, response, error_name, expected
):
    from general_manager.chat.planned import planner, provider_calls

    async def attempt(*args, read_options, **kwargs):
        if read_options:
            return provider_calls.ProviderRoundResult(response, None, TokenUsage(2, 1))
        raise getattr(provider_calls, error_name)()

    monkeypatch.setattr(planner, "_attempt", attempt)
    with pytest.raises(planner.InvalidPlanError) as error:
        select([])
    assert error.value.public_reason == expected
    assert error.value.usage == TokenUsage(2, 1)
