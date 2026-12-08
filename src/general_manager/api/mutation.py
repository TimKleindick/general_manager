"""Decorator utilities for building GraphQL mutations from manager functions."""

import inspect
from collections.abc import Sequence
from contextlib import nullcontext
from dataclasses import MISSING, dataclass, fields
from decimal import Decimal
from functools import partial
from typing import (
    Callable,
    TypeVar,
    Union,
    List,
    Tuple,
    get_origin,
    get_args,
    get_type_hints,
    TypeGuard,
    TypeAliasType,
    Protocol,
    cast,
    overload,
)
from uuid import UUID

import graphene
from django.core.exceptions import ValidationError
from django.db import transaction
from graphql import GraphQLError, GraphQLResolveInfo

from general_manager.api.graphql import GraphQL
from general_manager.api.graphql_identifiers import map_identification_scalar
from general_manager.api.graphql_relations import resolve_general_manager_type
from general_manager.api.graphql_resolvers import authorize_singular_manager_output
from general_manager.api.graphql_output import (
    _collection_element_annotation,
    _map_value_scalar_annotation,
    _unwrap_optional_annotation as _unwrap_value_optional,
    _value_field_is_identifier,
    create_output_field_resolver,
    resolve_output_type_hints,
)
from general_manager.api.graphql_type import GraphQLType, get_registered_graphql_types
from general_manager.manager.general_manager import GeneralManager
from general_manager.measurement.measurement import Measurement
from general_manager.uploads.graphql_types import UploadToken

from general_manager.utils.format_string import snake_to_camel
from general_manager.utils.type_checks import safe_issubclass
from general_manager.permission.mutation_permission import MutationPermission
from types import CodeType, UnionType


FuncT = TypeVar("FuncT", bound=Callable[..., object])
type GrapheneFieldMap = dict[str, object]
type MutationAnnotations = dict[str, object]
type MutationKwargs = dict[str, object]
type MutationData = dict[str, object]
_manager_input_type_registry: dict[str, type[graphene.InputObjectType]] = {}


class ManagerMutationInputField(Protocol):
    """Input descriptor attributes needed to build custom mutation arguments."""

    type: type[object]
    required: bool


class _MutationFunction(Protocol):
    """Distinguish a resolver function from a callable permission class."""

    __call__: Callable[..., object]

    @property
    def __code__(self) -> CodeType: ...


class _MutationDecorator(Protocol):
    """Register a resolver without changing its callable type."""

    def __call__(self, fn: FuncT, /) -> FuncT: ...


class MissingParameterTypeHintError(TypeError):
    """Raised when a mutation resolver parameter lacks a type hint."""

    def __init__(self, parameter_name: str, function_name: str) -> None:
        """
        Initialize the exception indicating a missing type hint for a function parameter.

        Parameters:
            parameter_name (str): Name of the parameter that lacks a type hint.
            function_name (str): Name of the function containing the parameter.
        """
        super().__init__(
            f"Missing type hint for parameter {parameter_name} in {function_name}."
        )


class MissingMutationReturnAnnotationError(TypeError):
    """Raised when a mutation resolver does not specify a return annotation."""

    def __init__(self, function_name: str) -> None:
        """
        Initialize the exception indicating a mutation is missing a return annotation.

        Parameters:
            function_name (str): Name of the mutation function that lacks a return annotation.
        """
        super().__init__(f"Mutation {function_name} missing return annotation.")


class InvalidMutationReturnTypeError(TypeError):
    """Raised when a mutation resolver declares a non-type return value."""

    def __init__(self, function_name: str, return_type: object) -> None:
        """
        Initialize an InvalidMutationReturnTypeError for a mutation whose return annotation is not a valid type.

        Parameters:
            function_name (str): Name of the mutation function that provided the invalid return annotation.
            return_type (object): The invalid return annotation value that triggered the error.
        """
        super().__init__(
            f"Mutation {function_name} return type {return_type} is not a type."
        )


class DuplicateMutationOutputNameError(ValueError):
    """Raised when a mutation resolver would expose duplicate output field names."""

    def __init__(self, function_name: str, field_name: str) -> None:
        """
        Initialize the exception indicating duplicate output field names.

        Parameters:
            function_name (str): Name of the mutation function that produced duplicates.
            field_name (str): The conflicting output field name.
        """
        super().__init__(
            f"Mutation {function_name} produces duplicate output field name '{field_name}'."
        )


