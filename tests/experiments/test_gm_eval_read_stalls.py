"""Offline GM chat probes of unavailable data against actual GraphQL fixtures."""

from tests.experiments.test_gm_eval_harness import _child


def test_creation_timestamp_not_exposed_ends_without_answer_or_proxy():
    results = _child("""
import asyncio
import json

from experiments.gm_eval.runtime import bootstrap
runtime = bootstrap(manager_count=5)
from experiments.gm_eval.execution.scripted import ScriptedFactory
from experiments.gm_eval.harness import run_case
from experiments.gm_eval.profiles import make_profile
from general_manager.chat.providers.base import ToolCallEvent

case = {"id":"missing-project-creation-time","turns":["Welches Projekt wurde zuletzt erstellt?"]}
plan = {"intent":"read","tasks":[
    {"task_id":"root","objective":"Find the latest reliable Project creation timestamp",
     "depends_on":[],"routing_features":[],"completion_criteria":["creation"],
     "requirements":[{"requirement_id":"creation","kind":"query","operation":None,
                      "description":"Read the actual creation timestamp. No ID or modification-time proxy."}]}
]}
planner_reply = json.dumps({"plan":plan,"choices":[],"definition_bindings":[],"clarification_requests":[]})

async def run():
    output = []
    for route in ("scheduler", "consumer"):
        tries = [
            ToolCallEvent(f"creation-{index}", "query",
                {"manager":"Project","fields":["id","name","createdAt"]})
            for index in range(5)
        ]
        factory = ScriptedFactory({"planner":[planner_reply], "executor":tries})
        report = await run_case(runtime, case, make_profile("weak-only"), factory, route=route)
        turn, = report["turns"]
        output.append({
            "answer":turn["answer"], "terminal":turn["terminal"],
            "tools":[{"args":request["args"],"result":call["result"]}
                     for request,call in zip(turn["tool_calls"],turn["tool_results"],strict=True)],
            "roles":[call["role"] for call in report["trace"]["provider_calls"]],
        })
    return output

try:
    print(json.dumps(asyncio.run(run())))
finally:
    runtime.close()
""")
    assert results[0] == results[1]
    result = results[0]
    assert result["roles"] == ["planner", "executor", "executor"]
    assert result["answer"] == ""
    assert result["terminal"] == {
        "type": "error",
        "code": "manager_unresolved",
        "message": "I could not reliably answer that from the available data.",
    }
    assert len(result["tools"]) == 2  # Rejection reaches the model once for correction.
    assert all(
        tool["args"]["fields"] == ["id", "name", "createdAt"]
        and tool["result"]["status"] == "error"
        and tool["result"]["code"] == "invalid_graphql_request"
        for tool in result["tools"]
    )
