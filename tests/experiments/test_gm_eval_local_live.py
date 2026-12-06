"""The local live route has no external approval artifacts or unbounded defaults."""

import asyncio
from contextlib import contextmanager

import pytest

from experiments.gm_eval import live
from experiments.gm_eval.catalog import load_catalog
from experiments.gm_eval.selection import build_run_request
from experiments.siwc_eval.errors import EvalError


def _request(*cases):
    return build_run_request(load_catalog(), cases)


@pytest.mark.parametrize(
    ("model", "limit", "case_ids", "error"),
    [
        (None, 8, ("E001",), "requires --model"),
        ("model", 17, ("E001",), "from 1 to 16"),
        ("model", 1, ("E001", "E002"), "budget cannot cover"),
        ("model", 8, ("E001", "E028"), "sharing one synthetic fixture"),
    ],
)
def test_invalid_scope_rejected_before_consent(
    monkeypatch, tmp_path, model, limit, case_ids, error
):
    monkeypatch.setattr(
        live, "_confirm", lambda *_args, **_kw: pytest.fail("invalid scope")
    )
    with pytest.raises(ValueError, match=error):
        live.run_local(
            _request(*case_ids),
            model=model,
            max_requests=limit,
            output=tmp_path / "out",
        )


def test_declined_live_run_never_bootstraps_or_reads_saved_session(
    monkeypatch, tmp_path
):
    from experiments.gm_eval import runtime
    from experiments.siwc_eval import persistent_auth

    monkeypatch.setattr(live, "_confirm", lambda *_args, **_kw: False)
    monkeypatch.setattr(runtime, "bootstrap", lambda **_kw: pytest.fail("not approved"))
    monkeypatch.setattr(
        persistent_auth, "saved_session", lambda **_kw: pytest.fail("not approved")
    )
    with pytest.raises(ValueError, match="interactive"):
        live.run_local(
            _request("E001"), model="model", max_requests=4, output=tmp_path / "out"
        )
    assert not (tmp_path / "out").exists()


def test_explicit_run_uses_the_saved_plan_and_no_external_launcher(
    monkeypatch, tmp_path
):
    from types import SimpleNamespace
    import json
    from experiments.gm_eval import runtime
    from experiments.siwc_eval import http, persistent_auth

    events = []

    @contextmanager
    def saved_session(*, allow_login):
        events.append(("session", allow_login))
        yield SimpleNamespace(access_token=lambda: "test-sentinel-token")

    monkeypatch.setattr(live, "_confirm", lambda *_args, **_kw: True)
    monkeypatch.setattr(persistent_auth, "saved_session", saved_session)
    monkeypatch.setattr(
        runtime,
        "bootstrap",
        lambda **kw: events.append(kw)
        or SimpleNamespace(close=lambda: events.append("closed")),
    )
    monkeypatch.setattr(
        http,
        "json_request",
        lambda url, **_kw: events.append(url)
        or {"models": [{"slug": "requested-model", "visibility": "list"}]},
    )

    async def perform(runtime, request, transport, report):
        assert request["case_ids"] == ["E001", "E002"]
        assert transport.model == "requested-model"
        assert transport.limit == 6
        report["complete"] = True
        report["results"] = [
            {
                "trace": {
                    "provider_calls": [
                        {"reported_usage": {"input_tokens": 15, "output_tokens": 5}},
                        {"reported_usage": None},
                    ]
                }
            },
        ]

    monkeypatch.setattr(live, "_run_cases", perform)
    path = tmp_path / "out"
    assert (
        live.run_local(
            _request("E002", "E001"),
            model="requested-model",
            max_requests=6,
            output=path,
        )
        == 0
    )
    data = (path / "report.json").read_text()
    assert "test-sentinel-token" not in data
    summary = json.loads(data)
    assert summary["model_requests"] == 0
    assert summary["input_token_budget"] is None
    assert summary["token_usage"]["input_tokens"] is None
    assert summary["token_usage"]["reported_input_tokens"] == 15
    assert summary["token_usage"]["reported_output_tokens"] == 5
    assert summary["token_usage"]["usage_coverage"] == {"reported": 1, "eligible": 2}
    assert events == [
        {"manager_count": 5, "snapshot": "RANK", "variant": "base"},
        ("session", True),
        http.API + "/models",
        "closed",
    ]


