# Core API

Use this reference for exact parameters, results, and exceptions. For the model
behind them, start with [architecture](../concepts/architecture.md) and
[managers and buckets](../concepts/models_entities.md).

| Responsibility | Reference section |
| --- | --- |
| Identify, read, and write one domain object | [Managers](#managers) |
| Read earlier versions | [ORM manager history](#orm-manager-history) |
| Configure discovery and registration | [Application startup](#application-startup) |
| Describe calculation inputs | [Inputs and domains](#inputs-and-domains) |
| Filter, sort, group, and project collections | [Buckets](#buckets) and [projected reads](#projected-reads) |
| Validate domain conditions | [Rules](#rules) |

See the separate [interface](interface.md), [permission](permission.md),
[GraphQL](graphql.md), and [cache](cache.md) references for those layers.

## Managers

::: general_manager.manager.general_manager.GeneralManager

`GeneralManager(*args, **kwargs)` constructs the configured `Interface`, stores
its `identification` mapping, and tracks an identification dependency. Public
constructor inputs are the interface inputs for that manager; constructor
validation and input-specific errors come from the interface. `identification`
returns the stored mapping (a defensive container copy for managers with typed
collection inputs), and `str(manager)`/`repr(manager)` render
`ClassName(**identification)`. Iterating a manager yields declared attributes and
GraphQL/property values after checking that the manager state is still valid.
Callable entries in `_attributes` are invoked with `self._interface`; the
synthetic `history` property and generated relation descriptors are skipped.
Managers start valid after construction or trusted hydration.
`_reload_interface_state()` reconstructs `Interface(**identification)`, marks
the manager valid, and clears the invalidation reason. `_invalidate_manager_state(reason)`
marks the manager invalid and stores the reason. Reading or mutating a manager
after `delete()` raises `InvalidManagerStateError`.

`GeneralManager.create(creator_id=None, history_comment=None,
ignore_permission=False, **fields)` checks create permission unless
`ignore_permission` is true, delegates to `Interface.create(...)`, logs the
created identification, and returns a new manager constructed from that
identification. `manager.update(...)` checks that the manager is still valid,
checks update permission unless skipped, delegates to the interface, reloads the
backing interface in place, preserves request payload cache when available, and
returns the same manager instance. For the built-in ORM path, a validated
no-op skips the row save, history insertion, and `post_data_change`-driven
workflow, search, and notification work while retaining permission checks,
validation, pre-change signals, cache preparation, and transaction cleanup.
Custom mutation overrides retain post-change events, and a nonempty
`history_comment` forces an audit touch and change event.
`manager.delete(creator_id=None, history_comment=None, ignore_permission=False)`
checks delete permission unless skipped, delegates to the interface, invalidates
the manager for later field reads, and returns `None`. ORM hard deletes record
the supplied history comment
with a `(deleted)` suffix, or `Deleted` when omitted, even when no earlier
history row exists; soft deletes append `(deactivated)` to a supplied comment
and otherwise use `Deactivated`.

For writable ORM interfaces as of GeneralManager 0.63.1, ordinary
`create()`/`update()` calls commit the row save, history actor/reason, and
many-to-many `<relation>_id_list` changes in one transaction on the configured
database alias. Validation, save, history, relation, and transaction exceptions
propagate and roll back that complete unit. Upload-aware writes retain their
separate atomic upload/finalization contract. After a caller-owned transaction
rolls back, discard an in-place-updated manager and reconstruct it from its ID;
materialized values on that Python object may reflect the failed transaction.
The [ORM transaction guide](../howto/orm_atomic_writes.md) shows the pattern.

`GeneralManager.create_many(records, *, creator_id=None, history_comment=None,
ignore_permission=False, batch_size=1000)` returns an iterator of
`CreateManyBatchResult` values through the interface's optional `create_many`
capability. Built-in support is provided by writable ORM-backed managers. Their iteration writes
one atomic batch at a time through the canonical create path or an explicitly
eligible bulk SQL path. It never eagerly
collects the entire input. Results contain `start_index`, exclusive `end_index`,
`ids` (a tuple of backend-defined identifiers; ORM primary keys by default), cumulative `successful_count`, `committed_successful_count`,
`pending_successful_count`, `database_alias`, and `committed`.
`database_alias` is `None` for a custom backend without a Django transaction.
`input_range` returns the half-open range; `durable` aliases `committed`. Results
inside a caller-owned transaction remain provisional until that transaction
commits. See the [bulk creation guide](../howto/create_many.md) for supported
combinations, memory bounds, error handling, and transaction semantics. The
direct `InterfaceBase.create_many()` entry point and its replaceable capability
contract are documented in the [Interface API reference](interface.md).

`bulk_create_eligibility(manager: type[GeneralManager])` returns an
immutable `BulkCreateEligibility(eligible: bool, reasons: tuple[str, ...])`
snapshot without consuming records. SQL batching requires explicit manager
`BulkCreate` declarations and compatible validation, models, and receivers;
ineligible managers retain canonical persistence.
The built-in `MeasurementField` is supported by the eligible SQL path. Supply
its ordinary field value, such as `"1.5 t"` or a `Measurement`, rather than
constructing backing columns. Normal field conversion and validation apply;
the value and unit are written to source and history rows. Custom field
subclasses remain ineligible for SQL batching. A measurement with an invalid
unit raises `CreateManyError` during iteration with the validation exception in
`cause` and the input index in `failure_index` when attributable. The failed batch
rolls back. See the [measurement import example](../examples/create_many.md#import-measurements)
and [bulk creation guide](../howto/create_many.md#opt-into-bulk-sql) for eligibility
and fallback details.
`connect_batch_refresh_receiver(callback, on_commit=False)` registers an
application-owned cache/refresh callback and returns a `BatchRefreshDisconnect`
handle. By default callbacks run during mutation dispatch. With
`on_commit=True`, dispatch waits for the outermost active transaction on the
mutation's database alias and is discarded on rollback. With no active
transaction and autocommit enabled, dispatch is immediate. An eligible SQL
batch invokes the callback once with a tuple of complete, copied, read-only
identification mappings (including composite keys); canonical row-by-row
creation retains per-row callbacks. These helpers are exported from `general_manager`; the refresh helper
and its handle are also available from `general_manager.cache`.

`CreateManyError` retains the original exception as `cause`, the optional
`failure_index`, `batch_start_index`, `batch_end_index`, `successful_count`,
`committed_successful_count`, `pending_successful_count`, `database_alias`, and
commit metadata. `CreateManyPostCommitError` additionally
carries `ids` for a batch that persisted before dispatch failed; retrying that
batch can create duplicates. `CreateManyUnsupportedError` rejects unsupported
create/interface combinations. `CreateManyInvalidBatchSizeError` is a `ValueError`
for nonpositive/noninteger batch sizes (including booleans). These types and
`CreateManyBatchResult` are
available from `general_manager` and `general_manager.manager`.

`GeneralManager.filter(**lookups)` and `exclude(**lookups)` forward lookup
expressions to the interface and return `Bucket[Self]`. Lookup values may be
manager instances or lists/tuples containing manager instances; those values are
replaced with their scalar `identification["id"]` value for normal single-id
managers, or with a copied identification mapping for composite identifiers,
before the interface call. Scalar normalization applies only when the
identification mapping has exactly the one key `"id"`. Empty mappings, single-key
non-`"id"` mappings, and multi-key mappings are forwarded as copied
identification mappings. Normalization is shallow: only top-level lookup values
and direct list/tuple items are inspected. Nested containers and non-manager
values are forwarded unchanged. Calls without manager values delegate the
original lookup mapping. These methods return the interface result typed as
`Bucket[Self]` and do not wrap identification access, mapping-copy, interface,
or bucket errors.
`GeneralManager.get(**lookups)` is `filter(**lookups).get()` and preserves the
bucket's single-item behavior. `GeneralManager.all()` returns
`Interface.filter()` as a bucket of the concrete manager class.

`manager.history` delegates to the configured history capability's
`get_history_queryset_for_manager(Interface, manager)` and returns its result.
The ORM capability returns a manager-valued query adapter: selected objects use
the original manager class and one fixed historical snapshot. Its `.raw`
attribute exposes the Django audit queryset. Other capability handlers retain
their own result contract. Missing history support raises `HistoryNotSupportedError`.

## ORM manager history

For ORM-backed managers, `manager.history` returns a `ManagerHistoryQuery` for
the original entity. Prior to 0.87.3 object selection returned Django audit
rows; use `.raw` to retain that behavior. `.raw` is the underlying, shaped
audit queryset, including deletion and zero-duration records, and is not limited
by the query's snapshot date. The adapter is obtained through `history`; its
constructor is not a package-level public import.

| Operation | Parameters and result |
| --- | --- |
| `all()`, `reverse()` | Return a new history query with the corresponding Django queryset operation applied. |
| `filter(*args, **kwargs)`, `exclude(*args, **kwargs)` | Accept Django history-model predicates and return a new history query. |
| `order_by(*fields)` | Accept history-model field names and return a new ordered history query. |
| `first()`, `last()` | Return an instance of the original manager class or `None` if no row matches. |
| `get(*args, **kwargs)` | Accept Django history-model predicates and return one manager; Django's history-model `DoesNotExist` or `MultipleObjectsReturned` propagates for zero or multiple matches. |
| `earliest(*fields)`, `latest(*fields)` | Accept history-model ordering fields and return one manager; the history-model `DoesNotExist` propagates if no row matches. |
| `count()`, `exists()` | Return an `int` row count or `bool`, respectively. `len(history)` and `bool(history)` have the same meanings. |
| `values(*fields, **expressions)`, `values_list(*fields, **kwargs)` | Return Django querysets of scalar projections; arguments follow Django's queryset methods. |
| Iteration, `history[index]`, `history[slice]` | Return managers one at a time, one manager, or an eager list of managers, respectively; Django indexing errors propagate. |

Selection, counts and projections limit rows to `history_date` at or before an
explicit or ambient snapshot. A selected manager preserves that exact instant;
without one, a closed version uses one microsecond before its successor and an
open version captures the current time once. The successor is found in the full
entity timeline even when the query is filtered. Construction calls the original
manager class with the entity ID under that snapshot, including custom ID-only
constructors. A conflicting snapshot, a selected interval that does not contain
the snapshot, or a zero-duration version raises `HistoricalContextConflictError`.
Materializing a deletion row raises the underlying model's `DoesNotExist`.
Other Django query and constructor errors propagate. For audit metadata or
Django operations not listed above, use `.raw`.

Historical `property` and `GraphQLProperty` descriptors, including their custom
subclasses, evaluate GM reads under the bound snapshot. Other descriptor types
must establish their own historical context. Historical raw
iterator or async iterator results raise `HistoricalReadNotSupportedError`;
awaitables retain the snapshot when awaited. Updates and deletes on a dated
manager or its interface raise `HistoricalMutationError`, even after an
`as_of` context exits. See the [concept](../concepts/historical_context.md),
[how-to](../howto/historical_queries.md), and
[cookbook](../examples/historical_queries.md#inspect-a-managers-history).

## Manager attribute access

Late descriptor fallback calls
`GeneralManagerMeta.ensure_attributes_initialized(cls, name)`; when it returns
true, the attribute is read normally, and otherwise `AttributeError(name)` is
raised.

`GeneralManager.__or__(other)` combines a manager instance with either a
compatible `Bucket` or another manager instance of the exact same class. Bucket
operands handle the union themselves; same-class manager operands call
`filter(id__in=[left.identification, right.identification])`. Other operands
raise `UnsupportedUnionOperandError`.

`GeneralManager._from_trusted_orm_instance(row, *, search_date=None)` is an
internal trusted hydration hook for framework-owned ORM rows. It bypasses public
input validation and should only be used with Django rows already loaded by the
owning ORM interface. Managers that use the base constructor hydrate by calling
the interface's trusted ORM hook directly, store the hydrated interface and its
identification, mark state valid, and track the identification dependency.
Managers with a custom `__init__` are
reconstructed with `cls(row.pk)` or `cls(row.pk, search_date=search_date)` so
their custom construction contract still runs. ORM interfaces normalize
`search_date` while building the trusted interface or constructor path.
Interfaces without a trusted hydration hook raise
`TrustedOrmHydrationNotSupportedError`.

`UnsupportedUnionOperandError(type_)` renders
`Unsupported type for union: {type_}.`.
`TrustedOrmHydrationNotSupportedError(interface_name)` renders
`{interface_name} does not support trusted ORM hydration.`.

::: general_manager.manager.general_manager.UnsupportedUnionOperandError

::: general_manager.manager.general_manager.TrustedOrmHydrationNotSupportedError

::: general_manager.utils.public_api.MissingExportError

Package-level imports such as `from general_manager import GeneralManager` and
`from general_manager.interface import DatabaseInterface` are resolved lazily
from the public API registry. A package `__getattr__(name)` returns the resolved
export object, caches it in that package module, and raises `MissingExportError`
for names not listed in that package's `__all__`. `dir(package)` includes both
currently loaded module globals and registered lazy exports. Successful lazy
resolutions are debug-logged with module, export, target module, and target
attribute context. Missing public exports are warning-logged with module and
export context.

`general_manager.models` is the root Django models module for this app. It
re-exports `SearchIndexState`, `WorkflowEventRecord`, `WorkflowOutbox`,
`WorkflowExecutionRecord`, and `WorkflowDeliveryAttempt` from their canonical
search/workflow modules for Django discovery and stable root-module imports.
The module defines no helper callables, accepts no application input, returns no
application output, and does not wrap import or Django app-registry errors.
Detailed field and model behavior is documented in the Search and Workflow API
pages.

## Application startup

::: general_manager.apps.GeneralmanagerConfig

`GeneralmanagerConfig.ready()` is the Django startup entry point for the
package. It installs the management-command startup-hook runner and registers
system checks before importing optional `<app>.managers` modules and
initializing pending manager classes. Installing the runner does not execute
registered startup hooks immediately; the patched management-command runner
executes them before supported commands run. After manager initialization,
`ready()` registers remote APIs, configures audit logging, search, workflow,
search reconciliation, and GraphQL warm-up schedules, and builds the GraphQL
schema only when `AUTOCREATE_GRAPHQL` is enabled. Startup failures from manager
imports, initialization, settings-backed configurators, remote API wiring, or
GraphQL bootstrap propagate through Django's app-loading path.

The static methods on `GeneralmanagerConfig` are compatibility wrappers around
`general_manager.bootstrap` helpers. They keep older imports and tests working:
`install_startup_hook_runner()`, `register_system_checks()`,
`initialize_general_manager_classes(...)`, `check_permission_class(...)`,
`handle_graph_ql(...)`, `handle_remote_api(...)`, `add_graphql_url(schema)`, and
`_ensure_asgi_subscription_route(graphql_url)`. `add_graphql_url(schema)`
requires a Graphene schema and raises `MissingRootUrlconfError` when Django has
no `ROOT_URLCONF`. Other wrapper errors propagate from the bootstrap helper they
call. `register_system_checks()` is process-idempotent by module-qualified
interface class identity, so repeated app setup skips already-registered hooks
without suppressing different interface classes that share the same bare class
name.

## Manager class construction

::: general_manager.manager.meta.GeneralManagerMeta

`GeneralManagerMeta` is the metaclass behind every `GeneralManager` subclass.
When a class body directly declares an `Interface` key in `attrs`, the metaclass
validates that it is an `InterfaceBase` subclass, calls
`interface.handle_interface()` on that class object, then calls the returned
lifecycle pre-creation hook with `(name, attrs, interface)` and expects
`(attrs, interface_cls, model)` back. Inherited `Interface` attributes are not
treated as declarations by this class-creation path; subclasses that should be
registered managers must declare their own `Interface` class body entry.
`InterfaceBase` itself passes the subclass check, but its default lifecycle path
raises `NotImplementedError` unless a lifecycle capability or override supplies
hooks.
`InterfaceBase.handle_interface()` is a classmethod; concrete interfaces may
inherit its capability-driven implementation or override it. It must return
`(pre_creation, post_creation)` callables. `pre_creation(name, attrs, interface)`
returns `(attrs, interface_cls, model)`: `attrs` is a `dict[str, object]`
namespace passed to `type.__new__`, `interface_cls` is a `type[InterfaceBase]`
used for post-creation and capability selection, and `model` is a Django
`Model` subclass or `None`. The metaclass does not separately assign
`new_class.Interface = interface_cls`; the returned `attrs` mapping must contain
the final `"Interface"` entry when the created class should expose that
interface. `post_creation(new_class, interface_cls, model)` returns `None`.
`model` is lifecycle pass-through owned by the interface capability; the
metaclass does not store or validate it except by passing it to `post_creation`.
Return values are not type-validated beyond tuple unpacking and the later calls
that consume them. After class creation the metaclass calls the post hook,
builds capability selection from `ManifestCapabilityBuilder.build(interface_cls)`,
stores it with `interface_cls.set_capability_selection(selection)` for later
capability-handler lookup, and appends the new class to `all_classes` and
`pending_attribute_initialization`. Capability selection is the interface
capability manifest chosen for the returned interface class. Invalid interface
declarations raise `InvalidInterfaceTypeError`. Malformed hook call signatures,
invalid class namespace values passed to `type.__new__`, invalid returned
interface classes consumed by capability setup, and descriptor/class creation
operations may raise `TypeError`; malformed lifecycle hook return unpacking may
raise `ValueError`; unsupported lifecycle hooks raise `NotImplementedError`;
other lifecycle hook errors, capability-selection errors, and selection-storage
errors propagate from their source. Classes without an `Interface` are still
created normally but are not added to the manager registries. When
`AUTOCREATE_GRAPHQL` is enabled,
`pending_graphql_interfaces` append happens after class creation and, for
interface-backed managers, after pre-hook, post-hook, capability selection,
`pending_attribute_initialization`, and `all_classes` registration. Every class
created by the metaclass is appended, including plain classes without an
`Interface`; downstream GraphQL bootstrap owns later filtering or failure
behavior. If class creation or any interface-backed setup step raises before the
settings check, `pending_graphql_interfaces` is not appended.
`read_only_classes` is a sibling registry populated by the read-only
lifecycle capability, not by `GeneralManagerMeta.__new__`; read-only lifecycle
creation appends generated read-only manager classes there and normal tests or
bootstrap cleanup may replace the list when restoring process state.

`ensure_attributes_initialized(manager_class, attribute_name=None)` installs
descriptor-backed fields from `manager_class.Interface.get_attributes()`.
Supplying `attribute_name` limits the success condition to that declared field:
unknown names, managers without an `Interface`, interfaces without
`get_attributes`, and interfaces whose read attributes raise
`NotImplementedError` return `False`. Other errors from `get_attributes()`
propagate. Probing an unknown public name may call `get_attributes()`, but it
does not cache attributes or install descriptors unless the name is declared.
Successful initialization stores the `dict[str, object]` interface attribute
mapping on the class-level `manager_class._attributes`, creates descriptors for
all declared fields, and removes the class from
`pending_attribute_initialization` when present. Mapping key order is preserved
when descriptors are installed. Empty mappings count as successful
initialization when no specific `attribute_name` was requested. Non-string keys
are not validated before descriptor installation; if `setattr()` rejects a key,
the original exception propagates, `_attributes` may already be cached,
descriptors from earlier keys may already be installed, and pending-initializer
removal is skipped because execution stops before that step. A later
`ensure_attributes_initialized(manager_class)` call sees the cached
`_attributes` mapping and retries descriptor creation for all keys; a targeted
call for a declared key also retries descriptor creation for all keys before
returning `True`. Manager instances also use `instance._attributes` for
resolved values; the shared attribute name is intentional compatibility
behavior.

Generated descriptors return `Interface.get_field_type(name)` when read on the
class. When read on an instance, they first call
`ensure_manager_is_valid(instance, name)`, then read
`instance._attributes[name]`. Callable attribute values are invoked with
`instance._interface` and are always treated as deferred evaluators; literal
callables must be wrapped in a non-callable container or exposed by a custom
descriptor path. Callable failures are wrapped in `AttributeEvaluationError`
whose message starts with `Error calling attribute {name}:`, with the original
exception chained as `__cause__`. Exceptions with a truthy
`preserve_attribute_evaluation_error` attribute, including
`ExcelValidationError`, are re-raised unchanged. Missing stored keys raise
`MissingAttributeError`, but missing `instance._attributes` or
`instance._interface` raises normal `AttributeError`. Invalidated managers raise
`InvalidManagerStateError`, and class-level field type lookup errors propagate
from the interface. Missing `_manager_state_valid` is treated as valid; a
missing invalidation reason falls back to `manager state is invalid`. Invalid
attribute reads render
`Cannot access attribute {attribute_name!r} on invalidated {ManagerName}: {reason}.`;
whole-manager checks render
`Cannot access invalidated {ManagerName}: {reason}.`.

`GeneralManagerMeta.__getattribute__` performs lazy descriptor installation
before class attribute reads whose names do not start with `_`, excluding
`Interface`, so a declared field can override inherited manager methods such as
`create`. `__getattr__` performs the same lazy installation for genuinely
missing class attributes and raises `AttributeError(name)` when the name is not
an interface-backed field. Descriptor installation overwrites existing
attributes with the same names, including explicit class attributes and
inherited methods. Generated descriptors implement only `__get__`: assigning the
same name on the class replaces the descriptor, assigning on an instance follows
normal non-data-descriptor shadowing rules, and descriptor reads do not cache
resolved values. Duplicate names are processed in order, so later duplicates
overwrite earlier descriptors. Non-string names or attribute iterables that fail
partway through propagate their original exception and may leave descriptors for
earlier names installed. A present but malformed `_interface` is passed to
callable attribute values unchanged; errors raised by that callable follow the
same preservation rule before otherwise being wrapped as
`AttributeEvaluationError`. Normal `GeneralManager` construction creates
`instance._interface` from `self.Interface(*args, **kwargs)`, and trusted ORM
hydration creates it through the interface's trusted hydration hook. The
descriptor does not check that the current `instance._interface` is an instance
of `new_class.Interface`; it passes the value currently stored on the instance.

The class registries are process-local mutable lists used by bootstrap, search,
GraphQL, tests, and read-only lifecycle wiring. Application code should treat
them as framework-owned; replacement or clearing is tolerated for tests and
advanced bootstrap integrations that restore process state afterward. Class
creation appends without deduplication. Descriptor initialization holds one
metaclass-level lock around checking/caching `_attributes`, calling
`get_attributes()`, installing descriptors, and removing the class from
`pending_attribute_initialization`; under that lock, `get_attributes()` is called
at most once for a class whose attributes are successfully cached. Other
registry mutation is not locked. Concurrent external clearing or replacement of
the registry lists while classes are being created or descriptors are being
initialized has no stronger guarantee than normal Python list assignment and
mutation semantics.

An empty attribute mapping means the interface has no descriptor-backed fields
to install. That still counts as initialized for bulk startup work because the
class no longer needs pending descriptor processing; targeted initialization for
a named field still returns `False` when the name is absent.

## Grouped managers

::: general_manager.manager.group_manager.GroupManager

`GroupManager` is the per-group object yielded by `GroupBucket`. Attribute
access first returns group-by key values, then lazily aggregates values from the
group's underlying bucket and caches the result. Cached aggregates are not
invalidated if the underlying bucket or group-key mapping is mutated later; they
are stored in the private `_grouped_data` dictionary under the requested
attribute name. Unsupported parameterized containers, such as `tuple[str, ...]`
and `set[str]`, raise `MissingGroupAttributeError` without caching a result.
Iteration yields keys from `manager_class.Interface.get_attributes()` first in
that mapping's order, then `GraphQLProperty` values declared directly on the
manager class in class-`__dict__` order; duplicate names are not filtered.

The explicit grouped-result API is `keys`, `members`, `count`, and
`sum(field)`. `keys` is a detached mapping of the configured grouping values;
`members` preserves the original managers rather than aggregating relations;
and `count` counts those members. `sum(field)` supports `int`, `float`,
`Decimal`, and `Measurement`, ignores null values, returns `None` when every
value is null, and rejects booleans and other nonnumeric fields.

`id`, empty buckets, and all-`None` inputs aggregate to `None`. Repeated manager
values with the same class and identification collapse to that manager;
distinct managers and bucket values are combined with `|`. Lists are
concatenated, dicts are merged with later values overwriting earlier keys,
strings are de-duplicated in encounter order and joined by `", "`, booleans use
`any()` before numeric handling, numeric (including `Decimal`) and
`Measurement` values are summed, and date/time values use `max()`. The
aggregation branch is chosen from
interface metadata or a `GraphQLProperty` return annotation, including inherited
properties, not from every runtime value. Mixed runtime values follow the
selected branch and may raise from that operation. Optional and `Annotated`
wrappers are unwrapped, and parameterized containers use their runtime class.
Ambiguous unions and unsupported annotations raise `MissingGroupAttributeError`.
`hash(group)` recursively freezes manager instances, mappings, lists, tuples,
and sets before hashing.
Mapping entries are sorted by their frozen key/value tuples, sets become
`frozenset` values, and the final hash is suitable only for unchanged
in-process group state, not as a persistent cross-process identifier. Missing
metadata or unsupported return annotations raise `MissingGroupAttributeError`;
errors from bucket iteration, attribute access, unioning, summing, merging, or
comparison propagate unchanged.

## Inputs and domains

### Calculation parameters

::: general_manager.manager.input.CalculationParameter

`CalculationParameter(type, *, required=False, default=None, min_value=None,
max_value=None, validator=None, normalizer=None, description=None,
validator_description=None, example=None)` declares a scalar applied to
each selected calculation. Import it from `general_manager` or
`general_manager.manager`. Supported types are `str`, `bool`, `int`, `float`,
`Decimal`, `date`, and `datetime`. Bounds, validation and normalization follow
`Input` semantics described below. An omitted optional value defaults to `None`
or the declared default; explicit `None` does not select the default. A required
parameter cannot have a non-`None` default. Unsupported types, contradictory
required/default declarations, and an enumerated input depending on a parameter
raise `InvalidCalculationParameterError` (a `TypeError`) from
`general_manager.manager.input`. Parameter values participate in calculation
identity and cache keys, but do not enumerate series. Optional public
descriptions and synthetic examples are available on the generated GraphQL
parameter input. A validator description requires a configured validator;
examples are validated and exposed only if representable by the native scalar.
See [targeted chat discovery](../howto/expose_via_graphql.md#document-a-parameter-for-targeted-chat-discovery).
Added in 0.95.0; public metadata arguments were added in 0.100.0.

`description` and `validator_description` are optional nonblank strings of at
most 512 characters; the latter requires `validator`. `example` must have the
exact declared Python type (strings are limited to 512 characters). At
declaration time the normalizer, bounds and validator check it; callback errors
or invalid metadata raise `InvalidCalculationParameterError`. Use synthetic
examples and callbacks safe to run at declaration time. GraphQL exposes the
description on its input field; targeted chat detail exposes a
`parameter_contract` with available validator text, static bounds and example
only when representable by the native GraphQL scalar. Metadata is opt-in.
`has_public_contract` returns whether a description, validator description or
non-`None` example was supplied.

`CalculationBucket.with_parameters(**parameters)` returns a new lazy bucket;
it retains filters, exclusions and ordering and merges the supplied values with
previous bindings, replacing matching names. An empty call returns a copy.
Unknown names raise `UnknownInputFieldError` (a `ValueError`) from
`general_manager.utils.filter_parser`. Required parameters missing or `None`
raise `MissingInputArgumentsError` on evaluation of a lazy population; normal
input conversion and validation errors also propagate. Explicitly empty buckets
remain empty. Rebinding reevaluates parameter-dependent property filters.
Parameters themselves cannot be used as filter or exclude operands. Counts and
pagination count selected series. The [recipe](../examples/graphql_queries.md#bind-calculation-series-parameters)
shows both Python and GraphQL use.

::: general_manager.manager.input.Input

`Input(type, possible_values=None, depends_on=None, *, required=True,
min_value=None, max_value=None, validator=None, normalizer=None)` is the public
descriptor used on calculation and custom interfaces. It stores the expected
Python class, optional static or callable allowed values, scalar bounds,
dependency names, and optional validation/normalization callbacks. Construction
does not check that static `possible_values` match `type`; value casting and
interface validation perform the runtime checks. Unless this section says a
detail belongs to an owning interface, the behavior described here is the public
contract for the exported `Input` and domain classes. Supported `type` values are
Python class objects that `issubclass(type, GeneralManager)` and
`isinstance(value, type)` can inspect. Manager-typed inputs declare a
`GeneralManager` subclass; manager instances are instances of that declared
manager class.

Parameterized `list[T]` and `typing.List[T]` declarations are also supported
for `T` equal to `str`, `bool`, `int`, `float`, `Decimal`, `date`, `datetime`,
`Measurement`, or a concrete `GeneralManager` subclass. They represent one
ordered constructor value, preserve duplicates, and do not add scalar bounds.
The outer list is required unless `required=False`; elements are always
non-null. The unparameterized `Input(list)` behavior remains unchanged, and
unsupported nested/nullable element types, non-list containers, and list bounds
raise the typed-collection validation errors rather than being expanded or
coerced implicitly. The typed-collection exception classes live in
`general_manager.manager.input` and are not additional package-root exports.

`Input.cast(value, identification=None, *, cache_context=None)` converts raw
values to the configured type and then normalizes them. `None` is returned
unchanged. `date` and `datetime` inputs accept native values and ISO strings;
`date` inputs convert native `datetime` values to `.date()`, while `datetime`
inputs convert native `date` values with `datetime.combine(value,
datetime.min.time())`. ISO strings are parsed by Python's
`date.fromisoformat()` or `datetime.fromisoformat()` exactly, including their
normal timezone-aware datetime behavior. Manager-typed inputs accept either a
mapping used as constructor keywords or a single value passed as `id`; existing
manager instances skip construction but still pass through normalization. The id
path constructs `manager_type(id=value)` and does not perform a query by itself.
Mappings, including mappings with an `id` key, are passed as
`manager_type(**mapping)`; invalid keywords and manager constructors that do not
accept `id` fail through the constructor's normal exception.
For a typed collection, `value` must be a Python `list`; each member is cast
with the existing scalar or manager input rules, then the whole list is passed
through the normalizer. The owning interface subsequently applies the
validator and possible-value checks. Null members and member
conversion failures raise `InvalidCollectionValueError` with the input name
and index. The returned collection and public identification are defensive
copies. A normalizer may therefore canonicalize an entire selection, while
`None` bypasses callbacks and `[]` remains a real empty selection. Manager
elements retain their dependency identities when the list is accessed.
For every other type, already-matching values pass through normalization and
non-matching values are converted with `type(value)`. Constructor errors
propagate unchanged. `Measurement` inputs accept the strings documented for
`Measurement.from_string()`.
`cast()` does not apply scalar bounds, possible-value membership checks, or the
validator callback; interface validation calls `validate_bounds()`, membership
validation, and `validate_with_callable()` separately. Conversion `ValueError`s,
constructor/callback `TypeError`s, and missing dependency `KeyError`s propagate.
`identification` is the current input-value mapping keyed by dependency input
name; `Input` only reads the dependency names declared on that input.

Callable `possible_values`, validators, and normalizers receive only declared
dependency values. Dependency names are supplied explicitly through `depends_on`
or inferred from non-variadic callback parameters. `resolve_possible_values()`
returns static values unchanged, invokes providers for the current dependency
context, and uses run-scoped caching only when a cache context and active
calculation run are present. Cache keys include the owner class, input field
name, and frozen declared dependency values; there is no cross-run invalidation.
Unhashable dependency values skip the run cache. Static possible values are
returned as the original object, not copied or materialized. The cache lives
only for the active `CalculationRunContext`; leaving that run ends the cache
lifetime.

Callback invocation follows each callback's signature. Dependency names are
inferred from callable `possible_values` in `Input(...)`, from `start`/`end`
callbacks in `Input.date_range(...)`, and from callable `query` in
`Input.from_manager_query(...)`. Validator and normalizer callbacks do not infer
dependencies by themselves; pass `depends_on` when they need other input values.
Names such as `value` or `domain` are not reserved during inference. Dependency
values are available as both positional values in declared dependency order and
named keyword values. Positional-only parameters consume positional values;
positional-or-keyword parameters consume positional values first and then named
values; keyword-only parameters consume named values; `*args` receives remaining
positional values; `**kwargs` receives remaining named values. Defaults are left
for Python to apply when no dependency value is supplied for that parameter.
Normalizers also receive the converted value before dependency values and may
accept a `domain` keyword containing the resolved possible values or `None`. For
example, with `depends_on=["project"]`, a validator `lambda value, project: ...`
gets the candidate first and the project second; a normalizer
`lambda value, project, domain=None: ...` gets the converted value, project, and
resolved possible-values object. Avoid naming dependencies `value` or `domain`
for normalizers unless you intentionally want Python-style positional binding to
win over the same keyword name.

`normalize(value, ...)` first applies static `InputDomain` normalization. Dynamic
possible values are resolved only when a custom normalizer exists; if the
resolved object is an `InputDomain`, dynamic-domain normalization then runs
before the custom normalizer. The `domain` keyword receives the resolved
possible-values object itself, including non-domain iterables or buckets, or
`None` when there are no possible values. A callable possible-values provider
that returns an `InputDomain` does not normalize values during `cast()` unless a
custom normalizer is present; this is intentional compatibility behavior.

`validate_bounds(value)` returns `True` for `None` only when `required=False`.
For non-`None` values it compares the value directly with configured scalar
bounds, so incompatible mixed types raise ordinary Python comparison errors.
`validate_with_callable(value, identification=None)` skips `None`, treats a
validator result of `None` as success, and propagates validator exceptions.
Validators receive the candidate value first, followed by declared dependency
values from `identification`. On `Input` itself, `validate_bounds(None)` is the
requiredness check; owning interfaces may combine it with their own input-shape
validation before calling the rest of the pipeline.

`Input.date_range(...)`, `Input.monthly_date(...)`, and
`Input.yearly_date(...)` build date inputs backed by `DateRangeDomain`;
`Input.from_manager_query(...)` builds manager inputs whose possible values come
from `.all()` or `.filter(**query)`. These helpers are stable public API.
`Input` does not define a public membership-validation helper for plain
iterables, buckets, or callable results; that validation belongs to the owning
interface. Static possible values that do not match the declared type therefore
fail only when an owning interface validates membership or a configured
normalizer/domain operation rejects them.

::: general_manager.manager.input.InputDomain

`InputDomain` is the base class for structured possible-value domains. It
provides `contains(value)`, `normalize(value)`, `metadata()`, and iteration.
The base class is intentionally not eagerly iterable and raises
`DomainIterationError`; use concrete domains or custom subclasses for finite
choices. The base `normalize()` is identity, base `metadata()` returns only
`{"kind": kind}`, `contains(value)` catches `TypeError` from membership and
returns `False`, and direct `value in domain` calls `__contains__` and can
propagate `DomainIterationError` from the base iterator or iteration errors from
subclasses.

::: general_manager.manager.input.NumericRangeDomain

`NumericRangeDomain(min_value, max_value, step=1)` represents an inclusive
finite numeric range for `int`, `float`, or `Decimal` values. It raises
`InvalidNumericRangeError` when `step <= 0` or `min_value > max_value`. Float
membership uses `max(1e-12, abs(step) * 1e-9)` tolerance, and decimal membership
uses `max(Decimal("1e-12"), abs(Decimal(str(step))) * Decimal("1e-9"))`, so
stepped ranges such as `0.0` to `0.3` by `0.1` behave predictably. Values inside
the bounds but not on the step sequence are rejected. If any bound, step, or
candidate is a `Decimal`, checks use decimal arithmetic and iteration yields
`Decimal` values. Otherwise, if any bound, step, or candidate is a `float`,
checks use float arithmetic and iteration yields floats. Pure integer ranges
yield integers. `bool` is not a documented numeric input type even though Python
may treat it as an integer at runtime; callers should not rely on bool-specific
behavior as part of this API.

::: general_manager.manager.input.DateRangeDomain

`DateRangeDomain(start, end, *, frequency="day", step=1)` represents an
inclusive finite date range. Supported frequencies are `day`, `week_end`,
`month_start`, `month_end`, `quarter_end`, `year_start`, and `year_end`.
Invalid bounds, non-positive steps, and unsupported frequencies raise
`InvalidDateRangeError`. Membership checks convert `datetime` values to their
date component, normalize non-daily candidates to the configured anchor, and
then require that anchored date to appear in the generated range. `week_end`
anchors to Sunday. Month and year steps advance by calendar months or years from
the current anchored date; quarter steps advance by three-month intervals.
Iteration starts at `normalize(start)` and stops when the next generated date
would be greater than the raw `end`, so unaligned starts may anchor before or
after the supplied start date and unaligned ends act as upper bounds. Examples:
`month_start` normalizes `2024-02-15` to `2024-02-01`; `month_end` normalizes it
to `2024-02-29`; `quarter_end` normalizes it to `2024-03-31`; `year_start`
normalizes it to `2024-01-01`; `year_end` normalizes it to `2024-12-31`.

## Buckets

::: general_manager.bucket.base_bucket.Bucket

`Bucket.with_instances(instances: Iterable[GeneralManagerType]) -> Bucket[GeneralManagerType]`
returns a bucket containing exactly the supplied manager instances. `instances`
must contain instances of the bucket's manager class; pass them in source
iteration order when the existing ordering matters. An empty iterable returns
an empty bucket. The base implementation starts from `none()` and unions the
instances, while concrete backends preserve the represented subset:
`DatabaseBucket` retains the supplied instances, order, and duplicates,
`RequestBucket` materializes the items without re-executing its request plan,
and `CalculationBucket` materializes the declared identifications while
retaining its filter, exclude, sort, and historical context. Database subsets
continue to use native Django `filter()` and `exclude()` semantics, including
exclusions whose conditions match different rows of a multivalued relation.

The method returns the concrete bucket family and raises the backend's existing
`TypeError` subclass for an instance from the wrong manager class. It raises
`HistoricalContextConflictError` when the bucket or an instance is used in an
incompatible historical context; a database bucket also requires each manager
identification to contain an `id` key. This backend-neutral contract is
available from GeneralManager 0.71.0 and is used by generated GraphQL
row-authorization flows. See the [bucket concept](../concepts/models_entities.md#buckets),
[authorization how-to](../howto/expose_via_graphql.md#preserve-an-exact-authorized-subset),
and [permission recipe](../examples/permission_cookbook.md#preserve-an-authorized-bucket-subset).

## Projected reads

The projected-read methods and their four validation exceptions are public from
GeneralManager 0.74.0 onward.

`Bucket.values(*fields: str) -> tuple[dict[str, object], ...]` returns a fully
materialized tuple of ordinary dictionaries in bucket iteration order. The
tuple-style and flat forms of `values_list()` are:

```python
def values(self, *fields: str) -> tuple[dict[str, object], ...]: ...

@overload
def values_list(
    self,
    *fields: str,
    flat: Literal[False] = False,
) -> tuple[tuple[object, ...], ...]: ...

@overload
def values_list(
    self,
    *fields: str,
    flat: Literal[True],
) -> tuple[object, ...]: ...
```

For example, `bucket.values("date", "revenue")` returns
`({"date": date(...), "revenue": Measurement(...)}, ...)`, while
`bucket.values_list("date", "revenue")` returns
`((date(...), Measurement(...)), ...)` and
`bucket.values_list("date", flat=True)` returns `(date(...), ...)`. The
`values()` dictionaries are newly created on every call, including a run-cache
hit. `values_list()` returns materialized tuple containers; tuple-style rows
are immutable tuples, and a same-run cache hit may reuse a canonical inner row
tuple, so inner-tuple identity is not part of the contract. These are shallow
snapshots: attribute values are not deep-copied, so mutable domain values retain
the identity and mutation semantics of normal manager access.

Fields must be explicit names from `manager_class.Interface.get_attributes()`
or names of declared `GraphQLProperty` values. Backend column names, request
payload paths, arbitrary properties, and private attributes are not a public
projection namespace. At least one field is required, and duplicate names are
rejected. Validation runs before historical checks, cache access, or bucket
evaluation, in this order: no fields (`EmptyProjectionFieldsError`),
non-string fields (`TypeError`), duplicates
(`DuplicateProjectionFieldError`), unknown names
(`UnknownProjectionFieldError`), a non-boolean `flat` (`TypeError`), and
`flat=True` with anything other than one field
(`FlatProjectionFieldCountError`). The four semantic exception classes are
stable imports from `general_manager.bucket`; their constructor details and
message text are diagnostic rather than inspection contracts. After validation,
normalizer, descriptor, property, ORM conversion, request-schema, and
historical-check exceptions propagate unchanged.

Eligible backends use an all-or-nothing native plan: `DatabaseBucket` can read
safe concrete non-relation scalars and logical measurement fields,
`CalculationBucket` can read declared calculation inputs, and `RequestBucket`
can read declared input/request fields from a raw request plan or snapshot.
Any relation, unsafe descriptor, `GraphQLProperty`, mixed field set, or
manager-only materialized request bucket makes the whole call use portable
manager iteration. Custom buckets and `GroupBucket` use that same portable
behavior; grouped projections read existing `GroupManager` rows and never
flatten group members. Native and portable paths preserve source order,
ordinary attribute values, dependency tracking, and the bucket's historical
context. Historical compatibility is checked before projection reuse, and a
historical database bucket reads its selected historical rows rather than live
data.

Buckets are not independently permission-aware. GraphQL and other callers must
authorize before terminal bucket operations; projection evaluates exactly the
supplied bucket and does not rebuild a broader query or accept a `user`,
`info`, permission object, or implicit authorization lookup. An authorized
subset remains restricted, while an unrestricted bucket has the same
authorization characteristics as iterating that bucket.

::: general_manager.bucket.projection.EmptyProjectionFieldsError

::: general_manager.bucket.projection.DuplicateProjectionFieldError

::: general_manager.bucket.projection.UnknownProjectionFieldError

::: general_manager.bucket.projection.FlatProjectionFieldCountError

::: general_manager.bucket.database_bucket.DatabaseBucket

`DatabaseBucket` is the ORM-backed collection returned by database and
existing-model managers. It keeps Django queryset laziness for builder methods
such as `filter()`, `exclude()`, `all()`, `sort()`, and slicing, then wraps model
rows as the configured manager class when terminal operations evaluate the
query. The constructor accepts a Django `QuerySet`, the manager class, optional
filter/exclude snapshots, optional `search_date`, and the run-scoped cache
flag. Use `sort(*signed_fields)` for ordering; its signed state is private to
derived buckets and snapshots. Those lookup snapshots are copied into bucket-owned
dictionaries, so mutating the original mappings after construction does not
change the bucket.

Common cookbook patterns:

```python
active = Project.filter(status="active")
first = active.sort("name").first()
total = active.count()

if first is not None and first in active:
    visible_names = [project.name for project in active[0:10]]
```

`count()` and `len(bucket)` return the queryset count unless a safe run-scoped
snapshot already exists. `first()`, `last()`, scalar indexing, iteration, and
membership checks record the effective dependency before reading rows; membership
uses the candidate manager's `identification["id"]` or a model instance's
primary key and returns `False` for unsaved objects. Python-only
`@graph_ql_property` filters and sorts are supported only when the property is
marked filterable or sortable; non-filterable properties raise
`NonFilterablePropertyError`, non-sortable properties raise
`NonSortablePropertyError`, invalid query annotations raise
`InvalidQueryAnnotationTypeError`, and rejected ORM filter/order expressions are
wrapped as `QuerysetFilteringError` or `QuerysetOrderingError`.

Run-scoped reuse is conservative. Database buckets bypass snapshot reuse for
select-for-update, combined, distinct, prefetch-related, deferred-field, invalid,
or oversized queryset shapes. When a safe row snapshot exists, terminal helpers
reuse trusted ORM rows; otherwise they can reuse cached primary keys or evaluate
the queryset normally. Historical buckets pass `search_date` into constructed
managers and only trust ORM rows that expose history state. Pickled bucket
snapshots store primary keys in queryset order, reject duplicate primary keys,
and restore by filtering those primary keys through the original model/database
alias while preserving the snapshot order. `filter()` and `exclude()` copy their
stored lookup snapshots before appending new lookups, and `get()` only answers
cached snapshots for single-key `pk` or `id` lookups. Python-only property sorts
materialize candidate rows, sort them in memory, then preserve the materialized
order with a Django `Case` annotation. Combining database buckets with `|`
requires the same bucket type, manager class, and `search_date`; union buckets
disable run-scoped result reuse. `none()` keeps the same manager, filter/exclude
snapshots, search date, sort metadata, and cache flag while replacing the
queryset with an empty queryset.

::: general_manager.bucket.group_bucket.GroupBucket

`GroupBucket` is the grouped view returned by `bucket.group_by(...)`. It
materializes one `GroupManager` per distinct tuple of group-by values from the
source bucket. Group keys must be strings listed by the manager interface's
attributes; non-string keys raise `InvalidGroupByKeyTypeError`, and unknown keys
raise `UnknownGroupByKeyError`. Group values are frozen into hashable identities
so manager-valued keys compare by manager class plus sorted identification
items, lists and tuples compare by element identities, sets compare as
frozensets, mapping values compare by recursively frozen key/value pairs sorted
by `repr`, and other values use their raw hashable value. Groups are emitted in
`str(group_by_value)` sort order. Equality ignores that order and compares the
set of groups plus manager class and grouping-key tuple. Pickle reconstruction
uses `(GroupBucket, (manager_class, group_by_keys, basis_data))`, rebuilding
groups from the stored basis bucket.

For manager-valued group keys, the source bucket slice is rebuilt with relation
lookups derived from the grouped manager identification. Attribute metadata
`filter_lookup` is used when present; otherwise the group key name is used.
`filter(**lookups)` and `exclude(**lookups)` delegate to the underlying basis
bucket and then rebuild the grouped view. `get(**lookups)` returns the first
matching group after that filtering step and raises `GroupItemNotFoundError`
when no group remains; it does not enforce uniqueness. `first()` and `last()`
return a group or `None`, while `count()` and `len(bucket)` count groups.

Scalar indexing returns a `GroupManager`. Slicing unions the selected groups'
underlying basis buckets and returns a new `GroupBucket`; an empty slice returns
an empty `GroupBucket`, and non-int/non-slice indexes raise
`InvalidGroupBucketIndexError`. `all()` returns `self`. `none()` returns a new
empty grouped bucket with the same manager class and grouping keys. Membership
checks test whether the supplied manager instance is present in the underlying
basis bucket, not whether a matching group key exists.

`sort(*fields)` sorts the current groups in memory by signed attribute names,
where a leading `-` makes that field descending. It returns a new grouped bucket
with the same basis bucket and sorted group list. Null values remain last in
either direction. The `|`
operator combines compatible grouped buckets by unioning their basis buckets and
regrouping; operands must be `GroupBucket` instances of the same concrete class,
manager class, and grouping-key tuple. Mismatches raise
`GroupBucketTypeMismatchError`, `GroupBucketManagerMismatchError`, or
`GroupBucketKeysMismatchError`.

::: general_manager.bucket.calculation_bucket.CalculationBucket

`CalculationBucket` is the lazy collection behind calculation-manager
`all()`, `filter()`, and `exclude()`. It stores raw filter/exclude definitions,
parses them against calculation inputs and derived GraphQL properties, and
materializes combinations only when iterated, counted, indexed, or converted to
text. `all()` returns an independent copy. `filter(**kwargs)` and
`exclude(**kwargs)` return new buckets with additional lookup definitions. Keys
use `field` or `field__lookup`; Python-level lookup operators are `exact`, `lt`,
`lte`, `gt`, `gte`, `contains`, `startswith`, `endswith`, and `in`. Manager-typed
inputs can be filtered by the manager object, by `<input>_id`, or by nested
manager lookups such as `project__name__startswith`. These filters and exclusions
apply whether `possible_values` returns a bucket or an iterable of managers
(such as a list). Generated reverse calculation relations retain their parent
filter in both cases, including when the relation is paginated in GraphQL.
Derived GraphQL properties
can be filtered with the same Python lookup operators and do not use the
database-bucket filterable marker. Unknown filter or exclude fields raise
`UnknownInputFieldError` from `general_manager.utils.filter_parser`.

Terminal helpers mirror the other bucket types: `first()` and `last()` return a
manager or `None`, `get(**kwargs)` requires exactly one match and raises
`MissingCalculationMatchError` or `MultipleCalculationMatchError` otherwise,
`count()` and `len(bucket)` count generated combinations, scalar indexing
returns a manager instance, slicing returns a new bucket with cached
combinations, and `none()` returns an empty bucket with the same manager class
and ordering while clearing raw and parsed filters/excludes. Sorting accepts
signed fields such as `sort("name", "-created_at")` and can sort either raw
inputs or declared sortable computed properties. Null values remain last in
either direction. Mixed scalar values order by category—booleans, numbers,
temporal values, strings, then bytes—without parsing date-looking strings or
coercing exact numeric values to floats; unsupported runtime value domains
raise `TypeError`.
Invalid calculation interfaces raise
`InvalidCalculationInterfaceError`, incompatible bucket unions raise
`IncompatibleBucketTypeError` or `IncompatibleBucketManagerError`, cyclic input
dependencies raise `CyclicDependencyError`, and required inputs without an
iterable or bucket-backed domain raise `InvalidPossibleValuesError`.

The `|` operator is a compatibility merge for calculation buckets, not a
materialized set union. Combining two compatible `CalculationBucket` instances
keeps only filter and exclude definitions that exist with equal values on both
operands, producing a bucket for their common constraints. Passing a same-class
manager instance first converts that instance into an `id__in=[identification]`
filter bucket before applying the same common-constraint merge.

`generate_combinations()`, `topological_sort_inputs()`, `get_possible_values()`,
and `transform_properties_to_input_fields()` are framework helpers. They remain
callable for advanced integrations, but application code should usually use
`all()`, `filter()`, `exclude()`, `sort()`, and terminal helpers instead.
`SortedFilters` is an internal typed partition of parsed filters used during
combination generation and is not a user-facing extension point.

::: general_manager.bucket.request_bucket.RequestBucket

`RequestBucket` is the lazy collection returned by request-backed managers.
`filter()`, `exclude()`, and `all()` preserve the configured request operation
for lazy request-plan buckets, even after iteration caches the fetched items.
Buckets built from concrete items, such as slices, unions, and `none()`, have no
request plan; their follow-up `filter()` and `exclude()` calls validate the same
request lookup rules and then operate on the contained manager instances in
memory. Missing attributes do not match materialized filters. These methods
return `RequestBucket` instances. Materialized `filter()` combines lookup keys
with AND semantics; each materialized `exclude()` call removes an item only when
all lookups from that call match. Lazy buckets preserve these call groups too:
every independently representable binding is pushed to the request, while a
conflicting binding becomes a local predicate only when its declaration explicitly
allows a readable local fallback. Unrepresentable conflicts fail during planning,
so repeated lookup names are never overwritten. Lookup suffix
semantics come from request filters: bare or unknown suffixes are exact matches,
supported suffixes include comparisons, `contains`, `icontains`, `in`, and
`isnull`, and incompatible comparisons return `False`.
The constructor accepts the manager class, request interface class, operation
name, optional request plan, optional filter/exclude lookup maps, optional
serialized manager items, and optional raw request payloads. Lookup maps are
copied into bucket-owned dictionaries. Supplying
`items` creates a concrete manager-item bucket; supplying `raw_items` rebuilds
manager instances from `extract_identification()` and installs each raw payload
as the manager interface's request payload cache.
Lazy `filter()`, `exclude()`, and `all()` compile a new request plan and can
raise the same lookup validation and planning errors as the request query
capability, including unknown or unsupported filters, unsupported exclude
lookups, required local fallbacks, fragment conflicts, and unsupported request
locations. Any method that materializes a lazy bucket, including iteration,
`len()`, `count()`, `first()`, `last()`, `get()`, indexing, slicing, membership,
sorting, equality against a concrete bucket, and concrete follow-up filters, can
propagate request execution, response-shape, permission, and validation errors
from the underlying request interface.

Concrete buckets keep the source `operation_name` as metadata even though they no
longer have a request plan. Unioning request buckets or adding a single manager
instance also produces a concrete item bucket; incompatible bucket types raise
`RequestBucketTypeMismatchError`, and request buckets for different manager
classes raise `RequestBucketManagerMismatchError`.
Only `bucket | other` is implemented here; `manager | bucket` follows the
manager's own union behavior. Union order is left items followed by right items,
with duplicate complete manager identities removed. Equality compares manager class and operation
name first; when both sides still have request plans it compares plan plus
compiled filters/excludes, otherwise it materializes and compares the ordered
sequence of each item’s `identification` mapping.
`sort(*fields)` materializes the bucket and accepts signed attribute paths, such
as `sort("name", "-updated_at")`. It raises
`RequestBucketSortAttributeError` when an item lacks a requested attribute.
Null values remain last in either direction; heterogeneous scalar values use
the category order booleans, numbers, temporal values, strings, then bytes;
date-looking strings are not parsed. Unsupported runtime domains raise
`TypeError`.

Pickle-restored buckets keep their operation name and request plan metadata, but
unpickling does not execute a request. Iteration after unpickling uses whatever
items were serialized, and serialized raw payloads are reinstalled on rebuilt
manager instances for field reads. Follow-up `filter()`, `exclude()`, or
`all()` calls on a restored bucket with a request plan compile a new lazy
request bucket. If neither serializable manager items nor raw payloads were
stored, iteration after unpickling yields the empty serialized item set even
when request-plan metadata is present. Normal pickle failures for unserializable
manager instances propagate from Python's pickle machinery.

`get()` requires exactly one represented result and raises
`RequestSingleItemRequiredError` for zero or multiple rows. A request-plan bucket
with one row also raises `RequestIncompleteResultError` when it cannot establish
global uniqueness: `total_count` must be supplied and equal the fetched response
length. This intentionally rejects legacy adapters that omit a total. Use the
configured detail read, an explicit materialized subset, or `first()` when
global uniqueness is not needed. `count()` and `len()` both describe represented
rows. The optional `total_count` property exposes the upstream response total
separately, and becomes `None` after local filtering changes membership. Local
fallback predicates reject partial remote pages with
`RequestLocalPaginationUnsupportedError` when the upstream `total_count` does
not match the returned item count.
When a normalized request response explicitly supplies positive `page` and
`page_size` coordinates, `upstream_page` and `upstream_page_size` retain that
source provenance until a concrete membership-changing operation creates a
local subset. These coordinates do not make an unknown response total complete.
Slices, unions, and `none()` are concrete buckets whose count is their concrete
item count; `all()` always returns a new bucket rather than `self`.
`__contains__` checks complete materialized manager identity, including concrete
manager class and snapshot context.

## Rules

::: general_manager.rule.rule.Rule

`Rule(func, custom_error_message=None, ignore_if_none=True)` returns the
predicate result from `evaluate(manager)` as `True`, `False`, or `None` when a
referenced value is skipped. After `False`, `get_error_message()` returns a
non-empty `dict[str, str]`: handler-derived messages when available, a
variable-keyed combination fallback otherwise, or Django's `"__all__"` key for
a variable-free predicate. A custom message is retained by the fallback.
Calling `get_error_message()` before evaluation or after a passing/skipped
evaluation returns `None`.

`custom_error_message` may be static or contain optional placeholders for any
subset of predicate variables, such as `{project.name}`. Placeholders support
only dot-separated Python identifiers; they read attributes and do not call
methods. Syntax and predicate roots are validated at `Rule` construction.
Dotted paths are validated against manager schemas during shared manager
startup for normal application managers. Late-created managers validate on
their first eligible public use after app readiness, before CRUD or field
evaluation. Invalid syntax, unrelated roots, and unknown or non-traversable
paths raise `InvalidErrorTemplateError`. Calls, indexes, conversions, format
specifications, filters, arbitrary expressions, and literal-brace escaping are
unsupported. With `ignore_if_none=False`, an intermediate or final `None`
renders as `"None"` when a failed rule is formatted. Templates do not change
the existing variable or non-field keys to which error output is attached.

The deprecated `MissingErrorTemplateVariableError` remains importable directly
from `general_manager.rule.rule` for compatibility, but omitted placeholders no
longer raise it. Documented custom or built-in handler exceptions propagate
unchanged. The defensive
`ErrorMessageGenerationError` applies only if internal state records failure
without retaining the evaluated input. The non-empty failed-rule fallback is
guaranteed from 0.62.2.
See the [task guide](../howto/write_validation_rules.md) and
[cookbook recipe](../examples/rule_validation.md).

`BaseRuleHandler.handle(node, left, right, op, var_values, rule)` is called by
`Rule` while explaining a failed predicate. It returns `{variable: message}` and
does not re-run or decide validation. Custom handlers should set
`function_name` to a non-empty string; duplicate names replace earlier
registrations from `RULE_HANDLERS` in order. `RULE_HANDLERS` entries must be
dotted import paths to `BaseRuleHandler` subclasses; import errors,
non-subclasses, invalid `function_name` values, and constructor errors surface
during `Rule` construction.

::: general_manager.rule.handler.BaseRuleHandler

::: general_manager.rule.handler.InvalidFunctionNodeError

::: general_manager.rule.handler.InvalidLenThresholdError

::: general_manager.rule.handler.InvalidNumericThresholdError

::: general_manager.rule.handler.NonEmptyIterableError

::: general_manager.rule.handler.NumericIterableError

::: general_manager.rule.rule.InvalidRuleHandlerConfigurationError

::: general_manager.rule.rule.InvalidErrorTemplateError
