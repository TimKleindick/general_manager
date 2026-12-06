"""Abstract interface layer shared by all GeneralManager implementations."""

from __future__ import annotations
from abc import ABC
from collections.abc import Awaitable, Iterator, Mapping
from dataclasses import dataclass
from functools import wraps
import inspect
from types import MappingProxyType
from decimal import Decimal
from typing import (
    Type,
    TYPE_CHECKING,
    NotRequired,
    TypeVar,
    Iterable,
    ClassVar,
    Callable,
    Literal,
    TypedDict,
    cast,
)
from django.conf import settings
from django.core.signals import setting_changed
from django.db.models import Model
from django.dispatch import receiver

from general_manager.conf import get_setting
from general_manager.as_of import (
    ensure_as_of_read_supported,
    reject_historical_mutation,
)
from general_manager.utils._args_to_kwargs import args_to_kwargs
from general_manager.utils.executable_contract import executable_signature
from general_manager.api.property import GraphQLProperty
from general_manager.interface.unit_contract import FieldUnitContract
from general_manager.interface.capabilities.base import (
    Capability,
    CapabilityName,
    CreateManyCapability,
)
from general_manager.interface.capabilities.configuration import (
    CapabilityConfigEntry,
    InterfaceCapabilityConfig,
    iter_capability_entries,
)
from general_manager.interface.capabilities.factory import CapabilityOverride
from general_manager.interface.infrastructure.startup_hooks import register_startup_hook
from general_manager.interface.infrastructure.system_checks import register_system_check

if TYPE_CHECKING:
    from general_manager.manager.bulk_create import CreateManyBatchResult
    from general_manager.manager.input import CalculationParameter, Input
    from general_manager.manager.general_manager import GeneralManager
    from general_manager.bucket.base_bucket import Bucket
    from general_manager.interface.manifests.capability_models import (
        CapabilitySelection,
    )
    from general_manager.interface.utils.models import GeneralManagerBasisModel
    from general_manager.interface.manifests.capability_builder import (
        ManifestCapabilityBuilder,
    )


GeneralManagerType = TypeVar("GeneralManagerType", bound="GeneralManager")
ResultT = TypeVar("ResultT")
type generalManagerClassName = str
type attributes = dict[str, object]
type interfaceBaseClass = Type[InterfaceBase]
type newlyCreatedInterfaceClass = Type[InterfaceBase]
type relatedClass = Type[Model] | None
type newlyCreatedGeneralManagerClass = Type[GeneralManager]

type classPreCreationMethod = Callable[
    [
        generalManagerClassName,
        attributes,
        interfaceBaseClass,
        type["GeneralManagerBasisModel"] | None,
    ],
    tuple[attributes, interfaceBaseClass, relatedClass],
]

type classPostCreationMethod = Callable[
    [newlyCreatedGeneralManagerClass, newlyCreatedInterfaceClass, relatedClass],
    None,
]

_SINGLE_INPUT_VALUE_CACHE_PREFIX = "interface_single_input_value"
_SINGLE_INPUT_VALUE_CACHE_MISS = object()
_OBSERVABILITY_HOOK_MISSING = object()
_RUN_SCOPED_SCALAR_INPUT_TYPES = (str, int, bool)
_FORMATLESS_IDENTIFICATION_VALUE_TYPES = {str, int, float, bool, type(None)}
_HISTORICAL_MUTATION_GUARD_MARKER = "_general_manager_historical_mutation_guard"
_INTERFACE_BASE_CLASS: type[object]


def _guard_mutation_callable(
    mutation: Callable[..., object],
) -> Callable[..., object]:
    """Wrap an interface mutation with the historical-context guard once."""
    if getattr(mutation, _HISTORICAL_MUTATION_GUARD_MARKER, False):
        return mutation

    if inspect.iscoroutinefunction(mutation):

        @wraps(mutation)
        async def async_guarded(*args: object, **kwargs: object) -> object:
            """Reject historical writes before invoking the async mutation."""
            reject_historical_mutation(args[0] if args else None)
            awaitable = cast(Awaitable[object], mutation(*args, **kwargs))
            return await awaitable

        setattr(async_guarded, _HISTORICAL_MUTATION_GUARD_MARKER, True)
        return async_guarded

    @wraps(mutation)
    def sync_guarded(*args: object, **kwargs: object) -> object:
        """Reject historical writes before invoking the synchronous mutation."""
        reject_historical_mutation(args[0] if args else None)
        return mutation(*args, **kwargs)

    setattr(sync_guarded, _HISTORICAL_MUTATION_GUARD_MARKER, True)
    return sync_guarded


def _guard_declared_mutation(cls: type[object], name: str) -> None:
    """Guard a mutation declared by an interface or inherited from a mixin."""
    descriptor = cls.__dict__.get(name)
    if descriptor is None:
        owner = next(
            (base for base in cls.__mro__[1:] if name in base.__dict__),
            None,
        )
        if owner is None or issubclass(owner, _INTERFACE_BASE_CLASS):
            return
        descriptor = owner.__dict__[name]
    if isinstance(descriptor, classmethod):
        guarded = _guard_mutation_callable(descriptor.__func__)
        setattr(cls, name, classmethod(guarded))
        return
    if isinstance(descriptor, staticmethod):
        guarded = _guard_mutation_callable(descriptor.__func__)
        setattr(cls, name, staticmethod(guarded))
        return
    if callable(descriptor):
        guarded = _guard_mutation_callable(descriptor)
        setattr(cls, name, guarded)


class AttributeTypedDict(TypedDict):
    """Describe metadata captured for each interface attribute."""

    type: type
    graphql_scalar: NotRequired[str]
    is_identifier: NotRequired[bool]
    is_primary_key: NotRequired[bool]
    is_auto_primary_key: NotRequired[bool]
    relation_kind: NotRequired[str]
    filter_lookup: NotRequired[str]
    orm_field_kind: NotRequired[Literal["file", "image"]]
    file_clearable: NotRequired[bool]
    default: object
    is_required: bool
    is_editable: bool
    is_derived: bool


class UnexpectedInputArgumentsError(TypeError):
    """Raised when parseInputFields receives keyword arguments not defined by the interface."""

    def __init__(self, extra_args: Iterable[str]) -> None:
        """
        Initialize the exception with a message listing unexpected input argument names.

        Parameters:
            extra_args (Iterable[str]): Names of the unexpected keyword arguments to include in the error message.
        """
        extras = ", ".join(extra_args)
        super().__init__(f"Unexpected arguments: {extras}.")


class MissingInputArgumentsError(TypeError):
    """Raised when required interface inputs are not supplied."""

    def __init__(self, missing_args: Iterable[str]) -> None:
        """
        Initialize the exception for missing required input arguments.

        Parameters:
            missing_args (Iterable[str]): Names of required input arguments that were not provided; these will be joined into the exception message.
        """
        missing = ", ".join(missing_args)
        super().__init__(f"Missing required arguments: {missing}.")


class CircularInputDependencyError(ValueError):
    """Raised when input fields declare circular dependencies."""

    def __init__(self, unresolved: Iterable[str]) -> None:
        """
        Initialize the CircularInputDependencyError with the names of inputs involved in the cycle.

        Parameters:
            unresolved (Iterable[str]): Iterable of input names that form the detected circular dependency.
        """
        names = ", ".join(unresolved)
        super().__init__(f"Circular dependency detected among inputs: {names}.")


class InvalidInputTypeError(TypeError):
    """Raised when an input value does not match its declared type."""

    def __init__(self, name: str, provided: type, expected: type) -> None:
        """
        Initialize the InvalidInputTypeError with a message describing a type mismatch for a named input.

        Parameters:
            name (str): The name of the input field with the invalid type.
            provided (type): The actual type that was provided.
            expected (type): The type that was expected.
        """
        super().__init__(f"Invalid type for {name}: {provided}, expected: {expected}.")