def test_transport_enforces_one_shared_budget_without_retry():
    calls = []

    class Wire:
        async def stream(self, payload):
            calls.append(payload)
            raise EvalError("test_transport_failure")
            yield  # pragma: no cover

    async def exercise():
        transport = live.BudgetedTransport(Wire(), "model", 1)
        payload = {"model": "model", "store": False, "stream": True}
        for change in ({"model": "another"}, {"store": True}, {"stream": False}):
            with pytest.raises(EvalError, match="outside_local_eval_contract"):
                _ = [e async for e in transport.stream({**payload, **change})]
        with pytest.raises(EvalError, match="test_transport_failure"):
            _ = [e async for e in transport.stream(payload)]
        with pytest.raises(EvalError, match="request_budget_exhausted"):
            _ = [e async for e in transport.stream(payload)]

    asyncio.run(exercise())
    assert len(calls) == 1
    assert "max_output_tokens" not in calls[0]


def test_transport_measures_large_bodies_without_an_input_budget():
    import json

    calls = []

    class Wire:
        async def stream(self, payload):
            calls.append(payload)
            yield {"type": "response.completed"}

    async def exercise():
        transport = live.BudgetedTransport(Wire(), "model", 4)
        payload = {
            "model": "model",
            "store": False,
            "stream": True,
            "input": "ü" * (90 * 1024),
        }
        for _ in range(4):
            assert [event async for event in transport.stream(payload)]
        assert transport.input_bytes == 4 * len(
            json.dumps(payload, ensure_ascii=False).encode()
        )
        with pytest.raises(EvalError, match="request_budget_exhausted"):
            _ = [event async for event in transport.stream(payload)]

    asyncio.run(exercise())
    assert len(calls) == 4


def test_optional_input_token_budget_stops_between_calls_and_resets_per_variant():
    class Wire:
        async def stream(self, payload):
            yield {
                "type": "response.completed",
                "response": {"usage": {"input_tokens": 11, "output_tokens": 8}},
            }

    async def exercise():
        transport = live.BudgetedTransport(Wire(), "model", 6, input_token_budget=20)
        payload = {"model": "model", "store": False, "stream": True}
        for _ in range(2):
            assert [event async for event in transport.stream(payload)]
        assert transport.case_input_tokens == 22
        with pytest.raises(EvalError, match="input_token_budget_exhausted"):
            _ = [event async for event in transport.stream(payload)]
        assert transport.attempts == 2

        transport.start_case()
        assert [event async for event in transport.stream(payload)]
        assert transport.case_input_tokens == 11
        assert transport.attempts == 3

    asyncio.run(exercise())


def test_cli_passes_optional_budget_without_an_environment_setting(
    monkeypatch, tmp_path
):
    from experiments.gm_eval import cli

    seen = []

    def perform(request, **options):
        seen.append(options["input_token_budget"])
        return 0

    monkeypatch.setattr(live, "run_local", perform)
    args = [
        "run",
        "--case",
        "E001",
        "--model",
        "model",
        "--max-requests",
        "8",
        "--output",
        str(tmp_path),
    ]
    assert cli.main(args) == 0
    assert cli.main([*args, "--input-token-budget", "1000"]) == 0
    assert seen == [None, 1000]


@pytest.mark.parametrize("configured", [0, -4, True, 2.5])
def test_bad_token_budget_never_starts_the_local_runner(
    monkeypatch, tmp_path, configured
):
    monkeypatch.setattr(live, "_local_source", lambda: pytest.fail("invalid budget"))
    with pytest.raises(ValueError, match="positive integer"):
        live.run_local(
            _request("E001"),
            model="model",
            max_requests=8,
            output=tmp_path / "out",
            input_token_budget=configured,
        )