class MutationTupleReturnLengthMismatchError(ValueError):
    """Raised when a tuple-annotated mutation returns the wrong number of values."""

    def __init__(
        self,
        function_name: str,
        expected_count: int,
        received_count: int,
    ) -> None:
        """
        Initialize the exception indicating a tuple return length mismatch.

        Parameters:
            function_name (str): Name of the mutation function that returned values.
            expected_count (int): Number of tuple values declared by the annotation.
            received_count (int): Number of tuple values returned by the resolver.
        """
        super().__init__(
            f"Mutation {function_name} expected {expected_count} "
            f"tuple return values but received {received_count}."
        )


def _is_general_manager_type(annotation: object) -> TypeGuard[type[GeneralManager]]:
    """Return True for class annotations that subclass GeneralManager."""
    return inspect.isclass(annotation) and issubclass(annotation, GeneralManager)


def _manager_input_fields(
    manager_class: type[GeneralManager],
) -> dict[str, ManagerMutationInputField]:
    """Return the manager interface input-field mapping when it is dict-shaped."""
    interface = getattr(manager_class, "Interface", None)
    input_fields = getattr(interface, "input_fields", {})
    if not isinstance(input_fields, dict):
        return {}
    return cast(dict[str, ManagerMutationInputField], dict(input_fields))


def _uses_single_id_input(manager_class: type[GeneralManager]) -> bool:
    """Return True when the manager expects one ID instead of nested input."""
    input_fields = _manager_input_fields(manager_class)
    return not input_fields or tuple(input_fields) == ("id",)


def _manager_input_type_identifier(manager_class: type[GeneralManager]) -> str:
    """Build a stable cache key from the manager's module and qualname."""
    return f"{manager_class.__module__}.{manager_class.__qualname__}"


def _manager_input_type_name(manager_class: type[GeneralManager]) -> str:
    """Build a GraphQL-safe input type name from a unique manager identifier."""
    identifier = _manager_input_type_identifier(manager_class)
    safe_identifier = "".join(
        char if char.isalnum() else "_" for char in identifier
    ).strip("_")
    if safe_identifier[:1].isdigit():
        safe_identifier = f"_{safe_identifier}"
    return f"{safe_identifier}MutationInput"


def _get_or_create_manager_input_type(
    manager_class: type[GeneralManager],
) -> type[graphene.InputObjectType]:
    """Build and cache a Graphene input object for multi-input manager arguments."""
    cache_key = _manager_input_type_identifier(manager_class)
    cached = _manager_input_type_registry.get(cache_key)
    if cached is not None:
        return cached

    type_name = _manager_input_type_name(manager_class)
    fields: GrapheneFieldMap = {}
    for input_name, input_field in _manager_input_fields(manager_class).items():
        field_type = input_field.type
        required = input_field.required
        if get_origin(field_type) is list:
            fields[input_name] = graphene.InputField(
                _mutation_input_type(field_type), required=required
            )
            continue
        if _is_general_manager_type(field_type):
            if _uses_single_id_input(field_type):
                fields[input_name] = graphene.ID(required=required)
            else:
                fields[input_name] = graphene.InputField(
                    _get_or_create_manager_input_type(field_type),
                    required=required,
                )
            continue

        fields[input_name] = map_identification_scalar(
            manager_class, input_name, field_type
        )(
            required=required,
        )

    input_type = type(type_name, (graphene.InputObjectType,), fields)
    _manager_input_type_registry[cache_key] = input_type
    return input_type


def _build_manager_argument_field(
    manager_class: type[GeneralManager],
    **kwargs: object,
) -> object:
    """Return ``ID`` for single-id managers or a nested input argument otherwise."""
    if _uses_single_id_input(manager_class):
        return graphene.ID(**kwargs)
    return graphene.Argument(_get_or_create_manager_input_type(manager_class), **kwargs)


def _normalize_manager_argument(
    manager_class: type[GeneralManager],
    value: object,
) -> GeneralManager | None:
    """Normalize ``None``, manager instances, mapping input, or ID input."""
    if value is None or isinstance(value, manager_class):
        return value
    if isinstance(value, dict):
        return manager_class(**value)
    return manager_class(value)


