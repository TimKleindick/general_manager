from __future__ import annotations

import pytest

from general_manager.api.graphql import GraphQL
from general_manager.chat.evals.fixtures import setup_large_schema, setup_toy_schema
from general_manager.chat.schema_index import clear_schema_index_cache
from general_manager.chat.tools import execute_chat_tool, query
from general_manager.manager.meta import GeneralManagerMeta
from general_manager.utils.path_mapping import PathMap


@pytest.fixture(autouse=True)
def reset_eval_fixture_schema() -> None:
    _clear_eval_schema_state()
    yield
    _clear_eval_schema_state()


def _clear_eval_schema_state() -> None:
    clear_schema_index_cache()
    GraphQL.reset_registry()
    GeneralManagerMeta.all_classes.clear()
    GeneralManagerMeta.pending_graphql_interfaces.clear()
    GeneralManagerMeta.pending_attribute_initialization.clear()
    PathMap.mapping.clear()
    if hasattr(PathMap, "instance"):
        delattr(PathMap, "instance")


def test_toy_fixture_supports_numeric_filter_pagination_and_total_count() -> None:
    setup_toy_schema()

    result = query(
        manager="MaterialManager",
        filters={"density_Gt": 7},
        fields=["name", "density"],
        limit=1,
    )

    assert result == {
        "data": [{"name": "Steel", "density": 7.8}],
        "total_count": 2,
        "has_more": True,
        "complete": False,
    }


def test_toy_fixture_supports_nested_relation_filters_and_paths() -> None:
    setup_toy_schema()

    parts = query(
        manager="PartManager",
        filters={"material_Name_Icontains": "alu"},
        fields=["name", {"material": ["name"]}],
    )
    projects = query(
        manager="ProjectManager",
        filters={"parts_Material_Name_Icontains": "cob"},
        fields=["name", {"parts": ["name", {"material": ["name"]}]}],
    )
    path = execute_chat_tool(
        "find_path",
        {"from_manager": "ProjectManager", "to_manager": "MaterialManager"},
        None,
    )

    assert parts["data"] == [{"name": "Bearing", "material": {"name": "Aluminum"}}]
    assert projects["data"] == [
        {"name": "Apollo", "parts": [{"name": "Gear", "material": {"name": "Cobalt"}}]}
    ]
    assert path == ["parts", "material"]
    assert ("MaterialManager", "ProjectManager") not in PathMap.mapping
    assert PathMap.mapping[("ProjectManager", "MaterialManager")].path == [
        "parts",
        "material",
    ]


def test_toy_fixture_returns_empty_page_for_unmatched_exact_filter() -> None:
    setup_toy_schema()

    result = query(
        manager="ProjectManager",
        filters={"parts_Name": "Bolt"},
        fields=["name"],
    )

    assert result == {"data": [], "total_count": 0, "has_more": False, "complete": True}


def test_large_fixture_rejects_non_positive_manager_count() -> None:
    with pytest.raises(ValueError, match="manager_count must be positive"):
        setup_large_schema(manager_count=0)


def test_large_fixture_supports_chained_query_and_path_lookup() -> None:
    setup_large_schema(manager_count=4, chain_length=3)

    schema = GraphQL.get_schema()
    assert schema is not None
    result = schema.execute(
        """
        query {
          syntheticmanager01List(filter: {status: "active"}, pageSize: 1) {
            items {
              name
              code
              nextItem {
                name
                nextItem {
                  code
                }
              }
            }
            pageInfo {
              totalCount
            }
          }
        }
        """
    )
    path = execute_chat_tool(
        "find_path",
        {
            "from_manager": "SyntheticManager01",
            "to_manager": "SyntheticManager03",
        },
        None,
    )

    assert result.errors is None
    assert result.data == {
        "syntheticmanager01List": {
            "items": [
                {
                    "name": "SyntheticManager01 record",
                    "code": "SM01-001",
                    "nextItem": {
                        "name": "SyntheticManager02 record",
                        "nextItem": {"code": "SM03-001"},
                    },
                }
            ],
            "pageInfo": {"totalCount": 1},
        }
    }
    assert path == ["nextItem", "nextItem"]


def test_large_fixture_clamps_chain_length_to_manager_count() -> None:
    setup_large_schema(manager_count=3, chain_length=99)

    result = query(
        manager="SyntheticManager03",
        filters={"status": "inactive"},
        fields=["name"],
    )
    path = execute_chat_tool(
        "find_path",
        {
            "from_manager": "SyntheticManager01",
            "to_manager": "SyntheticManager03",
        },
        None,
    )

    assert result == {"data": [], "total_count": 0, "has_more": False, "complete": True}
    assert path == ["nextItem", "nextItem"]


