# Schema Auto-Generation

`general_manager.api.graphql.GraphQL` inspects manager interfaces and creates matching Graphene types and mutations.
Classes without an `Interface` are ignored by interface and mutation
registration.

## Type mapping

For each manager class, GeneralManager:

1. Registers a Graphene `ObjectType` with fields derived from interface attribute types.
2. Creates resolvers that read values from the underlying manager or bucket.
3. Adds fields for every `@graph_ql_property` method. Union types and optional hints are converted into GraphQL-friendly types.
4. Registers measurement scalars (`MeasurementScalar`) and object wrappers so units stay intact.
5. Adds a `capabilities` field only when the manager exposes GraphQL permission capability declarations.

Single-valued manager relations are exposed as object fields. Generated
relation-list fields and `Bucket[Manager]` properties named with the `_list`
suffix are paginated, with filtering, sorting, and pagination arguments.
Grouping, when supported, uses a separate generated sibling field.
A native `@graph_ql_property` returning a manager, `list`, `tuple`,
or `set` instead follows its return annotation even if its name ends in
`_list`: a manager becomes an object and a native collection becomes a plain
GraphQL list. The owning property is checked for read access before evaluation,
and unreadable manager collection members are omitted. See the [property
guide](../../howto/expose_via_graphql.md#expose-manager-valued-properties) for a
declaration and the [cookbook](../../examples/graphql_queries.md#query-manager-valued-properties)
for a query.

### Identity fields

ORM primary keys and raw scalar foreign-key references map to GraphQL `ID`,
including integer, UUID, and string keys. For example, an actual primary key
named `code` becomes `code: ID`, and the raw foreign-key alias `owner_id`
becomes `ownerId: ID`. ID outputs serialize as JSON strings. Manager relations
still expose their object or paginated object fields; mutation reference lists
use `[ID]`, and references to composite managers use structured inputs.
Within a structured reference, an ORM constructor PK still uses `ID`; additional
business inputs retain their native scalars. Optional calculation/request
business inputs named `id` retain their declared nullability in generated CRUD
arguments.
Structured write references use the referenced manager's constructor for
validation. For a `to_field` relation they resolve the actual target-field value;
scalar `to_field` inputs continue to accept that raw referenced value.

The ORM descriptor records `is_identifier`, `is_primary_key`, and
`is_auto_primary_key` metadata from the Django fields. Native Python types and
scalar hints remain in that metadata. Names alone do not identify a field:
ordinary fields such as `external_id`, and calculation/request composite
business inputs named `id`, retain their native GraphQL scalars.

A manager whose record outputs always have a persisted primary key can set
`graphql_non_null_primary_key = True` on the manager class. The generated
record type then exposes the stored scalar PK as `ID!`. An extra field read
restriction, delegated permission, or unknown permission implementation keeps
it nullable. A foreign key that is itself the primary key also stays nullable
because access to the related record may be restricted. This setting does not
change read permissions. Ordinary foreign
keys, group outputs, computed scalar IDs, and request or calculation inputs are
unchanged. For an unreadable record with a required PK, a nullable singular
relation or nullable direct record field in an output value or mutation
returns `null`. A permitted mutation can still report `success: true`.
Use an optional record annotation on a `GraphQLType` for this behavior.
A non-null record field can propagate a GraphQL error when its required ID
is selected. Virtual composite keys stay nullable.
See the [setup guide](../../howto/expose_via_graphql.md#require-a-stored-primary-key)
and [API contract](../../api/graphql.md#required-primary-key-outputs).

Native properties lose their source field's identity metadata. Declare that
contract explicitly with `@graph_ql_property(is_identifier=True)`: an `int`,
`str`, or `UUID` result becomes `ID`, and a homogeneous `list`, `tuple`, or
`set` of those values becomes `[ID]`. Optional values and elements remain
nullable, as do ordinary manager property fields. Resolver, cache, database,
and detached `Bucket.values()` / `values_list()` values keep their native types.
Neither an ID-like name nor `query_annotation=F("id")` implies identity.
Manager objects and output value objects retain their existing object shapes;
do not mark them as native identifiers.

Equality, exact, and membership filters for identity fields use `ID`, `ID`,
and `[ID]`, respectively. Range comparisons retain their native scalar,
including any `graphql_scalar="bigint"` hint. Server-side conversion preserves
the Python and database identifier types. A UUID or string ORM PK still needs
the corresponding explicit constructor `Input(UUID)` or `Input(str)`
configuration; changing its GraphQL scalar does not configure that input.

This scalar change requires clients to update affected `Int`/`String` variable
declarations to `ID`, their lists to `[ID]`, and regenerate schema-derived
types. Keep returned IDs as strings in equality checks, application state, and
cache keys instead of converting them to numbers. See the [identifier
guide](../../howto/expose_via_graphql.md#filter-by-identifier) for configuration
and migration steps.

## GraphQL value types {#output-only-value-types}

Use the package-root `GraphQLType` when a response needs a nested object shape
but does not represent a manager with identity, lifecycle, or independent
operations. Import the module that declares each output type during startup so
the declaration is registered before the schema is built:

```python
from __future__ import annotations

from dataclasses import field

from general_manager import GraphQLType
from general_manager.measurement import Measurement
from your_app.managers import Task, User  # application-specific registered managers


class ProjectHour(GraphQLType):
    user: list[User]
    total_hours: Measurement
    task: Task
    notes: str | None = None
    tags: list[str] = field(default_factory=list)
```

`User` and `Task` in this illustrative import are application-defined
`GeneralManager` subclasses registered by your application; replace the import
with the module used by your project. The `user` and `task` values in the
property example below are likewise supplied by application-specific
calculation logic. The `GraphQLType` declaration describes their output shape;
it does not look them up or inject them.

Concrete subclasses automatically behave as frozen dataclasses; an explicit
`@dataclass` decorator is not needed. Dataclass defaults and
`default_factory` are supported, and `ClassVar` declarations are not exposed
as fields. The generated Graphene object is named `ProjectHourType`.

Python annotations define nullability and collection element nullability:

| Python annotation | GraphQL field |
| --- | --- |
| `str` | `String!` |
| `str \| None` | `String` |
| `list[User]` | `[UserType!]!` |
| `list[User \| None]` | `[UserType]!` |
| `list[User] \| None` | `[UserType!]` |

For native identity fields, use the explicit dataclass field metadata rather
than changing the Python annotation:

```python
class RecordProjection(GraphQLType):
    record_key: int = field(metadata={"is_identifier": True})
    record_keys: list[int | None] | None = field(metadata={"is_identifier": True})
    quantity: int
```

Import `field` from `dataclasses` and `GraphQLType` from `general_manager`.
The fields become `recordKey: ID!`, `recordKeys: [ID]`, and `quantity: Int!`.
Marked native `int`, `str`, and `UUID` identities and supported flat
`list`, `set`, and variadic tuple collections serialize as strings at the
GraphQL boundary. Python annotations and frozen values remain native.
Required/optional annotations determine both nullability levels exactly as
before. Missing/false metadata keeps ordinary scalars, including fields named
`id` or `external_id`; names never imply identity. Other flag values raise
a field-specific `TypeError`. This metadata describes the field's scalar
representation.

For scalar fields, the strict allowlist is `str`, `bool`, `int`, `float`,
`Decimal`, `datetime`, `date`, and subclasses of those types. Unknown
scalar-like classes are rejected; output declarations do not use the legacy
manager mapper's fallback to `String`. Other supported values are
`Measurement`, registered `GeneralManager` classes, registered `GraphQLType`
classes, and `list[T]`, `tuple[T, ...]`, or `set[T]` collections. Optional forms
use `T | None`. Bare collections, every fixed-length tuple (including
`tuple[int, int]`), `Any`, `Annotated[...]`, unresolved references, and unions
containing more than one non-null type are rejected during schema generation.
The same strict shape rules apply to marked identities, with native `UUID`
additionally accepted only for explicitly marked fields. Bool, float, manager,
measurement, nested collection, and output-object identity annotations fail.

An output type can be returned by any `@graph_ql_property` using a direct,
optional, or collection annotation:

```python
class ProjectHoursSummary(GeneralManager):
    @graph_ql_property
    def project_hours(self) -> list[ProjectHour]:
        return [
            ProjectHour(
                user=[user],
                total_hours=Measurement(8, "h"),
                task=task,
            )
        ]
```

`GraphQLType` declarations describe values referenced by schema fields. A
custom mutation parameter can reuse a declaration as a separate
`<ClassName>Input` type. The owning manager controls access to a property
returning the value. Nested manager fields retain their manager's normal
read resolvers and permissions. Plain scalar and nested output fields share
the owning property's permission boundary.

Output declarations and generated output `ObjectType` classes use registries
separate from manager declarations and generated manager types. Manager-only
roots, filters, subscriptions, search, capabilities, and lifecycle tooling
continue to consume the manager registries.

For a complete declaration, property, startup, and query example, see the
[typed output-object recipe](../../examples/graphql_output_types.md).

### Relation annotation compatibility

Before mapping a relation, schema generation resolves its annotation to one
registered `GeneralManager` class. The resolver accepts:

- a concrete manager class such as `User`;
- a generated or existing Django model class that carries the manager
  back-reference;
- `Bucket[User]`, `list[User]`, `tuple[User, ...]`, or `set[User]`; and
- optional and union forms such as `User | None`, `Optional[User]`, and their
  postponed string equivalents, including `"Bucket[User]"` and
  `"typing.List[User]"`.

This lets annotations remain useful with `from __future__ import annotations`
and with manager classes declared in a different order. A postponed annotation
must name a manager that GeneralManager registers during startup. An ambiguous
union containing more than one manager target is not treated as a manager
relation, so use one manager target per generated relation field.

The same resolution controls generated object fields, relation-list fields,
relation filters, sort options, mutation inputs, and subscription identifiers.
For a task-oriented declaration pattern, see [Expose managers via
GraphQL](../../howto/expose_via_graphql.md#declare-manager-relations); the
[GraphQL query cookbook](../../examples/graphql_queries.md#query-a-manager-relation)
shows the resulting schema, and the [GraphQL API reference](../../api/graphql.md#relation-annotation-compatibility)
records the compatibility note for 0.64.1 and 0.64.2.

## Mutations

Create, update, and delete mutations are added automatically when the operation
is included in the manager's `__graphql_mutations__` allowlist and the interface
either overrides the base method or advertises the matching capability from
`Interface.get_capabilities()`. When no allowlist is declared, the boolean
`GENERAL_MANAGER["GRAPHQL_MUTATIONS_ENABLED"]` controls the default. It defaults
to `True` (all three), preserving automatic exposure; `False` makes it opt-in.
Override the complete set per manager, for example
`__graphql_mutations__ = {"create", "delete"}` to omit only generated updates, or
`__graphql_mutations__ = set()` to omit all generated CRUD. Sets and frozensets are
accepted; other containers and unknown operation names raise `TypeError` during
schema registration, before that manager's mutation registry entries change.
The allowlist is inherited normally and a subclass assignment replaces it.
Explicit allowlists override the global default, including under `False`.

This configuration controls generated GraphQL entry points only. It does not
enable unsupported interface operations, disable direct Python writes, change
manager permissions, hide read queries, or remove separately registered custom
mutations. Declare it before schema construction; it is not a runtime permission
switch. See the [configuration how-to](../../howto/expose_via_graphql.md#disable-selected-generated-mutations)
for a custom-update example.

If a mutation factory returns no class for a
supported operation, that operation is skipped and later supported operations are
still considered. Each mutation returns:

- `success`: boolean indicating whether the operation completed.
- `errors`: list of validation or permission errors when present.
- A field with the manager name containing the affected object.

Generated create and update mutations expose writable, non-derived interface
attributes and skip raw direct-relation ID aliases when the canonical relation
field is already present. Raw many-relation ID-list aliases such as
`member_id_list` are skipped when the canonical `member_list` relation exists.
ORM create mutations omit auto-increment primary keys and accept editable
manual primary keys as `ID`, including fields named `id`. A manual PK is
required when it has no default and optional when the model supplies one.
ORM update and delete mutations require a stable `id: ID!` target argument,
even when the actual PK has another name. Writable fields cannot overwrite
that target argument, and primary keys are excluded from update payload fields.
Calculation/request composite target inputs preserve their business scalars;
actual manager references retain their scalar or structured input shape.

Update mutations make every generated write field optional, filter out omitted
Graphene `NOT_PROVIDED` values, and forward an explicit history comment as the
manager `history_comment`. Create fields retain literal interface/model
defaults. The `NOT_PROVIDED` sentinel and callable defaults do not appear as
GraphQL defaults, and schema construction never evaluates those callables.
The ORM evaluates a callable model default at write time when the create field
is omitted. `NOT_PROVIDED` means there is no default and preserves the field's
requiredness. This does not relax model or input validation. Required create
fields without real defaults need non-null variable declarations; removing the `NOT_PROVIDED`
schema default can make an old nullable declaration invalid even when a value
is supplied. Update fields deliberately have no GraphQL argument default:
omitting a field, including a nullable variable that was not supplied, removes
it from the manager payload and preserves the stored value even when the model field has a
default. An explicit `null` is different: it is forwarded as `None` and clears a
nullable field or fails validation when the field does not accept null. With
Graphene's default camel-casing, clients send `historyComment`; Python-side
tests and helpers use `history_comment`. Delete mutations also accept optional
history-comment metadata and forward it to `delete()`. Explicit GraphQL `null`
is forwarded as `history_comment=None`; when the history comment argument is
omitted, the resolver does not send a `history_comment` keyword at all.

For relation inputs, the GraphQL schema exposes the canonical manager-facing
field names and normalizes them before calling the ORM mutation layer. A direct
manager relation such as `owner: User` is exposed as `owner` in the mutation and
is forwarded as `owner_id`. If metadata also contains `owner_id`, that raw alias
is not exposed separately. A many-valued relation such as `member_list:
list[User]` is represented by the Python argument key `member_list`, exposed to
GraphQL clients as `memberList` with Graphene's default camel-casing, and
forwarded as `member_id_list`. If metadata also contains `member_id_list`, that
raw alias is not exposed separately.

Custom mutations use the `@graph_ql_mutation` decorator from `general_manager.api.mutation`. The decorator analyses the function signature to generate GraphQL input arguments and return types.

### Relation input contract

Automatic GraphQL mutations accept relation inputs in the GraphQL-facing forms below and normalize them to the ORM mutation contract before persistence:

- Single-valued relations: `<field>` or `<field>Id`
- Many-valued relations: `<field>List` or `<field>IdList`

Internally, GeneralManager treats the canonical mutation payload as:

- Single-valued relations: `<field>_id`
- Many-valued relations: `<field>_id_list`

These public names assume Graphene's default `auto_camelcase=True`. If your schema disables auto-camelcase, the Python-side argument names remain available as `<field>`, `<field>_id`, `<field>_list`, and `<field>_id_list`.

This keeps GraphQL mutations compatible with Graphene field naming while preserving a predictable backend contract for ORM-backed interfaces.

### Schema-generation expectations

Schema generation should remain resilient when interface metadata includes edge-case field types:

- Measurement fields continue to map to `MeasurementScalar` / `MeasurementType`
- Native large integer fields and identity range filters may use `BigIntScalar`
  through `graphql_scalar="bigint"`; identity outputs and equality filters use
  `ID` while preserving that hint in metadata.
- Non-relational field types that do not map cleanly to a specific GraphQL scalar fall back to string-like handling instead of aborting schema construction

The intended behavior is that startup and schema registration remain reviewable and predictable even when a manager exposes less common field metadata.

## Relation Filters

Generated root query fields use the same public camelCase convention as nested
fields. For example, `PartSoldType` is exposed as `partSoldType` and
`partSoldTypeList`, not `partsoldtype` or `partsoldtypeList`.

Generated list queries expose scalar filters and relation filters. Direct
relations such as foreign keys and one-to-one fields use nested filter input:

```graphql
query {
  changeRequestFeasibilityList(filter: {
    changeRequest: { title: "Primary" }
  }) {
    items { id score }
  }
}
```

Collection relations such as reverse foreign keys and many-to-many fields expose
`any` and `none`:

```graphql
query {
  changeRequestList(filter: {
    changeRequestFeasibilityList: {
      any: { score_Gte: 7 }
    }
  }) {
    items { id title }
  }
}
```

`any` keeps rows with at least one related object matching the nested filter.
`none` removes rows that have a related object matching the nested filter.

The maximum relation nesting depth defaults to `1`. Configure it with:

```python
GENERAL_MANAGER = {
    "GRAPHQL_FILTER_RELATION_DEPTH": 2,
}
```

## Buckets and pagination

For bucket-returning fields, the schema registers list fields and page types. `PageInfo` exposes `total_count`, `current_page`, `total_pages`, and optional `page_size` so clients can implement cursor-less pagination quickly.

Generated root and bucket relation fields have `…List` and `…Groups` siblings.
Groups require `groupBy` and use a distinct grouped item type inside the normal
page envelope. Grouped singular manager relations become `…List` / `…Groups`
collections of original managers; these operations can be nested recursively.
Plain `List[GraphQLType]` fields retain their output shape and gain no query
arguments or grouping companions. Ordinary pages are named from their item
type: a manager `Project` uses `ProjectTypePage`, and a relation to a manager
named `ProjectType` uses `ProjectTypeTypePage`. This prevents entity and
reference managers from sharing a page type; schema clients using relation
fragments must use the canonical item-derived page name. See the
[grouping contract](filters_pagination.md#grouping) for aggregate values,
relation cardinality, permissions, and migration.

## Extending the schema

- Override `_map_field_to_graphene_read` to customise how specific Python types map to GraphQL fields (for example, using Relay nodes).
- Register additional scalars or enums by updating `GraphQL.graphql_type_registry` before building the schema.
- Combine auto-generated queries with handcrafted ones by subclassing the generated query root and adding custom fields.
- Register additional schema directives with `GENERAL_MANAGER["GRAPHQL_DIRECTIVES"]`:

```python
from graphql import DirectiveLocation, GraphQLDirective

GENERAL_MANAGER = {
    "GRAPHQL_DIRECTIVES": [
        GraphQLDirective(
            name="scenario",
            locations=[DirectiveLocation.FIELD],
        )
    ]
}
```

This setting only adds directives to the generated schema. If a directive needs runtime behavior, implement that separately with Graphene middleware or a custom execution context.