def _normalize_mutation_arguments(
    annotations: MutationAnnotations,
    kwargs: MutationKwargs,
) -> MutationKwargs:
    """Normalize mutation values using the resolver annotations."""
    normalized = dict(kwargs)
    for name, annotation in annotations.items():
        if name not in normalized:
            continue
        normalized[name] = _normalize_mutation_value(
            annotation,
            normalized[name],
        )
    return normalized


def _unwrap_optional_annotation(annotation: object) -> tuple[bool, object]:
    """Return whether *annotation* permits ``None`` and its concrete member."""
    origin = get_origin(annotation)
    if (origin is Union or origin is UnionType) and type(None) in get_args(annotation):
        return True, next(
            item for item in get_args(annotation) if item is not type(None)
        )
    return False, annotation


def _normalize_mutation_value(annotation: object, value: object) -> object:
    """Normalize annotated value objects, managers, and lists."""
    if value is None:
        return None
    _, concrete = _unwrap_optional_annotation(annotation)
    origin = get_origin(concrete)
    if origin is list or origin is List:
        inner = get_args(concrete)[0]
        return [
            _normalize_mutation_value(inner, item) for item in _sequence_argument(value)
        ]
    if _is_general_manager_type(concrete):
        return _normalize_manager_argument(concrete, value)
    if safe_issubclass(concrete, GraphQLType) and not isinstance(value, concrete):
        if (
            not isinstance(value, _GraphQLTypeInput)
            or value.declaration is not concrete
        ):
            message = f"Expected coerced GraphQL input for {concrete.__name__}."
            raise TypeError(message)
        return value.construct()
    return value


def _mutation_input_type(annotation: object) -> object:
    """Map nested mutation input annotations to unmounted Graphene types."""
    _, concrete = _unwrap_optional_annotation(annotation)
    origin = get_origin(concrete)
    if origin is list or origin is List:
        inner_annotation = get_args(concrete)[0]
        inner_nullable, _ = _unwrap_optional_annotation(inner_annotation)
        inner_type = _mutation_input_type(inner_annotation)
        if not inner_nullable:
            inner_type = graphene.NonNull(inner_type)
        return graphene.List(inner_type)
    if _is_general_manager_type(concrete):
        if _uses_single_id_input(concrete):
            return graphene.ID
        return _get_or_create_manager_input_type(concrete)
    if safe_issubclass(concrete, GraphQLType):
        declaration = cast(type[GraphQLType], concrete)
        return lambda: _get_or_create_value_input_type(declaration)
    if concrete is UploadToken:
        return UploadToken
    return GraphQL._map_field_to_graphene_base_type(cast(type, concrete))


def _contains_upload_token(annotation: object) -> bool:
    """Detect the upload scalar, including in an optional or list argument."""
    return annotation is UploadToken or any(
        _contains_upload_token(member) for member in get_args(annotation)
    )


def _build_mutation_argument_field(
    annotation: object,
    **kwargs: object,
) -> object:
    """Mount one recursively mapped custom mutation argument."""
    _, concrete = _unwrap_optional_annotation(annotation)
    if _is_general_manager_type(concrete):
        return _build_manager_argument_field(concrete, **kwargs)
    input_type = _mutation_input_type(annotation)
    if isinstance(input_type, graphene.List):
        return graphene.List(input_type.of_type, **kwargs)
    if inspect.isfunction(input_type):
        return graphene.Argument(input_type, **kwargs)
    return cast(Callable[..., object], input_type)(**kwargs)


def _populate_omitted_nullable_arguments(
    signature: inspect.Signature,
    annotations: MutationAnnotations,
    kwargs: MutationKwargs,
) -> MutationKwargs:
    """Supply ``None`` only for omitted nullable parameters without defaults."""
    populated = dict(kwargs)
    for name, parameter in signature.parameters.items():
        if name == "info" or name in populated:
            continue
        nullable, _ = _unwrap_optional_annotation(annotations[name])
        if nullable and parameter.default is inspect.Parameter.empty:
            populated[name] = None
    return populated


def _call_mutation_resolver(
    fn: FuncT,
    signature: inspect.Signature,
    info: GraphQLResolveInfo,
    kwargs: MutationKwargs,
) -> object:
    """Call a resolver while injecting ``info`` at its declared signature slot."""
    positional: list[object] = []
    keyword = dict(kwargs)
    for name, parameter in signature.parameters.items():
        if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
            if name == "info":
                positional.append(info)
            elif name in keyword:
                positional.append(keyword.pop(name))
            elif parameter.default is not inspect.Parameter.empty:
                positional.append(parameter.default)
            continue
        if name == "info":
            keyword[name] = info
    return fn(*positional, **keyword)


