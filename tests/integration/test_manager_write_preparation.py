"""Transactional contracts for manager write preparation and actor attribution."""

from __future__ import annotations

from contextvars import copy_context
from typing import ClassVar

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, models
from django.db.models.signals import m2m_changed
from django.test import override_settings

from general_manager.interface import DatabaseInterface
from general_manager.interface.capabilities.orm.bulk import bulk_create_eligibility
from general_manager.manager.general_manager import GeneralManager
from general_manager.permission.manager_based_permission import ManagerBasedPermission
from general_manager.utils.testing import GeneralManagerTransactionTestCase


class ManagerWritePreparationTests(GeneralManagerTransactionTestCase):
    Item: ClassVar[type[GeneralManager]]
    Audit: ClassVar[type[GeneralManager]]

    @classmethod
    def setUpClass(cls) -> None:
        class Audit(GeneralManager):
            class Interface(DatabaseInterface):
                name = models.CharField(max_length=100)

        class Item(GeneralManager):
            class Interface(DatabaseInterface):
                label = models.CharField(max_length=100)
                actor = models.IntegerField(default=-1)
                members = models.ManyToManyField("auth.User", blank=True)

            class Permission(ManagerBasedPermission):
                __read__: ClassVar[list[str]] = ["public"]
                __create__: ClassVar[list[str]] = ["public"]
                __update__: ClassVar[list[str]] = ["public"]
                __delete__: ClassVar[list[str]] = ["public"]
                actor: ClassVar[dict[str, list[str]]] = {"update": ["denyAll"]}

            class BulkCreate:
                enabled = True
                local_permissions = True
                local_search = True

            @classmethod
            def prepare_write(cls, context, values):
                assert connection.in_atomic_block
                if context.action == "create":
                    values["actor"] = context.actor_id or 0
                if values.get("label") == "failure":
                    Audit.create(ignore_permission=True, name="dependent row")
                    raise ValidationError("failure")
                if values.get("label") == "forbidden":
                    values["actor"] = 999

        cls.Item = Item
        cls.Audit = Audit
        cls.general_manager_classes = [Audit, Item]
        super().setUpClass()

    def test_derives_server_values_and_prepared_fields_still_require_permission(self):
        actor = get_user_model().objects.create(username="manager-preparation")
        item = self.Item.create(creator_id=actor.pk, label="normal")
        self.assertEqual(item.actor, actor.pk)
        with self.assertRaises(PermissionError):
            item.update(creator_id=actor.pk, label="forbidden")
        self.assertEqual(self.Item(id=item.id).label, "normal")
        item.update(creator_id=actor.pk, ignore_permission=True, label="forbidden")
        self.assertEqual(item.actor, 999)

    def test_failure_rolls_back_dependencies_and_resets_the_actor(self):
        with self.assertRaises(ValidationError):
            self.Item.create(ignore_permission=True, label="failure")
        self.assertFalse(self.Item.all())
        self.assertFalse(self.Audit.all())
        from general_manager.manager.write_context import current_manager_write

        self.assertIsNone(current_manager_write())

    def test_nested_manager_calls_keep_the_correct_actor_for_many_to_many_receivers(
        self,
    ):
        outer = get_user_model().objects.create(username="outer")
        inner = get_user_model().objects.create(username="inner")
        observed = []
        copied = []
        from general_manager.manager.write_context import current_manager_write

        def receive(action, **_kwargs):
            if action != "post_add":
                return
            context = current_manager_write()
            observed.append((context.action, context.actor_id, context.manager_class))
            copied.append(copy_context())
            self.Audit.create(
                creator_id=inner.pk, ignore_permission=True, name="arrival"
            )
            self.assertIs(current_manager_write(), context)

        sender = self.Item.Interface._model.members.through
        m2m_changed.connect(receive, sender=sender, weak=False)
        self.addCleanup(m2m_changed.disconnect, receive, sender=sender)

        item = self.Item.create(
            creator_id=outer.pk,
            label="outer",
            members_id_list=[inner.pk],
        )
        item.update(creator_id=inner.pk, members_id_list=[outer.pk])
        self.assertEqual(
            observed, [("create", outer.pk, self.Item), ("update", inner.pk, self.Item)]
        )
        self.assertEqual(self.Audit.all().count(), 2)
        self.assertIsNone(current_manager_write())
        self.assertTrue(
            all(context.run(current_manager_write) is None for context in copied)
        )

    def test_bulk_preparation_is_not_skipped(self):
        actor = get_user_model().objects.create(username="batch-actor")
        self.assertIn(
            "custom manager write preparation",
            bulk_create_eligibility(self.Item).reasons,
        )
        result = list(self.Item.create_many([{"label": "batch"}], creator_id=actor.pk))
        self.assertEqual(self.Item(id=result[0].ids[0]).actor, actor.pk)

    def test_custom_preparation_rejects_database_routers_before_running(self):
        with override_settings(DATABASE_ROUTERS=[object()]):
            with self.assertRaises(NotImplementedError):
                self.Item.create(ignore_permission=True, label="normal")
        self.assertFalse(self.Item.all())

    def test_postgresql_preparation_lock_lasts_through_persistence(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL row lock contract")

        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import patch

        from django.db import OperationalError, transaction
        from django.db.models.signals import pre_save

        guard = self.Audit.create(name="sequence", ignore_permission=True)
        model = self.Audit.Interface._model

        def prepare(cls, context, values):
            locked = (
                model.objects.using(context.database_alias)
                .select_for_update()
                .get(pk=guard.id)
            )
            values["label"] = locked.name

        def competing_lock():
            try:
                with transaction.atomic():
                    model.objects.select_for_update(nowait=True).get(pk=guard.id)
            except OperationalError as exc:
                return exc.__cause__.sqlstate
            finally:
                connection.close()
            return None

        observations = []

        def before_save(**kwargs):
            observations.append(worker.submit(competing_lock).result(timeout=10))

        sender = self.Item.Interface._model
        pre_save.connect(before_save, sender=sender, weak=False)
        self.addCleanup(pre_save.disconnect, before_save, sender=sender)
        with (
            ThreadPoolExecutor(max_workers=1) as worker,
            patch.object(self.Item, "prepare_write", classmethod(prepare)),
        ):
            item = self.Item.create(label="input", ignore_permission=True)
            self.assertEqual(item.label, "sequence")
            self.assertEqual(observations, ["55P03"])  # lock_not_available
            self.assertIsNone(worker.submit(competing_lock).result(timeout=10))

    def test_workflow_receives_prepared_fields_and_nested_signals_keep_outer_context(
        self,
    ):
        from unittest.mock import patch

        from general_manager.cache.signals import post_data_change, pre_data_change
        from general_manager.manager.write_context import current_manager_write
        from general_manager.workflow.event_registry import (
            InMemoryEventRegistry,
            configure_event_registry,
            get_event_registry,
        )
        from general_manager.workflow.signal_bridge import (
            connect_workflow_signal_bridge,
            disconnect_workflow_signal_bridge,
        )

        events = []
        registry = InMemoryEventRegistry()
        self.addCleanup(configure_event_registry, get_event_registry())
        for name in ("manager_created", "manager_updated"):
            registry.register(
                name, handler=events.append, registration_id=f"prepared-{name}"
            )
        connect_workflow_signal_bridge(registry=registry)
        self.addCleanup(disconnect_workflow_signal_bridge)
        nested = []
        inputs = []

        def observe(sender, signal, **kwargs):
            context = current_manager_write()
            if sender is self.Audit:
                nested.append((signal, context.manager_class, context.action))
            elif sender is self.Item and signal is pre_data_change:
                inputs.append((kwargs["label"], kwargs["draft"]))

        for signal in (pre_data_change, post_data_change):
            signal.connect(observe, weak=False)
            self.addCleanup(signal.disconnect, observe)

        def prepare(cls, context, values):
            values["label"] = values.pop("draft")
            values["actor"] = 1 if context.action == "create" else 2
            self.Audit.create(name=context.action, ignore_permission=True)

        with patch.object(self.Item, "prepare_write", classmethod(prepare)):
            item = self.Item.create(
                label="input", draft="first", ignore_permission=True
            )
            item.update(label="other", draft="second", ignore_permission=True)

        self.assertEqual(inputs, [("input", "first"), ("other", "second")])
        self.assertEqual(
            nested,
            [
                (signal, self.Item, action)
                for action in ("create", "update")
                for signal in (pre_data_change, post_data_change)
            ],
        )
        self.assertEqual(events[0].payload["values"], {"name": "create"})
        self.assertEqual(events[1].payload["values"], {"label": "first", "actor": 1})
        self.assertEqual(events[2].payload["values"], {"name": "update"})
        changes = events[3].payload["changes"]
        self.assertEqual(
            {k: v["new"] for k, v in changes.items()}, {"label": "second", "actor": 2}
        )
        self.assertEqual((item.label, item.actor), ("second", 2))
