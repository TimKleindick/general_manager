"""Redacted read feedback from exact native calculation-parameter bindings."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from graphql import GraphQLError, coerce_input_value, get_named_type
from graphql.language import ast

from general_manager.api.graphql_calculation_parameters import (
    CalculationParameterBinding,
    calculation_parameter_bindings,
    public_parameter_contract,
)
from general_manager.interface.base_interface import _DocumentedParameterConstraintError


class ChatQueryParameterError(ValueError):
    """Correctable rejection with a payload independent of exception text."""

    def __init__(self, issues: list[dict[str, object]]) -> None:
        self.issues = issues
        super().__init__("Invalid GraphQL query parameter.")

    def tool_result(self) -> dict[str, object]:
        return {
            "status": "error",
            "code": "invalid_query_parameter",
            "issues": self.issues,
        }


@dataclass(frozen=True)
class _SelectedArgument:
    name: str
    native_type: Any
    fields: Mapping[str, CalculationParameterBinding]
    field_path: tuple[str, ...]

    def issue(
        self, rule: str, field: str | None = None
    ) -> tuple[dict[str, object], dict[str, object]]:
        container = get_named_type(self.native_type)
        issue: dict[str, object] = {
            "field_path": list(self.field_path),
            "argument_path": [self.name],
            "type": str(self.native_type),
            "rule": rule,
        }
        if field is None:
            issue["inspect_type"] = container.name
            return issue, {}
        native_field = container.fields[field]
        issue.update(argument_path=[self.name, field], type=str(native_field.type))
        contract = public_parameter_contract(self.fields[field], native_field.type)
        if "example" in contract:
            issue["example"] = contract["example"]
        return issue, contract

    def coercion_issues(self, value: object) -> list[dict[str, object]]:
        """Only native names and paths, never the rejected value/error message."""
        issues: list[dict[str, object]] = []

        def remember(path: list[str | int], _value: Any, _error: GraphQLError) -> None:
            field = (
                path[0]
                if len(path) == 1
                and isinstance(path[0], str)
                and path[0] in self.fields
                else None
            )
            issue, _ = self.issue("input_type", field)
            if issue not in issues:
                issues.append(issue)

        # The normal compiler already rejected this input. Only re-run the
        # input coercion to obtain the exact structured path, with no resolver.
        try:
            coerce_input_value(value, self.native_type, remember)
        except RecursionError:
            pass
        return issues or [self.issue("input_type")[0]]


class QueryParameterFeedback:
    """Track only optional published metadata for arguments selected in this read."""

    def __init__(self) -> None:
        self._selected: dict[str, _SelectedArgument] = {}

    def add(
        self,
        variable_name: str,
        field_path: tuple[str, ...],
        name: str,
        argument: Any,
    ) -> None:
        if (argument.out_name or name) != "parameters":
            return
        fields = calculation_parameter_bindings(get_named_type(argument.type))
        if fields:
            self._selected[variable_name] = _SelectedArgument(
                name, argument.type, fields, field_path
            )

    def coercion_error(
        self, errors: Sequence[GraphQLError], supplied: Mapping[str, object]
    ) -> ChatQueryParameterError | None:
        """Map graphql-core variable-definition nodes without parsing raw text."""
        names = {
            node.variable.name.value
            for error in errors
            for node in error.nodes or ()
            if isinstance(node, ast.VariableDefinitionNode)
        } & self._selected.keys()
        if not names:
            return None
        return ChatQueryParameterError(
            [
                issue
                for name in sorted(names)
                for issue in self._selected[name].coercion_issues(supplied[name])
            ]
        )

    def resolver_error(
        self, errors: Sequence[GraphQLError], supplied: Mapping[str, object]
    ) -> ChatQueryParameterError | None:
        """Do not classify unrelated or mixed resolver failures as bad input."""
        by_field = {
            arg.field_path: (arg, supplied[var]) for var, arg in self._selected.items()
        }
        issues: list[dict[str, object]] = []
        for error in errors:
            original = getattr(error, "original_error", None)
            path = getattr(error, "path", None)
            if (
                not isinstance(original, _DocumentedParameterConstraintError)
                or not path
            ):
                return None
            field_path = tuple(segment for segment in path if isinstance(segment, str))
            candidate = by_field.get(field_path)
            if candidate is None:
                return None
            arg, value = candidate
            native_name = next(
                (
                    name
                    for name, binding in arg.fields.items()
                    if binding.owner is original.owner
                    and binding.name == original.name
                    and binding.parameter is original.parameter
                ),
                None,
            )
            if (
                native_name is None
                or not isinstance(value, Mapping)
                or native_name not in value
            ):
                return None
            issue, contract = arg.issue(original.rule, native_name)
            if original.rule == "validator" and "validator" in contract:
                issue["expected"] = contract["validator"]
            elif original.rule == "bounds" and (
                {"min_value", "max_value"} & contract.keys()
            ):
                issue.update(
                    {
                        key: contract[key]
                        for key in ("min_value", "max_value")
                        if key in contract
                    }
                )
            else:
                return None
            if issue not in issues:
                issues.append(issue)
        return ChatQueryParameterError(issues) if issues else None
