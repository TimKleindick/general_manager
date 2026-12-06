"""Run an explicitly bounded local SIWC eval against disposable fixtures."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterable, Mapping
from contextlib import aclosing
from dataclasses import dataclass
import json
from importlib.util import find_spec
from pathlib import Path
import sys
from typing import Any

from .reporting import aggregate_calls
from .selection import ValidationError

MAX_REQUESTS = 16


def _rewrite_catalog(body: dict[str, Any]) -> dict[str, Any]:
    """Change one planner reference only, preserving every other input item."""
    from .catalog_budget import compact_catalog

    items = list(body["input"])
    for index, item in enumerate(items):
        text = item.get("content")
        if (
            item.get("role") != "user"
            or not isinstance(text, str)
            or not text.startswith("REFERENCE_DATA=")
        ):
            continue
        reference = json.loads(text.removeprefix("REFERENCE_DATA="))
        if (
            not isinstance(reference, dict)
            or "planner_context_version" not in reference
        ):
            continue
        catalog = reference["catalog_and_schema_summary"]
        reference["catalog_and_schema_summary"] = compact_catalog(catalog)
        items[index] = {
            **item,
            "content": "REFERENCE_DATA="
            + json.dumps(reference, ensure_ascii=False, separators=(",", ":")),
        }
    return {**body, "input": items}


@dataclass
class BudgetedTransport:
    """One budget for all planner, executor and synthesis calls, including errors."""

    transport: Any
    model: str
    limit: int
    attempts: int = 0
    input_bytes: int = 0
    compact: bool = False
    case_ceiling: int | None = None
    input_token_budget: int | None = None
    case_input_tokens: int = 0

    def start_case(self) -> None:
        self.case_input_tokens = 0

    async def stream(self, payload: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        from experiments.siwc_eval.errors import EvalError

        if (
            payload.get("model") != self.model
            or payload.get("store") is not False
            or payload.get("stream") is not True
        ):
            raise EvalError("request_outside_local_eval_contract")
        if self.attempts >= self.limit or (
            self.case_ceiling is not None and self.attempts >= self.case_ceiling
        ):
            raise EvalError("local_eval_request_budget_exhausted")
        if (
            self.input_token_budget is not None
            and self.case_input_tokens >= self.input_token_budget
        ):
            raise EvalError("local_eval_input_token_budget_exhausted")
        body = _rewrite_catalog(payload) if self.compact else payload
        size = len(json.dumps(body, ensure_ascii=False).encode())
        self.attempts += 1
        self.input_bytes += size
        async with aclosing(self.transport.stream(body)) as events:
            async for event in events:
                if (
                    self.input_token_budget is not None
                    and event.get("type") == "response.completed"
                ):
                    usage = event.get("response", {}).get("usage")
                    tokens = (
                        usage.get("input_tokens")
                        if isinstance(usage, Mapping)
                        else None
                    )
                    if type(tokens) is int and tokens >= 0:
                        self.case_input_tokens += tokens
                yield event


def _token_usage(results: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    totals = aggregate_calls(
        {"kind": "provider", "usage": call.get("reported_usage")}
        for result in results
        for call in result.get("trace", {}).get("provider_calls", [])
    )
    return {
        key: value
        for key, value in totals.items()
        if key.endswith("_tokens") or key == "usage_coverage"
    }


def _local_source() -> Path:
    """Identify what the experiment will actually exercise."""
    source = (
        Path(__file__).resolve().parents[2] / "src" / "general_manager" / "__init__.py"
    )
    spec = find_spec("general_manager")
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != source:
        message = (
            "live eval must import GeneralManager from this checkout; "
            "use an isolated Python environment and PYTHONPATH=src:."
        )
        raise ValidationError(message)
    return source


def _fixture_key(case: Mapping[str, Any]) -> tuple[int, str, str]:
    return case["managers"], case["snapshot"], case["fixture_variant"]


def _confirm(
    case_ids: list[str],
    model: str,
    max_requests: int,
    *,
    compare_catalog: bool,
    input_token_budget: int | None,
) -> bool:
    if not sys.stdin.isatty():
        return False
    print(
        f"ChatGPT plan: {model}; cases: {', '.join(case_ids)}; "
        f"at most {max_requests} model calls; no Azure or API-key fallback."
        + (
            f" Observed input-token budget per case variant: {input_token_budget}."
            if input_token_budget is not None
            else ""
        )
        + (" Compare current and compact catalogs." if compare_catalog else "")
    )
    try:
        return input("Type RUN to start: ").strip() == "RUN"
    except (EOFError, KeyboardInterrupt):
        return False


async def _run_cases(
    runtime: Any,
    request: Mapping[str, Any],
    transport: BudgetedTransport,
    report: dict[str, Any],
) -> None:
    from .harness import run_case
    from .profiles import make_profile, siwc_factory

    profile = make_profile("weak-only", weak_model=transport.model)
    compare = report["comparison"] == "catalog"
    for index, case in enumerate(request["cases"]):
        variants = ("current", "compact") if index % 2 == 0 else ("compact", "current")
        for variant in variants if compare else ("current",):
            transport.start_case()
            before = transport.attempts
            before_bytes = transport.input_bytes
            transport.compact = variant == "compact"
            if compare:
                transport.case_ceiling = before + transport.limit // (
                    2 * request["denominator"]
                )
            factory = siwc_factory(transport)
            result = await run_case(
                runtime,
                case,
                profile,
                factory,
                mode="live",
                reference_version=request["reference_version"],
                first_message=request["first_message"],
            )
            result["catalog_variant"] = variant
            result["request_body_bytes"] = transport.input_bytes - before_bytes
            result["model_requests"] = transport.attempts - before
            result["token_usage"] = _token_usage([result])
            report["results"].append(result)
            failures = set(result["failure_flags"])
            if failures:
                report["stopped"] = "case_did_not_complete_cleanly"
                # A variant hitting its own allowance is an A/B outcome. It
                # must not suppress the other variant's independent attempt.
                if not compare or failures != {"budget_exhausted"}:
                    return
    report["complete"] = "stopped" not in report


def run_local(
    request: dict[str, Any],
    *,
    model: str | None,
    max_requests: int | None,
    output: Path | None,
    compare_catalog: bool = False,
    confirm_live: bool = False,
    input_token_budget: int | None = None,
) -> int:
    """Use only the account's plan and require explicit on-device launch."""
    if (
        not model
        or not model.strip()
        or max_requests is None
        or not 1 <= max_requests <= MAX_REQUESTS
    ):
        message = f"live requires --model and --max-requests from 1 to {MAX_REQUESTS}"
        raise ValidationError(message)
    if input_token_budget is not None and (
        type(input_token_budget) is not int or input_token_budget < 1
    ):
        message = "input token budget must be a positive integer when enabled"
        raise ValidationError(message)
    if not 1 <= request["whole_turns"] <= max_requests:
        message = "request budget cannot cover the explicit selection"
        raise ValidationError(message)
    if compare_catalog and max_requests // (2 * request["denominator"]) < max(
        len(case["turns"]) for case in request["cases"]
    ):
        message = "comparison budget cannot cover both variants for every selected turn"
        raise ValidationError(message)
    keys = {_fixture_key(case) for case in request["cases"]}
    if len(keys) != 1:
        message = "choose cases sharing one synthetic fixture per local live run"
        raise ValidationError(message)
    if output is None or output.exists() or output.is_symlink():
        message = "live requires --output pointing to a fresh directory"
        raise ValidationError(message)
    source = _local_source()
    if not confirm_live and not _confirm(
        request["case_ids"],
        model,
        max_requests,
        compare_catalog=compare_catalog,
        input_token_budget=input_token_budget,
    ):
        message = "confirm live execution in an interactive local terminal"
        raise ValidationError(message)

    from experiments.siwc_eval.errors import EvalError
    from experiments.siwc_eval.http import API, LiveTransport, json_request
    from experiments.siwc_eval.persistent_auth import saved_session
    from experiments.siwc_eval.suite import select_model
    from .runtime import bootstrap

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    report: dict[str, Any] = {
        "mode": "live",
        "provider": "chatgpt-plan",
        "product_source": str(source.relative_to(Path(__file__).resolve().parents[2])),
        "comparison": "catalog" if compare_catalog else None,
        "model": model,
        "max_requests": max_requests,
        "input_token_budget": input_token_budget,
        "complete": False,
        "case_ids": request["case_ids"],
        "results": [],
    }
    transport = None
    manager_count, snapshot, variant = next(iter(keys))
    runtime = None
    try:
        runtime = bootstrap(
            manager_count=manager_count, snapshot=snapshot, variant=variant
        )
        with saved_session(allow_login=not confirm_live) as session:
            token = session.access_token()
            select_model(json_request(API + "/models", token=token), model)
            wire = LiveTransport(token)
            transport = BudgetedTransport(
                wire, model, max_requests, input_token_budget=input_token_budget
            )
            try:
                asyncio.run(_run_cases(runtime, request, transport, report))
            finally:
                wire.close()
    except EvalError as error:
        report["stopped"] = str(error)
        report["diagnostic"] = error.diagnostic
    except (Exception, KeyboardInterrupt):  # noqa: BLE001 -- never emit credential-bearing tracebacks
        # Keep tracebacks and any provider inputs out of the report.
        report["stopped"] = "local_eval_stopped"
    finally:
        if runtime is not None:
            runtime.close()
        report["model_requests"] = 0 if transport is None else transport.attempts
        report["request_body_bytes"] = 0 if transport is None else transport.input_bytes
        report["token_usage"] = _token_usage(report["results"])
        target = output / "report.json"
        with target.open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, default=str)
            stream.write("\n")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}))
    return 0 if report["complete"] else 1