class InvalidPossibleValuesTypeError(TypeError):
    """Raised when an input's possible_values configuration is not callable or iterable."""

    def __init__(self, name: str) -> None:
        """
        Exception raised when an input's `possible_values` configuration is neither callable nor iterable.

        Parameters:
            name (str): The input field name whose `possible_values` is invalid; included in the exception message.
        """
        super().__init__(f"Invalid type for possible_values of input {name}.")


class InvalidInputValueError(ValueError):
    """Raised when a provided input value is not within the allowed set."""

    def __init__(self, name: str, value: object, allowed: Iterable[object]) -> None:
        """
        Initialize the exception with a message describing an invalid input value for a specific field.

        Parameters:
            name (str): The name of the input field that received the invalid value.
            value (object): The value that was provided and deemed invalid.
            allowed (Iterable[object]): An iterable of permitted values for the field; used to include allowed options in the exception message.
        """
        super().__init__(
            f"Invalid value for {name}: {value}, allowed: {list(allowed)}."
        )


class InvalidInputConstraintError(ValueError):
    """Raised when a provided input value violates a declared constraint."""

    def __init__(self, name: str, detail: str) -> None:
        super().__init__(f"Invalid value for {name}: {detail}.")


_VALIDATE_POSSIBLE_VALUES_CACHE: bool | None = None


@receiver(setting_changed)
def _clear_possible_values_validation_cache(
    *,
    setting: str,
    **_kwargs: object,
) -> None:
    if setting in {
        "DEBUG",
        "GENERAL_MANAGER",
        "GENERAL_MANAGER_VALIDATE_INPUT_VALUES",
        "VALIDATE_INPUT_VALUES",
    }:
        global _VALIDATE_POSSIBLE_VALUES_CACHE
        _VALIDATE_POSSIBLE_VALUES_CACHE = None


def _should_validate_possible_values() -> bool:
    """Return whether ``possible_values`` membership should be enforced."""
    global _VALIDATE_POSSIBLE_VALUES_CACHE
    if _VALIDATE_POSSIBLE_VALUES_CACHE is not None:
        return _VALIDATE_POSSIBLE_VALUES_CACHE

    value = get_setting("VALIDATE_INPUT_VALUES")
    if value is None:
        result = bool(settings.DEBUG)
        _VALIDATE_POSSIBLE_VALUES_CACHE = result
        return result
    if isinstance(value, bool):
        _VALIDATE_POSSIBLE_VALUES_CACHE = value
        return value
    if isinstance(value, str):
        result = value.strip().lower() in {"true", "1", "yes", "on"}
        _VALIDATE_POSSIBLE_VALUES_CACHE = result
        return result
    if isinstance(value, int):
        result = value != 0
        _VALIDATE_POSSIBLE_VALUES_CACHE = result
        return result
    result = bool(settings.DEBUG)
    _VALIDATE_POSSIBLE_VALUES_CACHE = result
    return result


@dataclass(frozen=True, slots=True)
class _InputParsingPlan:
    names: tuple[str, ...]
    name_set: frozenset[str]
    field_by_name: Mapping[str, "Input[type[object]]"]
    alias_to_name: Mapping[str, str]
    required_names: frozenset[str]
    optional_names: frozenset[str]
    dependency_items: tuple[tuple[str, tuple[str, ...]], ...]
    has_dependencies: bool
    field_state: tuple[tuple[str, int, bool, tuple[str, ...]], ...]


class _DocumentedParameterConstraintError(InvalidInputConstraintError):
    """Internal binding to the validated input declaration, not a public payload."""

    def __init__(
        self,
        owner: type[GeneralManager],
        name: str,
        parameter: CalculationParameter[type[object]],
        rule: Literal["bounds", "validator"],
    ) -> None:
        self.owner = owner
        self.name = name
        self.parameter = parameter
        self.rule = rule
        super().__init__(name, f"did not satisfy the configured {rule}")


