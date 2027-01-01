"""Focused coverage for opt-in SQL persistence in ``create_many``."""

from __future__ import annotations

from decimal import Decimal
from typing import ClassVar
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db.models import CharField, IntegerField, Model, UniqueConstraint
from django.db.models import NOT_PROVIDED
from django.db.models.signals import post_save
from django.test.utils import CaptureQueriesContext
from django.db import connection, transaction

from general_manager.cache.batch_refresh import connect_batch_refresh_receiver
from general_manager.interface import DatabaseInterface
from general_manager.interface.capabilities.configuration import (
    InterfaceCapabilityConfig,
)
from general_manager.interface.capabilities.orm.bulk import bulk_create_eligibility
from general_manager.interface.capabilities.orm.lifecycle import OrmLifecycleCapability
from general_manager.interface.utils.models import GeneralManagerBasisModel
from general_manager.manager.bulk_create import (
    CreateManyError,
    CreateManyPostCommitError,
    CreateManyUnsupportedError,
)
from general_manager.manager.general_manager import GeneralManager
from general_manager.measurement import Measurement, MeasurementField
from general_manager.permission.manager_based_permission import ManagerBasedPermission
from general_manager.utils.testing import GeneralManagerTransactionTestCase


class _UntrackedModel(Model):
    class Meta:
        abstract = True


class _UntrackedLifecycle(OrmLifecycleCapability):
    def _determine_model_bases(
        self,
        base_model_class: type[GeneralManagerBasisModel],
        use_soft_delete: bool,
    ) -> tuple[type[Model], ...]:
        return (_UntrackedModel,)


class _UntrackedDatabaseInterface(DatabaseInterface):
    configured_capabilities = (
        *DatabaseInterface.configured_capabilities,
        InterfaceCapabilityConfig(_UntrackedLifecycle),
    )


class BulkSqlCreateWithoutHistoryTests(GeneralManagerTransactionTestCase):
    Item: ClassVar[type[GeneralManager]]
    ItemModel: ClassVar[type[Model]]

    @classmethod
    def setUpClass(cls) -> None:
        class Item(GeneralManager):
            class Interface(_UntrackedDatabaseInterface):
                name = CharField(max_length=100, unique=True)

            class Permission(ManagerBasedPermission):
                __create__: ClassVar[list[str]] = ["public"]

            class BulkCreate:
                enabled = True
                local_permissions = True
                local_search = True

        cls.Item = Item
        cls.ItemModel = Item.Interface._model
        cls.general_manager_classes = [Item]
        super().setUpClass()

    def test_create_many_inserts_untracked_rows_with_one_sql_statement(self) -> None:
        self.assertFalse(hasattr(self.ItemModel, "history"))
        eligibility = bulk_create_eligibility(self.Item)
        self.assertTrue(eligibility.eligible, eligibility.reasons)
        actor = get_user_model().objects.create_user(username="archive-operator")
        with CaptureQueriesContext(connection) as queries:
            (result,) = self.Item.create_many(
                [{"name": "untracked-one"}, {"name": "untracked-two"}],
                creator_id=actor.pk,
            )

        self.assertEqual(len(result.ids), 2)
        inserts = [
            query["sql"]
            for query in queries.captured_queries
            if query["sql"].lstrip().upper().startswith("INSERT")
        ]
        self.assertEqual(len(inserts), 1)
        self.assertIn(self.ItemModel._meta.db_table, inserts[0])
        self.assertEqual(self.ItemModel.objects.count(), 2)

    def test_untracked_actor_uses_the_user_manager_once_per_batch(self) -> None:
        users = get_user_model()._default_manager
        actor = users.create_user(username="untracked-actor")
        manager = users.db_manager("default")
        with (
            patch.object(users, "db_manager", return_value=manager),
            patch.object(manager, "get", wraps=manager.get) as resolve,
        ):
            list(
                self.Item.create_many(
                    [{"name": "one"}, {"name": "two"}],
                    creator_id=actor.pk,
                    ignore_permission=True,
                )
            )
        resolve.assert_called_once_with(pk=actor.pk)

    def test_create_many_rejects_unknown_actor_without_history(self) -> None:
        # Deleting a user traverses unrelated, dynamically registered test models.
        missing_actor_id = -1
        self.assertFalse(get_user_model().objects.filter(pk=missing_actor_id).exists())
        with self.assertRaises(CreateManyError) as raised:
            list(
                self.Item.create_many(
                    [{"name": "unknown-actor"}],
                    creator_id=missing_actor_id,
                    ignore_permission=True,
                )
            )
        self.assertEqual(raised.exception.failure_index, 0)
        self.assertIsInstance(raised.exception.cause, get_user_model().DoesNotExist)
        self.assertFalse(self.ItemModel.objects.exists())

    def test_create_many_does_not_discard_comments_for_untracked_models(self) -> None:
        with self.assertRaises(CreateManyError):
            list(
                self.Item.create_many(
                    [{"name": "commented"}],
                    history_comment="Do not silently discard me",
                    ignore_permission=True,
                )
            )
        self.assertFalse(self.ItemModel.objects.exists())

    def test_create_many_checks_permissions_for_each_untracked_row(self) -> None:
        with patch.object(
            self.Item.Permission,
            "check_create_permission",
            side_effect=[None, PermissionError("Rejected second row")],
        ) as permission:
            with self.assertRaises(CreateManyError) as raised:
                list(self.Item.create_many([{"name": "first"}, {"name": "second"}]))
        self.assertEqual(permission.call_count, 2)
        self.assertEqual(raised.exception.failure_index, 1)
        self.assertIsInstance(raised.exception.cause, PermissionError)
        self.assertFalse(self.ItemModel.objects.exists())

    def test_outer_transaction_rolls_back_untracked_batches(self) -> None:
        with self.assertRaises(CreateManyError):
            with transaction.atomic():
                list(
                    self.Item.create_many(
                        [{"name": "duplicate"}, {"name": "duplicate"}],
                        batch_size=1,
                        ignore_permission=True,
                    )
                )
        self.assertFalse(self.ItemModel.objects.exists())


