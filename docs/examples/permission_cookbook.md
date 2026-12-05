# Permission Cookbook

These recipes provide drop-in patterns for the permission system. They highlight how `AdditiveManagerPermission` and `OverrideManagerPermission` compose with reusable checks, attribute overrides, and queryset filters.

The snippets assume your application's managers, fields, and user fixtures.
For a complete setup and ordinary-user write examples, start with
[Define permission rules](../howto/add_permission_rule.md). Generated GraphQL
applies read policies to its responses; plain Python reads need explicit
authorization at the application's response boundary.

## Deny an operation

Add this rule to a manager's nested `Permission` class to deny deletion to
ordinary users:

```python
from general_manager.permission import AdditiveManagerPermission


class Permission(AdditiveManagerPermission):
    __delete__ = ["denyAll"]
```

With an existing manager instance `project` and a non-superuser `user`, verify
the policy directly:

```python
assert not Permission(project, user).check_permission("delete", "id")
```

Do not add an allowing alternative to the same list. Superusers bypass these
checks. For application write and read boundaries, see the
[permission guide](../howto/add_permission_rule.md#deny-an-operation).

## Attribute-level rule sets

```python
from general_manager.permission.manager_based_permission import (
    AdditiveManagerPermission,
    OverrideManagerPermission,
)


class InvoicePermission(AdditiveManagerPermission):
    __read__ = ["isAuthenticated"]
    __create__ = ["inGroup:finance"]
    __update__ = ["inGroup:finance"]
    __delete__ = ["isAdmin"]

    total_due = {"update": ["matches:status:open"]}
    paid_at = {"read": ["inGroup:finance"], "update": ["inGroup:finance"]}
```

- Restrict write access to finance operators.
- Allow authenticated users to read invoices, with `paid_at` additionally
  restricted to finance members.
- `matches` uses the helper registered in the [`permission_checks` registry](../api/permission.md#registry-and-reusable-checks). Update checks see the proposed state after supplied changes are applied. A simultaneous `status="open"` change can therefore satisfy this rule; it does not prove the stored invoice was already open.

## Delegating through `__based_on__`

```python
from general_manager.manager import GeneralManager
from general_manager.permission.manager_based_permission import (
    OverrideManagerPermission,
)


class InvoiceAttachmentPermission(OverrideManagerPermission):
    __based_on__ = "invoice"
    __read__ = ["isAuthenticated"]
    __create__ = ["inGroup:finance"]
    file = {"update": ["inGroup:finance"], "delete": ["inGroup:finance"]}


class InvoiceAttachment(GeneralManager):
    invoice: Invoice

    class Permission(InvoiceAttachmentPermission):
        pass


attachment = InvoiceAttachment.create(
    invoice=invoice,
    creator_id=user.id,
)
attachment = InvoiceAttachment.create(
    invoice_id=str(invoice.id),
    creator_id=user.id,
)
attachment = attachment.update(
    invoice_id=str(replacement_invoice.id),
    creator_id=user.id,
)
```

Attachments inherit the invoice's permission outcome. If the linked invoice denies access, the attachment is denied as well. Filters from the invoice permission are automatically prefixed with `invoice__` when applied to queries.

The two create calls are equivalent: GraphQL sends the second form after
normalizing the relation input. Create delegates the invoice's **create**
permission, update checks the proposed replacement invoice with **update**, and
delete delegates **delete**. If both `invoice` and `invoice_id` are present in a
Python payload, the last alias wins. For foreign keys that use `to_field`, the
normalized value is resolved through that target field before the delegated
permission is evaluated.

## Combining custom checks with filters

```python
from general_manager.permission.permission_checks import register_permission


@register_permission(
    "belongsToOrganisation",
    permission_filter=lambda user, config: {
        "filter": {f"{config[0]}__organisation_id": user.organisation_id}
    }
    if config
    else None,
)
def permission_belongs_to_org(instance, user, config):
    relation = getattr(instance, config[0])
    return relation.organisation_id == user.organisation_id
```

This fragment assumes an authenticated user with `organisation_id` and a
`customer` relation with the same attribute. Use
`"isAuthenticated&belongsToOrganisation:customer"` in `__read__`. Generated
GraphQL uses the filter to constrain rows; test that its result matches the
predicate. Plain Python queryset or bucket reads do not apply the policy for you.

Filters can also return `{"exclude": {...}}` or include both `filter` and
`exclude` keys:

```python
@register_permission(
    "visibleInvoice",
    permission_filter=lambda user, _config: {
        "filter": {"organisation_id": user.organisation_id},
        "exclude": {"status": "archived"},
    },
)
def permission_visible_invoice(instance, user, _config):
    return (
        instance.organisation_id == user.organisation_id
        and instance.status != "archived"
    )
```

## Static user-only decisions

When a rule depends only on the requesting user and its configuration, return a
`PermissionFilterDecision` instead of making the list/search path inspect every
row. This example lets staff users read every `Project` and denies the entire
manager for other users:

```python
from general_manager.manager import GeneralManager
from general_manager.permission import PermissionFilterDecision, register_permission
from general_manager.permission.manager_based_permission import AdditiveManagerPermission


def is_project_reviewer_filter(user, _config):
    return (
        PermissionFilterDecision.ALLOW_ALL
        if getattr(user, "is_staff", False)
        else PermissionFilterDecision.DENY_ALL
    )


@register_permission(
    "isProjectReviewer", permission_filter=is_project_reviewer_filter
)
def is_project_reviewer(_instance, user, _config):
    return bool(getattr(user, "is_staff", False))


class Project(GeneralManager):
    class Permission(AdditiveManagerPermission):
        __read__ = ["isProjectReviewer"]
```

Static decisions must be correct for every row. Return a mapping only when its
queryset constraints fully represent the rule: a mapping-only plan can skip the
final per-instance check. Return `None` when authorization still needs the
concrete instance. A filter that merely narrows candidates is not sufficient.
Read expressions joined with `&` are ANDed; entries in `__read__` remain OR
alternatives.

## Guarding GraphQL mutations

Mutation classes can reuse permission checks for fine-grained control. The example below assumes an `Invoice` manager backed by a Django model:

```python
from django.db.models import AutoField, CharField, TextField
from general_manager.interface import DatabaseInterface
from general_manager.manager import GeneralManager


class Invoice(GeneralManager):
    id: int
    status: str
    rejection_reason: str | None

    class Interface(DatabaseInterface):
        id = AutoField(primary_key=True)
        status = CharField(max_length=32)
        rejection_reason = TextField(null=True, blank=True)

    class Permission(InvoicePermission):
        ...
```

Because the GraphQL decorator emits `ID` inputs for conventional manager
arguments, clients pass the invoice identifier. The decorator casts that input
through the manager interface before calling the mutation permission or
resolver, so both receive an `Invoice` instance:

```python
from typing import Any

from general_manager.api.mutation import graph_ql_mutation
from general_manager.permission.base_permission import PermissionCheckError
from general_manager.permission.mutation_permission import MutationPermission


class RejectInvoicePermission(MutationPermission):
    @classmethod
    def check(cls, data: dict[str, Any], request_user: Any) -> None:
        invoice = data["invoice"]
        if invoice.status != "submitted":
            raise PermissionCheckError(
                request_user, ["Only submitted invoices can be rejected."]
            )
        if not request_user.groups.filter(name="finance_lead").exists():
            raise PermissionCheckError(
                request_user, ["Only finance leads may reject invoices."]
            )


@graph_ql_mutation(permission=RejectInvoicePermission)
def reject_invoice(info, invoice: Invoice, reason: str) -> Invoice:
    invoice.update(
        creator_id=getattr(info.context.user, "id", None),
        status="rejected",
        rejection_reason=reason,
    )
    return invoice
```

- `graph_ql_mutation` inspects the resolver signature and return annotation to build the GraphQL payload; no separate `base_type` configuration is required.
- `MutationPermission.check` is a classmethod that receives normalized mutation data and `request_user`, so manager-typed arguments are available as manager instances before enforcing domain rules.
- Raise `PermissionCheckError(request_user, [...])` from custom checks when a domain-specific denial should be converted into a GraphQL permission error.
- Call `GeneralManager.update` instead of writing to model fields directly; it re-runs permission checks and records history comments when provided.

## Preserve an authorized bucket subset

If a custom integration has already evaluated a per-instance rule, reconstruct
the result from the original bucket instead of issuing a second identifier
lookup. This works for database, request-backed, and calculation buckets:

```python
from typing import Any

from general_manager.bucket import Bucket
from myapp.managers import Invoice


def visible_invoices(
    invoices: Bucket[Invoice],
    request_user: Any,
) -> Bucket[Invoice]:
    is_finance = request_user.groups.filter(name="finance").exists()
    allowed = [
        invoice
        for invoice in invoices
        if invoice.status != "archived" or is_finance
    ]
    return invoices.with_instances(allowed)
```

`with_instances()` keeps exactly the selected managers and returns the same
concrete bucket family. Supply selected managers in source order when the
existing order matters. The generated GraphQL authorization flow uses the same
contract after row-level checks. See the [bucket concept](../concepts/models_entities.md#buckets)
and [GraphQL how-to](../howto/expose_via_graphql.md#preserve-an-exact-authorized-subset)
for the backend behavior and a generic resolver helper.

## Testing shortcuts

```python
import pytest

from general_manager.permission.base_permission import PermissionCheckError


def test_finance_cannot_delete_archived_invoice(finance_user, archived_invoice):
    with pytest.raises(PermissionCheckError):
        archived_invoice.Permission.check_delete_permission(
            archived_invoice,
            request_user=finance_user,
        )
```

Combine permission helper calls with fixtures to cover both granted and denied scenarios. Stubbing the audit logger makes it easy to assert on emitted `PermissionAuditEvent` instances.