class InterfaceBase(ABC):
    """Common base API for interfaces backing GeneralManager classes."""

    _parent_class: ClassVar[Type["GeneralManager"]]
    field_unit_contracts: ClassVar[Mapping[str, FieldUnitContract]] = MappingProxyType(
        {}
    )
    _interface_type: ClassVar[str]
    _as_of_behavior: ClassVar[Literal["unsupported", "historical", "transparent"]] = (
        "unsupported"
    )
    input_fields: ClassVar[dict[str, "Input[type[object]]"]]
    _input_parsing_plan: ClassVar[_InputParsingPlan | None] = None
    _input_dependency_order: ClassVar[tuple[str, ...] | None] = None
    lifecycle_capability_name: ClassVar[CapabilityName | None] = None
    _capabilities: ClassVar[frozenset[CapabilityName]] = frozenset()
    _capability_selection: ClassVar["CapabilitySelection | None"] = None
    _capability_handlers: ClassVar[dict[CapabilityName, "Capability"]] = {}
    capability_overrides: ClassVar[dict[CapabilityName, CapabilityOverride]] = {}
    configured_capabilities: ClassVar[tuple[CapabilityConfigEntry, ...]] = tuple()
    _configured_capabilities_applied: ClassVar[bool] = False
    _automatic_capability_builder: ClassVar["ManifestCapabilityBuilder | None"] = None

    def __init_subclass__(cls, **kwargs: object) -> None:
        """
        Initialize capability-related class state for newly created subclasses.

        This method resets per-subclass capability registries and configuration to a clean default, merges configured capability overrides into the class's capability_overrides mapping, and clears the flag that marks configured capabilities as applied. Keyword arguments are forwarded to the superclass implementation.
        """
        super().__init_subclass__(**kwargs)
        for mutation_name in ("create", "create_many", "update", "delete"):
            _guard_declared_mutation(cls, mutation_name)
        cls._input_parsing_plan = None
        cls._input_dependency_order = None
        cls._capabilities = frozenset()
        cls._capability_selection = None
        cls._capability_handlers = {}
        cls.capability_overrides = dict(getattr(cls, "capability_overrides", {}))
        cls.configured_capabilities = tuple(
            getattr(cls, "configured_capabilities", tuple()),
        )
        configured_overrides = cls._build_configured_capability_overrides()
        for name, override in configured_overrides.items():
            cls.capability_overrides.setdefault(name, override)
        cls._configured_capabilities_applied = False

    def __init__(self, *args: object, **kwargs: object) -> None:
        """
        Initialize the interface using the provided identification inputs.

        Positional arguments are mapped to the interface's declared input fields by position; keyword arguments are matched by name. Inputs are validated and normalized according to the interface's input field definitions and the resulting normalized identification is stored on the instance as `self.identification`.

        Parameters:
            *args: Positional identification values corresponding to the interface's input field order.
            **kwargs: Named identification values matching the interface's input field names.
        """
        identification = self.parse_input_fields_to_identification(*args, **kwargs)
        has_collections = any(
            getattr(field, "is_collection", False) is True
            for field in self.input_fields.values()
        )
        if not has_collections:
            from general_manager.manager.general_manager import GeneralManager

            has_collections = any(
                isinstance(value, GeneralManager)
                and getattr(
                    value.__dict__.get("_interface"), "_has_collection_inputs", False
                )
                is True
                for value in identification.values()
            )
        if has_collections:
            self._has_collection_inputs = True
            # Preserve normalized objects before format_identification replaces managers.
            self._resolved_input_values = {
                name: list(value) if isinstance(value, list) else value
                for name, value in identification.items()
            }
        if len(identification) == 1:
            value = next(iter(identification.values()))
            if value.__class__ in _FORMATLESS_IDENTIFICATION_VALUE_TYPES:
                self.identification = identification
                return
        self.identification = self.format_identification(identification)
        if has_collections:
            from copy import deepcopy

            for name, field in self.input_fields.items():
                if getattr(field, "is_collection", False) is True:
                    self.identification[name] = deepcopy(self.identification[name])

    @classmethod
    def set_capability_selection(cls, selection: "CapabilitySelection") -> None:
        """
        Attach a resolved capability selection to the interface and update its active capability names.

        Parameters:
            selection (CapabilitySelection): The resolved capability selection whose `all` set will become the interface's active capability names.
        """
        cls._capability_selection = selection
        cls._capabilities = selection.all

    @classmethod
    def get_capabilities(cls) -> frozenset[CapabilityName]:
        """
        Get the capability names attached to this interface class.

        Returns:
            frozenset[CapabilityName]: A frozenset of capability names registered on the interface class.
        """
        cls._ensure_capabilities_initialized()
        return cls._capabilities

    @classmethod
    def get_capability_handler(cls, name: CapabilityName) -> "Capability | None":
        """
        Retrieve the capability instance associated with the given capability name.

        Parameters:
            name (CapabilityName): The capability identifier to look up.

        Returns:
            Capability | None: The capability handler registered for `name`, or `None` if no handler is bound.
        """
        if (
            cls._capability_selection is not None
            and cls._configured_capabilities_applied
        ):
            return cls._capability_handlers.get(name)
        cls._ensure_capabilities_initialized()
        return cls._capability_handlers.get(name)

    @classmethod
    def iter_capability_configs(cls) -> Iterable[InterfaceCapabilityConfig]:
        """
        Iterate configured capability entries declared on the interface.

        Returns:
            Iterable[InterfaceCapabilityConfig]: An iterable of capability configuration entries registered on the interface.
        """
        return iter_capability_entries(cls.configured_capabilities)

    @classmethod
    def require_capability(
        cls,
        name: CapabilityName,
        *,
        expected_type: type["Capability"] | None = None,
    ) -> "Capability":
        """
        Retrieve the configured capability handler for the interface by name.

        Parameters:
            name (CapabilityName): The capability identifier to look up.
            expected_type (type[Capability] | None): If provided, require the returned handler to be an instance of this type.

        Returns:
            Capability: The capability handler instance corresponding to `name`.

        Raises:
            NotImplementedError: If the interface has no capability configured under `name`.
            TypeError: If `expected_type` is provided and the handler is not an instance of that type.
        """
        handler = cls.get_capability_handler(name)
        if handler is None:
            raise NotImplementedError(
                f"{cls.__name__} does not have the '{name}' capability configured."
            )
        if expected_type is not None and not isinstance(handler, expected_type):
            message = (
                f"Capability '{name}' on {cls.__name__} must be an instance of "
                f"{expected_type.__name__}."
            )
            raise TypeError(message)
        return handler

    def _require_capability(
        self,
        name: CapabilityName,
        *,
        expected_type: type["Capability"] | None = None,
    ) -> "Capability":
        """
        Retrieve the capability handler with the given name from this interface's class, enforcing an expected handler type if provided.

        Parameters:
                name (CapabilityName): The capability name to retrieve.
                expected_type (type[Capability] | None): If provided, the returned handler must be an instance of this type.

        Returns:
                Capability: The capability handler associated with `name`.

        Raises:
                NotImplementedError: If the named capability is not available.
                TypeError: If the found capability is not an instance of `expected_type`.
        """
        return self.__class__.require_capability(
            name,
            expected_type=expected_type,
        )

    @classmethod
    def capability_selection(cls) -> "CapabilitySelection | None":
        """
        Return the resolved capability selection associated with this interface.

        @returns
            `CapabilitySelection` if a selection has been set, `None` otherwise.
        """
        cls._ensure_capabilities_initialized()
        return cls._capability_selection

    @classmethod
    def _lifecycle_capability(cls) -> "Capability | None":
        """
        Retrieve the lifecycle capability handler attached to the interface, if one is configured.

        Returns:
            Capability | None: The `Capability` instance identified by the class's `lifecycle_capability_name`, or `None` if no lifecycle capability is configured.
        """
        name = getattr(cls, "lifecycle_capability_name", None)
        if not name:
            return None
        return cls.get_capability_handler(name)

    @classmethod
    def _ensure_capabilities_initialized(cls) -> None:
        """
        Ensure the interface's capability registry is initialized and configured for this class.

        If no capability selection has been attached, construct or reuse an automatic ManifestCapabilityBuilder to build the class's capabilities. Afterward, instantiate and bind any configured capability overrides so capability handlers, startup hooks, and system checks are registered.
        """
        if cls._capability_selection is None:
            from general_manager.interface.manifests import ManifestCapabilityBuilder

            builder = cls._automatic_capability_builder
            if builder is None:
                builder = ManifestCapabilityBuilder()
                cls._automatic_capability_builder = builder
            builder.build(cls)
        cls._apply_configured_capabilities()

    @classmethod
    def _apply_configured_capabilities(cls) -> None:
        """
        Apply and bind the interface's configured capability handlers exactly once.

        Instantiates each entry returned by iter_capability_configs and binds the resulting capability handlers to the class. This method is idempotent: if configured capabilities have already been applied it does nothing. It also sets the internal flag that marks the configured capabilities as applied.
        """
        if cls._configured_capabilities_applied:
            return
        configs = tuple(cls.iter_capability_configs())
        if not configs:
            cls._configured_capabilities_applied = True
            return
        for config in configs:
            handler = cls._instantiate_configured_capability(config)
            cls._bind_capability_handler(handler)
        cls._configured_capabilities_applied = True

    @classmethod
    def _build_configured_capability_overrides(
        cls,
    ) -> dict[CapabilityName, CapabilityOverride]:
        """
        Builds a mapping of configured capability names to capability handlers or factory callables.

        Instantiates an entry for each configured capability: if the configured entry supplies options, the value is a factory callable (created via _make_capability_factory) that will produce the capability when invoked; otherwise the value is the capability handler class itself. Configured handlers that do not expose a `name` attribute are skipped.

        Returns:
            overrides (dict[CapabilityName, CapabilityOverride]): Mapping from capability name to either a capability handler class or a factory callable that produces a capability instance.
        """
        overrides: dict[CapabilityName, CapabilityOverride] = {}
        for config in iter_capability_entries(cls.configured_capabilities):
            handler_cls = config.handler
            name = getattr(handler_cls, "name", None)
            if name is None:
                continue
            if config.options:
                overrides[name] = cls._make_capability_factory(
                    handler_cls,
                    dict(config.options),
                )
            else:
                overrides[name] = handler_cls
        return overrides

    @staticmethod
    def _make_capability_factory(
        handler_cls: type[Capability],
        options: dict[str, object],
    ) -> CapabilityOverride:
        """
        Create a factory callable that produces instances of a capability handler using the given options.

        Parameters:
            handler_cls (type[Capability]): The Capability subclass to instantiate.
            options: Keyword arguments to supply to the handler constructor.

        Returns:
            CapabilityOverride: A zero-argument callable that, when invoked, returns a new instance of `handler_cls` constructed with `options`.
        """

        def _factory(
            handler_cls: type[Capability] = handler_cls,
            options: dict[str, object] = options,
        ) -> Capability:
            return handler_cls(**dict(options))

        return _factory

    @classmethod
    def _instantiate_configured_capability(
        cls, config: InterfaceCapabilityConfig
    ) -> Capability:
        """
        Instantiate a configured capability and verify it implements the Capability protocol.

        Parameters:
            config (InterfaceCapabilityConfig): Configuration entry whose `instantiate()` method produces a capability handler.

        Returns:
            Capability: The instantiated capability handler.

        Raises:
            TypeError: If the instantiated handler does not implement the expected Capability protocol (missing a `setup` method).
        """
        handler = config.instantiate()
        if not hasattr(handler, "setup"):
            message = (
                "Configured capability "
                f"{handler!r} does not implement the Capability protocol."
            )
            raise TypeError(message)
        return handler

    @classmethod
    def _bind_capability_handler(cls, handler: Capability) -> None:
        """
        Bind a capability handler to the interface class, replacing any existing handler with the same name.

        Binds the provided capability to the interface by tearing down a previously bound handler with the same name (if any), setting up the new handler, adding its name to the class capability set, and registering any startup hooks and system checks exposed by the handler.

        Parameters:
            handler (Capability): Capability instance to bind. Must expose a `name` attribute.

        Raises:
            AttributeError: If `handler` does not have a `name` attribute.
        """
        name = getattr(handler, "name", None)
        if name is None:
            message = (
                f"Capability instance {handler!r} does not expose a name attribute."
            )
            raise AttributeError(message)
        existing = cls._capability_handlers.get(name)
        if existing is handler:
            return
        if existing is not None:
            existing.teardown(cls)
        handler.setup(cls)
        cls._capabilities = frozenset({*cls._capabilities, name})
        cls._register_startup_hooks(handler)
        cls._register_system_checks(handler)

    @classmethod
    def _register_startup_hooks(cls, handler: Capability) -> None:
        """
        Register startup hooks exposed by a capability handler on the interface class.

        If the handler provides a callable `get_startup_hooks(cls)` that returns hooks, that value is used; otherwise a `startup_hooks` attribute is used if present. If the handler provides a callable `get_startup_hook_dependency_resolver(cls)` or a `startup_hook_dependency_resolver` attribute, that resolver is supplied when registering each hook. Non-callable hook entries and empty or None hook collections are ignored.

        Parameters:
            cls: The interface class to receive the startup hooks.
            handler: A capability handler that may expose startup hooks and an optional dependency resolver.
        """
        hooks: Iterable[Callable[[], None]] | None = None
        dependency_resolver = None
        get_resolver = getattr(handler, "get_startup_hook_dependency_resolver", None)
        if callable(get_resolver):
            dependency_resolver = get_resolver(cls)
        elif hasattr(handler, "startup_hook_dependency_resolver"):
            dependency_resolver = handler.startup_hook_dependency_resolver

        get_hooks = getattr(handler, "get_startup_hooks", None)
        if callable(get_hooks):
            hooks = get_hooks(cls)
        elif hasattr(handler, "startup_hooks"):
            hooks = handler.startup_hooks
        if not hooks:
            return
        for hook in hooks:
            if callable(hook):
                register_startup_hook(
                    cls,
                    hook,
                    dependency_resolver=dependency_resolver,
                )

    @classmethod
    def _register_system_checks(cls, handler: Capability) -> None:
        """
        Register any system check callables exposed by a capability handler for the given interface class.

        The handler may expose checks via a callable `get_system_checks(cls)` or a `system_checks` iterable attribute.
        Each callable found is registered with register_system_check for the provided interface class; non-callable entries are ignored.

        Parameters:
            cls (type): The interface class to associate the system checks with.
            handler (Capability): Capability instance that may provide system checks.
        """
        hooks = None
        get_checks = getattr(handler, "get_system_checks", None)
        if callable(get_checks):
            hooks = get_checks(cls)
        elif hasattr(handler, "system_checks"):
            hooks = handler.system_checks
        if not hooks:
            return
        for hook in hooks:
            if callable(hook):
                register_system_check(cls, hook)

    @classmethod
    def _get_input_parsing_plan(cls) -> _InputParsingPlan:
        plan = cls._input_parsing_plan
        if plan is not None:
            if cls._input_parsing_plan_is_fresh(plan):
                return plan
            cls._input_dependency_order = None

        names = tuple(cls.input_fields.keys())
        field_items = tuple(cls.input_fields.items())
        name_set = frozenset(names)
        field_by_name = MappingProxyType(dict(field_items))
        alias_to_name = MappingProxyType({f"{name}_id": name for name in names})
        required_names = frozenset(
            name for name, input_field in field_items if input_field.required
        )
        optional_names = name_set - required_names
        dependency_items = tuple(
            (name, tuple(input_field.depends_on)) for name, input_field in field_items
        )
        field_state = tuple(
            (name, id(input_field), input_field.required, tuple(input_field.depends_on))
            for name, input_field in field_items
        )

        plan = _InputParsingPlan(
            names=names,
            name_set=name_set,
            field_by_name=field_by_name,
            alias_to_name=alias_to_name,
            required_names=required_names,
            optional_names=optional_names,
            dependency_items=dependency_items,
            has_dependencies=any(depends_on for _name, depends_on in dependency_items),
            field_state=field_state,
        )
        cls._input_parsing_plan = plan
        return plan

    @classmethod
    def _input_parsing_plan_is_fresh(cls, plan: _InputParsingPlan) -> bool:
        if len(plan.field_state) == 1:
            if len(cls.input_fields) != 1:
                return False
            name, input_id, required, depends_on = plan.field_state[0]
            input_field = cls.input_fields.get(name)
            if input_field is None:
                return False
            return (
                id(input_field) == input_id
                and input_field.required == required
                and tuple(input_field.depends_on) == depends_on
            )
        if len(cls.input_fields) != len(plan.field_state):
            return False
        if tuple(cls.input_fields) != plan.names:
            return False
        for name, input_id, required, depends_on in plan.field_state:
            input_field = cls.input_fields.get(name)
            if input_field is None:
                return False
            if id(input_field) != input_id:
                return False
            if input_field.required != required:
                return False
            if tuple(input_field.depends_on) != depends_on:
                return False
        return True

    @classmethod
    def _get_input_dependency_order(
        cls,
        plan: _InputParsingPlan,
    ) -> tuple[tuple[str, ...], frozenset[str]]:
        ordered_names = cls._input_dependency_order
        if ordered_names is not None:
            return ordered_names, frozenset()

        ordered: list[str] = []
        processed: set[str] = set()
        while len(processed) < len(plan.names):
            progress_made = False
            for name, depends_on in plan.dependency_items:
                if name in processed:
                    continue
                if all(dependency in processed for dependency in depends_on):
                    ordered.append(name)
                    processed.add(name)
                    progress_made = True
            if not progress_made:
                break

        ordered_names = tuple(ordered)
        unresolved = frozenset(plan.name_set - processed)
        if not unresolved:
            cls._input_dependency_order = ordered_names
        return ordered_names, unresolved

    @classmethod
    def _single_input_run_cache_key(
        cls,
        name: str,
        input_field: "Input[type[object]]",
        value: object,
    ) -> tuple[object, ...] | None:
        from general_manager.manager.input import Input as ManagerInput

        if type(input_field) is not ManagerInput:
            return None
        if input_field.type not in _RUN_SCOPED_SCALAR_INPUT_TYPES:
            return None
        if type(value) is not input_field.type:
            return None
        if input_field.is_manager:
            return None
        if (
            input_field.possible_values is not None
            or input_field.min_value is not None
            or input_field.max_value is not None
            or input_field.validator is not None
            or input_field.normalizer is not None
        ):
            return None
        try:
            hash(value)
        except TypeError:
            return None
        return (_SINGLE_INPUT_VALUE_CACHE_PREFIX, cls, name, id(input_field), value)

    def parse_input_fields_to_identification(
        self,
        *args: object,
        **kwargs: object,
    ) -> dict[str, object]:
        """
        Convert positional and keyword inputs into a validated identification mapping for the interface's input fields.

        Positional values are assigned in `input_fields` declaration order before
        keyword validation. A keyword named `<field>_id` is accepted when
        `<field>` is a declared input; if both are supplied, the `_id` alias
        overwrites the canonical value. Positional overflow,
        duplicate positional-plus-keyword values, and unknown aliases surface as
        `UnexpectedInputArgumentsError` through the argument-normalization path.

        Parameters:
            *args: Positional arguments matched, in order, to the interface's defined input fields.
            **kwargs: Keyword arguments supplying input values by name.

        Returns:
            dict[str, object]: Mapping of input field names to their validated values.

        Raises:
            UnexpectedInputArgumentsError: If extra keyword arguments are provided that do not match any input field (after allowing keys suffixed with "_id").
            MissingInputArgumentsError: If one or more required input fields are not provided.
            CircularInputDependencyError: If input fields declare dependencies that form a cycle and cannot be resolved.
            InvalidInputTypeError: If a provided value does not match the declared type for an input.
            InvalidInputConstraintError: If bounds validation or the configured
                validator rejects a value.
            InvalidPossibleValuesTypeError: If an input's `possible_values` configuration is neither callable nor iterable.
            InvalidInputValueError: If a provided value is not in the allowed set defined by an input's `possible_values`.
        """
        resolved_identification: dict[str, object] = {}
        plan = type(self)._get_input_parsing_plan()
        if (
            len(plan.names) == 1
            and plan.required_names == plan.name_set
            and plan.dependency_items[0][1] == ()
        ):
            name = plan.names[0]
            raw_value: object = None
            has_single_value = False
            if len(args) == 1 and not kwargs:
                raw_value = args[0]
                has_single_value = True
            elif not args and len(kwargs) == 1 and name in kwargs:
                raw_value = kwargs[name]
                has_single_value = True
            if has_single_value:
                input_field = plan.field_by_name[name]
                cache_key = type(self)._single_input_run_cache_key(
                    name,
                    input_field,
                    raw_value,
                )
                context = None
                if cache_key is not None:
                    from general_manager.cache.run_context import (
                        current_calculation_run_context,
                    )

                    context = current_calculation_run_context()
                    if context is not None:
                        cached_value = context.get(
                            cache_key,
                            _SINGLE_INPUT_VALUE_CACHE_MISS,
                        )
                        if cached_value is not _SINGLE_INPUT_VALUE_CACHE_MISS:
                            return {name: cached_value}
                cache_context = type(self)._input_possible_values_cache_context(name)
                value = input_field.cast(
                    raw_value,
                    resolved_identification,
                    cache_context=cache_context,
                )
                self._process_input_field(
                    name,
                    input_field,
                    value,
                    resolved_identification,
                    cache_context=cache_context,
                )
                if context is not None and cache_key is not None:
                    context.set(cache_key, value)
                return {name: value}

        if not args:
            kwarg_names = kwargs.keys()
            if kwarg_names <= plan.name_set and plan.required_names <= kwarg_names:
                if plan.has_dependencies:
                    ordered_names, unresolved = type(self)._get_input_dependency_order(
                        plan
                    )
                else:
                    ordered_names = plan.names
                    unresolved = frozenset()
                for name in ordered_names:
                    input_field = plan.field_by_name[name]
                    cache_context = type(self)._input_possible_values_cache_context(
                        name
                    )
                    value = input_field.cast(
                        kwargs.get(name),
                        resolved_identification,
                        cache_context=cache_context,
                    )
                    self._process_input_field(
                        name,
                        input_field,
                        value,
                        resolved_identification,
                        cache_context=cache_context,
                    )
                    resolved_identification[name] = value
                if unresolved:
                    raise CircularInputDependencyError(unresolved)
                return {name: resolved_identification[name] for name in plan.names}

        kwargs = args_to_kwargs(args, plan.names, kwargs)

        extra_args = set(kwargs) - plan.name_set
        if extra_args:
            handled: set[str] = set()
            for extra_arg in list(extra_args):
                alias = plan.alias_to_name.get(extra_arg)
                if alias is not None:
                    kwargs[alias] = kwargs.pop(extra_arg)
                    handled.add(extra_arg)
            remaining = (extra_args - handled) | (set(kwargs) - plan.name_set)
            if remaining:
                raise UnexpectedInputArgumentsError(remaining)

        for name in plan.optional_names:
            if name not in kwargs:
                kwargs[name] = None

        missing_args = plan.required_names - set(kwargs)
        if missing_args:
            raise MissingInputArgumentsError(missing_args)

        ordered_names, unresolved = type(self)._get_input_dependency_order(plan)
        for name in ordered_names:
            input_field = plan.field_by_name[name]
            cache_context = type(self)._input_possible_values_cache_context(name)
            value = input_field.cast(
                kwargs.get(name),
                resolved_identification,
                cache_context=cache_context,
            )
            self._process_input_field(
                name,
                input_field,
                value,
                resolved_identification,
                cache_context=cache_context,
            )
            resolved_identification[name] = value
        if unresolved:
            raise CircularInputDependencyError(unresolved)
        identification = {name: resolved_identification[name] for name in plan.names}
        return identification

    @classmethod
    def _input_possible_values_cache_context(
        cls,
        input_name: str,
    ) -> tuple[type[object], str] | None:
        parent_class = getattr(cls, "_parent_class", None)
        if parent_class is None:
            return None
        return (parent_class, input_name)

    @staticmethod
    def format_identification(identification: dict[str, object]) -> dict[str, object]:
        """
        Normalise identification data by replacing manager instances with their IDs.

        Parameters:
            identification: Raw identification mapping possibly containing manager instances.

        Returns:
            dict[str, object]: Identification mapping with nested managers replaced by their identifications.
        """
        from general_manager.manager.general_manager import GeneralManager

        for key, value in identification.items():
            if isinstance(value, GeneralManager):
                identification[key] = value.identification
            elif isinstance(value, (list, tuple)):
                normalized_values: list[object] = []
                for v in value:
                    if isinstance(v, GeneralManager):
                        normalized_values.append(v.identification)
                    elif isinstance(v, dict):
                        normalized_values.append(InterfaceBase.format_identification(v))
                    else:
                        normalized_values.append(v)
                identification[key] = normalized_values
            elif isinstance(value, dict):
                identification[key] = InterfaceBase.format_identification(value)
        return identification

    def _process_input(
        self, name: str, value: object, identification: dict[str, object]
    ) -> None:
        """
        Validate a single input value against its declared Input definition.

        Checks that the provided value matches the declared Python type and
        declared constraints. ``possible_values`` membership is enforced only
        when the ``VALIDATE_INPUT_VALUES`` setting is truthy; when that setting
        is unset, enforcement follows ``settings.DEBUG``. Possible values may
        be an iterable or a callable that receives dependent input values.

        Parameters:
            name: The input field name being validated.
            value: The value to validate.
            identification: Partially resolved identification mapping used to supply dependent input values when evaluating `possible_values`.

        Raises:
            InvalidInputTypeError: If `value` is not an instance of the input's declared `type`.
            InvalidInputConstraintError: If bounds validation or the configured
                validator rejects `value`.
            InvalidPossibleValuesTypeError: If `possible_values` is neither callable nor iterable.
            InvalidInputValueError: If possible-value validation is enabled and `value` is not contained in the evaluated `possible_values`.
        """
        input_field = self.input_fields[name]
        cache_context = type(self)._input_possible_values_cache_context(name)
        self._process_input_field(
            name,
            input_field,
            value,
            identification,
            cache_context=cache_context,
        )

    def _process_input_field(
        self,
        name: str,
        input_field: "Input[type[object]]",
        value: object,
        identification: dict[str, object],
        *,
        cache_context: tuple[type[object], str] | None,
    ) -> None:
        """Validate a value against an already-resolved input field."""
        if value is None:
            if input_field.required:
                raise InvalidInputTypeError(name, type(value), input_field.type)
            return
        if getattr(input_field, "is_collection", False) is True:
            input_field.validate_collection_type(value, name)
        elif not isinstance(value, input_field.type):
            raise InvalidInputTypeError(name, type(value), input_field.type)
        if (
            input_field.min_value is not None or input_field.max_value is not None
        ) and not input_field.validate_bounds(value):
            self._raise_documented_parameter_error(name, input_field, "bounds")
            raise InvalidInputConstraintError(
                name,
                f"{value} is outside the allowed range"
                f" [{input_field.min_value}, {input_field.max_value}]",
            )
        if input_field.validator is not None and not input_field.validate_with_callable(
            value,
            identification,
        ):
            self._raise_documented_parameter_error(name, input_field, "validator")
            raise InvalidInputConstraintError(
                name,
                f"{value} did not satisfy the configured validator",
            )

        if input_field.possible_values is None:
            return
        if not _should_validate_possible_values():
            return

        allowed_values = input_field.resolve_possible_values(
            identification,
            cache_context=cache_context,
        )
        if allowed_values is None:
            return
        contains = getattr(allowed_values, "contains", None)
        if callable(contains):
            if not contains(value):
                raise InvalidInputValueError(name, value, [])
            return
        if not isinstance(allowed_values, Iterable):
            raise InvalidPossibleValuesTypeError(name)

        if value not in allowed_values:
            raise InvalidInputValueError(name, value, allowed_values)

    def _raise_documented_parameter_error(
        self,
        name: str,
        input_field: Input[type[object]],
        rule: Literal["bounds", "validator"],
    ) -> None:
        from general_manager.manager.input import CalculationParameter

        if (
            isinstance(input_field, CalculationParameter)
            and input_field.has_public_contract
            and getattr(type(self), "parameter_fields", {}).get(name) is input_field
        ):
            raise _DocumentedParameterConstraintError(
                type(self)._parent_class, name, input_field, rule
            )

    @classmethod
    def create(cls, *args: object, **kwargs: object) -> dict[str, object]:
        """
        Create a new managed record in the underlying data store using the interface's inputs.

        This base method is intentionally typed to the capability-level mutation
        result, currently a dictionary such as `{"id": pk}`. Capability handlers
        used with `InterfaceBase.create()` should return that mapping shape;
        higher manager layers may convert it to a manager instance.

        Parameters:
            *args: Positional input values corresponding to the interface's defined input fields.
            **kwargs: Input values provided by name; unexpected extra keywords will be rejected.

        Returns:
            The capability-level create result mapping.
        """
        reject_historical_mutation()

        def _invoke() -> dict[str, object]:
            """
            Invoke the configured "create" capability handler for this interface and return its result.

            Returns:
                dict[str, object]: The payload returned by the create handler.

            Raises:
                NotImplementedError: If no create capability is available or the handler does not implement `create`.
            """
            handler = cls.require_capability("create")
            if hasattr(handler, "create"):
                create_handler = cast(Callable[..., dict[str, object]], handler.create)
                return create_handler(cls, *args, **kwargs)
            raise NotImplementedError(f"{cls.__name__} does not support create.")

        return cls._observe_create(args, kwargs, _invoke)

    @classmethod
    def _observe_create(
        cls,
        args: tuple[object, ...],
        kwargs: dict[str, object],
        invoke: Callable[[], dict[str, object]],
    ) -> dict[str, object]:
        """Share the public create observation envelope with ORM manager writes."""
        return cls._execute_with_observability(
            target=cls,
            operation="create",
            payload={"args": args, "kwargs": kwargs},
            func=invoke,
            observer=cls.get_capability_handler("observability"),
        )

    @classmethod
    def create_many(
        cls,
        records: Iterable[Mapping[str, object]],
        *,
        manager_class: type[GeneralManager] | None = None,
        creator_id: int | None = None,
        history_comment: str | None = None,
        ignore_permission: bool = False,
        batch_size: int = 1000,
    ) -> Iterator[CreateManyBatchResult]:
        """Dispatch to an optional backend-owned batch capability.

        Without a callable handler this raises CreateManyUnsupportedError before
        touching records. The handler owns lazy iteration, atomicity, permission,
        identity, lifecycle and observability guarantees; see CreateManyCapability.
        A direct interface call uses its owning manager unless explicitly supplied.
        """
        from general_manager.manager.bulk_create import (
            CreateManyInvalidBatchSizeError,
            CreateManyUnsupportedError,
        )

        reject_historical_mutation()
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size <= 0
        ):
            raise CreateManyInvalidBatchSizeError
        handler = cls.get_capability_handler("create_many")
        if not callable(getattr(handler, "create_many", None)):
            raise CreateManyUnsupportedError.missing_capability(cls.__name__)
        owner = manager_class if manager_class is not None else cls._parent_class
        return cast(CreateManyCapability, handler).create_many(
            cls,
            records,
            manager_class=owner,
            creator_id=creator_id,
            history_comment=history_comment,
            ignore_permission=ignore_permission,
            batch_size=batch_size,
        )

    def update(self, *args: object, **kwargs: object) -> object:
        """
        Update the underlying managed record.

        Positional and keyword arguments are forwarded unchanged to the
        configured update capability together with this interface instance. This
        base method does not combine payload values with `identification` and
        does not reject unexpected keywords itself; validation belongs to the
        update capability.

        Returns:
            The updated record or a manager-specific result.

        Raises:
            NotImplementedError: If this interface does not provide an update capability.
        """
        reject_historical_mutation(self)
        observer = self.get_capability_handler("observability")

        def _invoke() -> object:
            """
            Invoke the update capability handler to perform an update operation.

            Returns:
                The result returned by the capability's `update` handler.

            Raises:
                NotImplementedError: If the interface does not provide an `update` capability.
            """
            handler = self._require_capability("update")
            if hasattr(handler, "update"):
                update_handler = cast(Callable[..., object], handler.update)
                return update_handler(self, *args, **kwargs)
            raise NotImplementedError(
                f"{self.__class__.__name__} does not support update."
            )

        return self._execute_with_observability(
            target=self,
            operation="update",
            payload={"args": args, "kwargs": kwargs},
            func=_invoke,
            observer=observer,
        )

    def delete(self, *args: object, **kwargs: object) -> object:
        """
        Delete the underlying record managed by this interface.

        Delegates the deletion to the interface's configured delete capability and executes the operation with observability hooks.
        Positional and keyword arguments are forwarded unchanged together with
        this interface instance. This base method does not combine payload values
        with `identification` and does not reject unexpected keywords itself;
        validation belongs to the delete capability.

        Returns:
            The result of the delete operation as returned by the delete capability.

        Raises:
            NotImplementedError: If the interface does not provide a delete capability.
        """
        reject_historical_mutation(self)
        observer = self.get_capability_handler("observability")

        def _invoke() -> object:
            """
            Invoke the bound delete capability to remove the managed record.

            Returns:
                The result returned by the capability's `delete` handler.

            Raises:
                NotImplementedError: If the interface has no `delete` handler implemented.
            """
            handler = self._require_capability("delete")
            if hasattr(handler, "delete"):
                delete_handler = cast(Callable[..., object], handler.delete)
                return delete_handler(self, *args, **kwargs)
            raise NotImplementedError(
                f"{self.__class__.__name__} does not support delete."
            )

        return self._execute_with_observability(
            target=self,
            operation="delete",
            payload={"args": args, "kwargs": kwargs},
            func=_invoke,
            observer=observer,
        )

    def get_data(self) -> object:
        """
        Get the materialized data for this manager.

        Returns:
            The materialized data for this manager (implementation-defined).

        Raises:
            NotImplementedError: if reading is not supported for this manager.
        """
        observer = self.get_capability_handler("observability")

        def _invoke() -> object:
            """
            Invoke the configured read capability to retrieve this manager's materialized data.

            Returns:
                The materialized data returned by the read capability.

            Raises:
                NotImplementedError: If this interface does not support read (no `get_data` on the read capability).
            """
            handler = self._require_capability("read")
            if hasattr(handler, "get_data"):
                read_handler = cast(Callable[..., object], handler.get_data)
                return read_handler(self)
            raise NotImplementedError(
                f"{self.__class__.__name__} does not support read."
            )

        return self._execute_with_observability(
            target=self,
            operation="read",
            payload={"identification": getattr(self, "identification", None)},
            func=_invoke,
            observer=observer,
        )

    @classmethod
    def get_attribute_types(cls) -> dict[str, AttributeTypedDict]:
        """
        Retrieve metadata describing each attribute exposed by the manager.

        This method delegates entirely to the read capability. It does not build
        fallback metadata from `input_fields`.

        Returns:
            dict[str, AttributeTypedDict]: Mapping from attribute name to its metadata (keys include `type`, `default`, `is_required`, `is_editable`, and `is_derived`).

        Raises:
            NotImplementedError: If the manager does not provide a read capability implementing `get_attribute_types`.
        """
        handler = cls.get_capability_handler("read")
        if handler is not None and hasattr(handler, "get_attribute_types"):
            get_attribute_types = cast(
                Callable[..., dict[str, AttributeTypedDict]],
                handler.get_attribute_types,
            )
            return get_attribute_types(cls)
        raise NotImplementedError(
            f"{cls.__name__} must provide a read capability implementing get_attribute_types."
        )

    @classmethod
    def get_field_unit_contracts(cls) -> dict[str, dict[str, object]]:
        """Return explicit numeric/unit bindings through the shared read abstraction.

        Empty is the compatibility default. No field-name or backend inference.
        GraphQL construction maps these declared Python names to its actual names.
        """
        if not cls.field_unit_contracts:
            return {}
        attributes = cls.get_attribute_types()
        result: dict[str, dict[str, object]] = {}
        for name, declaration in cls.field_unit_contracts.items():
            if (
                name not in attributes
                or attributes[name]["type"] not in (int, float, Decimal)
                or not isinstance(declaration, FieldUnitContract)
            ):
                message = "unit declarations require an existing numeric attribute"
                raise ValueError(message)
            value = declaration.as_mapping()
            if value["kind"] == "quantity":
                unit_field = value["unit_field"]
                if (
                    unit_field not in attributes
                    or attributes[unit_field]["type"] is not str
                ):
                    message = "quantity units require an existing string unit attribute"
                    raise ValueError(message)
            result[name] = value
        return result

    @classmethod
    def get_unit_identity_contract(cls) -> dict[str, str] | None:
        """Prove the shared single-ID constructor; composite identities unsupported."""
        inputs = getattr(cls, "input_fields", {})
        if (
            set(inputs) != {"id"}
            or inputs["id"].type not in (int, str)
            or inputs["id"].required is not True
        ):
            return None
        return {
            "source": "interface_input",
            "input_name": "id",
            "input_type": inputs["id"].type.__name__,
        }

    @classmethod
    def get_attributes(cls) -> dict[str, object]:
        """
        Retrieve attribute values exposed by the interface.

        This method delegates entirely to the read capability. It does not build
        fallback values from `input_fields`.

        Returns:
            dict[str, object]: Mapping of attribute names to their current values.

        Raises:
            NotImplementedError: If the interface does not provide a read capability implementing `get_attributes`.
        """
        handler = cls.get_capability_handler("read")
        if handler is not None and hasattr(handler, "get_attributes"):
            get_attributes = cast(
                Callable[..., dict[str, object]],
                handler.get_attributes,
            )
            return get_attributes(cls)
        raise NotImplementedError(
            f"{cls.__name__} must provide a read capability implementing get_attributes."
        )

    @classmethod
    def get_graph_ql_properties(cls) -> dict[str, GraphQLProperty]:
        """
        Collect GraphQLProperty descriptors declared on the interface's parent manager class.

        Returns:
            dict[str, GraphQLProperty]: Mapping from attribute name to the corresponding GraphQLProperty instance found on the parent manager class. Returns an empty dict if no parent class is set or none of its attributes are GraphQLProperty instances.
        """
        if not hasattr(cls, "_parent_class"):
            return {}
        return {
            name: prop
            for name, prop in vars(cls._parent_class).items()
            if isinstance(prop, GraphQLProperty)
        }

    @classmethod
    def filter(cls, **kwargs: object) -> "Bucket[GeneralManager]":
        """
        Filter records through the query capability and return its Bucket of matches.

        Parameters:
            **kwargs: Lookup expressions mapping field lookups (e.g., "name__icontains") to values.

        Returns:
            Bucket[GeneralManager]: Bucket returned by the query capability, containing records that match the lookup expressions.

        Raises:
            NotImplementedError: If the interface's query capability does not implement filtering.
        """
        ensure_as_of_read_supported(cls)
        handler = cls.require_capability("query")
        if hasattr(handler, "filter"):
            filter_handler = cast(
                Callable[..., "Bucket[GeneralManager]"],
                handler.filter,
            )
            return filter_handler(cls, **kwargs)
        raise NotImplementedError

    @classmethod
    def exclude(cls, **kwargs: object) -> "Bucket[GeneralManager]":
        """
        Exclude records through the query capability and return its Bucket of matches.

        Parameters:
            **kwargs: Lookup expressions accepted by the query capability (e.g., field=value, field__lookup=value).

        Returns:
            Bucket[GeneralManager]: Bucket returned by the query capability, containing records that do not match the provided lookup expressions.

        Raises:
            NotImplementedError: If the interface's query capability does not implement an `exclude` operation.
        """
        ensure_as_of_read_supported(cls)
        handler = cls.require_capability("query")
        if hasattr(handler, "exclude"):
            exclude_handler = cast(
                Callable[..., "Bucket[GeneralManager]"],
                handler.exclude,
            )
            return exclude_handler(cls, **kwargs)
        raise NotImplementedError

    @classmethod
    def all(cls) -> "Bucket[GeneralManager]":
        """
        Retrieve all records through the query capability and return its Bucket.

        Returns:
            Bucket[GeneralManager]: Bucket returned by the query capability, containing every record accessible via this interface.

        Raises:
            NotImplementedError: If the configured query capability does not implement `all`.
        """
        ensure_as_of_read_supported(cls)
        handler = cls.require_capability("query")
        if hasattr(handler, "all"):
            all_handler = cast(Callable[..., "Bucket[GeneralManager]"], handler.all)
            return all_handler(cls)
        raise NotImplementedError

    @staticmethod
    def _execute_with_observability(
        *,
        target: object,
        operation: str,
        payload: dict[str, object],
        func: Callable[[], ResultT],
        observer: "Capability | None",
    ) -> ResultT:
        """
        Execute a callable while invoking optional observer lifecycle hooks before, after, and on error.

        Parameters:
            target (object): The subject of the operation (passed to observer hooks).
            operation (str): A short name of the operation (passed to observer hooks).
            payload: Contextual data about the operation (passed to observer hooks).
            func: The callable to execute.
            observer (Capability | None): Optional capability providing `before_operation`, `after_operation`, and/or `on_error` hooks.

        Returns:
            ResultT: The value returned by `func`.

        Notes:
            If `observer.before_operation(...)` raises, `func` is not called. If
            `func` raises, the exception is propagated after calling
            `observer.on_error(...)` if available; an `on_error` exception
            replaces the original. If `observer.after_operation(...)` raises
            after a successful `func`, that exception is propagated instead of
            the result.
        """
        if observer is not None:
            before_operation = getattr(
                observer,
                "before_operation",
                _OBSERVABILITY_HOOK_MISSING,
            )
        else:
            before_operation = _OBSERVABILITY_HOOK_MISSING
        if before_operation is not _OBSERVABILITY_HOOK_MISSING:
            cast(Callable[..., None], before_operation)(
                operation=operation,
                target=target,
                payload=payload,
            )
        try:
            result = func()
        except Exception as error:
            if observer is not None:
                on_error = getattr(
                    observer,
                    "on_error",
                    _OBSERVABILITY_HOOK_MISSING,
                )
            else:
                on_error = _OBSERVABILITY_HOOK_MISSING
            if on_error is not _OBSERVABILITY_HOOK_MISSING:
                cast(Callable[..., None], on_error)(
                    operation=operation,
                    target=target,
                    payload=payload,
                    error=error,
                )
            raise
        if observer is not None:
            after_operation = getattr(
                observer,
                "after_operation",
                _OBSERVABILITY_HOOK_MISSING,
            )
        else:
            after_operation = _OBSERVABILITY_HOOK_MISSING
        if after_operation is not _OBSERVABILITY_HOOK_MISSING:
            cast(Callable[..., None], after_operation)(
                operation=operation,
                target=target,
                payload=payload,
                result=result,
            )
        return result

    @staticmethod
    def _invoke_lifecycle_callable(
        lifecycle_callable: Callable[..., ResultT],
        **kwargs: object,
    ) -> ResultT:
        """
        Invoke a lifecycle callable using only the keyword arguments that match its signature.

        Parameters:
            lifecycle_callable: The callable to invoke.
            **kwargs: Candidate keyword arguments; only those with names present in the callable's parameter list will be passed.

        Returns:
            ResultT: The value returned by calling `lifecycle_callable` with the filtered arguments.
        """
        signature = inspect.signature(lifecycle_callable)
        allowed = {
            name: kwargs[name] for name in signature.parameters.keys() if name in kwargs
        }
        return lifecycle_callable(**allowed)

    @staticmethod
    def _default_base_model_class() -> type["GeneralManagerBasisModel"]:
        """
        Return the default base model class used by GeneralManager implementations.

        Returns:
            GeneralManagerBasisModel: The concrete model class used as the default base for managers.
        """
        from general_manager.interface.utils.models import GeneralManagerBasisModel

        return GeneralManagerBasisModel

    @classmethod
    def handle_interface(
        cls,
    ) -> tuple[
        classPreCreationMethod,
        classPostCreationMethod,
    ]:
        """
        Provide pre- and post-creation hooks for GeneralManager class construction derived from the interface's lifecycle capability.

        Returns:
            tuple[classPreCreationMethod, classPostCreationMethod]:
                - pre-create callable accepting (name, attrs, interface, base_model_class=None) and returning (attrs, interface_class, related_class).
                - post-create callable accepting (new_class, interface_class, model) and returning None.

        Raises:
            NotImplementedError: If no lifecycle capability is declared, or if
                the configured lifecycle capability does not provide callable
                `pre_create` and `post_create` hooks.
            Exception: Exceptions from lifecycle hooks propagate unchanged.
                Malformed hook return values are not validated here and fail in
                the caller that consumes the lifecycle tuple.
        """
        lifecycle = cls._lifecycle_capability()
        if lifecycle is not None:
            pre = getattr(lifecycle, "pre_create", None)
            post = getattr(lifecycle, "post_create", None)
            if callable(pre) and callable(post):
                pre_create = cast(
                    Callable[..., tuple[attributes, interfaceBaseClass, relatedClass]],
                    pre,
                )
                post_create = cast(Callable[..., None], post)

                def pre_wrapper(
                    name: generalManagerClassName,
                    attrs: attributes,
                    interface: interfaceBaseClass,
                    base_model_class: type["GeneralManagerBasisModel"] | None = None,
                ) -> tuple[attributes, interfaceBaseClass, relatedClass]:
                    """
                    Wraps and invoke the lifecycle pre-creation hook for a GeneralManager class.

                    Calls the configured pre-create lifecycle callable with the provided name, attrs, interface, and a base_model_class (uses the interface's default base model class when None) and returns the possibly-modified creation trio.

                    Parameters:
                        name (str): Proposed class name for the GeneralManager.
                        attrs: Attribute dictionary for the class being created.
                        interface (Type[InterfaceBase]): Interface base class passed to the lifecycle hook.
                        base_model_class (type[GeneralManagerBasisModel] | None): Base model class to supply to the lifecycle hook; if None, the interface's default is used.

                    Returns:
                        tuple[attributes, Type[InterfaceBase], Type[Model] | None]: A tuple of (attributes, interface class, related model class) as returned or transformed by the lifecycle pre-create callable.
                    """
                    if base_model_class is None:
                        base_model_class = cls._default_base_model_class()
                    return cls._invoke_lifecycle_callable(
                        pre_create,
                        name=name,
                        attrs=attrs,
                        interface=interface,
                        base_model_class=base_model_class,
                    )

                def post_wrapper(
                    new_class: newlyCreatedGeneralManagerClass,
                    interface_class: newlyCreatedInterfaceClass,
                    model: relatedClass,
                ) -> None:
                    """
                    Invoke the post-creation lifecycle callable for a newly created GeneralManager class.

                    Parameters:
                        new_class (Type[GeneralManager]): The newly created GeneralManager subclass.
                        interface_class (Type[InterfaceBase]): The interface class used to create the manager.
                        model (Type[Model] | None): The related Django model class, or None if not applicable.
                    """
                    cls._invoke_lifecycle_callable(
                        post_create,
                        new_class=new_class,
                        interface_class=interface_class,
                        model=model,
                    )

                return pre_wrapper, post_wrapper

        raise NotImplementedError(
            f"{cls.__name__} must override handle_interface or declare a lifecycle capability."
        )

    @classmethod
    def get_field_type(cls, field_name: str) -> type:
        """
        Resolve the declared Python type for the named input field.

        If a read capability implements `get_field_type()`, that capability owns
        the result. Otherwise this method falls back only to declared
        `input_fields`.

        Parameters:
            field_name (str): Name of the input field to look up.

        Returns:
            type: The Python type declared for the specified field.

        Raises:
            KeyError: If no input field with the given name is defined.
        """
        handler = cls.get_capability_handler("read")
        if handler is not None and hasattr(handler, "get_field_type"):
            get_field_type = cast(Callable[..., type], handler.get_field_type)
            return get_field_type(cls, field_name)
        field = cls.input_fields.get(field_name)
        if field is None:
            raise KeyError(field_name)
        return field.type


# Keep owner classification stable when callers patch the public module export.
_INTERFACE_BASE_CLASS = InterfaceBase

# Pin the owning implementations before applications install dynamic overrides.
# Native list structure preparation may only reuse these metadata operations.
_NATIVE_QUERY_METADATA_METHODS = tuple(
    (
        name,
        InterfaceBase.__dict__[name],
        executable_signature(InterfaceBase.__dict__[name].__func__),
    )
    for name in (
        "get_attribute_types",
        "get_attributes",
        "get_graph_ql_properties",
        "get_capability_handler",
        "require_capability",
    )
)
