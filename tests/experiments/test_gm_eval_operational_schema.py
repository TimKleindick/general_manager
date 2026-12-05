"""Exercise the fact-only synthesis projection with real selected GraphQL evidence."""

from tests.experiments.test_gm_eval_harness import _child


def test_factual_synthesis_omits_only_declared_operational_schema_payloads():
    report = _child("""
import asyncio
import json
from experiments.gm_eval.runtime import bootstrap
runtime = bootstrap(manager_count=5)
from experiments.gm_eval.execution.scripted import ScriptedFactory
from experiments.gm_eval.harness import run_case
from experiments.gm_eval.profiles import make_profile
from general_manager.chat.planned.schema_projection import logical_messages
from general_manager.chat.providers.base import DoneEvent,TextChunkEvent,TokenUsage,ToolCallEvent

question = "Zu welchem Kunden gehört das Projekt P01?"

def scenario(mode):
    requirements = [
        {"requirement_id":manager,"kind":"schema","description":"Inspect "+manager+" read fields",
         "operation":None,"schema":{"manager":manager,"view":"overview","types":[],"snapshot":"current"},
         **({"operational_schema":True} if mode=="operational" or (mode=="mixed" and manager=="Project") else {})}
        for manager in ("Project","Customer")
    ]
    requirements += [{"requirement_id":"rows","kind":"query","description":"Read the visible customer of P01", "operation":None}]
    plan={"intent":"read","tasks":[{"task_id":"root","objective":question,"depends_on":[],"routing_features":[],
        "requirements":requirements,"completion_criteria":[item["requirement_id"] for item in requirements]}]}
    response=json.dumps({"plan":plan,"choices":[],"definition_bindings":[],"clarification_requests":[]})
    observations=[]
    scripted=ScriptedFactory({"planner":[response], "executor":[
        *[ToolCallEvent("inspect-"+manager,"get_manager_schema",{"manager":manager,"view":"overview","requirement_id":manager})
          for manager in ("Project","Customer")],
        ToolCallEvent("read-P01","query",{"manager":"Project","filters":{"code":"P01"},
            "fields":["code",{"customer":["name"]}],"requirement_id":"rows"}),
        json.dumps({"action":"complete","evidence_ids":["root:schema:1","root:schema:2","root:query:3"]})]})

    def factory(config):
        if config["role"] != "synthesizer":
            return scripted(config)
        class Provider:
            async def complete(self,messages,tools):
                prefix="RESOLVED_REFERENCE_DATA="
                ref=json.loads(next(item.content.removeprefix(prefix) for item in logical_messages(messages) if item.content.startswith(prefix)))
                observations.append({"reference":ref,"wire_bytes":len(json.dumps([item.content for item in messages],ensure_ascii=False).encode())})
                query=next(item for item in ref["resolved_evidence"] if item["kind"]=="query")
                name=query["payload"]["data"][0]["customer"]["name"]
                yield TextChunkEvent(json.dumps({"answer":name,"evidence_ids":[query["evidence_id"]]}))
                yield DoneEvent(TokenUsage())
        return Provider()
    factory.offline_only=True
    return factory,observations

async def run():
    output={}
    for mode in ("operational","legacy","mixed"):
        output[mode]=[]
        for route in ("scheduler","consumer"):
            factory, observations=scenario(mode)
            result=await run_case(runtime,{"id":"fact-schema-use","turns":[question]},make_profile("weak-only"),factory,route=route)
            turn,=result["turns"]
            output[mode].append({"terminal":turn["terminal"],"answer":turn["answer"],"observations":observations,
                "tool_evidence":[item["result"] for item in turn["tool_results"]]})
    return output

try:
    print(json.dumps(asyncio.run(run())))
finally:
    runtime.close()
""")
    for scheduler, consumer in report.values():
        assert scheduler == consumer
        assert scheduler["terminal"]["type"] == "done"
        assert scheduler["answer"] == "XYZ Industrie"

    scoped = report["operational"][0]
    legacy = report["legacy"][0]
    mixed = report["mixed"][0]
    assert scoped["tool_evidence"] == legacy["tool_evidence"] == mixed["tool_evidence"]
    (compact,) = scoped["observations"]
    (baseline,) = legacy["observations"]
    (mixed_response,) = mixed["observations"]
    reference = compact["reference"]
    original = baseline["reference"]
    records = reference["resolved_evidence"]
    for index, record in enumerate(records[:2]):
        payload = record["payload"]
        raw = original["resolved_evidence"][index]
        assert payload["omitted_for_fact_synthesis"] is True
        assert payload["snapshot"] == raw["payload"]["snapshot"]
        assert "output_fields" not in payload
        assert {k: v for k, v in record.items() if k != "payload"} == {
            k: v for k, v in raw.items() if k != "payload"
        }
        assert mixed_response["reference"]["resolved_evidence"][index] == raw
    assert records[2] == original["resolved_evidence"][2]
    assert reference["coverage"] == original["coverage"]
    assert reference["required_json_schema"] == original["required_json_schema"]
    (task,) = reference["completed_task_context"]["tasks"]
    assert task["completion_criteria"] == ["Project", "Customer", "rows"]
    assert [item["selected_evidence_ids"] for item in task["requirements"]] == [
        ["root:schema:1"],
        ["root:schema:2"],
        ["root:query:3"],
    ]
    assert compact["wire_bytes"] < baseline["wire_bytes"]
