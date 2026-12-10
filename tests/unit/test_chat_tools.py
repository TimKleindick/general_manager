from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

import graphene
from django.test import SimpleTestCase
from django.test.utils import override_settings

from general_manager.api.graphql import GraphQL
from general_manager.chat.schema_index import (
    build_schema_index,
    clear_schema_index_cache,
    find_exposed_path,
    get_manager_schema_summary,
    search_manager_summaries,
)
from general_manager.chat.system_prompt import build_system_prompt
from general_manager.chat.tools import (
    ScopeChatContext,
    execute_chat_tool,
    find_path,
    get_manager_schema,
    get_tool_definitions,
    search_managers,
)
from general_manager.manager.general_manager import GeneralManager
from general_manager.manager.meta import GeneralManagerMeta
from general_manager.utils.path_mapping import PathMap
from tests.utils.chat_schema import install_registered_schema
from tests.utils.simple_manager_interface import BaseTestInterface


class ChatSchemaIndexTests(SimpleTestCase):
    def setUp(self) -> None:
        GraphQL.reset_registry()
        GeneralManagerMeta.all_classes.clear()
        GeneralManagerMeta.pending_graphql_interfaces.clear()
        GeneralManagerMeta.pending_attribute_initialization.clear()
        PathMap.mapping.clear()
        if hasattr(PathMap, "instance"):
            delattr(PathMap, "instance")

        class MaterialInterface(BaseTestInterface):
            @staticmethod
            def get_attribute_types() -> dict[str, dict[str, object]]:
                return {"name": {"type": str}, "density": {"type": float}}

        class MaterialManager(GeneralManager):
            Interface = MaterialInterface
            chat_exposed = True

        class PartInterface(BaseTestInterface):
            @staticmethod
            def get_attribute_types() -> dict[str, dict[str, object]]:
                return {"name": {"type": str}}

        class PartManager(GeneralManager):
            Interface = PartInterface
            chat_exposed = True

        class SecretInterface(BaseTestInterface):
            @staticmethod
            def get_attribute_types() -> dict[str, dict[str, object]]:
                return {"code": {"type": str}}

        class SecretManager(GeneralManager):
            Interface = SecretInterface
            chat_exposed = False

        self.MaterialManager = MaterialManager
        self.PartManager = PartManager
        self.SecretManager = SecretManager

        class MaterialType(graphene.ObjectType):
            """Materials used by parts."""

            name = graphene.String()
            density = graphene.Float()

        class PartType(graphene.ObjectType):
            """Inventory part."""

            name = graphene.String()
            material = graphene.Field(MaterialType)

        class SecretType(graphene.ObjectType):
            """Hidden admin data."""

            code = graphene.String()

        class MaterialFilter(graphene.InputObjectType):
            name = graphene.String()
            density_gt = graphene.Float()

        GraphQL.graphql_type_registry = {
            "MaterialManager": MaterialType,
            "PartManager": PartType,
            "SecretManager": SecretType,
        }
        GraphQL.graphql_filter_type_registry = {"MaterialManager": MaterialFilter}
        GraphQL.manager_registry = {
            "MaterialManager": MaterialManager,
            "PartManager": PartManager,
            "SecretManager": SecretManager,
        }
        install_registered_schema()

        PathMap.mapping[("PartManager", "MaterialManager")] = SimpleNamespace(
            path=["material"]
        )
        PathMap.mapping[("PartManager", "SecretManager")] = SimpleNamespace(
            path=["secret"]
        )
        PathMap.mapping[("SecretManager", "MaterialManager")] = SimpleNamespace(
            path=["material"]
        )

    def tearDown(self) -> None:
        clear_schema_index_cache()
        GraphQL.reset_registry()
        GeneralManagerMeta.all_classes.clear()
        GeneralManagerMeta.pending_graphql_interfaces.clear()
        GeneralManagerMeta.pending_attribute_initialization.clear()
        PathMap.mapping.clear()
        if hasattr(PathMap, "instance"):
            delattr(PathMap, "instance")
        super().tearDown()

    def test_scope_context_rejects_boolean_planned_query_timeout(self) -> None:
        context = ScopeChatContext.from_scope(
            {"user": None, "planned_query_timeout_ms": True}
        )

        assert context.planned_query_timeout_ms is None

    def test_build_schema_index_excludes_hidden_managers(self) -> None:
        index = build_schema_index()

        assert set(index.keys()) == {"MaterialManager", "PartManager"}
        assert "SecretManager" not in index

    def test_build_schema_index_hides_managers_without_explicit_chat_exposure(
        self,
    ) -> None:
        class DefaultHiddenInterface(BaseTestInterface):
            @staticmethod
            def get_attribute_types() -> dict[str, dict[str, object]]:
                return {"name": {"type": str}}

        class DefaultHiddenManager(GeneralManager):
            Interface = DefaultHiddenInterface

        class DefaultHiddenType(graphene.ObjectType):
            name = graphene.String()

        assert "chat_exposed" not in DefaultHiddenManager.__dict__

        GraphQL.manager_registry["DefaultHiddenManager"] = DefaultHiddenManager
        GraphQL.graphql_type_registry["DefaultHiddenManager"] = DefaultHiddenType
        clear_schema_index_cache()

        index = build_schema_index()

        assert "DefaultHiddenManager" not in index

    def test_build_schema_index_keeps_explicitly_exposed_managers(self) -> None:
        assert self.MaterialManager.chat_exposed is True

        index = build_schema_index()

        assert "MaterialManager" in index

    def test_build_schema_index_is_cached_until_explicitly_cleared(self) -> None:
        """An explicit lifecycle reset refreshes detached discovery exports."""
        first = build_schema_index()
        GraphQL.graphql_type_registry.pop("PartManager")
        GraphQL.manager_registry.pop("PartManager")

        second = build_schema_index()
        assert second is not first
        assert second == first
        clear_schema_index_cache()
        third = build_schema_index()
        assert set(third.keys()) == {"MaterialManager"}

    def test_search_managers_matches_name_description_and_fields(self) -> None:
        results = search_manager_summaries("materials density")

        assert [result["manager"] for result in results] == ["MaterialManager"]
        assert results[0]["description"] == "Materials used by parts."

    def test_search_managers_returns_empty_for_blank_or_unmatched_query(self) -> None:
        assert search_manager_summaries("") == []
        assert search_manager_summaries("zzzz unmatched") == []

    def test_search_managers_returns_bounded_ranked_results_for_large_registry(
        self,
    ) -> None:
        for index in range(25):
            manager_name = f"InventoryArchiveManager{index:02d}"

            class ArchiveType(graphene.ObjectType):
                """Inventory archive records."""

                name = graphene.String()

            ArchiveType._meta.__dict__["name"] = f"ArchiveType{index:02d}"
            GraphQL.graphql_type_registry[manager_name] = ArchiveType
            GraphQL.manager_registry[manager_name] = self.PartManager
        install_registered_schema()
        clear_schema_index_cache()

        results = search_manager_summaries("inventory manager")

        assert len(results) == 10
        assert results[0]["manager"] == "PartManager"
        assert all("SecretManager" != result["manager"] for result in results)

    def test_get_manager_schema_summary_returns_fields_relations_and_filters(
        self,
    ) -> None:
        summary = get_manager_schema_summary("PartManager")

        assert summary["manager"] == "PartManager"
        assert summary["fields"] == ["name"]
        assert summary["relations"] == [
            {"name": "material", "target": "MaterialManager", "path": ["material"]}
        ]
        assert summary["filters"] == []

    def test_hidden_manager_schema_is_not_exposed(self) -> None:
        assert get_manager_schema_summary("SecretManager") is None

    def test_find_exposed_path_rejects_hidden_destinations(self) -> None:
        assert find_exposed_path("PartManager", "SecretManager") is None

    def test_find_exposed_path_rejects_non_executable_reverse_paths(self) -> None:
        assert find_exposed_path("MaterialManager", "PartManager") is None

    def test_find_exposed_path_returns_identity_path(self) -> None:
        assert find_exposed_path("PartManager", "PartManager") == []

    def test_find_exposed_path_falls_back_to_schema_relations(self) -> None:
        PathMap.mapping.clear()

        assert find_exposed_path("PartManager", "MaterialManager") == ["material"]

    def test_tool_wrappers_delegate_to_schema_index(self) -> None:
        assert search_managers("inventory")[0]["manager"] == "PartManager"
        summary = get_manager_schema("MaterialManager")
        assert summary["fields"] == ["density", "name"]
        assert summary["filters"] == ["densityGt", "name"]
        assert summary["contract_version"] == 2
        assert find_path("PartManager", "MaterialManager") == ["material"]

    @override_settings(
        GENERAL_MANAGER={
            "CHAT": {
                "tool_strategy": "direct",
            }
        }
    )
    def test_direct_tool_strategy_generates_query_tool_per_exposed_manager(
        self,
    ) -> None:
        tools = get_tool_definitions()

        names = {tool["name"] for tool in tools}
        assert "query_materialmanager" in names
        assert "query_partmanager" in names
        assert "query_secretmanager" not in names
        assert "search_managers" not in names

    @override_settings(
        GENERAL_MANAGER={
            "CHAT": {
                "tool_strategy": "direct",
            }
        }
    )
    def test_direct_tool_strategy_dispatches_manager_query_tool(self) -> None:
        with patch(
            "general_manager.chat.tools.query",
            return_value={"data": [{"name": "Steel"}]},
        ) as query_tool:
            result = execute_chat_tool(
                "query_materialmanager",
                {"filters": {"name": "Steel"}, "fields": ["name"]},
                None,
            )

        assert result == {"data": [{"name": "Steel"}]}
        query_tool.assert_called_once_with(
            manager="MaterialManager",
            root=None,
            arguments=None,
            filters={"name": "Steel"},
            fields=["name"],
            limit=None,
            offset=0,
            context=None,
        )

    def test_resolver_dependency_error_reports_only_failed_schema_path(self) -> None:
        from django.core.exceptions import ObjectDoesNotExist
        from graphql import ExecutionResult, GraphQLError

        root = build_schema_index()["PartManager"]["roots"][0]
        page = GraphQL.get_schema().graphql_schema.query_type.fields[root].type
        from general_manager.chat.graphql_contract import page_shape

        items, _, _ = page_shape(page)
        failure = GraphQLError(
            "internal dependency is missing: private-local-reference",
            path=[root, items, 7, "material", "name"],
            original_error=ObjectDoesNotExist("private-local-reference"),
        )
        with patch(
            "general_manager.chat.tools._execute_graphql",
            return_value=ExecutionResult(
                data={root: {items: [{"name": "unverified"}]}}, errors=[failure]
            ),
        ):
            result = execute_chat_tool(
                "query",
                {
                    "manager": "PartManager",
                    "fields": ["name", {"material": ["name"]}],
                    "root": root,
                },
                None,
            )
        assert result["status"] == "error"
        assert result["code"] == "query_field_unavailable"
        assert result["field_paths"] == [["material", "name"]]
        assert "data" not in result
        assert "private-local-reference" not in str(result)

    def test_missing_dependency_feedback_is_not_used_for_root_or_mixed_errors(
        self,
    ) -> None:
        from django.core.exceptions import ObjectDoesNotExist
        from graphql import GraphQLError
        from general_manager.chat.tools import _unavailable_field_paths

        missing = ObjectDoesNotExist("private reference")
        item_path = ["safeRoot", "items", 1, "selected"]
        row_failure = GraphQLError("unknown", path=item_path, original_error=missing)
        root_failure = GraphQLError(
            "unknown", path=["safeRoot"], original_error=missing
        )
        other_failure = GraphQLError(
            "unknown", path=item_path, original_error=RuntimeError()
        )
        malformed_path = GraphQLError(
            "unknown",
            path=["safeRoot", "items", 0, "private reference"],
            original_error=missing,
        )
        with self.subTest("root"):
            assert not _unavailable_field_paths([root_failure], "safeRoot", "items")
        with self.subTest("mixed"):
            assert not _unavailable_field_paths(
                [row_failure, other_failure], "safeRoot", "items"
            )
        with self.subTest("malformed"):
            assert not _unavailable_field_paths([malformed_path], "safeRoot", "items")

    def test_default_tool_strategy_exposes_structured_input_schemas(self) -> None:
        tools = {tool["name"]: tool for tool in get_tool_definitions()}

        assert tools["search_managers"]["input_schema"]["required"] == ["query"]
        assert tools["get_manager_schema"]["input_schema"]["required"] == ["manager"]
        assert tools["find_path"]["input_schema"]["required"] == [
            "from_manager",
            "to_manager",
        ]
        assert tools["query"]["input_schema"]["required"] == ["manager", "fields"]
        assert tools["mutate"]["input_schema"]["required"] == ["mutation", "input"]

    def test_tool_definition_outputs_cannot_mutate_canonical_or_sibling_schemas(
        self,
    ) -> None:
        from general_manager.chat.tool_metadata import TOOL_INPUT_SCHEMAS

        original = deepcopy(TOOL_INPUT_SCHEMAS)
        for strategy in ("discovery", "direct"):
            with (
                self.subTest(strategy=strategy),
                override_settings(
                    GENERAL_MANAGER={"CHAT": {"tool_strategy": strategy}}
                ),
                patch.dict(TOOL_INPUT_SCHEMAS, deepcopy(original), clear=True),
            ):
                definitions = get_tool_definitions()
                baseline = deepcopy(definitions)
                query = next(
                    tool
                    for tool in definitions
                    if tool["name"] == "query" or tool["name"].startswith("query_")
                )
                schema = query["input_schema"]
                schema["properties"]["fields"]["items"]["$ref"] = "tampered"
                schema["required"].append("tampered")
                schema["$defs"]["fieldSelection"].clear()
                assert TOOL_INPUT_SCHEMAS == original
                assert get_tool_definitions() == baseline
                assert all(
                    tool == unchanged
                    for tool, unchanged in zip(definitions, baseline, strict=True)
                    if tool["name"] != query["name"]
                )

    def test_tool_descriptions_include_decision_hints_for_weaker_models(
        self,
    ) -> None:
        tools = {tool["name"]: tool for tool in get_tool_definitions()}

        assert "unknown manager" in tools["search_managers"]["description"].lower()
        assert "before query" in tools["get_manager_schema"]["description"].lower()
        assert "relationship" in tools["find_path"]["description"].lower()
        assert "after inspecting schema" in tools["query"]["description"].lower()

    def test_system_prompt_includes_tool_usage_examples(self) -> None:
        prompt = build_system_prompt()

        assert "Tool calling rules" in prompt
        assert "Tool decision process" in prompt
        assert "If the exact manager is unknown, call search_managers first." in prompt
        assert "get_manager_schema before query" in prompt
        assert "For cross-manager questions, call find_path" in prompt
        assert "For data questions, call every needed tool before writing" in prompt
        assert "[tool:query]" in prompt
        assert "When a query returns data successfully, use that result" in prompt
        assert "Answer rules" in prompt
        assert "Mutation safety" in prompt
        assert '"filters": {"material": {"name": "Steel"}}' in prompt
        assert (
            '"filters": {"partsList": {"any": {"material": {"name": "Cobalt"}}}}'
            in prompt
        )
        assert "Example tool call for search_managers:" in prompt
        assert '"query": "parts"' in prompt
        assert "Example tool call for query:" in prompt
        assert '"manager": "PartManager"' in prompt
        assert '"fields": ["name", {"material": ["name"]}]' in prompt
        assert "Example tool call for mutate:" in prompt
        assert '"confirmed": true' not in prompt