def _sequence_argument(value: object) -> Sequence[object]:
    """Return a GraphQL list argument as a sequence for manager normalization."""
    if isinstance(value, Sequence) and not isinstance(value, str | bytes | bytearray):
        return value
    return (value,)


@dataclass(frozen=True, slots=True)
class _GraphQLTypeInput:
    """A coerced input object awaiting construction at the mutation boundary."""

    declaration: type[GraphQLType]
    construct: Callable[[], GraphQLType]


@dataclass(frozen=True, slots=True)
class _ValueInputField:
    type: object
    nullable: bool
    normalize: Callable[[object], object]


def _normalize_value_identifier(
    identity_type: type, field_path: str, value: object
) -> object:
    try:
        return identity_type(str(value))
    except ValueError as error:
        message = f"{field_path} must be a valid {identity_type.__name__} ID."
        raise ValidationError(message) from error


def _map_value_input_field(
    annotation: object,
    *,
    owner_name: str,
    field_name: str,
    is_identifier: bool,
) -> _ValueInputField:
    """Map a declared field and prepare its GraphQL-to-Python conversion."""
    nullable, concrete = _unwrap_value_optional(
        annotation, owner_name=owner_name, field_name=field_name
    )
    origin = get_origin(concrete)
    field_path = f"{owner_name}.{field_name}"
    convert: Callable[[object], object] | None = None

    if origin is not None:
        element = _collection_element_annotation(
            concrete,
            owner_name=owner_name,
            field_name=field_name,
            is_identifier=is_identifier,
        )
        item = _map_value_input_field(
            element,
            owner_name=owner_name,
            field_name=field_name,
            is_identifier=is_identifier,
        )
        item_type = item.type if item.nullable else graphene.NonNull(item.type)
        input_type = graphene.List(item_type)

        def convert_collection(value: object) -> object:
            return origin(
                item.normalize(element) for element in _sequence_argument(value)
            )

        convert = convert_collection
    elif not is_identifier and safe_issubclass(concrete, (GraphQLType, GeneralManager)):
        input_type = _mutation_input_type(concrete)
        convert = partial(_normalize_mutation_value, concrete)
    elif not is_identifier and safe_issubclass(concrete, Measurement):
        input_type = GraphQL._map_field_to_graphene_base_type(concrete)
    else:
        input_type = _map_value_scalar_annotation(
            concrete,
            owner_name=owner_name,
            field_name=field_name,
            scalar_mapper=GraphQL._map_field_to_graphene_base_type,
            is_identifier=is_identifier,
        )
        if is_identifier and (concrete is int or concrete is UUID):
            convert = partial(_normalize_value_identifier, concrete, field_path)

    def normalize(value: object) -> object:
        if value is None and not nullable:
            # Defaults let clients omit a field, while the Python field
            # annotation still determines whether it accepts explicit null.
            message = f"{field_path} cannot be null."
            raise ValidationError(message)
        if value is None:
            return None
        if convert is not None:
            return convert(value)
        return Decimal(str(value)) if concrete is Decimal else value

    return _ValueInputField(input_type, nullable, normalize)


