from typing import ClassVar

from django.contrib.auth import get_user_model
from django.db import models
from graphql import GraphQLResolveInfo

from general_manager.api import graph_ql_property
from general_manager.api.graphql_type import (
    GraphQLType,
    _restore_registered_graphql_types,
    get_registered_graphql_types,
)
from general_manager.api.mutation import graph_ql_mutation
from general_manager.interface import DatabaseInterface
from general_manager.manager import GeneralManager
from general_manager.permission import ManagerBasedPermission
from general_manager.permission.mutation_permission import MutationPermission
from general_manager.utils.testing import GeneralManagerTransactionTestCase


class WritablePrivateRows(ManagerBasedPermission):
    __read__: ClassVar[list[str]] = ["isAdmin"]
    __create__: ClassVar[list[str]] = ["isAuthenticated"]
    __update__: ClassVar[list[str]] = ["isAuthenticated"]


class GraphQLNonNullPrimaryKeyVisibilityTests(GeneralManagerTransactionTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        class RequiredKeyRecord(GeneralManager):
            graphql_non_null_primary_key = True
            Permission = WritablePrivateRows

            class Interface(DatabaseInterface):
                label = models.CharField(max_length=32)

        class PublicKeyNote(GeneralManager):
            graphql_non_null_primary_key = True

            class Permission(ManagerBasedPermission):
                __read__: ClassVar[list[str]] = ["public"]

            class Interface(DatabaseInterface):
                owner = models.OneToOneField(
                    "general_manager.RequiredKeyRecord",
                    primary_key=True,
                    on_delete=models.CASCADE,
                )
                note = models.CharField(max_length=32)

        class NullableKeyRecord(GeneralManager):
            Permission = WritablePrivateRows

            class Interface(DatabaseInterface):
                label = models.CharField(max_length=32)

        cls.addClassCleanup(
            _restore_registered_graphql_types, get_registered_graphql_types()
        )

        class KeyDetails(GraphQLType):
            summary: str
            record: RequiredKeyRecord | None

        class PublicKeyLinks(GeneralManager):
            class Permission(ManagerBasedPermission):
                __read__: ClassVar[list[str]] = ["public"]

            class Interface(DatabaseInterface):
                required_key = models.ForeignKey(
                    "general_manager.RequiredKeyRecord", on_delete=models.CASCADE
                )
                nullable_key = models.ForeignKey(
                    "general_manager.NullableKeyRecord", on_delete=models.CASCADE
                )

            @graph_ql_property(cache="none")
            def key_details(self) -> KeyDetails:
                return KeyDetails(summary="Public summary", record=self.required_key)

        class AuthenticatedWriter(MutationPermission):
            __mutate__: ClassVar[list[str]] = ["isAuthenticated"]

        @graph_ql_mutation(permission=AuthenticatedWriter)
        def write_private_key_record(
            info: GraphQLResolveInfo, label: str
        ) -> RequiredKeyRecord:
            return RequiredKeyRecord.create(
                label=label, creator_id=info.context.user.id
            )

        type SavedKeyRecord = RequiredKeyRecord | None

        @graph_ql_mutation(permission=AuthenticatedWriter)
        def write_optional_key_record(
            info: GraphQLResolveInfo, label: str
        ) -> SavedKeyRecord:
            if not label:
                return None
            return RequiredKeyRecord.create(
                label=label, creator_id=info.context.user.id
            )

        cls.RequiredRecord = RequiredKeyRecord
        cls.NullableRecord = NullableKeyRecord
        cls.Links = PublicKeyLinks
        cls.Note = PublicKeyNote
        cls.general_manager_classes = [
            RequiredKeyRecord,
            NullableKeyRecord,
            PublicKeyLinks,
            PublicKeyNote,
        ]

    def setUp(self) -> None:
        super().setUp()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="writer-without-read")
        self.admin = user_model.objects.create_user(
            username="writer-with-read", is_staff=True, is_superuser=True
        )
        self.client.force_login(self.user)

    def test_hidden_relational_primary_key_preserves_the_public_row(self) -> None:
        owner = self.RequiredRecord.Interface._model.objects.create(label="Private")
        self.Note.Interface._model.objects.create(owner=owner, note="Public")
        query = "{ publicKeyNoteList { items { note ownerId } } }"
        for user, expected in ((self.user, None), (self.admin, str(owner.pk))):
            with self.subTest(user=user):
                self.client.force_login(user)
                response = self.query(query)
                self.assertResponseNoErrors(response)
                self.assertEqual(
                    response.json()["data"]["publicKeyNoteList"]["items"],
                    [{"note": "Public", "ownerId": expected}],
                )

    def test_create_and_update_keep_success_when_the_written_record_is_unreadable(
        self,
    ) -> None:
        model = self.RequiredRecord.Interface._model
        response = self.query("""
            mutation {
                createRequiredKeyRecord(label: "Created") {
                    success
                    RequiredKeyRecord { id label }
                }
            }
        """)
        row = model.objects.get(label="Created")
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["createRequiredKeyRecord"],
            {"success": True, "RequiredKeyRecord": None},
        )

        update = """
            mutation ($id: ID!, $label: String!) {
                updateRequiredKeyRecord(id: $id, label: $label) {
                    success
                    RequiredKeyRecord { id label }
                }
            }
        """
        response = self.query(update, variables={"id": str(row.pk), "label": "Updated"})
        row.refresh_from_db()
        self.assertEqual(row.label, "Updated")
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["updateRequiredKeyRecord"],
            {"success": True, "RequiredKeyRecord": None},
        )

        self.client.force_login(self.admin)
        response = self.query(
            update, variables={"id": str(row.pk), "label": "By admin"}
        )
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["updateRequiredKeyRecord"],
            {
                "success": True,
                "RequiredKeyRecord": {"id": str(row.pk), "label": "By admin"},
            },
        )

    def test_custom_write_keeps_success_without_exposing_an_unreadable_record(
        self,
    ) -> None:
        query = """
            mutation ($label: String!) {
                writePrivateKeyRecord(label: $label) {
                    success
                    requiredKeyRecord { id label }
                }
            }
        """
        model = self.RequiredRecord.Interface._model
        response = self.query(query, variables={"label": "Private custom"})
        self.assertTrue(model.objects.filter(label="Private custom").exists())
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["writePrivateKeyRecord"],
            {"success": True, "requiredKeyRecord": None},
        )

        self.client.force_login(self.admin)
        response = self.query(query, variables={"label": "Visible custom"})
        row = model.objects.get(label="Visible custom")
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["writePrivateKeyRecord"],
            {
                "success": True,
                "requiredKeyRecord": {"id": str(row.pk), "label": row.label},
            },
        )

    def test_optional_alias_authorizes_custom_mutation_record(self) -> None:
        query = """
            mutation ($label: String!) {
                writeOptionalKeyRecord(label: $label) {
                    success
                    savedKeyRecord { id label }
                }
            }
        """
        model = self.RequiredRecord.Interface._model

        response = self.query(query, variables={"label": "Private alias"})
        self.assertTrue(model.objects.filter(label="Private alias").exists())
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["writeOptionalKeyRecord"],
            {"success": True, "savedKeyRecord": None},
        )

        self.client.force_login(self.admin)
        response = self.query(query, variables={"label": "Visible alias"})
        row = model.objects.get(label="Visible alias")
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["writeOptionalKeyRecord"],
            {
                "success": True,
                "savedKeyRecord": {"id": str(row.pk), "label": row.label},
            },
        )

        response = self.query(query, variables={"label": ""})
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["writeOptionalKeyRecord"],
            {"success": True, "savedKeyRecord": None},
        )

    def test_graphql_value_keeps_sibling_fields_when_related_record_is_unreadable(
        self,
    ) -> None:
        required = self.RequiredRecord.Interface._model.objects.create(label="Required")
        nullable = self.NullableRecord.Interface._model.objects.create(label="Nullable")
        parent = self.Links.Interface._model.objects.create(
            required_key=required, nullable_key=nullable
        )
        query = """
            query ($id: ID!) {
                publicKeyLinks(id: $id) {
                    keyDetails { summary record { id label } }
                }
            }
        """
        response = self.query(query, variables={"id": str(parent.pk)})
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["publicKeyLinks"]["keyDetails"],
            {"summary": "Public summary", "record": None},
        )

        self.client.force_login(self.admin)
        response = self.query(query, variables={"id": str(parent.pk)})
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["publicKeyLinks"]["keyDetails"],
            {
                "summary": "Public summary",
                "record": {"id": str(required.pk), "label": "Required"},
            },
        )

    def test_nullable_key_mutation_keeps_existing_record_shape(self) -> None:
        response = self.query("""
            mutation {
                createNullableKeyRecord(label: "Legacy") {
                    success
                    NullableKeyRecord { id label }
                }
            }
        """)
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["createNullableKeyRecord"],
            {"success": True, "NullableKeyRecord": {"id": None, "label": None}},
        )

    def test_singular_relation_returns_null_only_for_the_unreadable_opted_in_record(
        self,
    ) -> None:
        required = self.RequiredRecord.Interface._model.objects.create(label="Required")
        nullable = self.NullableRecord.Interface._model.objects.create(label="Nullable")
        parent = self.Links.Interface._model.objects.create(
            required_key=required, nullable_key=nullable
        )
        query = """
            query ($id: ID!) {
                publicKeyLinks(id: $id) {
                    requiredKey { id label }
                    nullableKey { id label }
                }
            }
        """
        response = self.query(query, variables={"id": str(parent.pk)})
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["publicKeyLinks"],
            {"requiredKey": None, "nullableKey": {"id": None, "label": None}},
        )

        self.client.force_login(self.admin)
        response = self.query(query, variables={"id": str(parent.pk)})
        self.assertResponseNoErrors(response)
        self.assertEqual(
            response.json()["data"]["publicKeyLinks"],
            {
                "requiredKey": {"id": str(required.pk), "label": "Required"},
                "nullableKey": {"id": str(nullable.pk), "label": "Nullable"},
            },
        )
