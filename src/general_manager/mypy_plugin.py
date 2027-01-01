"""Opt-in MyPy support for declarative DatabaseInterface fields."""

from __future__ import annotations

from collections.abc import Callable

from mypy.nodes import CallExpr, IndexExpr, TypeInfo
from mypy.plugin import FunctionContext, Plugin
from mypy.types import (
    Instance,
    Type,
    UninhabitedType,
    get_proper_type,
)


_DATABASE_INTERFACE = "general_manager.interface.interfaces.database.DatabaseInterface"
_DJANGO_FIELD = "django.db.models.fields.Field"


def _interface_field(context: FunctionContext) -> Type:
    result = get_proper_type(context.default_return_type)
    if not isinstance(result, Instance) or not result.type.has_base(_DJANGO_FIELD):
        return context.default_return_type
    # MyPy can still mark Never as ambiguous when an assignment supplies
    # the expected type. Leave all contextually typed calls to MyPy.
    if context.api.type_context[-1] is not None:
        return context.default_return_type
    if isinstance(context.context, CallExpr) and isinstance(
        context.context.callee, IndexExpr
    ):
        return context.default_return_type

    # CheckerPluginInterface does not expose lexical scope. Supported MyPy
    # versions use TypeChecker here; fail closed if that implementation changes.
    scope = getattr(context.api, "scope", None)
    active_class = getattr(scope, "active_class", None)
    if not callable(active_class):
        return context.default_return_type
    owner = active_class()
    if not isinstance(owner, TypeInfo) or not owner.has_base(_DATABASE_INTERFACE):
        return context.default_return_type

    # This field object is a schema declaration, not a model-instance value.
    # Only ambiguous bottom types are inference holes. A concrete Never can
    # come from a type alias or from the expected assignment type.
    fallback = context.api.named_generic_type("builtins.object", [])
    return result.copy_modified(
        args=[
            fallback
            if isinstance(proper := get_proper_type(argument), UninhabitedType)
            and proper.ambiguous
            else argument
            for argument in result.args
        ]
    )


class DatabaseInterfacePlugin(Plugin):
    """Infer Django field declarations without changing manager-side value types."""

    def get_function_hook(
        self, fullname: str
    ) -> Callable[[FunctionContext], Type] | None:
        if not fullname.startswith("django.db.models.fields."):
            return None
        # MyPy uses the first matching hook. django-stubs already handles
        # field constructors, including declarations outside Django models.
        if any(
            entry.partition(":")[0] == "mypy_django_plugin.main"
            for entry in self.options.plugins
        ):
            return None
        symbol = self.lookup_fully_qualified(fullname)
        if (
            symbol
            and isinstance(symbol.node, TypeInfo)
            and symbol.node.has_base(_DJANGO_FIELD)
        ):
            return _interface_field
        return None


def plugin(version: str) -> type[Plugin]:
    """Entrypoint used by MyPy, never imported during GeneralManager startup."""
    return DatabaseInterfacePlugin
