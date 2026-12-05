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
    def query(call_id, selected, priority, order):
        term = {"field":priority}
        if order is not None:
            term["direction"] = order
        return ToolCallEvent(call_id, "query", {"manager":manager, "fields":selected,
             "arguments":{"orderBy":[term]}, "limit":1})
    complete = json.dumps({"action":"complete","evidence_ids":["root:query:1"]})
    wrong_order = "ASC" if available and direction == "DESC" else "DESC"
    executor = [query("original-field", ["id",field], field, wrong_order)]
    if available:
        correct_order = None if direction == "ASC" else direction
        executor += [query("corrected-sort", ["id",{"field":field}], field, correct_order),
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
        assert available["terminal"]["type"] == "done"
        assert available["answer"] == available["tools"][1]["data"][0]["shippedAt"]
        assert available["roles"].count("synthesizer") == 1
    assert results["desc"][0]["answer"] == "2026-09-30"
    assert results["asc_default"][0]["answer"] == "2023-06-15"