def _get_or_create_value_input_type(
    declaration: type[GraphQLType],
) -> type[graphene.InputObjectType]:
    """Build an input object only when the schema references the declaration."""
    cache = GraphQL._value_input_type_cache
    cached = cache.get(declaration)
    if cached is not None:
        return cached

    input_name = f"{declaration.__name__}Input"
    if input_name == "ChecksumInput":
        message = f"GraphQL input type '{input_name}' is reserved for file uploads."
        raise ValueError(message)
    declarations = {
        value_type.__name__: value_type for value_type in get_registered_graphql_types()
    }
    declarations[declaration.__name__] = declaration
    hints = resolve_output_type_hints(
        declaration,
        manager_registry=GraphQL.manager_registry,
        output_class_registry=declarations,
    )
    input_fields: dict[str, graphene.InputField] = {}
    conversions: dict[str, _ValueInputField] = {}
    omitted_as_none: dict[str, object] = {}
    for declared_field in fields(declaration):
        if not declared_field.init:
            continue
        name = declared_field.name
        mapped = _map_value_input_field(
            hints[name],
            owner_name=declaration.__name__,
            field_name=name,
            is_identifier=_value_field_is_identifier(
                declaration.__name__, declared_field
            ),
        )
        has_default = (
            declared_field.default is not MISSING
            or declared_field.default_factory is not MISSING
        )
        input_fields[name] = graphene.InputField(
            mapped.type, required=not (mapped.nullable or has_default)
        )
        conversions[name] = mapped
        if mapped.nullable and not has_default:
            omitted_as_none[name] = None

    if not input_fields:
        message = f"{declaration.__name__} must declare an initializer field for GraphQL input."
        raise TypeError(message)

    def construct(values: dict[str, object]) -> GraphQLType:
        kwargs = {
            name: conversions[name].normalize(value) for name, value in values.items()
        }
        return declaration(**(omitted_as_none | kwargs))

    def wrap_input(values: dict[str, object]) -> _GraphQLTypeInput:
        # Delay constructors, manager lookups, and validation until the
        # mutation's existing error and permission boundary is active.
        return _GraphQLTypeInput(declaration, partial(construct, values))

    generated = type(
        input_name,
        (graphene.InputObjectType,),
        {"Meta": type("Meta", (), {"container": wrap_input})},
    )
    # Keep field names separate from Graphene's reserved class attributes.
    generated._meta.fields.update(input_fields)  # type: ignore[attr-defined]
    cache[declaration] = generated
    return generated


def _create_mutation_output_resolver(
    field_name: str, output_type: object
) -> Callable[..., object]:
    """Guard direct record payloads with the generated required-PK contract."""
    resolve_value = create_output_field_resolver(field_name, output_type)
    manager_type = resolve_general_manager_type(output_type, GraphQL.manager_registry)
    if (
        manager_type is None
        or inspect.getattr_static(manager_type, "graphql_non_null_primary_key", False)
        is not True
    ):
        return resolve_value

    def resolve_record(
        parent: object, info: GraphQLResolveInfo, **kwargs: object
    ) -> object:
        return authorize_singular_manager_output(
            resolve_value(parent, info, **kwargs), info
        )

    return resolve_record


@overload
def graph_ql_mutation(
    _func: type[MutationPermission] | None = None,
    permission: type[MutationPermission] | None = None,
    *,
    atomic: bool = False,
    using: str | None = None,
) -> _MutationDecorator: ...


@overload
def graph_ql_mutation[F: _MutationFunction](
    _func: F,
    permission: type[MutationPermission] | None = None,
    *,
    atomic: bool = False,
    using: str | None = None,
) -> F: ...


