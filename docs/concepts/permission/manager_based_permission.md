# Manager-Based Permissions

Choose a manager-based permission class according to how field rules should
combine with the operation's default rule:

- `AdditiveManagerPermission`: attribute-specific rules add an extra gate on top of the class-level CRUD rule.
- `OverrideManagerPermission`: attribute-specific rules replace the class-level CRUD rule for that field/action.

`ManagerBasedPermission` remains available as a compatibility alias for `AdditiveManagerPermission`, but new code should use the explicit class names.

## Configuration

Add a nested policy to your manager. This fragment uses built-in permission
keywords; the [permission tutorial](../../howto/add_permission_rule.md) shows a
complete manager and verifies allowed and denied operations.

```python
from general_manager import GeneralManager
from general_manager.permission import AdditiveManagerPermission

class Project(GeneralManager):
    ...

    class Permission(AdditiveManagerPermission):
        __read__ = ["public"]
        __create__ = ["isAdmin"]
        __update__ = ["isAdmin", "inGroup:project-editors"]
        __delete__ = ["isAdmin"]
```

Each list contains permission expressions evaluated by
`validate_permission_string`. Expressions name registered permission functions:

- Built-in keywords such as `public`, `denyAll`, `isAuthenticated`, `isAdmin`
  (Django staff access), or `inGroup:project-editors`.
