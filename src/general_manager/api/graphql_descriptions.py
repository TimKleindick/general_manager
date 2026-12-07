"""Publish explicit application descriptions on generated GraphQL definitions."""

from collections.abc import Mapping

import graphene


def declared_field_description(owner: type[object], field_name: str) -> str | None:
    """Read an intentionally authored field description without running a resolver."""
    descriptions = getattr(owner, "graphql_field_descriptions", None)
    if not isinstance(descriptions, Mapping):
        return None
    description = descriptions.get(field_name)
    return (
        description.strip()
        if isinstance(description, str) and description.strip()
        else None
    )


def attach_description(field: object, description: str | None) -> None:
    """Attach text without altering the resolver, value type, or default."""
    if not description:
        return
    if isinstance(field, (graphene.Field, graphene.InputField, graphene.Argument)):
        field.description = description
    elif isinstance(field, (graphene.Scalar, graphene.List)):
        field.kwargs["description"] = description


FILTER_OPERATION_DESCRIPTIONS = {
    "exact": "Match the supplied value exactly.",
    "gt": "Match values greater than the supplied value.",
    "gte": "Match values greater than or equal to the supplied value.",
    "lt": "Match values less than the supplied value.",
    "lte": "Match values less than or equal to the supplied value.",
    "in": "Match any one of the supplied values.",
    "contains": "Match text containing the supplied text.",
    "icontains": "Match text containing the supplied text, ignoring case.",
    "startswith": "Match text beginning with the supplied text.",
    "endswith": "Match text ending with the supplied text.",
    "relation": "Match records by the selected fields of this relation.",
}

UNIT_ARGUMENT_DESCRIPTION = "Convert the returned measurement to this compatible unit."
