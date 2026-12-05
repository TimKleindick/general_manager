"""Declared ordered source fields are enforced at both planned chat entrypoints."""

from tests.experiments.test_gm_eval_harness import _child


def test_actual_query_evidence_rejects_an_id_proxy_and_accepts_correct_order():
    results = _child("""
import asyncio
import json

from experiments.gm_eval.runtime import bootstrap
runtime = bootstrap(manager_count=5, snapshot="TREND")
from experiments.gm_eval.execution.scripted import ScriptedFactory
from experiments.gm_eval.harness import run_case
from experiments.gm_eval.profiles import make_profile
from general_manager.chat.providers.base import ToolCallEvent

def scenario(available, direction):
    manager,field,question = (
        ("Shipment","shippedAt",f"When was the {'earliest' if direction == 'ASC' else 'latest'} shipment?")
        if available else ("Project","createdAt","Welches Projekt wurde zuletzt erstellt?")
    )
    plan = {"intent":"read","tasks":[
        {"task_id":"root","objective":question,"depends_on":[],"routing_features":[],
         "completion_criteria":["criterion"], "requirements":[
             {"requirement_id":"criterion","kind":"query","operation":None,
              "description":f"Read the exact date in {direction} order.",
              "query_field":{"manager":manager,"field":field,"direction":direction}}
         ]}
    ]}
    planner = json.dumps({"plan":plan,"choices":[],"definition_bindings":[],"clarification_requests":[]})
    def query(call_id, selected, priority, order, *, singleton=False):
        term = {"field":priority}
        if order is not None:
            term["direction"] = order
        return ToolCallEvent(call_id, "query", {"manager":manager, "fields":selected,
             "arguments":{"orderBy":term if singleton else [term]}, "limit":1})
    complete = json.dumps({"action":"complete","evidence_ids":["root:query:1"]})
    wrong_order = "ASC" if available and direction == "DESC" else "DESC"
    executor = [query("original-field", ["id",field], field, wrong_order)]
    if available:
        correct_order = None if direction == "ASC" else direction
        executor += [query("corrected-sort", ["id",{"field":field}], field, correct_order, singleton=True),
                     json.dumps({"action":"complete","evidence_ids":["root:query:2"]})]
    else:
        executor += [query("id-proxy", ["id","name"], "id", "DESC"), complete, complete]
    def make_provider(config):
        class Provider:
            async def complete(self,messages,tools):
                from general_manager.chat.providers.base import DoneEvent,TextChunkEvent,TokenUsage
                reference = json.loads(next(
                    message.content.removeprefix("RESOLVED_REFERENCE_DATA=")
                    for message in messages
                    if message.content.startswith("RESOLVED_REFERENCE_DATA=")
                ))
                assert available
                selected = reference["resolved_evidence"]
                query = next(item for item in selected if item["kind"]=="query")
                assert query["evidence_id"]=="root:query:2"
                date = query["payload"]["data"][0][field]
                yield TextChunkEvent(json.dumps({"answer":date, "evidence_ids":[query["evidence_id"]]}))
                yield DoneEvent(TokenUsage())
        return Provider()
    def factory():
        scripted = ScriptedFactory({"planner":[planner], "executor":executor})
        def build(config):
            return make_provider(config) if config["role"]=="synthesizer" else scripted(config)
        return build
    return {"id":"bound-query-field","turns":[question]},factory

async def run():
    output = {}
    for label,available,direction in (("missing",False,"DESC"),("desc",True,"DESC"),("asc_default",True,"ASC")):
        case,factory = scenario(available,direction)
        output[label] = []
        for route in ("scheduler", "consumer"):
            report = await run_case(runtime, case, make_profile("weak-only"), factory(), route=route)
            turn, = report["turns"]
            output[label].append({
                "answer":turn["answer"], "terminal":turn["terminal"],
                "tools":[call["result"] for call in turn["tool_results"]],
                "roles":[call["role"] for call in report["trace"]["provider_calls"]],
            })
    return output

try:
    print(json.dumps(asyncio.run(run())))
finally:
    runtime.close()
""")
    missing, missing_consumer = results["missing"]
    assert missing == missing_consumer
    assert missing["answer"] == ""
    assert missing["terminal"]["code"] == "manager_unresolved"
    assert missing["tools"][0]["code"] == "invalid_graphql_request"
    assert missing["tools"][1]["data"]
    assert "synthesizer" not in missing["roles"]

    for label in ("desc", "asc_default"):
        available, available_consumer = results[label]
        assert available == available_consumer
        assert available["tools"][1]["data"][0]["shippedAt"]
        assert available["terminal"]["type"] == "done"
        assert available["answer"] == available["tools"][1]["data"][0]["shippedAt"]
        assert available["roles"].count("synthesizer") == 1
    assert results["desc"][0]["answer"] == "2026-09-30"
    assert results["asc_default"][0]["answer"] == "2023-06-15"


