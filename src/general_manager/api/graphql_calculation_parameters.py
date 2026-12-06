"""Public documentation bound to native generated calculation parameter inputs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from weakref import WeakKeyDictionary

from graphql import (
    GraphQLError,
    GraphQLInputType,
    Undefined,
    ast_from_value,
    coerce_input_value,
    is_input_object_type,
    value_from_ast_untyped,
)

from general_manager.manager.general_manager import GeneralManager
from general_manager.manager.input import CalculationParameter


@dataclass(frozen=True)
class CalculationParameterBinding:
    """Match a GraphQL input field to the declaration that validates it."""

    owner: type[GeneralManager]
    name: str
    parameter: CalculationParameter[type[object]]


_GENERATED: WeakKeyDictionary[type, dict[str, CalculationParameterBinding]] = (
    WeakKeyDictionary()
)


def register_parameter_input(
    input_type: type,
    owner: type[GeneralManager],
    parameters: Mapping[str, CalculationParameter[type[object]]],
) -> None:
    """Keep provenance separately from arbitrary Graphene/schema extensions."""
    bindings = {
        name: CalculationParameterBinding(owner, name, parameter)
        for name, parameter in parameters.items()
        if parameter.has_public_contract
    }
    if bindings:
        _GENERATED[input_type] = bindings


def _parameter_bindings(container: Any) -> Mapping[str, CalculationParameterBinding]:
    if not is_input_object_type(container):
        return {}
    generated = getattr(container, "graphene_type", None)
    if not isinstance(generated, type):
        return {}
    return _GENERATED.get(generated, {})


def calculation_parameter_bindings(
    container: Any,
) -> dict[str, CalculationParameterBinding]:
    """Find explicitly documented native input fields, not guessed aliases."""
    bindings = _parameter_bindings(container)
    return (
        {
            name: binding
            for name, field in container.fields.items()
            if (binding := bindings.get(field.out_name or name)) is not None
        }
        if bindings
        else {}
    )


def _literal(value: object, native_type: GraphQLInputType) -> object:
    """Encode an actual peer of the selected GraphQL scalar, not Python repr."""
    try:
        literal = ast_from_value(value, native_type)
        if literal is None:
            return Undefined
        decoded = value_from_ast_untyped(literal)
        coerced = coerce_input_value(decoded, native_type)
        exact = type(coerced) is type(value) and coerced == value
        exact_numeric = (
            type(coerced) is float
            and type(value) in (Decimal, int)
            and Decimal(coerced) == value
        )
    except (TypeError, ValueError, ArithmeticError, GraphQLError):
        return Undefined
    else:
        return decoded if exact or exact_numeric else Undefined


def public_parameter_contract(
    binding: CalculationParameterBinding, native_type: GraphQLInputType
) -> dict[str, object]:
    """Only explicit public static documentation, never runtime inputs."""
    spec = binding.parameter
    result: dict[str, object] = {}
    if spec.validator_description is not None:
        result["validator"] = spec.validator_description
    for name in ("example", "min_value", "max_value"):
        value = getattr(spec, name)
        if value is not None:
            encoded = _literal(value, native_type)
            if encoded is not Undefined:
                result[name] = encoded
    return result


def public_parameter_contracts(container: Any) -> dict[int, dict[str, object]]:
    """Capture metadata from one executable native input type."""
    return {
        id(container.fields[name]): contract
        for name, binding in calculation_parameter_bindings(container).items()
        if (contract := public_parameter_contract(binding, container.fields[name].type))
    }
