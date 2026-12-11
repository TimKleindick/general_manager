"""Opt-in MyPy support for declarative DatabaseInterface fields."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from mypy.nodes import CallExpr, IndexExpr
from mypy.plugin import FunctionContext, Plugin
from mypy.types import (
    Instance,
    Type,
    TypeVarType,
    UninhabitedType,
    get_proper_type,
)

if TYPE_CHECKING:
    from mypy.checker import TypeChecker


_DATABASE_INTERFACE = "general_manager.interface.interfaces.database.DatabaseInterface"
_DJANGO_FIELD = "django.db.models.fields.Field"


def _interface_field(context: FunctionContext) -> Type:
    result = get_proper_type(context.default_return_type)
    if not isinstance(result, Instance) or not result.type.has_base(_DJANGO_FIELD):
        return context.default_return_type
    if isinstance(context.context, CallExpr) and isinstance(
        context.context.callee, IndexExpr
    ):
        return context.default_return_type

    # CheckerPluginInterface does not expose lexical scope. Supported MyPy
    # versions use TypeChecker here; fail closed if that implementation changes.
    checker = cast("TypeChecker", context.api)
    scope = getattr(checker, "scope", None)
    if scope is None:
        return context.default_return_type
    owner = scope.active_class()
    if owner is None or not owner.has_base(_DATABASE_INTERFACE):
        return context.default_return_type

    # This field object is a schema declaration, not a model-instance value.
    # Keep any generics MyPy could infer; fill only uninferred placeholders.
    fallback = context.api.named_generic_type("builtins.object", [])
    return result.copy_modified(
        args=[
            fallback
            if isinstance(get_proper_type(argument), (UninhabitedType, TypeVarType))
            else argument
            for argument in result.args
        ]
    )


class DatabaseInterfacePlugin(Plugin):
    """Infer Django field declarations without changing manager-side value types."""

    def get_function_hook(
        self, fullname: str
    ) -> Callable[[FunctionContext], Type] | None:
        if fullname.startswith("django.db.models.fields."):
            return _interface_field
        return None


def plugin(version: str) -> type[Plugin]:
    """Entrypoint used by MyPy, never imported during GeneralManager startup."""
    return DatabaseInterfacePlugin