def test_catalog_comparison_rewrites_only_the_planner_catalog_on_wire():
    import json
    from copy import deepcopy

    catalog = {
        "contract_version": 2,
        "catalog": {"terms": []},
        "schema": {"Project": {"roots": ["projectList"]}},
    }
    reference = {
        "planner_context_version": "test",
        "catalog_and_schema_summary": catalog,
        "original_request": "List projects.",
    }
    body = {
        "input": [
            {"role": "developer", "content": "Instruction."},
            {"role": "user", "content": "REFERENCE_DATA=" + json.dumps(reference)},
            {"role": "user", "content": 'REFERENCE_DATA={"task":2}'},
        ]
    }
    before = deepcopy(body)
    changed = live._rewrite_catalog(body)
    assert body == before
    left, actual, right = changed["input"]
    assert (left, right) == (before["input"][0], before["input"][2])
    encoded = json.loads(actual["content"].removeprefix("REFERENCE_DATA="))
    assert encoded.pop("catalog_and_schema_summary")["schema"] == [
        ["Project", ["projectList"]]
    ]
    assert encoded == {
        key: value
        for key, value in reference.items()
        if key != "catalog_and_schema_summary"
    }


def test_paired_runs_have_fresh_conversations_equal_allowances_and_alternating_order(
    monkeypatch,
):
    from experiments.gm_eval import harness

    seen = []
    transport = live.BudgetedTransport(None, "model", 16)

    async def perform(runtime, case, profile, factory, **kwargs):
        seen.append(
            (case["id"], transport.compact, transport.case_ceiling - transport.attempts)
        )
        transport.attempts += 2
        transport.input_bytes += 32
        return {"failure_flags": []}

    monkeypatch.setattr(harness, "run_case", perform)
    report = {"comparison": "catalog", "results": [], "complete": False}
    asyncio.run(live._run_cases(None, _request("E001", "E002"), transport, report))
    assert seen == [
        ("E001", False, 4),
        ("E001", True, 4),
        ("E002", True, 4),
        ("E002", False, 4),
    ]
    assert report["complete"]
    assert [r["model_requests"] for r in report["results"]] == [2] * 4
    assert [r["request_body_bytes"] for r in report["results"]] == [32] * 4
    assert all(
        result["token_usage"]["usage_coverage"] == {"reported": 0, "eligible": 0}
        for result in report["results"]
    )


def test_noninteractive_consent_never_starts_a_browser_sign_in(tmp_path, monkeypatch):
    from experiments.siwc_eval import persistent_auth

    monkeypatch.setattr(
        persistent_auth, "credential_path", lambda: tmp_path / "session.json"
    )
    monkeypatch.setattr(
        persistent_auth,
        "login",
        lambda: pytest.fail("explicit start never opens login"),
    )
    with pytest.raises(EvalError, match="interactive_login_required"):
        with persistent_auth.saved_session(allow_login=False):
            pytest.fail("no saved session")


def test_budget_stop_does_not_skip_the_other_catalog_variant(monkeypatch):
    from experiments.gm_eval import harness

    attempted = []

    async def perform(runtime, case, profile, factory, **kwargs):
        attempted.append(transport.compact)
        return {"failure_flags": [] if transport.compact else ["budget_exhausted"]}

    monkeypatch.setattr(harness, "run_case", perform)
    transport = live.BudgetedTransport(None, "model", 12)
    report = {"comparison": "catalog", "results": [], "complete": False}
    asyncio.run(live._run_cases(None, _request("E002"), transport, report))
    assert attempted == [False, True]
    assert len(report["results"]) == 2
    assert not report["complete"]


def test_foreign_product_import_is_rejected_before_provider(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from experiments.siwc_eval import persistent_auth

    monkeypatch.setattr(
        live,
        "find_spec",
        lambda _name: SimpleNamespace(origin="/foreign/general_manager/__init__.py"),
    )
    monkeypatch.setattr(
        persistent_auth, "saved_session", lambda **_kw: pytest.fail("foreign source")
    )
    with pytest.raises(ValueError, match="from this checkout"):
        live.run_local(
            _request("E001"),
            model="model",
            max_requests=4,
            output=tmp_path / "out",
            confirm_live=True,
        )
    assert not (tmp_path / "out").exists()