class BulkSqlCreateIntegrationTests(GeneralManagerTransactionTestCase):
    """Exercise the narrow generated-model SQL path on SQLite."""

    Item: ClassVar[type[GeneralManager]]
    ItemModel: ClassVar[type[Model]]

    @classmethod
    def setUpClass(cls) -> None:
        class Item(GeneralManager):
            class Interface(DatabaseInterface):
                name = CharField(max_length=100, unique=True)
                action = CharField(max_length=100, default="", blank=True)
                signal = CharField(max_length=100, default="", blank=True)
                note = CharField(max_length=100, default="default note")
                group = CharField(max_length=100, null=True, blank=True, default=None)
                sequence = IntegerField(default=0)

                class Meta:
                    unique_together = (("group", "sequence"),)

            class Permission(ManagerBasedPermission):
                __read__: ClassVar[list[str]] = ["public"]
                __create__: ClassVar[list[str]] = ["public"]
                __update__: ClassVar[list[str]] = ["public"]
                __delete__: ClassVar[list[str]] = ["public"]

            class BulkCreate:
                enabled = True
                local_permissions = True
                local_search = True

        cls.Item = Item
        cls.ItemModel = Item.Interface._model
        cls.general_manager_classes = [Item]
        super().setUpClass()

    def test_opted_in_generated_manager_uses_bulk_source_and_history_rows(self) -> None:
        eligibility = bulk_create_eligibility(self.Item)
        self.assertTrue(eligibility.eligible, eligibility.reasons)
        with CaptureQueriesContext(connection) as queries:
            result = list(
                self.Item.create_many(
                    [{"name": "one"}, {"name": "two"}],
                    ignore_permission=True,
                )
            )
        self.assertEqual(
            result[0].ids, tuple(self.ItemModel.objects.values_list("id", flat=True))
        )
        self.assertEqual(self.ItemModel.history.filter(history_type="+").count(), 2)
        inserts = [
            query["sql"].upper()
            for query in queries.captured_queries
            if "INSERT" in query["sql"].upper()
        ]
        self.assertEqual(len(inserts), 2)

    def test_missing_opt_in_declaration_falls_back_with_a_reason(self) -> None:
        class NonOptedIn(self.Item):
            class BulkCreate:
                enabled = True
                local_search = True

        eligibility = bulk_create_eligibility(NonOptedIn)
        self.assertFalse(eligibility.eligible)
        self.assertIn(
            "BulkCreate.local_permissions must be exactly True", eligibility.reasons
        )

    def test_sql_refresh_dispatch_failure_retains_committed_rows_and_ids(self) -> None:
        failure = RuntimeError("refresh unavailable")

        def fail_refresh(*_: object) -> None:
            raise failure

        registration = connect_batch_refresh_receiver(fail_refresh, on_commit=True)
        self.addCleanup(registration.disconnect)
        with self.assertRaises(CreateManyPostCommitError) as raised:
            list(
                self.Item.create_many(
                    [{"name": "committed-one"}, {"name": "committed-two"}],
                    ignore_permission=True,
                )
            )
        error = raised.exception
        self.assertIs(error.cause, failure)
        self.assertTrue(error.committed)
        self.assertEqual(error.committed_successful_count, 2)
        self.assertEqual(
            set(error.ids), set(self.ItemModel.objects.values_list("id", flat=True))
        )
        self.assertEqual(self.ItemModel.history.count(), 2)

    def test_batch_refresh_receiver_runs_once_for_bulk_and_once_per_mutation(
        self,
    ) -> None:
        calls: list[tuple[type[GeneralManager], tuple[object, ...], str, str]] = []
        disconnect = connect_batch_refresh_receiver(
            lambda sender, identifications, action, database_alias: calls.append(
                (sender, identifications, action, database_alias)
            )
        )
        self.addCleanup(disconnect)

        list(
            self.Item.create_many(
                [{"name": "batch-a"}, {"name": "batch-b"}],
                ignore_permission=True,
            )
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], self.Item)
        self.assertEqual(calls[0][2:], ("create", "default"))
        self.assertEqual(len(calls[0][1]), 2)

        self.Item.create(name="ordinary", ignore_permission=True)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1][2:], ("create", "default"))
        self.assertEqual(len(calls[1][1]), 1)

    def test_eligibility_is_rechecked_between_lazy_batches(self) -> None:
        iterator = self.Item.create_many(
            [{"name": "first"}, {"name": "second"}],
            ignore_permission=True,
            batch_size=1,
        )
        next(iterator)
        observed: list[str] = []

        def custom_post_save(sender: object, instance: object, **_: object) -> None:
            del sender, instance
            observed.append("called")

        post_save.connect(custom_post_save, sender=self.ItemModel, weak=False)
        self.addCleanup(post_save.disconnect, custom_post_save, self.ItemModel)

        next(iterator)
        self.assertEqual(observed, ["called"])

    def test_custom_scalar_field_runs_its_cleaner_through_fallback(self) -> None:
        cleaned: list[object] = []

        class CustomCharField(CharField):
            def clean(self, value: object, model_instance: object) -> object:
                cleaned.append(value)
                return super().clean(value, model_instance)

        field = self.ItemModel._meta.get_field("name")
        original_type = type(field)
        field.__class__ = CustomCharField
        try:
            eligibility = bulk_create_eligibility(self.Item)
            self.assertFalse(eligibility.eligible)
            self.assertIn("custom or unsupported model field", eligibility.reasons)
            list(
                self.Item.create_many(
                    [{"name": "custom-a"}, {"name": "custom-b"}], ignore_permission=True
                )
            )
        finally:
            field.__class__ = original_type
        self.assertEqual(cleaned, ["custom-a", "custom-b"])

    def test_history_model_save_receiver_is_preserved_by_fallback(self) -> None:
        history_model = self.ItemModel.history.model
        created_history: list[object] = []

        def record_history(
            sender: object, instance: object, created: bool, **_: object
        ) -> None:
            if created:
                created_history.append(instance)

        post_save.connect(record_history, sender=history_model, weak=False)
        self.addCleanup(post_save.disconnect, record_history, history_model)
        self.assertFalse(bulk_create_eligibility(self.Item).eligible)
        list(
            self.Item.create_many(
                [{"name": "audit-a"}, {"name": "audit-b"}], ignore_permission=True
            )
        )
        self.assertEqual(len(created_history), 2)

    def test_inactive_framework_consumers_do_not_require_manager_construction(
        self,
    ) -> None:
        from general_manager.api.graphql import GraphQL

        with (
            patch.object(GraphQL, "manager_registry", {}),
            patch.object(
                self.Item,
                "_from_trusted_orm_instance",
                side_effect=AssertionError("unnecessary manager hydration"),
            ),
        ):
            self.assertTrue(bulk_create_eligibility(self.Item).eligible)
            results = list(
                self.Item.create_many(
                    [{"name": "ids-a"}, {"name": "ids-b"}], ignore_permission=True
                )
            )
        self.assertEqual(len(results[0].ids), 2)

    def test_not_provided_preserves_model_defaults_for_source_and_history(self) -> None:
        results = list(
            self.Item.create_many(
                [
                    {"name": "default-one", "note": NOT_PROVIDED},
                    {"name": "default-two", "note": NOT_PROVIDED},
                ],
                ignore_permission=True,
            )
        )
        self.assertEqual(len(results[0].ids), 2)
        self.assertEqual(
            list(
                self.ItemModel.objects.filter(name__startswith="default-")
                .order_by("name")
                .values_list("note", flat=True)
            ),
            ["default note", "default note"],
        )
        self.assertEqual(
            list(
                self.ItemModel.history.filter(name__startswith="default-")
                .order_by("name")
                .values_list("note", flat=True)
            ),
            ["default note", "default note"],
        )

    def test_not_provided_has_the_same_defaults_in_canonical_fallback(self) -> None:
        def force_canonical(sender: object, **_: object) -> None:
            del sender

        post_save.connect(force_canonical, sender=self.ItemModel, weak=False)
        self.addCleanup(post_save.disconnect, force_canonical, self.ItemModel)
        self.assertFalse(bulk_create_eligibility(self.Item).eligible)
        list(
            self.Item.create_many(
                [
                    {"name": "canonical-default-one", "note": NOT_PROVIDED},
                    {"name": "canonical-default-two", "note": NOT_PROVIDED},
                ],
                ignore_permission=True,
            )
        )
        self.assertEqual(
            list(
                self.ItemModel.objects.filter(name__startswith="canonical-default-")
                .order_by("name")
                .values_list("note", flat=True)
            ),
            ["default note", "default note"],
        )
        self.assertEqual(
            list(
                self.ItemModel.history.filter(name__startswith="canonical-default-")
                .order_by("name")
                .values_list("note", flat=True)
            ),
            ["default note", "default note"],
        )

    def test_composite_validation_chunks_a_thousand_values(self) -> None:
        results = list(
            self.Item.create_many(
                [
                    {
                        "name": f"chunked-{index}",
                        "group": f"group-{index}",
                        "sequence": index,
                    }
                    for index in range(1000)
                ],
                ignore_permission=True,
                batch_size=1000,
            )
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0].ids), 1000)
        self.assertEqual(self.ItemModel.objects.count(), 1000)

    def test_earliest_existing_composite_conflict_wins_over_later_duplicate(
        self,
    ) -> None:
        list(
            self.Item.create_many(
                [{"name": "existing-composite", "group": "taken", "sequence": 7}],
                ignore_permission=True,
            )
        )
        records = [
            {"name": "earliest-existing", "group": "taken", "sequence": 7},
            {"name": "later-duplicate", "group": "fresh", "sequence": 1},
            {"name": "later-duplicate", "group": "another", "sequence": 2},
        ]
        with self.assertRaises(CreateManyError) as raised:
            list(self.Item.create_many(records, ignore_permission=True, batch_size=3))
        self.assertEqual(raised.exception.failure_index, 0)
        self.assertIsInstance(raised.exception.cause, ValidationError)
        self.assertIn(NON_FIELD_ERRORS, raised.exception.cause.message_dict)

    def test_non_concrete_input_key_is_rejected_without_silent_assignment(self) -> None:
        with self.assertRaises(CreateManyError) as raised:
            list(
                self.Item.create_many(
                    [{"name": "extension-key", "history": "ignored"}],
                    ignore_permission=True,
                )
            )
        self.assertEqual(raised.exception.failure_index, 0)
        self.assertIsInstance(raised.exception.cause, CreateManyUnsupportedError)
        self.assertIn("Disable BulkCreate.enabled", str(raised.exception.cause))

    def test_custom_history_attribution_hook_forces_fallback(self) -> None:
        type.__setattr__(self.ItemModel, "_history_date", object())
        self.addCleanup(delattr, self.ItemModel, "_history_date")
        eligibility = bulk_create_eligibility(self.Item)
        self.assertFalse(eligibility.eligible)
        self.assertIn(
            "custom history attribution or timestamp hook", eligibility.reasons
        )

    def test_inherited_history_hooks_force_fallback(self) -> None:
        base = self.ItemModel.__mro__[1]
        for name in ("_history_date", "_change_reason", "_history_user"):
            with self.subTest(hook=name):
                with patch.object(base, name, property(lambda _: None), create=True):
                    eligibility = bulk_create_eligibility(self.Item)
                    self.assertFalse(eligibility.eligible)
                    self.assertIn(
                        "custom history attribution or timestamp hook",
                        eligibility.reasons,
                    )

    def test_graphql_rewarm_waits_for_commit_and_is_discarded_on_rollback(self) -> None:
        from general_manager.cache.dependency_index import (
            record_invalidated_cache_keys_for_graphql_rewarm,
        )

        def invalidate(*args: object) -> None:
            record_invalidated_cache_keys_for_graphql_rewarm(("recipe-key",))

        for rollback in (False, True):
            with self.subTest(rollback=rollback):
                registration = connect_batch_refresh_receiver(invalidate)
                try:
                    with patch(
                        "general_manager.api.graphql_warmup.enqueue_graphql_recipe_warmup"
                    ) as enqueue:
                        with transaction.atomic():
                            list(
                                self.Item.create_many(
                                    [{"name": f"warmup-{rollback}"}],
                                    ignore_permission=True,
                                )
                            )
                            enqueue.assert_not_called()
                            if rollback:
                                transaction.set_rollback(True)
                        if rollback:
                            enqueue.assert_not_called()
                        else:
                            enqueue.assert_called_once_with(("recipe-key",))
                finally:
                    registration.disconnect()

    def test_signal_named_fields_are_persisted_without_overriding_metadata(
        self,
    ) -> None:
        from general_manager.cache.signals import post_data_change

        events = []

        def capture(sender, **kwargs):
            if sender is self.Item:
                events.append(kwargs)

        post_data_change.connect(capture, weak=False)
        try:
            self.Item.create(
                name="canonical-collision",
                action="application",
                signal="value",
                ignore_permission=True,
            )
        finally:
            post_data_change.disconnect(capture)
        self.assertEqual(events[0]["action"], "create")
        list(
            self.Item.create_many(
                [
                    {
                        "name": "bulk-collision",
                        "action": "application",
                        "signal": "value",
                    }
                ],
                ignore_permission=True,
            )
        )
        self.assertEqual(
            self.ItemModel.objects.get(name="bulk-collision").action, "application"
        )
        self.assertEqual(
            self.ItemModel.objects.get(name="bulk-collision").signal, "value"
        )

    def test_sql_process_control_exceptions_roll_back_the_batch(self) -> None:
        from django.db.models.query import QuerySet

        original_bulk_create = QuerySet.bulk_create
        for exception_type in (KeyboardInterrupt, SystemExit, GeneratorExit):
            with self.subTest(exception_type=exception_type):

                def interrupt_after_insert(
                    queryset, *args, error_type=exception_type, **kwargs
                ):
                    original_bulk_create(queryset, *args, **kwargs)
                    raise error_type

                with patch.object(QuerySet, "bulk_create", interrupt_after_insert):
                    with self.assertRaises(exception_type):
                        list(
                            self.Item.create_many(
                                [{"name": "interrupted-sql"}], ignore_permission=True
                            )
                        )
                self.assertFalse(
                    self.ItemModel.objects.filter(name="interrupted-sql").exists()
                )
                self.assertEqual(self.ItemModel.history.count(), 0)

    def test_graphql_rewarm_dispatch_failure_does_not_fail_committed_batch(
        self,
    ) -> None:
        from general_manager.cache.dependency_index import (
            record_invalidated_cache_keys_for_graphql_rewarm,
        )

        def invalidate(*args: object) -> None:
            record_invalidated_cache_keys_for_graphql_rewarm(("recipe-key",))

        registration = connect_batch_refresh_receiver(invalidate)
        try:
            with patch(
                "general_manager.api.graphql_warmup.enqueue_graphql_recipe_warmup",
                side_effect=RuntimeError("broker unavailable"),
            ) as enqueue:
                results = list(
                    self.Item.create_many(
                        [{"name": "warmup-dispatch-error"}], ignore_permission=True
                    )
                )
                enqueue.assert_called_once_with(("recipe-key",))
            self.assertTrue(results[0].committed)
            self.assertTrue(
                self.ItemModel.objects.filter(name="warmup-dispatch-error").exists()
            )
        finally:
            registration.disconnect()


