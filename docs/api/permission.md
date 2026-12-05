# Permission API

Use manager permission classes to declare access policy, registered checks to
reuse predicates, and audit loggers to observe evaluated decisions. Begin with
[permission concepts](../concepts/permission/index.md) and
[where enforcement runs](../concepts/permission/index.md#where-permissions-run).
This page documents the concrete extension contracts; normal manager writes
and generated GraphQL resolvers already call their owning checks.

## Core classes

::: general_manager.permission.base_permission.BasePermission

`BasePermission` is abstract. Its constructor and helper contracts below are
implemented or inherited by concrete permission classes. In application code,
use the manager's policy, for example `Project.Permission(...)` or
`Project.Permission.check_create_permission(...)`, rather than calling checks
on `BasePermission` itself. Normal manager writes already invoke those checks.

`BasePermission(instance, request_user)` stores the permission context and
resolves `request_user` through `get_user_with_id()`. The request user may be a
Django user, `AnonymousUser`, `SimpleLazyObject`, or a primary-key value. Lazy
users are forced once; existing user objects are returned unchanged; lookup
failures, invalid primary-key values, and unsupported values resolve to
`AnonymousUser`.

`check_create_permission(data, manager, request_user)` and
`check_update_permission(data, old_manager_instance, request_user)` accept
`dict[str, object]` payloads. Each payload key is checked as an attribute; empty
payloads still evaluate the operation-level gate once. Superusers bypass checks
and, when audit logging is enabled, emit bypass audit events. Denials are
logged with manager/action/user context, collected, and raised as one
`PermissionCheckError`. `check_delete_permission()` iterates the manager's
permission attributes and follows the same superuser, audit, denial logging, and
denial aggregation behavior. When no permission attributes are declared, it
evaluates the class-level delete gate once; an anonymous user therefore remains
denied by the default `isAuthenticated` rule.

`can_read_instance()` returns `True` for superusers and for read plans that do
not require a row-level check. Otherwise it infers candidate readable attributes
from the manager `_attributes` mapping or dictionary permission payload keys and
returns after the first allowed read attribute. When candidate attributes are
available but all of them deny access, it returns `False`. If no candidate
readable attribute can be inferred, it raises `NotImplementedError`.

`PermissionCheckError(user, errors)` renders the user as `anonymous` when no
`id` is available, otherwise as `id=<id>`, and includes the collected denial
messages.

`_get_permission_filter(permission)` resolves a permission expression to optional
`filter`/`exclude` mappings with object-valued lookup values. Superusers and
registered permission filters that return `None` or a `PermissionFilterDecision`
both produce empty filter and exclude mappings for this low-level compatibility
helper. Read-plan composition preserves static decisions so GraphQL list and
search resolvers can short-circuit definitive allow/deny outcomes.
`_get_permission_filter_info(permission)` returns the same constraint plus a
boolean indicating whether the permission was representable as a prefilter;
`None` and static decisions mean `False`. Unknown permission names raise
`PermissionNotFoundError`.

::: general_manager.permission.manager_based_permission.AdditiveManagerPermission

::: general_manager.permission.manager_based_permission.OverrideManagerPermission

::: general_manager.permission.manager_based_permission.ManagerBasedPermission

### Relation field permissions

For a declared forward foreign key or one-to-one relation, the relation name and
its raw ID attribute share field-permission declarations. A rule declared only
under `project` also protects `project_id`, and a rule declared only under
`project_id` also protects `project`. Explicit, non-derived manager-typed
`RequestField` relations follow the same rule. Ordinary scalar names and
many-to-many `_list` aliases are not inferred as relation pairs.

```python
class Permission(OverrideManagerPermission):
    __update__ = ["isAuthenticated"]
    project = {"update": ["isAdmin"]}
    # No separate `project_id = project` declaration is needed.
```

Each action is resolved separately. When both aliases explicitly define rules
for the same action, **both groups must allow it**, regardless of which spelling
the caller supplies. Alternatives inside each list remain OR alternatives;
between the two lists the requirement is AND. An empty list allows its group
but does not bypass a restrictive group on the other alias. Repeating identical
definitions is harmless.

`AdditiveManagerPermission` still requires the CRUD base rule as well as the
field groups. `OverrideManagerPermission` still replaces the CRUD base rule
when a matching field declaration exists. Delegated authorization and superuser
behavior remain unchanged. Field rules do not become row-visibility or
field-free operation rules. Read-field optimization uses the same declared
relation metadata rather than skipping a restriction under the other alias.

This rule for permission **definitions** is independent of value precedence:
a single supplied relation alias is protected, even though raw-ID value
precedence applies only when both values are explicitly supplied.

### Delegated manager configuration

`AdditiveManagerPermission` and `OverrideManagerPermission` expose the class
configuration attribute:

```python
__based_on__: ClassVar[str | None] = None
```

Set it to the name of a related manager field to make the related manager's
permission the outer CRUD gate. Create, update, and delete delegate the same
operation to the related manager. Read filters are prefixed with
`<field>__` and combined with the local read plan. `ManagerBasedPermission` is
the deprecated compatibility alias for `AdditiveManagerPermission`; it keeps
the same `__based_on__` behavior.

The public CRUD entry points retain these signatures and return `None` on
success:

```python
BasePermission.check_create_permission(
    data: dict[str, object],
    manager: type[GeneralManager],
    request_user: UserLike | object,
) -> None

BasePermission.check_update_permission(
    data: dict[str, object],
    old_manager_instance: GeneralManager,
    request_user: UserLike | object,
) -> None

BasePermission.check_delete_permission(
    manager_instance: GeneralManager,
    request_user: UserLike | object,
) -> None
```

`data` may contain either a related manager object (`project`) or the
normalized foreign-key value (`project_id`). Update checks use the proposed
post-update relation. When both aliases are explicitly supplied in the same
ORM create or update call, `project_id` wins regardless of keyword order,
including an explicit `None`, matching ORM normalization. A lone `project`
update overrides the old relation and its old ID; a lone `project_id` update
also replaces both views. For a foreign key with `to_field`, both manager-valued
and raw-ID inputs use the actual target field, not necessarily the related
manager's primary key, in permission checks and the persisted write.

Instance-level delegation raises `PermissionCheckError` when the related
manager denies the operation, `InvalidBasedOnConfigurationError` when the
configured relation is missing, and `InvalidBasedOnTypeError` when it resolves
to a non-`GeneralManager` value. Missing or null relation values use the
configured default CRUD permissions; invalid identifiers fail rather than
falling back to those defaults. The class-level permission context cannot
resolve a concrete relation and therefore defers the delegated read check to
the row-level path.

::: general_manager.permission.mutation_permission.MutationPermission

`MutationPermission` protects custom GraphQL mutations registered with
`graph_ql_mutation`. Subclasses normally declare `__mutate__: ClassVar[list[str]]`
with permission expressions that apply to every payload field. Any expression in
that list may grant the global mutation gate. A subclass may also declare
field-specific `list[str]` class attributes whose names match payload keys; those
expressions add a second gate for that field. For matching fields, both the
global gate and the field-specific gate must pass. Expressions within one list
are alternatives. Payload fields with no field-specific list are governed by the
global gate alone. Field-specific declarations are collected across the
permission class MRO from base to derived classes; a child declaration for the
same field replaces the inherited declaration.

`MutationPermission.check(data, request_user)` receives the normalized mutation
argument mapping. Manager-typed GraphQL arguments have already been converted to
manager instances. `request_user` may be a Django user, `AnonymousUser`, lazy
user, or user identifier; non-user values are resolved through the same helper as
manager CRUD permissions, falling back to anonymous access when resolution fails.
Directly constructing `MutationPermission(data, request_user)` expects an already
resolved Django user or `AnonymousUser`.

Omitting `__mutate__` denies by default. Setting `__mutate__ = []` intentionally
allows the global mutation gate, while field-specific lists still apply to their
matching payload keys. `__mutate__` itself is resolved through normal class
inheritance, so a subclass may inherit a base class's global mutation gate.
`__mutate__` must be a `list` containing only strings; tuples, mixed-type lists,
non-list values, and other sequences deny the global gate.

Empty field-specific lists allow that field gate. Non-dunder attributes whose
value is a `list` containing only strings are collected as field-specific
permission lists while walking the permission class MRO; a child list replaces
an inherited list for the same field. Mixed-type lists, tuples, other sequences,
constants, and non-list attributes are ignored. `describe_permissions(attribute)` returns
declared expressions for diagnostics in evaluation order, with global expressions
first and matching field expressions second, without deduplication. Superusers
bypass expression evaluation. When audit logging is enabled, `check()` emits one
mutation audit event per payload key and marks superuser events as bypassed. On
denial, all failed fields are collected and one `PermissionCheckError` is raised.

## Data access helpers

::: general_manager.permission.permission_data_manager.InvalidPermissionDataError

::: general_manager.permission.permission_data_manager.PermissionDataManager

`PermissionDataManager` is the public wrapper used by create, update, delete,
mutation, and delegated permission checks when the permission engine needs one
attribute-access surface for either a payload dictionary or a manager instance.

Dictionary payloads must be `dict` instances or subclasses, not arbitrary
`Mapping` objects. Ordinary attributes use `dict.get(...)`, so missing values
resolve to `None`; `manager=None` is valid when delegated manager resolution is
not needed. When `manager` supplies ORM metadata for a forward foreign-key or
one-to-one relation, either input spelling exposes both attributes:
`candidate.project` is the related manager (or Django object for an unwrapped
model) and `candidate.project_id` is the raw foreign-key value. Both identify the
same target; an explicit null resolves both to `None`. Resolving an object from
an ID may load the related row and propagate invalid-value or missing-row errors.
Resolved ORM alias values are cached only within that check wrapper.
Related-row lookup uses source-instance database routing hints and the related
model's base manager, including rows hidden by its default manager. Standalone
permission checks build hints from submitted concrete fields and field-converted
literal defaults without executing callable defaults. In a built-in ORM create
with database routers, resolving a supplied related object initializes the
source model when needed. The write reuses its initialized defaults, including
values from callable defaults. The check loads the related row on the selected
write database. If validation changes that database or a checked relation key,
the create raises `PermissionError` before saving. Custom ORM writers need a
fixed interface database alias to resolve a related object in a create
permission when database routers are installed. A custom create permission
that copies the payload must preserve the checked relation keys. No relation
aliases are inferred for ordinary scalar fields.

Custom related-manager and interface constructors run normally. Their result
must preserve the resolved row's primary key, database alias, and foreign-key
target value. A constructor that cannot reconstruct that row raises
`PermissionRelationResolutionError` before the permission rule can evaluate
another row.

The `permission_data` property retains the original payload mapping; the
consistent relation view is provided by attribute access. Wrapper properties
win over same-named payload keys, so a key such
as `"manager"` must be read from `permission_data` directly. For manager
instance payloads, lookups delegate to `getattr(instance, name)` and therefore
follow the manager's normal attribute behavior.

`for_update(base_data, update_data)` requires `base_data` to support
`dict(base_data)`, shallowly overlays `update_data`, and records
`type(base_data)` as the associated manager class. The wrapper exposes only the
merged final state; keep the original manager instance separately when a rule
needs an explicit before/after comparison. Unsupported payload types raise
`InvalidPermissionDataError` with the stable message
`permission_data must be either a dict or an instance of GeneralManager.`

Its exact signature is
`for_update(base_data: GeneralManagerData, update_data: dict[str, object]) -> PermissionDataManager[GeneralManagerData]`.
Values from `update_data` replace matching base keys. Relation resolution keeps
the explicitly submitted update separate from the old snapshot, so an old
`project_id` cannot outrank a new `project`. Only when both aliases occur in
`update_data` does its explicit `project_id` win. If neither is supplied, the old
relation remains available for permission checks.

ORM model rules receive the proposed backing Django model during `full_clean()`.
The write payload is normalized before assignment, so rules also see matching
relation and raw-ID attributes without a separate rule adapter. These ORM
relation semantics do not infer relationships for untyped payloads or arbitrary
objects passed directly to `Rule.evaluate()`.

Request interfaces support the same check-view aliases for explicitly
manager-typed, non-derived `RequestField` attributes, including optional types. Single-ID
targets expose the scalar ID; composite targets expose a complete identification
mapping. A scalar alone cannot identify a composite target. Request serializers
retain the submitted key set and lone values; if both aliases are explicit, the
relation value is reconciled to the ID target before rule checks and serialization.
Existing `source`/`normalizer` hooks are used only to read the old relation, not
to invent remote write keys. See the
[request write contract](../concepts/interfaces/request_interface.md).

## Registry and reusable checks

::: general_manager.permission.permission_checks.PermissionFilterDecision

::: general_manager.permission.permission_checks.register_permission

::: general_manager.permission.permission_checks.permission_functions

`register_permission(name, *, permission_filter=None)` returns a decorator for
custom permission checks. Applying the decorator registers the function in the
global `permission_functions` registry and returns the original function
unchanged. Duplicate names raise `ValueError` when the decorator is applied.

Permission methods receive `(instance, user, config)` and return `True` to allow
access or `False` to deny access. `config` is the list of colon-separated values
after the permission name, so `"belongsToCustomer:customer"` passes
`["customer"]`. The low-level evaluator normalizes permission method results
with `bool(...)`, but custom methods should return real `bool` values.

`name` is stored exactly as the registry key. Permission expression parsing
splits on `&` and `:` without escaping, so use colon-free names for permissions
that must be referenced from permission strings. Empty config segments are
preserved: `"rule:"` passes `[""]`, and `"rule::x"` passes `["", "x"]`.

Permission filters receive `(user, config)` and return one of these shapes:

- `None` when the rule cannot be represented as a queryset prefilter and needs
  a concrete instance check.
- `{"filter": {"field": value}}` for Django-style filter kwargs.
- `{"exclude": {"field": value}}` for Django-style exclude kwargs.
- Both `filter` and `exclude` keys when a rule needs both constraints.
- `PermissionFilterDecision.ALLOW_ALL` when this user/config combination may
  read every possible instance.
- `PermissionFilterDecision.DENY_ALL` when this user/config combination may
  read no instances.

For example, a user-only rule can make the static decision directly:

```python
from general_manager.permission import PermissionFilterDecision, register_permission


def is_tenant_operator_filter(user, config):
    if user.is_authenticated and user.tenant_role == "operator":
        return PermissionFilterDecision.ALLOW_ALL
    return PermissionFilterDecision.DENY_ALL


@register_permission(
    "isTenantOperator", permission_filter=is_tenant_operator_filter
)
def is_tenant_operator(instance, user, config):
    return bool(user.is_authenticated and user.tenant_role == "operator")
```

Mappings constrain candidate rows; they do not by themselves make a static
authorization claim. `None` keeps authorization conditional and requires a
concrete instance check. `ALLOW_ALL` is stronger: it grants every possible
instance for that user/config pair, while `DENY_ALL` grants none. Return
`ALLOW_ALL` only when that statement is true for every row: an incorrect value
broadens access.

Registry entries always contain a callable `permission_filter`. When a
permission is registered without one, GeneralManager stores a default callable
that returns `None`.

For Django queryset authorization, GeneralManager applies returned constraints as
`queryset.filter(**filter_kwargs).exclude(**exclude_kwargs)`. Search backends use
the `filter` side as a backend prefilter and rely on the final instance gate for
`exclude` checks. Custom permission methods and filters are called without
exception wrapping; exceptions from those callables propagate to the caller.

`permission_functions` is a normal process-local mutable dictionary. Direct
mutation changes later permission checks in the current process. Tests may
snapshot and restore it, but application code should prefer
`register_permission()` so duplicate-name protection stays active.

Built-in registry names:

| Name | Config | Instance check | Query filter |
| --- | --- | --- | --- |
| `public` | none | Allows every user, including anonymous and inactive users. | `ALLOW_ALL` |
| `denyAll` | none | Denies every user evaluated by the rule. | `DENY_ALL` |
| `matches` | `<field>:<value>` | Allows when `str(getattr(instance, field)) == value`. | `{"filter": {field: value}}`; `DENY_ALL` when fewer than two configuration values are supplied. |
| `isAdmin` | none | Allows Django staff users, including superusers. | `ALLOW_ALL` for staff; otherwise `DENY_ALL` |
| `isSelf` | none | Allows when `instance.creator == user`. | `{"filter": {"creator_id": user.id}}`; `DENY_ALL` when the user has no id. |
| `isAuthenticated` | none | Allows authenticated users. | `ALLOW_ALL` when authenticated; otherwise `DENY_ALL` |
| `isActive` | none | Allows active users. | `ALLOW_ALL` when active; otherwise `DENY_ALL` |
| `hasPermission` | `<app_label.codename>` | Delegates to `user.has_perm(...)`. | `ALLOW_ALL` when granted; otherwise `DENY_ALL` |
| `inGroup` | `<group name>` | Allows users in the named Django group. | `ALLOW_ALL` when in the group; otherwise `DENY_ALL` |
| `relatedUserField` | `<field>` | Allows when `getattr(instance, field) == user`. | `{"filter": {f"{field}_id": user.id}}`; `DENY_ALL` when configuration is missing or the user has no id. |
| `manyToManyContainsUser` | `<field>` | Allows when the related manager contains the user. | `{"filter": {f"{field}__id": user.id}}`; `DENY_ALL` when configuration is missing or the user has no id. |

`denyAll` was added in 0.97.0. It is an ordinary expression, not a veto:
permission-list entries are alternatives, so another allowed entry can grant
access. Permission classes bypass evaluation for superusers. See the
[denial recipe](../examples/permission_cookbook.md#deny-an-operation).

## GraphQL permission capabilities

::: general_manager.permission.graphql_capabilities.object_capability

::: general_manager.permission.graphql_capabilities.permission_capability

::: general_manager.permission.graphql_capabilities.mutation_capability

::: general_manager.permission.graphql_capabilities.CapabilityEvaluationContext

::: general_manager.permission.graphql_capabilities.GraphQLPermissionCapability

## Audit logging

::: general_manager.permission.audit.AuditLogger

::: general_manager.permission.audit.AuditLoggerClosedError

::: general_manager.permission.audit.FileAuditLogger

::: general_manager.permission.audit.DatabaseAuditLogger

::: general_manager.permission.audit.configure_audit_logger

::: general_manager.permission.audit.configure_audit_logger_from_settings

::: general_manager.permission.audit.get_audit_logger

::: general_manager.permission.audit.audit_logging_enabled

::: general_manager.permission.audit.emit_permission_audit_event

::: general_manager.permission.audit.PermissionAuditEvent

## Utility functions

::: general_manager.permission.utils.validate_permission_string

`validate_permission_string(permission, data, request_user)` is the low-level
AND evaluator used by permission classes and mutation checks. It splits
`permission` on `&`, evaluates fragments left-to-right, and stops at the first
fragment whose registered permission method returns `False`. A later unknown
permission name is therefore raised only when every earlier fragment grants
access.

Each reached fragment is split on `:`. The first part selects a key from
`permission_functions`; the remaining parts are passed unchanged as the
permission method's `config` list. There is no escaping: `rule:` passes `[""]`,
`rule::x` passes `["", "x"]`, `rule&&other` attempts to resolve an empty
permission name between the two ampersands, and an entirely empty string also
attempts to resolve the empty permission name. Unknown reached names raise
`PermissionNotFoundError`, and exceptions from custom permission methods
propagate unchanged. Permission method results are normalized through `bool(...)`
before the AND expression continues.

::: general_manager.permission.utils.PermissionNotFoundError

`PermissionNotFoundError.permission` stores the full unresolved fragment,
including any colon-separated config, and the exception message remains
`Permission <fragment> not found.`

Lazy Django relation references are resolved using the final ORM relation model
when constructing create/update permission candidates. An early cached string
reference does not prevent an otherwise authorized operation. Unresolved model
metadata fails closed; raw-ID precedence, database routing, and verification of
the hydrated manager's identity remain unchanged.