def graph_ql_mutation(
    _func: _MutationFunction | type[MutationPermission] | None = None,
    permission: type[MutationPermission] | None = None,
    *,
    atomic: bool = False,
    using: str | None = None,
) -> _MutationFunction | _MutationDecorator:
    """
    Register a synchronous function as a Graphene GraphQL mutation.

    Supported forms are ``@graph_ql_mutation``, ``@graph_ql_mutation()``,
    ``@graph_ql_mutation(SomePermission)``, and
    ``@graph_ql_mutation(permission=SomePermission)``. Passing both a
    positional permission class and ``permission=`` is unsupported; the
    positional class is treated as the permission and replaces the keyword
    value.

    Registration happens immediately when the decorator runs. A generated
    ``graphene.Mutation`` subclass is stored in ``GraphQL._mutations`` under
    the decorated function name converted by ``snake_to_camel``: the first
    underscore-delimited segment is kept unchanged and later segments are
    title-cased. The payload type capitalizes the first character of that name
    without changing the registry key or the GraphQL root field. The original
    function object is returned so it remains directly callable.

    The decorated function must provide type hints for all parameters except
    the parameter named ``info``; ``info`` is skipped by name and may appear in
    any position. Parameters become GraphQL arguments. ``Optional[T]`` marks an
    argument as not required, default values are passed through as Graphene
    defaults, ``list[T]`` becomes a GraphQL list, GeneralManager parameters with
    no declared inputs or only one ``id`` input become ``ID`` arguments, and
    multi-input GeneralManager parameters become generated nested input objects.
    Runtime manager normalization preserves existing manager instances, returns
    ``None`` unchanged, constructs mapping inputs with ``manager_class(**value)``,
    and constructs non-mapping inputs with ``manager_class(value)``. For
    ``list[Manager]`` and ``List[Manager]`` arguments, each list item follows
    that same manager normalization. Concrete ``GraphQLType`` subclasses
    generate ``<ClassName>Input`` objects, including when used as list elements
    or nullable arguments. Their fields are recursively converted to native
    Python values and passed to the dataclass constructor. Manager references
    inside the input use the same normalization as direct manager arguments.
    Conversion completes before permission checks and resolver calls.
    An ``UploadToken`` argument uses the file-upload scalar. It reaches the
    resolver as a string, not a verified file. Explicitly bind and preflight
    it before passing the result to a manager write.
    Other supported Python annotations are mapped through
    ``GraphQL._map_field_to_graphene_base_type``.

    The return annotation creates output fields. A single type creates one
    output field named after that type with a lower-case first letter; a tuple
    return annotation creates one output field per tuple member. Duplicate
    output names are rejected. The generated mutation also includes a required
    ``success`` field. Resolver execution normalizes GeneralManager arguments,
    calls ``permission.check(normalized_kwargs, info.context.user)`` when a
    permission class is configured, calls the original function, and returns the
    generated mutation instance. Explicit ``GraphQLError`` instances are
    preserved. Validation and deliberately public errors retain their intended
    client behavior, while unexpected ordinary exceptions are sanitized and
    assigned correlation IDs by ``GraphQL._handle_graph_ql_error``.

    With ``atomic=True``, the authorized resolver and initial payload assembly
    share a single Django transaction. Errors leave the transaction before
    GraphQL translates them. Argument and permission checks, subsequent payload
    field resolution, and direct Python calls are outside this transaction.
    Use this option for related database writes, not upload or other external
    I/O. ``UploadToken`` arguments are not supported with ``atomic=True``.

    Parameters:
        _func: Decorated function for bare usage, or a positional
            ``MutationPermission`` subclass.
        permission: Optional permission class used to enforce access control on
            the normalized mutation arguments.
        atomic: Open a Django transaction for this custom GraphQL mutation
            after its permission check. Defaults to ``False``.
        using: Database alias for ``atomic=True``. Defaults to Django's default
            database. Only writes on the selected alias participate.

    Returns:
        The original function for bare usage, or a decorator that registers the
        mutation and returns the original function.

    Raises:
        MissingParameterTypeHintError: A non-``info`` parameter has no type
            annotation.
        MissingMutationReturnAnnotationError: The decorated function has no
            return annotation.
        InvalidMutationReturnTypeError: The return annotation is not a concrete
            type or supported type alias.
        DuplicateMutationOutputNameError: Two return values would expose the
            same output field name.
        TypeError: An atomic mutation declares an ``UploadToken`` argument.
        ValueError: A database alias is supplied without opting into ``atomic``.
    """
    if using is not None and not atomic:
        message = "The 'using' option requires graph_ql_mutation(atomic=True)."
        raise ValueError(message)

    if (
        _func is not None
        and inspect.isclass(_func)
        and issubclass(_func, MutationPermission)
    ):
        permission = _func
        _func = None

    def decorator(fn: FuncT) -> FuncT:
        """
        Transform ``fn`` into a Graphene-compatible mutation class.

        Parameters:
            fn: Resolver implementing the mutation behavior.

        Returns:
            Original function after registration.
        """
        vars(fn)["_general_manager_mutation_permission"] = permission
        sig = inspect.signature(fn)
        hints = get_type_hints(fn)

        mutation_field_name = snake_to_camel(fn.__name__)
        payload_name = mutation_field_name[:1].upper() + mutation_field_name[1:]

        # Build Arguments inner class dynamically
        arg_fields: GrapheneFieldMap = {}
        argument_annotations: MutationAnnotations = {}
        for name, param in sig.parameters.items():
            if name == "info":
                continue
            ann = hints.get(name)
            if ann is None:
                raise MissingParameterTypeHintError(name, fn.__name__)
            if atomic and _contains_upload_token(ann):
                message = (
                    f"Mutation {fn.__name__} cannot combine atomic=True with "
                    f"UploadToken argument '{name}'; upload preflight must run "
                    "outside the resolver transaction."
                )
                raise TypeError(message)
            default = param.default
            has_default = default is not inspect._empty
            nullable, _ = _unwrap_optional_annotation(ann)

            # Prepare kwargs
            kwargs: MutationKwargs = {}
            if not nullable:
                kwargs["required"] = True
            else:
                kwargs["required"] = False
            if has_default:
                kwargs["default_value"] = default

            argument_annotations[name] = ann
            arg_fields[name] = _build_mutation_argument_field(ann, **kwargs)

        Arguments = type("Arguments", (), arg_fields)

        # Build output fields: success + fn return types
        outputs: GrapheneFieldMap = {
            "success": graphene.Boolean(required=True),
        }
        output_resolvers: GrapheneFieldMap = {}
        return_ann = hints.get("return")
        if return_ann is None:
            raise MissingMutationReturnAnnotationError(fn.__name__)

        # Unpack tuple return or single
        return_origin = get_origin(return_ann)
        is_tuple_return = return_origin in (tuple, Tuple)
        out_types = list(get_args(return_ann)) if is_tuple_return else [return_ann]
        for out in out_types:
            is_named_type = isinstance(out, TypeAliasType)
            is_type = isinstance(out, type)
            if not is_type and not is_named_type:
                raise InvalidMutationReturnTypeError(fn.__name__, out)
            name = out.__name__
            field_name = name[0].lower() + name[1:]
            if field_name in outputs:
                raise DuplicateMutationOutputNameError(fn.__name__, field_name)

            basis_type = out.__value__ if is_named_type else out

            outputs[field_name] = GraphQL._map_field_to_graphene_read(
                basis_type, field_name
            )
            output_resolvers[f"resolve_{field_name}"] = (
                _create_mutation_output_resolver(
                    field_name,
                    basis_type,
                )
            )

        # Define mutate method
        def _mutate(
            root: object,
            info: GraphQLResolveInfo,
            **kwargs: object,
        ) -> graphene.Mutation:
            """
            Execute the mutation resolver, enforce an optional permission check, and convert the resolver result into the mutation's output fields.

            Parameters:
                root: Graphene root object (unused).
                info: GraphQL execution info provided by Graphene.
                **kwargs: Mutation arguments provided by the client.

            Returns:
                An instance of the generated mutation with output fields populated
                and ``success=True``. An instance is returned only on success.

            Raises:
                GraphQLError: The resolver raises an explicit GraphQL error, or a
                    resolver failure is mapped to a GraphQL error.
            """
            try:
                normalized_kwargs = _normalize_mutation_arguments(
                    argument_annotations,
                    kwargs,
                )
                normalized_kwargs = _populate_omitted_nullable_arguments(
                    sig,
                    argument_annotations,
                    normalized_kwargs,
                )
                if permission:
                    permission.check(normalized_kwargs, info.context.user)
                with transaction.atomic(using=using) if atomic else nullcontext():
                    result = _call_mutation_resolver(
                        fn,
                        sig,
                        info,
                        normalized_kwargs,
                    )
                    data: MutationData = {}
                    if is_tuple_return:
                        result_values = (
                            result if isinstance(result, tuple) else (result,)
                        )
                        expected_count = len(out_types)
                        received_count = len(result_values)
                        if received_count != expected_count:
                            raise MutationTupleReturnLengthMismatchError(  # noqa: TRY301
                                fn.__name__,
                                expected_count,
                                received_count,
                            )
                        # unpack according to outputs ordering after success
                        for field, val in zip(
                            (field for field in outputs if field != "success"),
                            result_values,
                            strict=True,
                        ):
                            data[field] = val
                    else:
                        only = next(k for k in outputs if k != "success")
                        data[only] = result
                    data["success"] = True
                    return mutation_class(**data)
            except GraphQLError:
                raise
            except Exception as error:
                raise GraphQL._handle_graph_ql_error(
                    error,
                    field_name_mapper=snake_to_camel,
                ) from error

        # Assemble class dict
        class_dict: GrapheneFieldMap = {
            "Arguments": Arguments,
            "__doc__": fn.__doc__,
            "mutate": staticmethod(_mutate),
        }
        class_dict.update(outputs)
        class_dict.update(output_resolvers)

        # Create Mutation class
        class_dict["_gm_renamed_custom_payload"] = payload_name != mutation_field_name
        mutation_class = type(payload_name, (graphene.Mutation,), class_dict)

        if mutation_field_name not in GraphQL._mutations:
            GraphQL._mutations[mutation_field_name] = mutation_class

        return fn

    if _func is not None and inspect.isfunction(_func):
        return decorator(_func)
    return decorator
