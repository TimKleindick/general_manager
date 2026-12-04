"""Exercise opt-in transaction handling through the served GraphQL schema."""

from types import SimpleNamespace
from typing import ClassVar

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import connection, connections, models, transaction
from graphql import GraphQLError

from general_manager.api.graphql import GraphQL
from general_manager.api.mutation import graph_ql_mutation
from general_manager.interface import DatabaseInterface
from general_manager.manager.general_manager import GeneralManager
from general_manager.permission.mutation_permission import MutationPermission
from general_manager.uploads.graphql_types import UploadToken
from general_manager.utils.testing import GeneralManagerTransactionTestCase


class AtomicCustomMutationTests(GeneralManagerTransactionTestCase):
    databases: ClassVar[set[str]] = {"default", "secondary"}

    @classmethod
    def setUpClass(cls) -> None:
        class AtomicRecord(GeneralManager):
            class Interface(DatabaseInterface):
                name = models.CharField(max_length=16)

        cls.record = AtomicRecord
        cls.general_manager_classes = [AtomicRecord]
        cls.events: list[tuple[str, bool | int]] = []

        class Authenticated(MutationPermission):
            __mutate__: ClassVar[list[str]] = ["isAuthenticated"]

            @classmethod
            def check(permission_cls, data, request_user) -> None:
                cls.events.append(("permission", connection.in_atomic_block))
                super().check(data, request_user)

        def write_pair(info, second_name: str) -> str:
            cls.events.append(("resolver", connection.in_atomic_block))
            creator_id = info.context.user.id
            AtomicRecord.create(name="first", creator_id=creator_id)
            transaction.on_commit(
                lambda: cls.events.append(("committed", len(AtomicRecord.all())))
            )
            return AtomicRecord.create(name=second_name, creator_id=creator_id).name

        @graph_ql_mutation(Authenticated, atomic=True)
        def atomic_record_pair(info, second_name: str) -> str:
            return write_pair(info, second_name)

        cls.run_atomic_pair = staticmethod(atomic_record_pair)

        @graph_ql_mutation(permission=Authenticated)
        def unwrapped_record_pair(info, second_name: str) -> str:
            return write_pair(info, second_name)

        @graph_ql_mutation(atomic=True, using="secondary")
        def reject_secondary_write() -> str:
            cls.events.append(("default", connection.in_atomic_block))
            cls.events.append(("secondary", connections["secondary"].in_atomic_block))
            Group.objects.using("secondary").create(name="Rolled back")
            raise GraphQLError("Rejected.", extensions={"code": "EXPECTED"})

        @graph_ql_mutation(atomic=True)
        def malformed_atomic_payload(info) -> tuple[str, int]:
            AtomicRecord.create(name="first", creator_id=info.context.user.id)
            return ("missing integer",)

    def setUp(self) -> None:
        super().setUp()
        self.events.clear()
        self.user = get_user_model().objects.create_user(username="atomic-test")
        self.client.force_login(self.user)

    def execute_pair(self, field: str, second_name: str):
        return self.query(
            f"""mutation Pair($secondName: String!) {{
                {field}(secondName: $secondName) {{ success str }}
            }}""",
            variables={"secondName": second_name},
        )

    def test_commits_both_writes_before_running_callbacks(self) -> None:
        response = self.execute_pair("atomicRecordPair", "second")

        self.assertResponseNoErrors(response)
        assert response.json()["data"]["atomicRecordPair"] == {
            "success": True,
            "str": "second",
        }
        assert {record.name for record in self.record.all()} == {"first", "second"}
        assert self.events == [
            ("permission", False),
            ("resolver", True),
            ("committed", 2),
        ]

    def test_second_write_validation_rolls_back_first_write_and_callback(self) -> None:
        response = self.execute_pair("atomicRecordPair", "n" * 17)

        self.assertResponseHasErrors(response)
        assert response.json()["errors"][0]["extensions"]["code"] == "BAD_USER_INPUT"
        assert not self.record.all()
        assert self.events == [("permission", False), ("resolver", True)]

    def test_permission_denial_does_not_run_the_resolver(self) -> None:
        self.client.logout()
        response = self.execute_pair("atomicRecordPair", "second")

        self.assertResponseHasErrors(response)
        assert "Permission denied" in response.json()["errors"][0]["message"]
        assert not self.record.all()
        assert self.events == [("permission", False)]

    def test_default_does_not_open_an_outer_transaction(self) -> None:
        response = self.execute_pair("unwrappedRecordPair", "n" * 17)

        self.assertResponseHasErrors(response)
        assert [record.name for record in self.record.all()] == ["first"]
        assert self.events == [
            ("permission", False),
            ("resolver", False),
            ("committed", 1),
        ]

    def test_direct_call_retains_the_original_non_transactional_contract(self) -> None:
        info = SimpleNamespace(context=SimpleNamespace(user=self.user))
        with pytest.raises(ValidationError):
            self.run_atomic_pair(info, "n" * 17)

        assert [record.name for record in self.record.all()] == ["first"]
        assert self.events == [("resolver", False), ("committed", 1)]

    def test_inner_rollback_leaves_an_existing_transaction_usable(self) -> None:
        with transaction.atomic():
            self.record.create(name="outer", creator_id=self.user.id)
            response = self.execute_pair("atomicRecordPair", "n" * 17)
            self.assertResponseHasErrors(response)
            assert [record.name for record in self.record.all()] == ["outer"]

        assert [record.name for record in self.record.all()] == ["outer"]
        assert self.events == [("permission", True), ("resolver", True)]

    def test_selected_alias_rolls_back_and_preserves_explicit_graphql_error(
        self,
    ) -> None:
        response = self.query("mutation { rejectSecondaryWrite { success } }")

        self.assertResponseHasErrors(response)
        error = response.json()["errors"][0]
        assert error["message"] == "Rejected."
        assert error["extensions"]["code"] == "EXPECTED"
        assert not Group.objects.using("secondary").filter(name="Rolled back").exists()
        assert self.events == [("default", False), ("secondary", True)]

    def test_invalid_payload_rolls_back_before_error_mapping(self) -> None:
        response = self.query("mutation { malformedAtomicPayload { success } }")

        self.assertResponseHasErrors(response)
        error = response.json()["errors"][0]
        assert error["extensions"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "missing integer" not in error["message"]
        assert not self.record.all()


@pytest.mark.parametrize("annotation", [UploadToken, list[UploadToken | None] | None])
def test_atomic_upload_token_argument_is_rejected(monkeypatch, annotation) -> None:
    monkeypatch.setattr(GraphQL, "_mutations", {})

    def finalize_document(document: annotation) -> str:
        return str(document)

    with pytest.raises(TypeError, match=r"UploadToken.*outside.*transaction"):
        graph_ql_mutation(atomic=True)(finalize_document)

    assert not GraphQL._mutations


def test_using_requires_atomic_opt_in() -> None:
    with pytest.raises(ValueError, match=r"using.*requires.*atomic=True"):
        graph_ql_mutation(using="secondary")