- Custom keywords added with `register_permission`; see
  [custom permission functions](#custom-permission-functions).

A method with a matching name on the manager is not discovered automatically.
An unregistered name raises `PermissionNotFoundError` when evaluation reaches
it. Use the exact registry spelling: `isAdmin` and `inGroup`, not `is_staff` or
`group`.

Each expression is an alternative: if any expression evaluates to `True`, the
action is allowed. Within one expression, `&` is an AND operator, so
`"isAuthenticated&inGroup:project-editors"` requires both checks. The same algebra
is used while planning read access: a static deny in an AND expression denies that
alternative, a static allow contributes no additional restriction, and the
remaining mapping or instance checks determine conditional alternatives.

Use `__delete__ = ["denyAll"]`, for example, to deny an operation without
depending on a field value that is unlikely to occur. You can also use it in a
field rule. A read gate containing only `denyAll` excludes all rows without
per-instance checks. It is not a veto over other alternatives in the same list:
an allowed alternative can still grant access. The usual superuser bypass
still applies. Do not use an empty rule list to express a denial.

Manager writes enforce these policies with the actor supplied as `creator_id`.
Read policies are enforced by generated GraphQL or an explicit caller-owned
authorization flow; plain Python manager/bucket reads do not apply them. See
[where permissions run](index.md#where-permissions-run).

## Default permissions from settings

If a permission class does not define one or more CRUD lists explicitly,
`AdditiveManagerPermission` and `OverrideManagerPermission` fill them from Django settings:

```python
GENERAL_MANAGER = {
    "DEFAULT_PERMISSIONS": {
        "READ": ["public"],
        "CREATE": ["isAuthenticated"],
        "UPDATE": ["isAuthenticated"],
        "DELETE": ["isAuthenticated"],
    }
}
```

When `GENERAL_MANAGER["DEFAULT_PERMISSIONS"]` is not configured, these same
values are used as the built-in fallback.

Default permission values may be configured with uppercase keys such as `READ`
or lowercase keys such as `read`; uppercase wins when both are present. The
configured value is copied with `list(...)`, so use a list or another iterable of
permission-expression strings.

This affects three places:

- subclasses that omit `__read__`, `__create__`, `__update__`, or `__delete__`
- direct use of `AdditiveManagerPermission`, `OverrideManagerPermission`, or the `ManagerBasedPermission` compatibility alias
- `__based_on__` permissions when the delegated manager attribute exists but is `None`

For `__based_on__` subclasses, implicit CRUD defaults are still initialised as
empty lists at class creation time so delegation remains the primary source of
permissions. If the delegated object is `None` at runtime, the instance falls
back to the configured defaults above unless the subclass explicitly defined its
own CRUD list for that action. If the configured delegated attribute is missing
for an instance-level check, `InvalidBasedOnConfigurationError` is raised.
Class-level checks cannot inspect a concrete delegated object, so missing
delegation there keeps the read plan fail-closed by requiring a row-level
instance check. If the delegated attribute resolves to a value that is neither a
`GeneralManager` instance nor a manager class after any field-type dictionary/id
coercion, `InvalidBasedOnTypeError` is raised.

## Attribute-level rules

Define nested dictionaries to restrict specific attributes:

In these fragments, `isFinanceTeam` is an application-specific registered
permission. For a simple Django group rule, use `inGroup:finance` instead.

```python
class Permission(AdditiveManagerPermission):
    total_capex = {
        "update": ["isFinanceTeam"],
    }
```

### Merge semantics

Use `AdditiveManagerPermission` when a field-specific rule should add a second requirement:

```python
class Permission(AdditiveManagerPermission):
    __update__ = ["isAdmin"]
    total_capex = {"update": ["isFinanceTeam"]}
```

For `total_capex`, the user must satisfy both `isAdmin` and `isFinanceTeam`.

Use `OverrideManagerPermission` when a field-specific rule should replace the class-level CRUD rule:

```python
class Permission(OverrideManagerPermission):
    __update__ = ["isAdmin"]
    total_capex = {"update": ["isFinanceTeam"]}
```

For `total_capex`, only `isFinanceTeam` is evaluated locally; the class-level `__update__` rule still applies to other attributes.

Field-specific dictionaries are collected across the permission class MRO from
base classes to derived classes. A child declaration for the same field replaces
the inherited declaration, so a subclass with no declaration retains its
parent's field rules while an explicit declaration can change them.

When `__based_on__` is set, delegated permissions always remain an outer gate
in both classes. In read planning this is an AND with the local alternatives:
the delegated plan must allow access as well as one local alternative. A
delegated `DENY_ALL` therefore denies the result, while a delegated `ALLOW_ALL`
leaves the local plan unchanged. Conditional delegated filters are prefixed with
`<based_on>__` before being combined with local filters.

## Permission filters

`AdditiveManagerPermission.get_permission_filter()` and
`OverrideManagerPermission.get_permission_filter()` retain the legacy filter
interface. Their newer `get_read_permission_plan()` counterpart additionally
captures whether a read is statically `allow_all`, statically `deny_all`, or
conditional. It is an internal resolver adapter, rather than a public
application import; its `decision` field defaults to `"conditional"` so
plan-shaped compatibility objects that predate the field keep the safe legacy
behavior.

For conditional plans, read expressions become queryset prefilters. Generated
GraphQL list/search resolvers apply the plan before any necessary final
per-instance check, so an unfilterable rule remains fail-closed. Plain Python
buckets do not apply these plans automatically. Static allow and deny avoid that
work:
list resolvers return every candidate row or an empty result respectively,
without per-row authorization calls. Aggregate authorization logs are emitted
only for conditional list/search paths that actually required the final
instance check; they record candidate, authorized, and denied counts plus the
reason labels. Custom callbacks that return mappings remain conditional.
Mappings may fully constrain a conditional plan without a final per-instance
check. `None` requires the final per-instance check. Legacy
`get_permission_filter()` fallback also requires that check.

`get_read_permission_plan()` combines delegated `__based_on__` filters and local
read filters as alternative constraint groups. Delegated filter and exclude keys
are prefixed with `<based_on>__` before they are merged with local constraints.
The plan requires a row-level instance check when a read rule is unfilterable,
when delegated permissions are evaluated in class context without a concrete
object, or when delegated/local filter keys conflict. Reason labels are sorted
for deterministic diagnostics.

The read path also plugs into the project's existing observability pattern:

- GraphQL list and search paths emit one aggregate structured log event per manager/query path only when a conditional plan requires the final instance gate, with the structured payload attached at the log call site (for example `logger.info(..., context=...)`).
- The log context records candidate rows, authorized rows, denied rows, whether a final instance gate was required, and the reason labels that triggered it.
- These events complement the existing GraphQL metrics pipeline; the permission hardening does not introduce a separate telemetry subsystem or a new public metrics API.

## Custom permission functions

Use the `register_permission` decorator to add project-specific keywords to the global permission registry:

```python
from general_manager.permission import register_permission


@register_permission("isProjectOwner")
def is_project_owner(instance, user, _config):
    return bool(user.is_authenticated and instance.owner_id == user.pk)
```

This example assumes the manager declares an `owner` foreign key and therefore
exposes `owner_id`. The function receives the object being checked, the resolved
user and a list of colon-separated configuration values. Write checks may pass
a `PermissionDataManager` representing the proposed create/update data. Declare
separate field rules if changing the owner itself needs a stricter policy.

For a read policy, supply a matching filter when the same decision can be
represented as a lookup. Replace the registration above with this version;
do not register both under the same name:

```python
from general_manager.permission import PermissionFilterDecision, register_permission


def project_owner_filter(user, _config):
    if not user.is_authenticated:
        return PermissionFilterDecision.DENY_ALL
    return {"filter": {"owner_id": user.pk}}


@register_permission(
    "isProjectOwner", permission_filter=project_owner_filter
)
def is_project_owner(instance, user, _config):
    return bool(user.is_authenticated and instance.owner_id == user.pk)
```

The filter and predicate must describe the same allowed records. If the policy
cannot be represented by a filter, omit `permission_filter` or return `None`
and let generated GraphQL perform the required instance checks.

Registered permissions are available in every process that imports their
module. Put registrations in the application's auto-imported `managers.py`, or
import a dedicated permissions module from there before the policy is used.
Attempting to register the same name twice raises `ValueError` to prevent
accidental overrides.

The duplicate check runs when the returned decorator is applied, because that is
the point where the function is inserted into the global `permission_functions`
registry. Each registry entry stores the permission method and a callable
`permission_filter`. If you omit `permission_filter`, the stored callable
returns `None`.

Permission filters can return `{"filter": {...}}`, `{"exclude": {...}}`, both
keys, or `None`. A user/config-only rule may instead return
`PermissionFilterDecision.ALLOW_ALL` or `PermissionFilterDecision.DENY_ALL`:

```python
from general_manager.permission import PermissionFilterDecision, register_permission


def is_tenant_operator_filter(user, _config):
    return (
        PermissionFilterDecision.ALLOW_ALL
        if getattr(user, "is_staff", False)
        else PermissionFilterDecision.DENY_ALL
    )


@register_permission(
    "isTenantOperator", permission_filter=is_tenant_operator_filter
)
def is_tenant_operator(_instance, user, _config):
    return bool(getattr(user, "is_staff", False))
```

Use a static decision only when every row has the same outcome for that
user/configuration. `ALLOW_ALL` and `DENY_ALL` are preserved while read plans
compose `&` fragments as AND and permission-list entries as OR alternatives;
`None` remains the correct result for a rule that needs a concrete instance.
The GraphQL/list path applies mapping constraints as `filter(...).exclude(...)`
and still evaluates a final per-instance read check for conditional rules that
need it. Search backends receive the `filter` side as the backend prefilter and
rely on the final instance gate for `exclude` checks.

Permission expressions use simple string splitting: `&` joins sub-permissions and
`:` separates the registry name from config values. There is no escape syntax,
and empty config segments are passed through. The registry itself is a normal
mutable dictionary, but production code should use `register_permission()` so
duplicate-name protection remains in place.

## Superuser bypass

`BasePermission` short-circuits evaluation for users with `is_superuser=True`. Superusers skip all CRUD checks and associated queryset filters, ensuring the registry logic never blocks administrative maintenance tasks.

## Delegation in mutation payloads

For `__based_on__ = "parent"`, create and update checks accept both a `parent`
manager object and the normalized `parent_id` produced by GraphQL. Normalized
foreign-key values resolve through the relation's target field, including
`to_field` relations. Delegation preserves the operation: creating a child checks
its parent's **create** permission; updates check **update**, and deletes check
**delete**.

Updates check the proposed parent after applying explicit inputs over existing
state. If Python callers provide both relation aliases, their input order follows
ORM normalization: the last alias wins. Missing or null parents retain the
configured default-permission behavior; invalid identifiers fail rather than
falling back to those defaults.