def test_child_query_only_satisfies_a_matching_parent_criterion():
    results = _child("""
import asyncio
import json

from experiments.gm_eval.runtime import bootstrap
runtime = bootstrap(manager_count=5, snapshot="TREND")
from experiments.gm_eval.execution.scripted import ScriptedFactory
from experiments.gm_eval.harness import run_case
from experiments.gm_eval.profiles import make_profile
from general_manager.chat.providers.base import ToolCallEvent


def criterion(manager, field, direction):
    return {"manager":manager,"field":field,"direction":direction}


def task(task_id, requirement, dependency=None):
    return {"task_id":task_id,"objective":"Read the specified source field",
            "depends_on":[dependency] if dependency else [],
            "requirements":[requirement],"completion_criteria":["criterion"],
            "routing_features":["has_dependency"] if dependency else []}


def scenario(label):
    missing = label == "missing"
    mixed = label == "mixed"
    manager,field,child_field = ("Project","createdAt","id") if missing else ("Shipment","shippedAt","shippedAt")
    question = "Welches Projekt wurde zuletzt erstellt?" if missing else "When was the latest shipment?"
    base = {"requirement_id":"criterion", "kind":"query", "operation":None,
            "description":"Read the required direct field"}
    root = task("root", {**base, "query_field":criterion(manager,field,"DESC")})
    child_req = dict(base)
    child_order = "DESC" if missing else "ASC"
    if not mixed:
        child_req["query_field"] = criterion(manager,child_field,child_order)
    child = task("child", child_req, "root")
    plan = {"intent":"read","tasks":[root]}
    planner_reply = json.dumps({"plan":plan,"choices":[],"definition_bindings":[],"clarification_requests":[]})

    def read(call_id, name, order):
        return ToolCallEvent(call_id, "query", {"manager":manager,"fields":[name],
            "arguments":{"orderBy":[{"field":name,"direction":order}]},"limit":1})

    def complete(ids):
        return json.dumps({"action":"complete","evidence_ids":ids})

    executor = [json.dumps({"action":"spawn_children","children":[child]}),
                read("child-read",child_field,child_order)]
    child_ids = ["child:query:1"]
    if mixed:
        executor.append(read("child-compatible",child_field,"DESC"))
        child_ids.append("child:query:2")
    executor.append(complete(child_ids))
    if missing:
        executor.extend([read("root-attempt",field,"DESC"),read("root-retry",field,"DESC")])
        synthesis = []
    else:
        if mixed:
            evidence_id = "root:child:child:query:2"
        else:
            executor.append(read("root-corrected",field,"DESC"))
            evidence_id = "root:query:1"
        executor.append(complete([evidence_id]))
        synthesis = [json.dumps({"answer":"Latest verified date: 2026-09-30", "evidence_ids":[evidence_id]})]
    return {"id":"child-query-criterion","turns":[question]}, {"planner":[planner_reply],"executor":executor,"synthesizer":synthesis}


def reference(messages, prefix="REFERENCE_DATA="):
    return json.loads(next(item["content"].removeprefix(prefix) for item in reversed(messages)
                           if item["role"]=="user" and item["content"].startswith(prefix)))


async def run():
    output = {}
    for label in ("missing", "wrong_direction", "mixed"):
        case, responses = scenario(label)
        output[label] = []
        for route in ("scheduler","consumer"):
            report = await run_case(runtime, case, make_profile("weak-only"), ScriptedFactory(responses), route=route)
            turn, = report["turns"]
            calls = report["trace"]["provider_calls"]
            resume = next((ref for call in calls if call["role"]=="executor"
                           and (ref:=reference(call["messages"]))["task"]["task_id"]=="root"
                           and "dependency_evidence" in ref), {})
            synthesis = next((reference(call["messages"], "RESOLVED_REFERENCE_DATA=")["resolved_evidence"]
                              for call in calls if call["role"]=="synthesizer"), [])
            output[label].append({"answer":turn["answer"], "terminal":turn["terminal"],
                "calls":[call["args"] for call in turn["tool_calls"]],
                "results":[item["result"] for item in turn["tool_results"]],
                "parent_records":[item["evidence_id"] for item in resume.get("task_evidence",[])],
                "dependency_records":[item["evidence_id"] for item in resume.get("dependency_evidence",[])],
                "synthesized":[(item["evidence_id"],item["payload"]["data"]) for item in synthesis]})
    return output

try:
    print(json.dumps(asyncio.run(run())))
finally:
    runtime.close()
""")
    for scheduler, consumer in results.values():
        assert scheduler == consumer

    missing = results["missing"][0]
    assert missing["results"][0]["data"][0]["id"]
    assert missing["terminal"]["code"] == "manager_unresolved"
    assert [call["fields"] for call in missing["calls"]] == [
        ["id"],
        ["createdAt"],
        ["createdAt"],
    ]
    assert missing["dependency_records"] == ["child:query:1"]
    assert missing["parent_records"] == []
    assert not missing["answer"] and not missing["synthesized"]

    wrong = results["wrong_direction"][0]
    assert wrong["results"][0]["data"][0]["shippedAt"] == "2023-06-15"
    assert wrong["terminal"]["type"] == "done"
    assert wrong["results"][1]["data"][0]["shippedAt"] == "2026-09-30"
    assert wrong["dependency_records"] == ["child:query:1"]
    assert wrong["parent_records"] == []
    assert wrong["synthesized"] == [["root:query:1", [{"shippedAt": "2026-09-30"}]]]

    mixed = results["mixed"][0]
    assert mixed["terminal"]["type"] == "done"
    assert len(mixed["calls"]) == 2  # The root can reuse the matching child read.
    assert mixed["dependency_records"] == ["child:query:1", "child:query:2"]
    assert mixed["parent_records"] == ["root:child:child:query:2"]
    assert mixed["synthesized"] == [
        ["root:child:child:query:2", [{"shippedAt": "2026-09-30"}]]
    ]