class BulkSqlMeasurementTests(GeneralManagerTransactionTestCase):
    """Compare bulk and canonical persistence for paired measurement columns."""

    Reading: ClassVar[type[GeneralManager]]

    @classmethod
    def setUpClass(cls) -> None:
        class Reading(GeneralManager):
            class Interface(DatabaseInterface):
                name = CharField(max_length=100, unique=True)
                mass = MeasurementField(base_unit="kg", default="1 kg")
                revenue = MeasurementField(base_unit="EUR", null=True, blank=True)
                length = MeasurementField(base_unit="m", null=True, blank=True)

                class Meta:
                    constraints: ClassVar[list[UniqueConstraint]] = [
                        UniqueConstraint(fields=["length"], name="bulk_reading_length")
                    ]

            class BulkCreate:
                enabled = True
                local_permissions = True
                local_search = True

        cls.Reading = Reading
        cls.general_manager_classes = [Reading]
        super().setUpClass()

    def test_bulk_persists_the_same_measurement_columns_and_history_as_create(
        self,
    ) -> None:
        reading = self.Reading
        model = reading.Interface._model
        actor = get_user_model()._default_manager.create_user(username="bulk-audit")
        inputs: tuple[dict[str, object], ...] = (
            {"mass": Measurement("1.234567890123456", "t"), "revenue": "42.51 EUR"},
            {"mass": "250 g", "revenue": None},
            {"mass": NOT_PROVIDED},
        )
        for index, values in enumerate(inputs):
            reading.create(
                name=f"single-{index}",
                creator_id=actor.pk,
                history_comment="measurement import",
                ignore_permission=True,
                **values,
            )

        eligibility = bulk_create_eligibility(reading)
        self.assertTrue(eligibility.eligible, eligibility.reasons)
        with CaptureQueriesContext(connection) as queries:
            results = list(
                reading.create_many(
                    (
                        dict(values, name=f"batch-{index}")
                        for index, values in enumerate(inputs)
                    ),
                    creator_id=actor.pk,
                    history_comment="measurement import",
                    ignore_permission=True,
                )
            )
        self.assertEqual(len(results[0].ids), len(inputs))
        self.assertEqual(
            len(
                [
                    query
                    for query in queries.captured_queries
                    if query["sql"].upper().startswith("INSERT ")
                ]
            ),
            2,
        )

        fields = (
            "mass_value",
            "mass_unit",
            "revenue_value",
            "revenue_unit",
        )
        for repository, columns in (
            (model.objects, fields),
            (
                model.history,
                (*fields, "history_user_id", "history_type", "history_change_reason"),
            ),
        ):
            canonical = list(
                repository.filter(name__startswith="single-")
                .order_by("name")
                .values_list(*columns)
            )
            bulk = list(
                repository.filter(name__startswith="batch-")
                .order_by("name")
                .values_list(*columns)
            )
            self.assertEqual(bulk, canonical)
            self.assertEqual(bulk[0][:2], (Decimal("1234.5678901235"), "metric_ton"))
            if repository is not model.objects:
                self.assertEqual(bulk[0][-3:], (actor.pk, "+", "measurement import"))
            self.assertEqual(bulk[1][2:4], (None, None))
            self.assertEqual(bulk[2][0], 1)

    def test_bulk_invalid_unit_matches_canonical_and_rolls_back_the_batch(self) -> None:
        reading = self.Reading
        model = reading.Interface._model
        with self.assertRaises(ValidationError) as canonical:
            reading.create(name="invalid", mass="1 s", ignore_permission=True)
        with self.assertRaises(CreateManyError) as raised:
            list(
                reading.create_many(
                    [
                        {"name": "valid", "mass": "1 t"},
                        {"name": "invalid", "mass": "1 s"},
                    ],
                    ignore_permission=True,
                )
            )
        error = raised.exception
        self.assertEqual(error.failure_index, 1)
        self.assertIsInstance(error.cause, ValidationError)
        self.assertEqual(error.cause.message_dict, canonical.exception.message_dict)
        self.assertFalse(model.objects.exists())
        self.assertFalse(model.history.exists())

    def test_equivalent_measurements_collide_on_the_canonical_value(self) -> None:
        reading = self.Reading
        with self.assertRaises(CreateManyError) as raised:
            list(
                reading.create_many(
                    [
                        {"name": "first", "length": "1 m"},
                        {"name": "second", "length": "100 cm"},
                    ],
                    ignore_permission=True,
                )
            )
        self.assertEqual(raised.exception.failure_index, 1)
        model = reading.Interface._model
        self.assertFalse(model.objects.exists())
        self.assertFalse(model.history.exists())

    def test_custom_measurement_subclass_remains_ineligible(self) -> None:
        class CustomMeasurementField(MeasurementField):
            pass

        field = self.Reading.Interface._model._meta.get_field("mass")
        original_type = type(field)
        field.__class__ = CustomMeasurementField
        try:
            eligibility = bulk_create_eligibility(self.Reading)
        finally:
            field.__class__ = original_type
        self.assertFalse(eligibility.eligible)
        self.assertIn("custom or unsupported model field", eligibility.reasons)
