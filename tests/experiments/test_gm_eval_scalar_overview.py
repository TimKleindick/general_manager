"""Read the project-owner fixture via two overviews, not full filter types."""

from tests.experiments.test_gm_eval_harness import _child


def test_project_lookup_can_use_typed_scalar_filters_from_overview():
    result = _child("""
import json
from experiments.gm_eval.runtime import bootstrap

runtime = bootstrap(manager_count=5, snapshot="RANK", variant="base")
try:
    customer = runtime.tool("get_manager_schema", {"manager":"Customer"})
    project = runtime.tool("get_manager_schema", {"manager":"Project"})
    assert runtime.tool("find_path", {"from_manager":"Project","to_manager":"Customer"}) == ["customer"]
    assert customer["scalar_filter_types"]["customerList"]["name_Exact"] == "String"
    assert project["scalar_filter_types"]["projectList"]["customerId_Exact"] == "ID"
    owner = runtime.tool("query", {
        "manager":"Customer", "root":"customerList",
        "filters":{"name_Exact":"XYZ Industrie"}, "fields":["id","code"]
    })
    assert owner["complete"] is True
    assert len(owner["data"]) == 1
    assert owner["data"][0]["code"] == "C01"
    projects = runtime.tool("query", {
        "manager":"Project","root":"projectList",
        "filters":{"customerId_Exact":owner["data"][0]["id"]},
        "fields":["code","name",{"customer":["id","name"]}]
    })
    print(json.dumps({"complete":projects["complete"],"codes":sorted(row["code"] for row in projects["data"])}))
finally:
    runtime.close()
""")
    assert result == {"complete": True, "codes": ["P01", "P02"]}
