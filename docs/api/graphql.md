# GraphQL API

GeneralManager builds GraphQL types, queries and mutations from registered
managers and their interfaces. Start with [exposing a manager](../howto/expose_via_graphql.md)
for a complete query and update; use this page for exact schema contracts.

| Task | Reference section |
| --- | --- |
| Create, update or delete a record | [Generated CRUD mutations](#generated-crud-mutation-contract) |
| Pass native record identities | [Identifier scalars](#identifier-scalar-contract) |
| Require a stored record key | [Required primary key outputs](#required-primary-key-outputs) |
| Supply calculation inputs | [Typed lists](#typed-calculation-list-arguments) and [manager inputs](#manager-typed-calculation-input-filters) |
| Sort or aggregate collections | [Sorting](#compound-list-sorting) and [grouped sums](#explicit-grouped-result-sums) |
| Read an earlier snapshot | [Historical queries](#historical-queries-with-asof) |
| Receive change notifications | [Commit-bound delivery](#commit-bound-websocket-delivery) and [subscription authorization](#detail-subscription-authorization) |
| Upload files | [File uploads](#file-uploads) |

Generated resolvers apply manager and field permissions in the request context.
See [where permissions run](../concepts/permission/index.md#where-permissions-run)
before using a custom resolver or invoking Python managers directly.

## Required primary key outputs

`GeneralManager.graphql_non_null_primary_key: ClassVar[bool] = False` is a
class-level schema option. Set it to `True` on a manager before schema
construction to opt in. Since 0.100.1, the generated record field is `ID!` only for an identified,
non-derived, concrete scalar Django primary key that is non-null and has no
additional field read gate, delegated permission, or unknown permission
implementation. Otherwise the field retains its existing nullable mapping.
Virtual composite keys and foreign keys serving as primary keys stay nullable.
Group fields, ordinary foreign keys,
computed identifiers and calculation/request inputs are unaffected.

This changes schema nullability, so regenerate schema-derived clients and
check assumptions when opting in. It does not change write or read permissions.
An unreadable required-key record resolves to `null` on a nullable singular
relation or a nullable direct record field of an output value or mutation.
An authorized mutation can therefore return `success: true` with a null record.
In a `GraphQLType`, use `record: Project | None` to allow that outcome.
With `record: Project`, the non-null wrapper prevents the early record check.
Selecting an unreadable required ID then raises a GraphQL error and propagates
null to the nearest nullable parent. Selecting only nullable fields may return
an object with null fields. See the
[concept](../concepts/graphql/schema_autogen.md#identity-fields),
[setup guide](../howto/expose_via_graphql.md#require-a-stored-primary-key), and
[introspection recipe](../examples/graphql_queries.md#inspect-a-required-primary-key).

## Calculation series parameters

Generated root and reverse calculation list fields with declared
`CalculationParameter` fields accept `parameters: <Manager>Parameters`.
The generated input contains the declared scalar fields, using GraphQL's type
mapping and camel-case names. The input argument is non-null if any field is
required, and required fields are non-null. Parameter names are omitted from
filter, sorting, and grouping options. Detail queries continue to accept flat
constructor arguments. Calculations without parameters retain their previous
schema. This list argument was added in 0.95.0.

Parameters bind before filters, grouping, sorting, and pagination; they do not
expand the selected population or bypass permissions. Supplying nonempty parameters to an authorized, materialized rather than lazy
calculation relation raises a GraphQL error with
`Parameters require a lazy calculation relation.` Required and scalar input
errors are also reported through GraphQL. See the
[task guide](../howto/expose_via_graphql.md#bind-parameters-to-a-calculation-list),
[recipe](../examples/graphql_queries.md#bind-calculation-series-parameters),
and [Python contract](core.md#calculation-parameters).

## Typed calculation list arguments

`Input(list[T])` generates a required list with non-null elements;
`Input(list[T], required=False)` generates a nullable list with non-null elements.
The descriptor introduces no `default` or `default_factory` option. Optional
omission and explicit `null` both mean `None`; `[]` remains a valid empty list.

| Input declaration | Detail argument |
| --- | --- |
| `values = Input(list[int])` | `values: [Int!]!` |
| `values = Input(list[int], required=False)` | `values: [Int!]` |
| `employees = Input(list[Employee], required=False)` | `employeesId: [ID!]` for a single-ID manager |

The existing `<input>_id` convention is retained even for collections, so Python
`employees_id` becomes `employeesId`. Manager lists use the existing ID mapping
or, for composite constructors, a list of the generated structured
`...MutationInput` type. Nested constructor references use the same list mapping.
IDs retain exact integer/string/UUID identity; supply large integer identities as
ID strings. Ordinary business integers remain `Int`, not `ID`.

GraphQL applies normal scalar and list coercion, including singleton-to-list
coercion. Python constructors require an explicit list. Null elements are rejected.
Generated input-value outputs expose native scalar lists or lists of manager
objects. The owning field retains its read-permission check; manager-list outputs
omit members denied by their manager-level read gate while preserving the order
and duplicates of permitted members. Existing KPI properties are unchanged.
Collection constructor arguments do not introduce new GraphQL list-filter fields.

See [typed list semantics](../concepts/interfaces/computed_data_interfaces.md#typed-list-inputs)
and the [executable summary recipe](../examples/collection_inputs.md).

::: general_manager.api.graphql.GraphQL

::: general_manager.api.graphql.MeasurementType

::: general_manager.api.graphql.MeasurementScalar

::: general_manager.api.graphql.BigIntScalar

::: general_manager.api.graphql_type.GraphQLType

::: general_manager.api.graphql_errors.PublicGraphQLError

`PublicGraphQLError(message: str, *, code: str)` constructs a GraphQL error for
an intentionally public application failure. `message` is exposed unchanged to
the client. The required keyword-only `code` is stored as the complete
`extensions` mapping: `{"code": code}`. Construction returns a
`PublicGraphQLError` instance, which is also a `graphql.GraphQLError`; it does
not perform code-format validation or sanitize the supplied message. Callers
are responsible for ensuring both values are safe and stable. Import the class
from `general_manager.api`, not its implementation module.

The constructor has no GeneralManager-specific failure path. Normal Python and
`GraphQLError` constructor errors propagate if callers pass incompatible values.
When raised inside a GeneralManager-generated mutation or a mutation registered
with `@graph_ql_mutation`, the same error instance, message, and extensions are
preserved.

Compatibility: this stable export was added in GeneralManager 0.63.0. In the
same release, plain `ValueError` stopped producing public `BAD_USER_INPUT`
messages at GeneralManager mutation boundaries; use `PublicGraphQLError` for an
application code or Django `ValidationError` for validation details.

Stable imports from `general_manager.api` include `GraphQL`,
`MeasurementType`, `MeasurementScalar`, `PublicGraphQLError`,
`bulk_data_change_notifications`, and the file-upload contracts documented
below. Stable imports from
`general_manager.api.graphql` are limited to the compatibility exports `GraphQL`,
`MeasurementType`, `MeasurementScalar`, and `BigIntScalar`. The implementation keeps lower-level helpers,
constants, pagination types, permission-plan adapters, and exception mappers in
extracted submodules; those submodules are private implementation details and
are not stable import paths. Some internal types may still appear in generated
reference pages or type-checker-visible implementation annotations when they are
part of generated GraphQL plumbing; that visibility does not make them public
import targets.

Import `GraphQLType` from the package root to declare a structured GraphQL value.

```python
from general_manager import GraphQLType
```

Its concrete subclasses are frozen dataclass-style values whose annotated
fields become GraphQL output fields. Python required and optional annotations
and the supported `list`, `tuple[T, ...]`, and `set` shapes determine GraphQL
nullability. Use them as direct, optional, or collection return values from
`@graph_ql_property` and as arguments to custom mutations. Import declarations
during startup so they are registered before schema construction.

The manager owning the `@graph_ql_property` controls access to the returned
value. A nested `GeneralManager` field keeps its manager-level read permission
checks, while plain scalar fields and nested `GraphQLType` fields have no
independent permission boundary. Applications should omit or pre-authorize
sensitive values before returning an output value.

Concrete subclasses use the dataclass-generated constructor: each annotated
field with `init=True` is a constructor parameter, defaults follow standard
dataclass rules, and `ClassVar` fields are not constructor or GraphQL fields.
Instances are frozen; assigning to a field raises `dataclasses.FrozenInstanceError`.
Invalid annotations fail schema generation with a field-specific `TypeError`,
and duplicate or colliding output declarations fail with `ValueError` before
the live GraphQL registries are mutated. The output-type contract is available
from GeneralManager 0.75.0. See the [concept](../concepts/graphql/schema_autogen.md#output-only-value-types),
[how-to](../howto/expose_via_graphql.md#return-output-only-graphql-types), and
[cookbook recipe](../examples/graphql_output_types.md) for directly usable
examples.

During schema assembly, `GraphQL.create_graphql_output_type(output_class: type[GraphQLType]) -> type[graphene.ObjectType]` generates and
registers the Graphene object for one declaration. It returns the existing
generated type when the same declaration is already registered. Invalid
annotations raise `TypeError`; duplicate declarations and registry or schema
name collisions raise `ValueError` before registry state is changed. This is
bootstrap plumbing rather than the application-facing registration API: define
`GraphQLType` subclasses and import their module before startup schema
construction.

Native output fields can declare identities with
`dataclasses.field(metadata={"is_identifier": True})`. The flag must be a
boolean; missing or `False` metadata preserves existing scalar mapping.
Marked `int`, `str`, and `UUID` fields use `ID`, including flat homogeneous
`list[T]`, `set[T]`, and `tuple[T, ...]` collections. Required/optional field
and element annotations retain their existing nullability: `int` becomes
`ID!`, `int | None` becomes `ID`, `list[int]` becomes `[ID!]!`, and
`list[int | None] | None` becomes `[ID]`. Resolver annotations, frozen Python
values, defaults, and constructors stay native; only GraphQL serializes them
as identity strings. Field names never imply identity.

Unlike manager-property identity hints, output declarations keep their strict
annotation rules: fixed tuples, `Annotated`, nested identity collections,
ambiguous unions, bool/float/object/manager/measurement identities, and
Graphene scalar annotations are rejected. Invalid flags and unsupported
identity annotations fail schema generation with a field-specific `TypeError`
before the generated output type is registered. Unmarked UUID fields remain
unsupported by the ordinary output scalar allowlist.

This field metadata contract is independent of the owning property's
`is_identifier` option. Keep an object-returning property unmarked and declare
the identity fields inside its `GraphQLType`. Opting in changes
`Int`/`String` fields to
`ID` and integer JSON values to strings; regenerate client types and treat
IDs as opaque strings, preserving significant leading zeros.

## Identifier scalar contract

Generated ORM primary-key fields and raw foreign-key reference fields use
GraphQL `ID`, whether their stored values are integers, UUIDs, or strings. A
primary key named `code` therefore appears as `code: ID`; a scalar foreign-key
alias such as `owner_id` appears as `ownerId: ID`. Returned ID values serialize
as JSON strings, including integer-backed IDs. Single manager relations remain
object fields, and collection relations retain their paginated object shape.
Scalar reference lists, such as mutation inputs for related managers, use
`[ID]`; references to managers with composite inputs use structured inputs.

For `to_field` relations, the raw reference ID carries the referenced field's
value, while the related object's ID carries its primary key. A structured
manager reference supplies the constructor PK and business inputs; the write
stores the relation's actual target-field value.

Identity comes from interface metadata derived from actual Django fields, not
from a field's name. ORM descriptors mark scalar identities with
`is_identifier`, primary keys with `is_primary_key`, and auto-increment keys
with `is_auto_primary_key`. These flags preserve the native Python `type` and
scalar hints such as `graphql_scalar="bigint"`. An ordinary integer field
named `external_id`, or a calculation/request composite business input named
`id`, keeps its native GraphQL scalar.

`graph_ql_property(..., is_identifier: bool = False)` adds an explicit native
identity contract. With `is_identifier=True`, supported return annotations are
`int`, `str`, `UUID`, and homogeneous `list[T]`, `set[T]`, or `tuple` collections
of those types (including `tuple[T, ...]` and fixed homogeneous tuples).
`Annotated` and optional wrappers are supported, including nullable elements.
Generated fields are nullable `ID` / `[ID]`, preserving manager-property
nullability. Values serialize as strings only at the GraphQL boundary, without
changing the resolver annotation, Python/cache values, or Bucket projections.

The descriptor exposes `is_identifier` alongside `graphql_type_hint` through
`Interface.get_graph_ql_properties()`. Treat metadata as read-only after class
definition. Filterable declared identities use that flag for equality/`exact`
(`ID`) and membership (`[ID]`) input scalars; ordered comparisons retain the
native type and existing backend filter semantics. The flag does not enable
filtering or supply a query annotation. Global search consumes the same
metadata for configured property filters, using the validated native element
type and standard `Input.cast()` conversion. No source ORM field is inferred.

Unsupported identity annotations fail schema generation with a field-specific
`TypeError`: booleans, floats, untyped collections, nested collections,
heterogeneous tuples, ambiguous unions, manager objects, measurements, and
output value objects are unsupported. Declare the native key type, rather than
`graphene.ID`. The flag defaults to `False`, so existing property schemas remain
unchanged until an application opts in. Opting in changes the schema scalar and
JSON value type for integer identities; regenerate client types and keep IDs
as opaque strings, including significant leading zeros.

Equality and exact filters for a scalar identity use `ID`; membership filters
use `[ID]`. This also applies to non-`id` primary-key names and raw foreign-key
aliases. Ordered comparisons retain the native scalar and its hints. Python
manager identifications and database values keep their configured types;
GraphQL conversion does not change storage or replace interface input
configuration. UUID and string ORM keys still require an explicit constructor
input such as `input_fields = {"id": Input(UUID)}` or
`input_fields = {"id": Input(str)}`.

When migrating clients, change affected variable declarations from `Int` or
`String` to `ID`, and their list equivalents to `[ID]`, preserving nullability.
Regenerate schema-derived client types and update equality checks, application
state, and normalized cache keys to use the returned strings consistently.
Keep IDs as opaque strings; numeric coercion can lose large integer precision
and cannot represent UUID or string keys. Native business scalars and range
variables retain their existing types. See the [migration steps and input
configuration](../howto/expose_via_graphql.md#filter-by-identifier).

For a business field named `id` that older schemas incorrectly classified as
an identifier, use its native scalar for equality and membership variables,
such as `Int` and `[Int]`. Its existing `exact`, `in`, and range filter operators
remain available; the field name alone does not select `ID`.

Check required create arguments as well: removing `NOT_PROVIDED` from schema
defaults means a required field without a real default requires a non-null
variable declaration, such as `$budget: MeasurementScalar!`, even when the
variables object always supplies a value.

## Generated CRUD mutation contract

`GeneralManager.__graphql_mutations__: ClassVar[set[str] | frozenset[str]]` controls
which generated CRUD mutation fields may be registered for that manager.
When no allowlist is declared, `GENERAL_MANAGER["GRAPHQL_MUTATIONS_ENABLED"]`
controls the default (`True` exposes all three, `False` exposes none). Assign a set or
frozenset containing any subset of these lower-case operation names; an empty
set disables all generated CRUD. For example, `__graphql_mutations__ = {"create",
"delete"}` omits generated updates only. The configured set is inherited;
assigning it on a subclass replaces the complete allowlist.

`GraphQL.create_graphql_mutation()` validates this configuration before changing
that manager's mutation registry entries. Unsupported containers, including
`None`, strings, lists, tuples and dictionaries, or unknown operation names
raise `TypeError`. An allowlisted operation is registered only if the interface
already supports it. Configure the attribute before schema assembly; it does
not change a schema that has already been built.

The option affects only registration of generated mutations. Direct Python
writes, their permission checks, interface capabilities, generated read queries
and separately registered custom mutations retain their existing behavior.
See the [selective-exposure recipe](../howto/expose_via_graphql.md#disable-selected-generated-mutations).

`GraphQL.create_graphql_mutation(generalManagerClass: type[GeneralManager]) -> None`
registers the supported generated fields `create<ManagerName>`,
`update<ManagerName>`, and `delete<ManagerName>`. Its parameter is the
`GeneralManager` subclass whose `Interface` supplies the capability and field
metadata. The method returns `None`; a manager without an `Interface` produces
no registry changes, and a mutation factory returning `None` skips only that
operation.

For an ORM manager, the generated update field has the following schematic
shape, with one optional argument for each editable, non-derived field other
than the primary key:

```text
update<ManagerName>(
  id: ID!
  <editableField>: <GraphQLType>
  historyComment: String
): Update<ManagerName>
```

The payload contains `success: Boolean` and the nullable manager-named field
containing the updated object. ORM update and delete mutations keep the target
argument `id: ID!`, including when the underlying PK has another name. Writable
fields cannot replace that target argument, and primary keys are excluded from
update payload fields. All generated write fields are optional for partial
updates. Managers with composite constructor inputs retain their declared
business scalar types and structured manager references as target arguments.

ORM create mutations omit auto-increment primary keys. Editable manual primary
keys, including a field named `id`, are accepted as `ID`: they are required
when there is no default and optional when the model supplies one. Create
fields retain literal interface/model defaults. `NOT_PROVIDED` and callable
defaults are omitted from the GraphQL schema; callables are not evaluated
during schema construction and apply through the ORM when a write omits the
field. Model and input validation still apply, including requiredness and
validation of explicit `null`.

Update fields use no GraphQL argument defaults. Therefore, an omitted update
argument—including a nullable variable that is declared but absent from the
variables object—is not included
in the manager payload and preserves the stored value, even when the model
field has a default. An explicitly supplied `null` is included as `None` and
must be valid for the field; a concrete value, including the model-default
value, is written normally.

GraphQL input coercion rejects an omitted `id`, a null `id`, null values for
non-null fields, and values with the wrong scalar type before the resolver
runs. Resolver and manager failures use the shared generated-mutation error
mapper: validation errors remain structured `BAD_USER_INPUT`, permission
failures use `PERMISSION_DENIED`, explicit `GraphQLError` and `PublicGraphQLError`
remain public, and other ordinary exceptions become
`INTERNAL_SERVER_ERROR` with an opaque `errorId`. A resolver-level missing ID
raises `MissingManagerIdentifierError` before it can update state. The
[mutation concept](../concepts/graphql/schema_autogen.md#mutations),
[partial-update how-to](../howto/expose_via_graphql.md#partially-update-a-generated-manager),
and [query cookbook](../examples/graphql_queries.md#update-only-the-fields-you-supply)
show the same contract in conceptual, task-oriented, and runnable forms.

Compatibility: the omission-preserving update behavior is guaranteed from
GeneralManager 0.80.1. Clients that need to clear or reset a field must send an
explicit value (including `null` for nullable fields); omitting the field never
re-applies its model default during an update.

Generated create and update fields reserve the manager execution controls
`creator_id`, `ignore_permission`, and `history_comment`. Editable interface
fields with those names, including relation aliases that normalize to
`creator_id`, raise `ReservedMutationControlFieldError` during schema
generation. GraphQL documents that supply the undeclared `creatorId` or
`ignorePermission` arguments fail schema validation before a resolver runs.
If resolver kwargs contain `creator_id` or `ignore_permission`, the runtime
guard raises `ReservedMutationControlInputError` as a GraphQL error with
`extensions.code == "BAD_USER_INPUT"`; the check runs before upload-token
preflight and again after relation normalization. The actor is always taken
from `info.context.user`. The generated `historyComment` argument remains the
supported audit-metadata input and is passed to the manager as
`history_comment`. Direct trusted manager calls retain their existing metadata
parameters; this restriction applies to generated GraphQL writes.

## Historical queries with `@asOf`

The [Historical Context API reference](historical_context.md) contains the
directive signature, Python context helpers, and stable historical error-code
table; this section describes the generated GraphQL behavior in context.

GeneralManager registers the built-in query directive
`@asOf(date: DateTime!)`. Use either a literal:

```graphql
query HistoricalProjects @asOf(date: "2022-01-01T00:00:00Z") {
  projectList {
    items {
      id
      name
    }
  }
}
```

or a variable:

```graphql
query HistoricalProjects($date: DateTime!) @asOf(date: $date) {
  projectList {
    items {
      id
      name
    }
  }
}
```

```json
{"date":"2022-01-01T00:00:00Z"}
```

The directive belongs to the selected query operation, not individual fields.
When a document contains multiple operations, `operationName` therefore chooses
which operation and snapshot execute. The date applies to every resolver,
nested relation, calculation, and cache access in that operation. A resolver
that reaches a request-backed or otherwise unsupported interface fails closed
instead of mixing current data into the response. ORM reads use the exact
snapshot even when it is only milliseconds old; there is no recent-time fallback
to the live row. A timestamp before creation yields no matching historical row.

`@asOf` is query-only and accepts exactly one non-null `date`. It cannot be
placed on mutations or subscriptions. The synchronous GeneralManager GraphQL
endpoint also rejects mutation root resolvers declared with `async def` before
their body starts, because they cannot retain the endpoint's atomic mutation
scope; use synchronous mutation resolvers there.

Each item in a batched GraphQL request has an independent historical context.
Its date is restored after success or failure, so one batch item cannot leak a
snapshot into the next. Historical failures use stable public extension codes:

- invalid or unresolved dates: `BAD_USER_INPUT`;
- conflicting snapshots: `HISTORICAL_CONTEXT_CONFLICT`;
- attempted historical mutations: `HISTORICAL_MUTATION_FORBIDDEN`;
- unsupported historical reads: `HISTORICAL_READ_NOT_SUPPORTED`; and
- invalid directive placement or shape: `GRAPHQL_VALIDATION_FAILED`.

## Bulk notification context

::: general_manager.api.notification_batching.bulk_data_change_notifications

`bulk_data_change_notifications()` accepts no arguments and yields `None` to the
`with` body. It returns a context manager, not a notification result. The
context deduplicates targets and flushes one `refresh` event per affected
GraphQL manager class or RemoteAPI resource after the body exits. Individual
ordinary channel-layer send failures are logged and do not abort the remaining
flushes; `MemoryError` and other `BaseException` failures propagate.

The context does not open, commit, or roll back a database transaction. Put it
outside the true outermost `transaction.atomic()` block: a successful commit
runs the GraphQL and RemoteAPI `transaction.on_commit()` callbacks while the
batch is still accepting targets, and context exit then flushes the aggregate
refreshes. A full transaction rollback discards all callbacks. Rolling back to
an inner savepoint discards only callbacks registered after that savepoint;
callbacks registered before it remain queued and run if the outer transaction
commits. Reversing the contexts remains commit-safe but does not guarantee
aggregation because the batch closes before the commit callbacks run. Body
exceptions are re-raised after any queued notifications are flushed; if
flushing also raises, both failures are reported in a `BaseExceptionGroup`.

The stable import is available from `general_manager.api` in 0.64.0 and later;
the notification batching module is an implementation location rather than a
separate package-level compatibility promise. See the [subscription delivery
concept](../concepts/graphql/subscriptions.md#signals-and-channels), the [bulk
notification how-to](../howto/bulk_data_change_notifications.md), and the
[runnable recipe](../examples/bulk_data_change_notifications.md).

## Relation page type names

Ordinary root lists and relation lists use the same page type for the same
manager. Its name is the GraphQL item type name followed by `Page`: a manager
`Project` exposes items of type `ProjectType` through `ProjectTypePage`, and a
reference manager `ProjectType` exposes items of type `ProjectTypeType` through
`ProjectTypeTypePage`. Generated relation lists inside grouped outputs use these
ordinary related-manager pages too.

Relation page names formerly used the manager name followed by `Page`. That
could assign `ProjectTypePage` both to the root list of `Project` and to a
relation list of `ProjectType`, binding one field to the wrong item type. Root
page names and query field names are retained. Regenerate schema-based clients
and update fragments on a former `<Manager>Page` relation type to
`<Manager>TypePage`. List arguments, `items`, `pageInfo`, identity scalars and
authorization retain their contracts. The separate `<Manager>GroupPage` and
`<Manager>GroupType` aggregate types keep their existing names.

## Commit-bound websocket delivery

GraphQL ordinary row-level subscription events and RemoteAPI invalidations are
published after the outermost transaction on the originating database alias
commits. A full transaction rollback publishes nothing. A savepoint rollback
discards only events registered after that savepoint; events registered before
it remain queued and publish when the outer transaction commits. When no
transaction is active, Django executes the `on_commit()` callback immediately.
GraphQL class-wide ordinary events hydrate the changed object and apply
`can_read_instance()` in an async-safe worker using the user captured when the
subscription starts. Unreadable or missing objects are suppressed, while an
unexpected permission exception propagates; aggregate `refresh` events have no
row identification and yield `item = null` without object-level hydration only
after the class-level `check_operation_permission("read")` gate succeeds. The
gate is evaluated afresh in an async-safe worker for every aggregate event.

RemoteAPI delivery is best-effort after commit: a missing channel layer emits
no message, and ordinary channel-layer failures are logged while other queued
targets continue. The [RemoteAPI websocket concept](../concepts/interfaces/remote_api.md)
explains the event model and the [end-to-end recipe](../examples/remote_manager_interface_end_to_end.md)
shows the client/server setup.

## Detail subscription authorization

For a registered manager, the generated
`on<Manager>Change(<identification arguments>)` field returns a
`<Manager>SubscriptionEvent` async stream. Its existing `action` values and
`item` selection remain unchanged, but detail delivery is bound to the request
user:

- **Initial target:** the manager is hydrated and
  `Permission(instance, request_user).can_read_instance()` is checked before
  selected-property priming or channel registration. An unavailable or
  unreadable target produces the GraphQL error
  `Subscription target is unavailable or not readable.`.
- **Snapshot and updates:** access is checked again after asynchronous channel
  registration, before the initial `snapshot`, and before each queued action.
  Each readable event contains a fresh manager instance. If hydration or access
  fails after the stream starts, the stream completes without forwarding the
  action and without emitting `item: null`.
- **Selected fields:** ordinary field, measurement, and stored-file read rules
  still apply to the readable instance. A denied nullable field resolves to
  `null` without evaluating its value; permission or value-access exceptions
  follow normal GraphQL error handling.
- **Cleanup and compatibility:** listeners and channel memberships are removed
  on every completion, revocation, hydration failure, or cancellation. The
  subscription schema, generated arguments, `SubscriptionEvent` shape, and
  stable Python exports are unchanged. Authorization is evaluated at the
  preparation and event boundaries; the stream does not poll independently of
  incoming events, so clients should resubscribe after termination if access is
  restored.

See the [subscription concept](../concepts/graphql/subscriptions.md), the
[protected-instance how-to](../howto/expose_via_graphql.md#subscribe-to-an-authorized-manager-instance),
and the [runnable query](../examples/graphql_queries.md#subscribe-to-a-protected-manager-instance).

## Subscription field authorization

Generated subscription payloads retain the existing GraphQL field names and
arguments. For each selected normal, measurement, or stored-file field, the
effective resolver contract is:

- **Inputs:** the generated manager instance and GraphQL execution context; no
  new client-visible arguments or stable Python export were added. Detail and
  class-wide subscriptions retain their existing generated operation shapes;
  measurement payload fields retain the optional `targetUnit: String` argument.
- **Permission check:** `Permission(instance, info.context.user).check_permission(
  "read", field_name)` runs before field value access. Managers without a
  `Permission` class allow the field by default.
- **Allowed result:** the existing scalar value, measurement payload, or
  stored-file payload. Measurement conversion and stored-file formatting keep
  their existing behavior.
- **Denied result:** `null` for that nullable payload field only; sibling fields
  and the subscription action remain available, without accessing the denied
  field's value.
- **Exceptions:** exceptions raised by the field permission checker, value
  access, measurement conversion, or stored-file formatting propagate through
  normal GraphQL subscription error handling. No new exception type or error
  code is introduced.

For subscription execution, the permission check, value access, and formatting
run together in an async-safe worker after the event-level object check. This
allows lazy ORM reads such as uncached foreign keys to other GeneralManagers to
complete safely. Query and mutation field resolution remains synchronous. This
behavior is compatible with the existing object-level class-subscription check,
which runs before an identified event is yielded, and with aggregate `refresh`
events, whose `item` remains `null`. The generated schema is unchanged. The
async-safe field authorization behavior was introduced in GeneralManager
0.73.1; subscription value access and formatting joined that worker in 0.79.5.
See the [subscription concept](../concepts/graphql/subscriptions.md#signals-and-channels),
[how-to](../howto/expose_via_graphql.md#protect-subscription-payload-fields), and
[cookbook recipe](../examples/graphql_queries.md#subscribe-to-fields-with-read-permissions).

## Relation annotation compatibility

Generated GraphQL relation fields resolve annotations to one registered
`GeneralManager` class before generating the schema. The supported annotation
shapes are:

- a manager class, a generated/existing Django model class with its manager
  back-reference, or a named postponed reference such as `"User"`;
- `Bucket[User]`, `list[User]`, `tuple[User, ...]`, `set[User]`, and their
  `typing` spellings; and
- `User | None`, `Optional[User]`, and equivalent postponed string forms such
  as `"Bucket[User]"` or `"typing.List[User]"`.

The resolved type is used for object fields, paginated relation-list fields,
nested relation filters, mutation relation inputs, sort options, and
subscription identifiers. If a postponed name is not registered, or a union
contains more than one manager target, the annotation is not recognized as a
manager relation and the generated schema does not provide manager-relation
behavior for that field. The resolver returns the single manager target when
recognized and otherwise no manager target; it does not raise a framework
exception for an unresolved or ambiguous annotation.

The helper that performs this resolution is an implementation detail, not a
stable import. Applications should declare manager annotations and consume the
generated schema rather than importing the helper directly.

This compatibility behavior is covered by the 0.64.1 and 0.64.2 GraphQL
relation fixes. The [concept guide](../concepts/graphql/schema_autogen.md#relation-annotation-compatibility)
explains the model, the [task guide](../howto/expose_via_graphql.md#declare-manager-relations)
shows declaration patterns, and the [cookbook recipe](../examples/graphql_queries.md#query-a-manager-relation)
shows directly usable queries.

For `@graph_ql_property`, the return annotation determines the output shape even
when the property name ends in `_list`. A `list[User]` property named
`reviewers_list` exposes `reviewersList { id }` as a plain GraphQL list; a
singular `User` property exposes a single object. Native manager collections
check the owning property's read permission before evaluation and omit members
denied by their instance read permission. `Bucket[User]` properties ending in
`_list` and generated relation-list fields retain paginated `items` and
`pageInfo` output.

Singular-manager and native-collection property fields have no pagination,
filtering, sorting, or grouping arguments. A native collection returns a GraphQL
list. List and tuple values preserve their order and duplicates after unreadable
members are removed; set iteration order is not guaranteed. Optional values can
resolve to `null`,
distinct from an empty list. A denied owning property resolves to `null` before
its getter runs. Errors raised during permission checks or value resolution
follow normal GraphQL error handling.

The corrected property shapes were introduced in 0.87.4. Clients that used
the previous incorrect paginated shape for affected properties must update
their selections and regenerate schema-derived types; paginated bucket and
generated relation-list fields are unchanged. See the [concept](../concepts/graphql/schema_autogen.md#type-mapping),
[how-to](../howto/expose_via_graphql.md#expose-manager-valued-properties), and
[cookbook](../examples/graphql_queries.md#query-manager-valued-properties).

## Compound list sorting

Generated top-level list fields and generated relation-list fields expose the
following arguments when the manager has at least one sortable field:

```graphql
orderBy: [<Manager>OrderBy!]
```

The argument is nullable. `orderBy` may be omitted, `null`, or an empty list;
all three forms skip sorting. Each entry requires a generated `OrderField` enum
and accepts `direction: OrderDirection! = ASC`, so terms can independently use
`ASC` or `DESC`. A typed variable uses the list form, for example
`$order: [ProjectOrderBy!]`.
The generated field returns the manager's paginated page type with its normal
`items` and `pageInfo` fields; these arguments only change item ordering.

The generated enum includes root scalar interface fields, root
`@graph_ql_property` values declared with `sortable=True`, and eligible direct
manager relations. A direct manager relation contributes the relation field
itself, which sorts by its identifier, plus one-hop scalar interface fields such
as `commercials__name`. Collection relations, multi-hop paths, and computed
GraphQL properties on the related manager are not exposed as options. The
generated enum is schema output, not a stable Python import.

Terms are applied in list order: the first field is primary and later fields
break ties. Each term controls its own direction. For database
buckets, eligible relation paths use the declared relation metadata and remain
compatible with custom `filter_lookup` prefixes. Request and in-memory buckets
resolve the same paths as attributes; missing attributes or incomparable values
raise through the existing bucket/resolver error path without a new
sorting-specific public error code. Invalid enum values and null list elements
are rejected by GraphQL input coercion before the resolver runs.

This compound sorting contract is available from GeneralManager 0.73.0. The
[sorting concept](../concepts/graphql/filters_pagination.md#sorting) explains
the model and ordering semantics, the [generated-list how-to](../howto/expose_via_graphql.md#query-generated-lists)
shows the setup, and the [cookbook query](../examples/graphql_queries.md#sort-by-a-compound-relation-key)
provides a directly usable request.

## Explicit grouped-result sums

When a manager or generated relation list has eligible scalar fields, GraphQL
adds a sibling grouped field with this shape:

```graphql
<manager>Groups(
  groupBy: [String!]!
  filter: <Manager>FilterInput
  exclude: <Manager>FilterInput
  orderBy: [<Manager>GroupsOrderBy!]
  page: Int
  pageSize: Int
  includeInactive: Boolean
) -> <Manager>GroupPage
```

`filter`, `exclude`, and `orderBy` are generated only when the corresponding
manager options exist. `includeInactive` is available on root manager group
fields when soft delete is enabled; relation group fields do not expose it.
`groupBy` accepts generated GraphQL field names, requires at least one eligible
non-collection field, and is mapped to the Python interface names before the
bucket is grouped.

The returned page contains flat aggregate `items` and `pageInfo`. Each item
exposes grouping keys and eligible aggregate fields directly. Numeric fields
(`Int`, `Float`, and `Decimal`) are added; measurement fields retain their
`targetUnit: String` argument and existing conversion behavior. Text fields
return a nullable `String` made by excluding null member values, deduplicating remaining values
in encounter order, and joining them with `", "`. An all-null text field
returns null. Nullable `Boolean` fields use `any()` over non-null member values;
an all-null Boolean field returns `null`. The Python `GroupManager.sum(field)`
method remains numeric-only.
Entity `id` values are null unless selected as grouping keys. Singular manager
relations and bucket collections expose distinct original related managers
through nested `…List` and `…Groups` pages, each with independent query controls.
The legacy `keys`, `sums`, `members`, and synthetic `count` wrappers are not
generated. `pageInfo.totalCount` counts groups; query an ordinary filtered
`…List` for original records and their count.

Row and grouping-key authorization are applied before grouping. Rows with an
unreadable grouping key are excluded. Each aggregate field uses its own
authorized member values; denying one metric does not erase another metric's
readable contributors. An aggregate with no non-null authorized values returns
`null`. Group membership uses authorized roots and grouping keys.
Omitting the required `groupBy` argument fails GraphQL validation; `groupBy: []`
raises `groupBy must select at least one grouping key.`. Unknown keys raise
`'<field>' is not an eligible grouping key.`. `orderBy` accepts eligible
aggregate scalar fields, including fields not selected in `groupBy`, and sorts
their grouped values before pagination. Grouping and ordering fields both
require source-field permission before their values are read. The grouped
ordering enum excludes collections, object fields, and relation traversal;
eligible scalar relation-ID aliases remain available. Root fields use
`<Manager>GroupsOrderBy`; relation group fields use the corresponding
`<Manager>RelationGroupsOrderBy` input. Normal filter, bucket, and pagination
errors retain their existing GraphQL behavior.

The generated `<Manager>GroupPage` and `<Manager>GroupType` types and their
resolvers are schema output, not stable Python imports. See the
[grouping concept](../concepts/graphql/filters_pagination.md#grouping),
[GraphQL how-to](../howto/expose_via_graphql.md#query-generated-lists), and
[cookbook query](../examples/graphql_queries.md#aggregate-unique-text-values-in-groups)
for the model and a directly usable request.

## Manager-typed calculation input filters

`GraphQL.create_graphql_interface(manager: type[GeneralManager])` generates a
direct nested relation filter for a calculation input declared with
`Input(RelatedManager)`, even though calculation `get_attribute_types()` rows
do not include `relation_kind` or `filter_lookup`. A list query can therefore
use:

```graphql
query ProjectCommercials($projectId: ID!) {
  projectCommercialList(filter: {project: {id: $projectId}}) {
    items { project { id } targetDate }
  }
}
```

The resolver returns the equivalent backend plan
`{"filter": {"project__id": 42}, "exclude": {}}` when the variable is `42`.
Nested fields and lookups are prefixed in the same way. The generated input is
subject to `GRAPHQL_FILTER_RELATION_DEPTH`; when the depth is exhausted or the
input type is not a registered manager, the nested relation field is omitted.
Explicit `relation_kind` and `filter_lookup` metadata remains authoritative,
including custom prefixes. Invalid nested values continue through the existing
GraphQL input and bucket error paths; no new framework exception is introduced.

The [calculation concept guide](../concepts/interfaces/computed_data_interfaces.md#iterating-combinations)
explains the model, the [task guide](../howto/expose_via_graphql.md#filter-calculation-managers-by-manager-input)
shows the declaration, and the [cookbook recipe](../examples/graphql_queries.md#filter-a-calculation-by-manager-input)
provides a directly usable request.

## File uploads

Use the lazy stable imports from `general_manager.api`; modules under
`general_manager.uploads` are implementation locations, not additional public
import promises.

Configuration and inspection:

- `FileUploadPolicy(max_bytes=None, allowed_content_types=None,
  allowed_extensions=None, public=None, content_inspector=None)` configures one
  manager file field. Invalid limits, allowlists, booleans, or inspectors raise
  `FileUploadConfigurationError` during construction.
- `FileInspection` is the credential-free bounded value passed to a
  `FileContentInspector`.
- `FileContentInspector` has the callable signature
  `(inspection: FileInspection) -> str | None`; a returned string rejects the
  file with that reason and `None` accepts it.
- `FileUploadConfigurationError` reports invalid policy/settings construction.

GraphQL contracts:

- `UploadToken` is the opaque generated mutation scalar.
- `StoredFile` and `StoredImage` are generated structured output types.
- `StoredFileStatus` contains `AVAILABLE`, `PROCESSING`, and `FAILED`.
- `UploadTransport` contains `DIRECT` and `PROXY`.
- New built-in S3 upload intents use `PROXY` through the authenticated
  application transfer endpoint; `S3UploadAdapter.create_upload_instructions()`
  is retained for persisted legacy identities and rejects new PUT instructions
  with `UploadBackendUnsupportedError`. Legacy direct identities remain
  resolvable for existing intent processing and downloads, and previously
  issued presigned PUT URLs are not revoked.
- S3 proxy instructions and streamed bodies are bounded by the single-`PUT`
  limit of 5,368,709,120 bytes. The global upload setting may be lower, but
  cannot raise this S3-specific ceiling. Conditional put/get/delete and safe
  signing/transport capabilities are required; known S3 backends fail closed
  instead of falling back to generic `save()` behavior.

Custom storage extension contracts:

- `register_upload_adapter(storage_class: type[Storage], factory:
  UploadAdapterFactory) -> None` registers one global factory before upload
  use. Invalid arguments raise `TypeError`; duplicate or ambiguous registration
  raises `ValueError`.
- `UploadAdapterFactory` has the callable signature
  `(storage: Storage) -> UploadAdapter`.
- `UploadAdapter` is the complete transfer/inspect/download protocol.
- `UploadFinalizationAdapter` is the exact post-commit and replacement cleanup
  protocol.
- `ExactPublicDownloadAdapter` is the optional unsigned immutable public URL
  protocol required for retained uploads in public mode.
- `ProxyUploadSink` adds streaming `save_stage` for proxy adapters.
- `UploadInstructions`, `ObjectVersion`, and `ClaimedObject` are immutable
  boundary values. Instruction credentials and object-version identities have
  redacted reprs; treat a `ClaimedObject` key as sensitive operational data and
  do not log it.

See [the setup and custom-adapter guide](../howto/graphql_file_uploads.md) for
method semantics and contract testing, or use the
[end-to-end upload recipe](../examples/graphql_file_upload.md). Persistence models, token/digest helpers,
the registry instance, local capability codecs, and finalization functions are
not public API.

The file-upload surface was introduced in GeneralManager 0.62.0. The current
contract includes the same-release hardening for Unicode-safe paths,
no-overwrite storage behavior, deterministic admission, single-use token
preflight, post-commit finalization, secure downloads, and cleanup. Callers must
not depend on the intermediate behavior of earlier commits in that release.

Expected failures derive from `UploadError` and carry stable `code` class
attributes. Public exception classes are:

- `UploadAuthenticationError`, `UploadManagerInvalidError`,
  `UploadFieldInvalidError`, `UploadOperationInvalidError`,
  `UploadTargetUnavailableError`;
- `InvalidUploadFilenameError`, `InvalidUploadSizeError`,
  `InvalidUploadChecksumError`, `UploadQuotaExceededError`,
  `UploadRateLimitExceededError`, `UploadDatabaseMismatchError`;
- `UploadExpiredError`, `UploadTokenInvalidError`, `UploadIncompleteError`,
  `UploadAlreadyConsumedError`, `UploadTransferConflictError`,
  `UploadSupersededError`, `UploadBindingMismatchError`;
- `UploadSizeMismatchError`, `UploadChecksumMismatchError`,
  `InvalidFileTypeError`, `InvalidImageError`;
- `UploadBackendUnsupportedError`, `UploadStorageChangedError`,
  `UploadObjectMissingError`, `UploadFinalizationFailedError`, and
  `UploadStorageError`.

Adapters may raise these framework exceptions. Arbitrary subclasses, messages,
and exception chains are sanitized at GraphQL/HTTP boundaries; do not rely on
custom error codes reaching clients.

Custom adapters should raise `UploadObjectMissingError` only when an exact
inspect or cleanup operation can prove that its target is already absent. The
cleanup worker treats that signal as idempotent success. Direct-upload
preflight maps it to the generic client-safe `UPLOAD_INCOMPLETE` error; the
exception message is never exposed to GraphQL clients.

For local replacement cleanup, `gm-upload-old-claims/` is reserved internal
storage. The built-in adapter's exact-delete contract assumes no application or
external process mutates that namespace; GeneralManager's durable lease
serializes framework workers. Storage integrations that cannot provide this
exclusivity should not enable replacement deletion and should instead register
an adapter with a backend-native atomic exact-delete operation.

The built-in `FileSystemStorage` materialization path reserves `.gm-upload-*`
names, writes a private sibling completely, and hard-links that inode to the
final key. It never overwrites an occupied final key, and concurrent retries do
not read a partially written final file. The filesystem must support hard links.
An occupied final key with different content raises `UploadTransferConflictError`
(`UPLOAD_TRANSFER_CONFLICT`); other filesystem publication errors raise
`UploadStorageError` (`UPLOAD_STORAGE_ERROR`). During post-commit finalization,
these error codes are recorded in `finalization_error_code`, and clients observe
`StoredFile.status` as `FAILED`. They do not propagate as GraphQL/HTTP error
responses for the committed mutation. Custom filesystem storage must preserve
private sibling names; storage that rewrites them requires a custom adapter.

::: general_manager.uploads.config.FileUploadPolicy

::: general_manager.uploads.config.FileInspection

::: general_manager.uploads.config.FileUploadConfigurationError

::: general_manager.uploads.public.register_upload_adapter

::: general_manager.uploads.adapters.UploadAdapter

::: general_manager.uploads.adapters.UploadFinalizationAdapter

::: general_manager.uploads.adapters.ExactPublicDownloadAdapter

::: general_manager.uploads.adapters.ProxyUploadSink

::: general_manager.uploads.adapters.UploadInstructions

::: general_manager.uploads.adapters.ClaimedObject

::: general_manager.uploads.types.ObjectVersion

::: general_manager.uploads.types.UploadTransport

::: general_manager.uploads.types.StoredFileStatus

::: general_manager.uploads.graphql_types.UploadToken

::: general_manager.uploads.graphql_types.StoredFile

::: general_manager.uploads.graphql_types.StoredImage

::: general_manager.uploads.errors.UploadError

Every public upload exception listed above inherits
`UploadError(message: str | None = None)`, returns no value when raised, and
exposes its stable `code` plus a safe default message. Passing a message changes
the local exception text only. At generated-mutation and `@graph_ql_mutation`
GraphQL boundaries, framework-owned exception types are re-created with their
documented safe default message and code. An application-defined `UploadError`
subclass is mapped to `UploadStorageError`, producing
`The file upload could not be completed.` with code `UPLOAD_STORAGE_ERROR`.
GraphQL and HTTP boundaries sanitize arbitrary messages and exception chains;
third-party GraphQL resolvers that bypass these mutation paths are outside this
contract. This GraphQL normalization behavior is part of the public contract
from GeneralManager 0.67.4.

`MeasurementScalar` parses string inputs such as `"12.5 m/s"` into
`Measurement` values and serializes stored measurements with the canonical
`Measurement` string formatting; it does not preserve the caller's original text
exactly. Invalid measurement text propagates the measurement module's validation
errors during input coercion. `BigIntScalar` serializes large integers as strings
so clients do not lose precision beyond GraphQL's built-in `Int` range; boolean
values and non-coercible Python objects are rejected. Float and `Decimal` inputs
are accepted for compatibility; current releases guarantee Python `int(...)`
truncation toward zero for those inputs.

For pagination, treat the generated GraphQL `pageInfo` response field as the
user-facing contract. `totalCount` is counted after permission filters, user
filters, excludes, and sorting, but before page slicing when the
source is complete. Request-backed pages whose authorization cannot prove a
global total return `totalCount: null` and `totalPages: null`. Ordinary lists
sort records; grouped endpoints sort eligible aggregate scalars after grouping
and before pagination, and `totalCount` counts groups. Generated root and nested
lists and groups return the complete result when both pagination controls are
omitted or null. In that mode, `pageInfo.pageSize` is null. Supplying either
control enables pagination, defaulting the other to page 1 or size 10. Set
`GENERAL_MANAGER["GRAPHQL_DEFAULT_PAGE_SIZE"]` and
`GENERAL_MANAGER["GRAPHQL_MAX_PAGE_SIZE"]` to configure the default and maximum
(default maximum: 100). Both settings must be positive integers and the default
must not exceed the maximum. Explicit zero, negative, or oversized page sizes
are rejected before source loading; oversized sizes are not silently clamped.
`pageInfo` reports the effective coordinates. Explicit pagination bounds returned items, while
permission evaluation, exact totals, grouping, and local sorting can still
process the full source. Plain list-valued properties are outside this paged
contract. Empty known result sets report
`totalPages: 0`; an out-of-range positive page returns an empty item list while
retaining known metadata. An already-empty grouped result with pagination returns
an empty `items` list and its normal page metadata; it does not raise the
grouped-bucket empty-slice error. Do not import generated/internal Python
pagination classes directly. An unpaged request-backed list requires a complete
upstream response; a partial remote page raises an error instead of being
presented as a complete result. RemoteAPI's own finite defaults remain unchanged.

Global search always uses page 1 and size 10 defaults and exposes the same
`pageInfo` shape alongside its existing `total` and `totalIsExact` fields. In
bounded search mode, `total` remains the existing lower bound while `pageInfo`
uses null totals until the authorized total is exact.

::: general_manager.api.mutation.graph_ql_mutation

`graph_ql_mutation` registers a synchronous function as a Graphene mutation at
import time and returns the original function unchanged. Supported decorator
forms are bare usage, call usage, positional `MutationPermission`, and
`permission=...`; if both permission forms are supplied, the positional class is
used. The root mutation field is the function name converted by
`snake_to_camel`: the first underscore-delimited segment is kept unchanged and
later segments are title-cased. Duplicate root field names are first-writer-wins
in `GraphQL._mutations`. The payload type capitalizes the first character of
the root field name: `publish_project` produces the field `publishProject` and
the type `PublishProject`. If a renamed custom payload conflicts with another
GraphQL type, schema construction rejects the collision. Depending on where
Graphene encounters it, the underlying `TypeError` may be wrapped in a
`TypeError` or `ValueError`.

Earlier versions used the camel-case root field name as the payload type. On
upgrade, update named and inline fragment type conditions, persisted queries,
typed clients, and comparisons against `__typename`. Field selections without
typed fragments do not need to change. See the
[custom mutation concept](../concepts/graphql/custom_mutations.md#payload-type-names)
and [cookbook example](../examples/graphql_queries.md#custom-mutation-with-measurement-input).

Every non-`info` parameter needs a type annotation. Optional annotations make an
argument nullable, defaults become Graphene defaults, list annotations become
GraphQL lists, manager arguments with no declared inputs or only one `id` input
become `ID`, and multi-input manager arguments become cached nested input
objects keyed by manager module and qualified name. Runtime manager
normalization preserves existing instances, leaves `None` unchanged, constructs
mapping inputs with `Manager(**value)`, and constructs non-mapping inputs with
`Manager(value)`. For `list[Manager]` and `List[Manager]` arguments, each list
item follows that same normalization.

A `GraphQLType` argument uses the generated `<ClassName>Input` object.
The framework reserves `ChecksumInput` for the file upload contract.
`list[GraphQLTypeSubclass]` arguments use lists of those input objects and
support optional list and element annotations. Input fields come from
dataclass fields with `init=True`. Nested value objects are converted
recursively. Manager fields use the same ID or composite input mapping as
direct manager arguments. Measurement fields take `MeasurementScalar`
strings such as `"12.5 h"`. Explicitly marked ID fields are converted to
their declared native types.

Fields with a dataclass default or `default_factory` may be omitted. Explicit
`null` is valid for nullable annotations. Omitted nullable fields without
a dataclass default receive `None`. The mutation permission class and resolver
receive the constructed dataclass instances. See the
[structured mutation how-to](../howto/expose_via_graphql.md#accept-structured-mutation-inputs).

Return annotations create output fields
plus required `success`; tuple annotations create multiple output fields and
duplicate field names are rejected. Type aliases expose the alias name while
mapping through the target type. Runtime tuple results must contain exactly one
value per annotated tuple output and are assigned to fields in annotation order.
A count mismatch is sanitized as `INTERNAL_SERVER_ERROR` under the shared
mutation boundary; internal mismatch details are not exposed. Resolver execution
normalizes arguments before permission checks and before calling the original
function.

`atomic=True` opts the authorized custom resolver into one Django transaction.
It defaults to `False`. `using=...` selects a fixed database alias for the
transaction and requires `atomic=True`. See
[grouping related writes](../concepts/graphql/custom_mutations.md#group-related-writes-in-one-transaction)
for the transaction boundary, direct calls, and upload restrictions.

At that boundary, explicit `GraphQLError` instances are preserved;
`ValidationError` and `PublicGraphQLError` retain their intended public
behavior; `PermissionError` receives the fixed safe denial; and every other
ordinary `Exception` is sanitized and correlated for server logs.

::: general_manager.api.property.graph_ql_property

For practical declarations and the two `query_annotation` forms, see
[computed GraphQL properties](../howto/expose_via_graphql.md#declare-computed-graphql-properties).
Query annotations are consumed by database buckets for filtering, exclusion,
and sorting; they do not supply the returned field value and are not executed
by calculation buckets. The guide also covers queryset callback aliases,
Python fallbacks, and the class-level ORM filter shortcut limitation.

::: general_manager.api.property.GraphQLPropertyReturnAnnotationError

::: general_manager.api.property.GraphQLPropertyTimeoutConfigurationError

::: general_manager.api.property.GraphQLPropertyWarmUpConfigurationError

::: general_manager.api.registry.GraphQLRegistry

`GraphQLRegistry` is the public snapshot shape returned by
`GraphQL.get_registry_snapshot()`. Registry dictionaries in a snapshot are
shallow copies, so adding or removing keys on the snapshot does not mutate the
live `GraphQL` registries. The generated Graphene classes, fields, and resolver
objects stored inside those dictionaries are shared with the live registry.
Use `GraphQL.reset_registry()` in tests before rebuilding a schema; it clears
generated query, mutation, subscription, search, capability, and manager
registries as well as the output-type registry. The
`graphql_output_type_registry` snapshot field maps `GraphQLType` declaration
names to generated Graphene output classes and remains separate from the
manager registry. Generated registry entries are Graphene classes, fields, and
callables, so treat them as opaque objects unless you are writing integration
tests around schema assembly.

`GraphQL.create_graphql_interface(MyManager)` registers the manager's Graphene
object type, list/detail queries, relation filters, pagination wrapper, and
subscription fields. It returns without side effects when the manager has no
`Interface`, and it adds a `capabilities` field only when the manager exposes
GraphQL permission capabilities. `GraphQL.create_graphql_mutation(MyManager)`
also returns without side effects when the manager has no `Interface`; otherwise
it registers create/update/delete mutations only for operations supported by the
manager interface through an overridden base method or an advertised capability.
Mutation factory results of `None` are skipped.

Generated update mutations change only explicitly supplied fields. Omitted
arguments (including omitted variables) preserve stored values, even when the
model field has a default. Explicit `null` is still passed through and must be
valid for the field. Create mutations continue to use model defaults.

Filter helper inputs are mapping-shaped lookup objects or JSON object strings;
malformed JSON and decoded non-object JSON normalize to empty filters. Search
filter helpers additionally accept the list-of-filter-object form used by search
UIs, where each item contains `field` plus optional `op`, `value`, or `values`.
When `values` is present and `op` is omitted, search filter parsing uses the
`__in` lookup, and `values` takes precedence over `value`. JSON strings may also
decode to that list form. The lookup key is `field` when `op` is blank and
`field__op` otherwise; operator names are not validated during parsing.
Malformed list entries are ignored.

Global search normalizes confirmed identity operands independently for each
selected, readable manager before invoking its backend. Default equality,
`__exact`, and list/tuple `__in` use the existing identity converter: actual ORM
PKs use the declared constructor input, raw references use their target field
(including `to_field`), and properties declared with `is_identifier=True` use
`property_identifier_type()` and `Input.cast()` for the native element type.
List/tuple equality operands are element-cast as well, preserving adapters'
existing OR grammar. Nullable values/elements
remain null. Invalid ID operands propagate GraphQL/input/ORM conversion errors;
booleans and fractional numbers are rejected before integer casting.

Parsed filters and permission constraints remain unchanged. Shared field names
can identify an integer on one manager and a string or business value on another.
Business fields, composite constructor inputs, ranges and pattern lookups keep
their existing backend transport. Neither names nor query annotations infer
identity. Backend collection comparisons and production filter grammar remain
unchanged; indexed values retain their native types.

Permission constraints used by generated resolvers are ordered alternatives.
Each entry may contain a `filter` mapping, an `exclude` mapping, both, or
neither. Search merges each alternative's `filter` mapping with the normalized
user mapping before the backend query. Conflicting lookup keys retain the user
predicate; the final permission check enforces the permission predicate; matching `exclude` mappings remain paired
with that alternative for the per-instance authorization pass. Empty
constraints such as `{}`, `{"filter": {}}`, and `{"exclude": {}}` therefore
represent one unrestricted alternative relative to the user filters. If the
read permission plan still requires instance checks, that unrestricted
alternative must still pass `can_read_instance()`.

GraphQL relation filters are flattened before backend/query execution. Direct
relations are attribute metadata entries with `relation_kind="direct"` and
flatten to the relation's `filter_lookup` prefix. Collection relations use
`relation_kind="collection"` and expose nested `any` and `none` inputs: `any`
becomes positive filters, `none` becomes excludes, and nested excludes under
`none` invert back into positive filters. Generated relation filter input types
are cached only in the caller-owned registry under a name containing the manager
class and remaining relation depth; rebuild them with a fresh registry when
metadata or depth changes. Equality-style identity filters (`<field>`,
`<field>__exact`, and list/tuple-shaped `<field>__in`) normalize string-valued
IDs to native values before backend filtering. Actual ORM primary keys use the
configured constructor `id` input, even when the PK field has another name;
raw foreign-key aliases use their referenced Django target field. Native
business inputs and range comparisons retain their own types. Other iterable
shapes are returned unchanged.

For Excel attributes whose metadata declares `is_identifier=True`, an
applicable constructor input's `cast` takes precedence. Otherwise the declared
`int`, `str`, or `UUID` type supplies the converter for equality and
list/tuple membership operands in `filter` and `exclude`. The standard
converters preserve null operands and null list elements. A custom constructor
input's `cast` receives these values and determines how to handle them.
Conversion errors propagate. Ordered lookups and non-list/tuple `in` operands
are unchanged, as are constructor and write validation. GraphQL `ID`
values are returned as strings: preserve them as strings in clients to avoid
losing integer precision or leading zeros. See the [configuration](../howto/expose_via_graphql.md#filter-custom-excel-identifiers)
and [query recipe](../examples/graphql_queries.md#filter-excel-identifiers).

Subscription identifiers and signal payloads are object-valued manager
identification mappings and are copied before channel dispatch.

The optional global `me` field is added only when
`GRAPHQL_GLOBAL_CAPABILITIES_PROVIDER` points to a provider class. Provider
`graphql_fields` entries may be Graphene fields or Python types; provider
methods named `resolve_<field>` are used when present, otherwise the field is
read from the current request user. Provider `graphql_capabilities` entries that
are not `GraphQLPermissionCapability` instances are ignored.

GeneralManager-generated mutations and mutations created with
`@graph_ql_mutation` convert exceptions through the shared safe error mapper.
This boundary does not intercept arbitrary third-party GraphQL resolvers that
bypass GeneralManager's generated and decorator mutation paths.

Existing `GraphQLError` instances are trusted and returned unchanged, preserving
object identity, message, and the full existing `extensions` mapping.
`PublicGraphQLError` is the stable application contract for an intentional
public failure with a safe message and stable application `code`; import it from
`general_manager.api`.

Django `ValidationError` remains public validation output. Unstructured errors
preserve Django's rendered validation message with code `BAD_USER_INPUT`. When a
`ValidationError` has `message_dict`, the mutation error uses the generic message
`Validation failed.` and includes structured details in
`extensions.fieldErrors` and `extensions.nonFieldErrors`. Generated mutations
use schema-aware input field names, so a Python/Django field such as
`project_phase_type` is reported as `projectPhaseType`, and relation raw-id
implementation keys such as `customer_id` are reported as their exposed GraphQL
input field, such as `customer`. Decorator-created mutations map structured
validation field keys with `snake_to_camel`.

`PermissionError` returns the fixed message `Permission denied.` with code
`PERMISSION_DENIED`, unless application code deliberately raises an explicit
public error. Framework-owned `UploadError` types retain their documented safe
message and stable upload code; application-defined subclasses are sanitized to
`UPLOAD_STORAGE_ERROR`. Every other ordinary exception crossing these
boundaries, including `ValueError`, returns exactly
`An internal server error occurred.` with code `INTERNAL_SERVER_ERROR` and an
opaque `errorId`. Server logs retain the original exception details and
traceback with the matching `error_id`; failures while rendering the original
exception are also kept out of the client response.

Migrate client-facing `ValueError` uses to `PublicGraphQLError`, or to Django
`ValidationError` for validation (use structured validation errors for field
details). Public messages must never contain secrets or other internal details.

See the [safe mutation error recipe](../examples/graphql_error_handling.md) for
a directly usable resolver and client-handling pattern.

::: general_manager.api.graphql_view.GeneralManagerGraphQLView

::: general_manager.api.graphql_warmup.GraphQLWarmUpManagerClass

::: general_manager.api.graphql_warmup.GraphQLWarmUpSummary

::: general_manager.api.graphql_warmup.warmable_graphql_properties

::: general_manager.api.graphql_warmup.warm_up_graphql_properties

::: general_manager.api.graphql_warmup.warm_up_graphql_recipe

::: general_manager.api.graphql_warmup.refresh_due_graphql_warmup_recipes

::: general_manager.api.graphql_warmup.enqueue_graphql_warmup

::: general_manager.api.graphql_warmup.enqueue_graphql_recipe_warmup

::: general_manager.api.graphql_warmup.graphql_warmup_enabled

::: general_manager.api.graphql_warmup_registry.GraphQLWarmUpRecipe

::: general_manager.api.graphql_warmup_registry.GraphQLWarmUpRecipeLock

::: general_manager.api.graphql_warmup_registry.GraphQLWarmUpRecipeLockTimeoutError

::: general_manager.api.graphql_warmup_registry.register_graphql_warmup_recipe

::: general_manager.api.graphql_warmup_registry.get_graphql_warmup_recipe

::: general_manager.api.graphql_warmup_registry.get_graphql_warmup_recipes

::: general_manager.api.graphql_warmup_registry.graphql_warmup_recipe_keys

::: general_manager.api.graphql_warmup_registry.due_timeout_graphql_warmup_recipe_keys

::: general_manager.api.graphql_warmup_registry.delete_graphql_warmup_recipe

::: general_manager.api.graphql_warmup_registry.acquire_graphql_warmup_recipe_lock

::: general_manager.api.graphql_warmup_registry.release_graphql_warmup_recipe_lock

::: general_manager.api.graphql_warmup_tasks.configure_graphql_warmup_beat_schedule_from_settings

::: general_manager.api.graphql_warmup_tasks.warm_up_graphql_properties_task

::: general_manager.api.graphql_warmup_tasks.warm_up_graphql_recipes_task

::: general_manager.api.graphql_warmup_tasks.refresh_due_graphql_warmup_recipes_task

::: general_manager.api.graphql_warmup_tasks.dispatch_graphql_warmup

::: general_manager.api.graphql_warmup_tasks.dispatch_graphql_recipe_warmup

::: general_manager.api.graphql.SubscriptionEvent

::: general_manager.api.graphql_subscription_consumer.GraphQLSubscriptionContext

::: general_manager.api.graphql_subscription_consumer.GraphQLSubscriptionConsumer

::: general_manager.api.remote_invalidation_client.RemoteInvalidationClient

::: general_manager.api.remote_invalidation.remote_invalidation_group_name

::: general_manager.api.remote_invalidation.emit_remote_invalidation

`emit_remote_invalidation(sender, *, instance=None, identification=None,
action, database_alias="default", **_) -> None` is the `post_data_change`
receiver for an enabled RemoteAPI manager. `sender` is the manager class;
`instance` supplies fallback identification; explicit `identification` takes
priority; `action` is forwarded without validation; and `database_alias`
selects the Django connection whose successful commit triggers publication, or
the connection used for immediate callback execution when no transaction is
active.
The extra signal keyword arguments accepted by `**_` are ignored.

The function returns `None` and returns without scheduling when the manager has
no enabled websocket RemoteAPI configuration. Before registration,
`RemoteAPIConfigurationError`, identification-copy errors, and transaction
registration errors propagate. After commit, missing channel layers produce no
message, ordinary channel-layer delivery errors are logged, and `MemoryError`
propagates. The callback uses the deep-copied identification captured at signal
time, so rolled-back transactions and later instance mutations cannot publish
stale or uncommitted row data.

Compatibility: `database_alias` and commit-bound delivery are available in
GeneralManager 0.67.7 and later. Earlier versions attempted websocket delivery
immediately from the signal receiver. Callers should use the documented
`post_data_change` integration rather than treating the underscored publisher
helper as public.

`RemoteInvalidationConsumer` requires an authenticated, active Django user in
the ASGI scope and closes anonymous or inactive connections with `4401` before
channel/group registration. For identified create/update events it reloads the
current principal and manager row and applies native read authorization;
missing, deleted, unreadable, or failed rows are suppressed without sending a
fallback identity. A connection therefore needs the application's existing
authentication middleware, and `RemoteInvalidationClient` callers must provide
credentials through their connection factory when the default URL-only factory
cannot do so. Existing client data is not evicted when access is later lost.

`ensure_remote_invalidation_route()` and
`clear_remote_invalidation_routes()` preserve accessible Channels
`URLRouter`/middleware stacks in place, including origin validators and custom
authentication. Opaque root callables are left unchanged with a warning; only
an unwrapped Django `ASGIHandler` is automatically wrapped. Clearing removes
only GeneralManager-marked routes and never reconstructs an opaque application.

::: general_manager.api.remote_invalidation.RemoteInvalidationConsumer

::: general_manager.api.remote_invalidation.ensure_remote_invalidation_route

::: general_manager.api.remote_invalidation.clear_remote_invalidation_routes

::: general_manager.api.remote_api.RemoteAPIConfig

::: general_manager.api.remote_api.add_remote_api_urls

::: general_manager.api.remote_api.clear_remote_api_urls

`RemoteAPIConfig` is the normalized server-side REST exposure for managers that
define `RemoteAPI.enabled = True`. `base_path` defaults to `/gm`, is normalized
with one leading slash and no trailing slash, rejects root or empty paths,
rejects empty `//` segments, and requires lowercase slug path segments.
`resource_name` is required; surrounding slashes are stripped before validation,
and the remaining value must be a lowercase slug. At least one of
`allow_filter`, `allow_detail`, `allow_create`, `allow_update`, or `allow_delete`
must be true, and
`websocket_invalidation=True` requires one of the mutation operations. Duplicate
`(base_path, resource_name)` exposures raise `RemoteAPIConfigurationError`.
When the manager interface declares an `id` input typed as `int`, URL item
identifiers are coerced with `int(identifier)`. The coercion check is exactly
`identifier_type is int`; compatible subclasses or other numeric types leave URL
identifiers as strings.

`add_remote_api_urls(manager_classes)` imports `settings.ROOT_URLCONF`, builds
the enabled RemoteAPI registry, and appends generated URL patterns in query,
item, then create order. Repeated calls skip already marked generated routes for
the same route key. It returns without changes when `ROOT_URLCONF` is unset.
`clear_remote_api_urls()` removes only URL patterns marked as generated
RemoteAPI routes and also returns without changes when `ROOT_URLCONF` is unset.

RemoteAPI views accept an optional `X-General-Manager-Protocol-Version` header;
when present it must match the configured protocol version. Request bodies must
be empty or JSON objects. `POST <base>/<resource>/query` accepts optional
`filters`, `excludes`, `ordering`, `page`, and `page_size`. It starts with
`manager_cls.all()`, applies the manager's row read policy before
local ordering, counting, and slicing, and always resolves finite pagination:
omitted or null controls mean page 1 and size 10. Non-null `page` and `page_size`
values must be positive integers; boolean values are rejected.
`REMOTE_API_DEFAULT_PAGE_SIZE` and `REMOTE_API_MAX_PAGE_SIZE` are positive
integer settings (the maximum defaults to 100). Invalid controls or a
`page_size` above the maximum return HTTP 400 before execution. Only readable
rows contribute to local `total_count`, and an
incomplete upstream result requiring per-instance authorization omits the
count. Request-backed managers with multiple permission alternatives reject
global pagination or ordering controls that cannot be proven complete.
`ordering` may be one field name or an iterable of field names; entries prefixed
with `-` sort descending. The complete normalized ordering is passed to one
`bucket.sort(*fields)` call, replacing prior ordering. `GET`, `PATCH`, and
`DELETE <base>/<resource>/<identifier>` are controlled by the item operation
flags; disabled operations and unsupported methods return HTTP 405 without
constructing a manager. `PATCH` and `POST <base>/<resource>` require object
payloads and call the manager's normal `update()` or `create()` methods, so
permission, validation, and interface errors still apply.

Success envelopes include `items`, `metadata.protocol_version`,
`metadata.request_id`, response header `X-Request-ID`, optional metadata extras
such as effective query controls, and `total_count` only when the authorized
scope is complete and known. `RemoteManagerInterface` forwards effective page
controls upstream. Matching upstream pages can be returned without claiming
that the source is complete, and output is capped at the effective page size.
An incomplete source rejects mismatched pagination or ordering that cannot be
forwarded upstream. Detail reads return
`403/permission_denied` when the row policy denies access, denied fields are
omitted, and a successful create/update may retain its success status with
`items: []` when the resulting row is unreadable.
Error responses are sanitized envelopes with `error`, `error_code`, `metadata`,
`X-Request-ID`, and optional `details`. `ObjectDoesNotExist` maps to
`404/not_found`, `PermissionError` to `403/permission_denied`, `ValidationError`
to `400/validation_error`, `RuntimeError` to `500/internal_error`, and caught
`AttributeError`, `LookupError`, `RemoteAPIConfigurationError`, `TypeError`,
`ValueError`, and `RemoteAPIRequestError` subclasses map to
`400/invalid_request`.


### Grouped bucket endpoints

Generated `…Groups` fields require `groupBy` and return flat aggregate `items`
with the normal `pageInfo` envelope. Ordinary `…List` fields return records and
do not accept grouping. Grouped singular relations expose distinct original
managers through `…List` and `…Groups`; bucket-backed collections support the
same operations recursively. Each collection applies source permissions and
filters before grouping, aggregate sorting before pagination, and field
permissions before reading values.

Grouped item types are distinct from ordinary manager types. There are no
legacy `keys`, `sums`, `members` or `count` wrappers. Plain
`List[GraphQLType]` properties remain output collections without query controls.
See the [grouping contract](../concepts/graphql/filters_pagination.md#grouping)
for aggregation rules, identity handling and backend restrictions.

### Native filter pushdown and field permissions

Ordinary database lists apply safe native scalar/FK predicates early. Only used
filter, exclusion, ordering and grouping paths require contributor authorization;
unused restricted fields do not force candidate-wide field checks. Proven
ordinary paths and exact native permission plans retain SQL count/order/page
execution. Unknown custom policies retain runtime checks. A denied scalar/FK
excludes its root row before counts and filled pages. A denied plural child
cannot act as a predicate witness or add join multiplicity. Group metrics use
independent authorized contributor subsets. Real validation and callback errors
still fail the operation. Search retains its separate strict projection contract.