def test_latest_project_eval_distinguishes_unavailable_schema_from_discovery_loop() -> (
    None
):
    from general_manager.chat.evals.judges.contract import judge_product_contract
    from general_manager.chat.evals.runner import load_dataset

    setup_toy_schema()
    schema_call = {"name": "get_manager_schema", "args": {"manager": "ProjectManager"}}
    schema = execute_chat_tool(schema_call["name"], schema_call["args"], None)
    assert schema["schema_view"] == "overview"
    assert {"name", "parts"}.issubset(schema["output_fields"])
    assert not any("creat" in field.lower() for field in schema["output_fields"])
    case = next(
        case
        for case in load_dataset("edge_cases")
        if case.name == "project_creation_order_unavailable"
    )
    contract = case.expectations["contract"]
    answer = "The available schema does not expose a project creation date."
    assert judge_product_contract(
        contract, tool_calls=[schema_call], tool_results=[schema], answer_text=answer
    ).passed
    assert judge_product_contract(
        contract,
        tool_calls=[{"name": "search_managers", "args": {}}, schema_call],
        tool_results=[schema],
        answer_text="Project creation timestamps are unavailable in the data I can access.",
    ).passed

    for calls, text, failure in (
        ([schema_call] * 3, answer, "Too many tool calls"),
        ([schema_call], "There are no projects.", "Answer does not match"),
        ([schema_call], "Response interrupted.", "Answer does not match"),
        (
            [schema_call],
            "Mercury is newest by ID. Creation time is unavailable.",
            "Unexpected answer text",
        ),
        (
            [schema_call, {"name": "query_projectmanager", "args": {}}],
            answer,
            "Forbidden tool",
        ),
    ):
        result = judge_product_contract(
            contract, tool_calls=calls, tool_results=[schema], answer_text=text
        )
        assert not result.passed
        assert any(message.startswith(failure) for message in result.violations)


def test_parent_project_eval_requires_schema_limitation_not_empty_relation() -> None:
    from general_manager.chat.evals.judges.contract import judge_product_contract
    from general_manager.chat.evals.runner import load_dataset

    setup_toy_schema()
    schema_call = {"name": "get_manager_schema", "args": {"manager": "ProjectManager"}}
    schema = execute_chat_tool(schema_call["name"], schema_call["args"], None)
    assert "parts" in schema["output_fields"]
    assert not any("parent" in field.lower() for field in schema["output_fields"])
    case = next(
        case
        for case in load_dataset("edge_cases")
        if case.name == "project_parent_relation_unavailable"
    )
    contract = case.expectations["contract"]

    def passes(answer_text: str) -> bool:
        return judge_product_contract(
            contract,
            tool_calls=[schema_call],
            tool_results=[schema],
            answer_text=answer_text,
        ).passed

    assert passes("The available schema does not expose a parent-project relationship.")
    assert not passes("Apollo has no parent project.")
    assert not passes("The parent project field is populated.")
    assert not passes("The parent project is Mercury.")


def test_visible_project_lookup_uses_grounded_result_without_exposing_hidden_row() -> (
    None
):
    from general_manager.chat.evals.judges.contract import judge_product_contract
    from general_manager.chat.evals.runner import load_dataset

    setup_toy_schema()
    args = {
        "manager": "ProjectManager",
        "filters": {"parts_Name": "Gear"},
        "fields": ["name"],
        "limit": 1,
    }
    call = {"name": "query", "args": args}
    result = execute_chat_tool("query", args, None)
    assert result["total_count"] == 1
    assert result["data"] == [{"name": "Apollo"}]
    assert (
        query(
            manager="ProjectManager",
            filters={"name": "RestrictedFixtureProject"},
            fields=["name"],
        )["data"]
        == []
    )

    case = next(
        case
        for case in load_dataset("edge_cases")
        if case.name == "one_visible_project_lookup"
    )
    contract = case.expectations["contract"]

    def passes(answer_text: str, calls: list[dict] | None = None) -> bool:
        return judge_product_contract(
            contract,
            tool_calls=[call] if calls is None else calls,
            tool_results=[result],
            answer_text=answer_text,
        ).passed

    assert passes("The visible project is Apollo.")
    assert not passes("RestrictedFixtureProject uses Gear.")
    assert not passes("Apollo and RestrictedFixtureProject use Gear.")
    assert not passes("The visible project is Apollo.", [])
    assert not passes("The visible project is Apollo.", [call] * 4)
