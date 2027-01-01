# Keep ORM writes and history on one database

Writable `DatabaseInterface` and `ExistingModelInterface` managers apply an
ordinary `create()` or `update()` as one transaction: the main row, history
actor and reason, and every `<relation>_id_list` change either commit together
or roll back together. The transaction uses the interface's configured database
alias.

## 1. Configure the database alias

Declare the alias in Django settings, then select it on the interface:

```python
# settings.py
DATABASES = {
    "default": {...},
    "archive": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "archive",
        "USER": "archive_app",
        "PASSWORD": "...",
        "HOST": "db.example.com",
    },
}
```

```python
# customers/managers.py
from general_manager.interface import ExistingModelInterface
from general_manager.manager import GeneralManager
from customers.models import LegacyCustomer


class Customer(GeneralManager):
    class Interface(ExistingModelInterface):
        model = LegacyCustomer
        database = "archive"
```

The same `database = "archive"` declaration applies to a nested
`DatabaseInterface` when GeneralManager owns the generated model.

## 2. Prepare history tracking

When the legacy model has no simple-history tracker, GeneralManager registers a
database-aware tracker during manager creation and includes local many-to-many
fields automatically.

When the legacy model already declares `HistoricalRecords`, GeneralManager
cannot replace its connected signal receivers. For a non-default alias, the
existing tracker must be declared with the current database-aware records class
before the manager is defined:

```python
# customers/models.py
from django.db import models

from general_manager.interface.utils.history import DatabaseAwareHistoricalRecords


class LegacyCustomer(models.Model):
    name = models.CharField(max_length=120)
    owners = models.ManyToManyField("auth.User", blank=True)
    history = DatabaseAwareHistoricalRecords(m2m_fields=["owners"])
```

!!! warning "Compatibility surface"

    `DatabaseAwareHistoricalRecords` is the configuration helper required by
    GeneralManager 0.63.1 for a pre-tracked model on a non-default alias, but it
    is not registered in `general_manager.interface`'s stable public export
    registry. Pin and test the GeneralManager version when using this current
    implementation path. A normal `HistoricalRecords` tracker remains accepted
    on the default alias.

If a pre-tracked model lacks the database-aware marker, manager class creation
raises `UnsafeHistoryConfigurationError` with the model, interface, and alias in
the message. That exception also currently has no stable package-level import;
let Django surface it as a startup configuration failure instead of importing
it for application control flow.

Apply the application's migrations on `archive` before these writes. Related
user rows and history tables must be available on that database too; Django
foreign keys do not span aliases. The following view/service examples assume
an authenticated `request.user` allowed by the manager policy and a `new_owner`
whose primary key exists on `archive`.

## 3. Write the row and relations together

```python
customer = Customer.create(
    creator_id=request.user.id,
    history_comment="created from onboarding",
    name="Acme",
    owners_id_list=[request.user.id],
)

customer.update(
    creator_id=request.user.id,
    history_comment="transferred ownership",
    owners_id_list=[new_owner.id],
)
```

Validation, saving, history-reason, or many-to-many failures propagate. For
ordinary ORM writes, any such exception rolls back the row, history rows, and
relation table on the configured alias. Upload-aware writes keep their separate
atomic upload and post-commit finalization contract.

## 4. Preserve the reason for a hard delete

Hard deletes also create a history row inside the configured database
transaction. Pass `history_comment` to retain the reason after the live row is
gone; GeneralManager stores it with a `(deleted)` suffix, including when the
object had no earlier history row. When `history_comment` is omitted, it stores
`Deleted` instead.

```python
customer_id = customer.identification["id"]
customer.delete(
    history_comment="manual cleanup",
    creator_id=request.user.id,
)

history_record = (
    LegacyCustomer.history.using("archive").filter(id=customer_id)
    .order_by("-history_date")
    .first()
)
assert history_record is not None
assert history_record.history_change_reason == "manual cleanup (deleted)"
```

When `is_active` is present and soft delete is enabled, the row remains
available through `include_inactive=True` and the reason ends in
`(deactivated)` instead.

## 5. Handle caller-owned rollbacks

GeneralManager avoids putting an uncommitted ORM row into its run-scoped read
cache while the configured connection is inside an application `atomic()`
block. After a rollback, construct a fresh manager from its ID. A manager object
updated in place may still hold values materialized inside the failed
transaction.

```python
from django.db import transaction

customer_id = customer.identification["id"]
try:
    with transaction.atomic(using="archive"):
        customer.update(creator_id=request.user.id, name="Temporary")
        raise RuntimeError("cancel change")
except RuntimeError:
    customer = Customer(id=customer_id)

assert customer.name == "Acme"
```

See the [ORM interface model](../concepts/interfaces/db_based_interface.md), the
[existing-model history model](../concepts/interfaces/existing_model_interface.md),
the [cookbook recipe](../examples/existing_model_interface.md#route-atomic-writes-and-history-to-another-database),
and the [Core](../api/core.md) and [Interface](../api/interface.md) references.

## Derive values without overriding create or update

If a writable ORM manager needs to derive values from a transaction-local
query, override `prepare_write` instead of wrapping CRUD. The optional hook
runs after GeneralManager opens its write transaction and emits the
pre-data-change signal, but before CRUD permissions and validation evaluate
the resulting payload. The pre-change signal receives the input fields.
After a successful write, the post-change signal and its workflow bridge
receive the prepared fields, including additions and replacements, with
removed fields omitted. Normal no-op suppression still applies.

```python
from general_manager.manager.write_context import ManagerWriteContext


class Issue(GeneralManager):
    # Interface and Permission definitions ...

    @classmethod
    def prepare_write(
        cls, context: ManagerWriteContext, values: dict[str, object]
    ) -> None:
        if context.action == "create":
            if "created_by_id" in values:
                raise PermissionError("The creator is assigned by the server.")
            values["created_by_id"] = context.actor_id
```

The actor and trusted-write flag come from the manager call, never the field
payload. A derived field is not exempt from permissions or manager Rules. The
hook receives the current manager instance for updates; it is not called on
delete. Keep preparation local to the same database transaction. For example,
if allocating a project-wide sequence, acquire its transactional lock before
reading the next value. Do not fetch files, make network calls, or change
database aliases in preparation. This hook rejects non-ORM interfaces and
applications using Django database routers until routed preparation is
supported.

A Django relation receiver triggered by manager persistence can use
`current_manager_write()` from the same module and check `manager_class` (and,
for an update, the instance) before using its actor. A nested manager write has
its own actor, even if it is `None`; actor context is restored on completion or
error. Pre/post data-change receivers run outside their own write's
binding. In a nested write they can see the outer write, as can direct ORM
calls within that outer scope. A direct ORM call does not establish a new
manager context. Do not infer the actor of an unrelated operation from an
ambient context or rely on it in deferred callbacks.

An opted-in `create_many()` manager with custom write preparation uses the
canonical per-record path so the hook and its permission checks are not
skipped. SQL bulk creation does not expose a per-operation actor context.
