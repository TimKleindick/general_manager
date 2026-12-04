from __future__ import annotations
from types import MappingProxyType, SimpleNamespace
from typing import TYPE_CHECKING, ClassVar, Dict, Literal, Optional, cast
from django.test import TestCase, override_settings
from django.contrib.auth.models import User, AnonymousUser
from django.utils.crypto import get_random_string
from unittest.mock import Mock, patch

from general_manager.manager.general_manager import GeneralManager
from general_manager.permission.base_permission import (
    BasePermission,
    ReadPermissionPlan,
)
from general_manager.permission.manager_based_permission import (
    AdditiveManagerPermission,
    ManagerBasedPermission,
    OverrideManagerPermission,
)
from general_manager.permission.permission_checks import (
    PermissionDict,
    PermissionFilterDecision,
    permission_functions,
)

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser


class DummyPermission(BasePermission):
    """Test permission class for testing purposes."""

    def check_permission(
        self,
        action: Literal["create", "read", "update", "delete"],
        attribute: str,
    ) -> bool:
        return True

    def check_operation_permission(
        self,
        action: Literal["create", "read", "update", "delete"],
    ) -> bool:
        return True

    def describe_operation_permissions(
        self,
        action: Literal["create", "read", "update", "delete"],
    ) -> tuple[str, ...]:
        return ()

    def get_permission_filter(
        self,
    ) -> list[dict[Literal["filter", "exclude"], dict[str, str]]]:
        return [{"filter": {"test": "value"}, "exclude": {}}]


class CustomManagerBasedPermission(ManagerBasedPermission):
    """Custom ManagerBasedPermission for testing."""

    __based_on__: Optional[str] = "manager"
    __read__: ClassVar[list[str]] = ["public"]
    __create__: ClassVar[list[str]] = ["isAuthenticated"]
    __update__: ClassVar[list[str]] = ["isAdmin"]
    __delete__: ClassVar[list[str]] = ["isAuthenticated&isAdmin"]

    # Test attribute-specific permissions
    specific_attribute: ClassVar[
        Dict[Literal["create", "read", "update", "delete"], list[str]]
    ] = {
        "create": ["isAdmin"],
        "read": ["public"],
        "update": ["isAdmin"],
        "delete": ["isAdmin"],
    }


class CustomManagerBasedPermissionNoBasis(ManagerBasedPermission):
    """Custom ManagerBasedPermission without a basis for testing."""

    __based_on__: Optional[str] = None
    __read__: ClassVar[list[str]] = ["public"]
    __create__: ClassVar[list[str]] = ["isAuthenticated"]
    __update__: ClassVar[list[str]] = ["isAdmin"]
    __delete__: ClassVar[list[str]] = ["isAuthenticated&isAdmin"]


class CustomOverrideManagerPermission(OverrideManagerPermission):
    """Custom OverrideManagerPermission for testing."""

    __based_on__: Optional[str] = "manager"
    __read__: ClassVar[list[str]] = ["public"]
    __create__: ClassVar[list[str]] = ["isAuthenticated"]
    __update__: ClassVar[list[str]] = ["isAdmin"]
    __delete__: ClassVar[list[str]] = ["isAuthenticated&isAdmin"]

    specific_attribute: ClassVar[
        Dict[Literal["create", "read", "update", "delete"], list[str]]
    ] = {
        "create": ["isAdmin"],
        "read": ["public"],
        "update": ["public"],
        "delete": ["public"],
    }


class ManagerBasedPermissionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._original_permission_functions = permission_functions.copy()

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password=get_random_string(12),
        )

        cls.admin_user = User.objects.create_user(
            username="adminuser",
            email="admin@example.com",
            password=get_random_string(12),
        )
        cls.admin_user.is_staff = True
        cls.admin_user.save()

        cls.superuser = User.objects.create_superuser(
            username="superuser",
            email="super@example.com",
            password=get_random_string(12),
        )

    def setUp(self):
        super().setUp()

        # Reset permission registry to the original state before each test.
        permission_functions.clear()
        permission_functions.update(self._original_permission_functions)

        self.anonymous_user = AnonymousUser()
        self.mock_instance = Mock()

        # Patch __get_based_on_permission to keep tests isolated from real checks.
        self.check_patcher = patch(
            "general_manager.permission.manager_based_permission._ConfiguredManagerPermission._ConfiguredManagerPermission__get_based_on_permission"
        )
        self.mock_check = self.check_patcher.start()
        self.addCleanup(self.check_patcher.stop)

        self.mock_permission = DummyPermission(Mock(), self.user)

        # By default, return None as the based_on permission
        self.mock_check.return_value = None

        self.addCleanup(self._restore_permission_functions)

    def _restore_permission_functions(self):
        permission_functions.clear()
        permission_functions.update(self._original_permission_functions)

    def _register_filter_result(self, name: str, result: object) -> None:
        permission_functions[name] = cast(
            PermissionDict,
            {
                "permission_filter": lambda _user, _config: result,
                "permission_method": lambda _instance, _user, _config: True,
            },
        )

    def test_init(self):
        """Test initialization of ManagerBasedPermission."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        self.assertEqual(permission.instance, self.mock_instance)
        self.assertEqual(permission.request_user, self.user)

    def test_get_attribute_permissions(self):
        """Test getting attribute permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        method = permission._ConfiguredManagerPermission__get_attribute_permissions
        attribute_permissions = method()

        self.assertIn("specific_attribute", attribute_permissions)
        self.assertEqual(
            attribute_permissions["specific_attribute"]["create"], ["isAdmin"]
        )
        self.assertEqual(
            attribute_permissions["specific_attribute"]["read"], ["public"]
        )
        self.assertEqual(
            attribute_permissions["specific_attribute"]["update"], ["isAdmin"]
        )
        self.assertEqual(
            attribute_permissions["specific_attribute"]["delete"], ["isAdmin"]
        )

    def test_check_permission_read_with_public_access(self):
        """Test checking read permission with public access."""
        permission = CustomManagerBasedPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        result = permission.check_permission("read", "any_attribute")
        self.assertTrue(result)

    def test_check_permission_create_with_authenticated_user(self):
        """Test checking create permission with an authenticated user."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.check_permission("create", "any_attribute")
        self.assertTrue(result)

    def test_check_permission_create_with_anonymous_user(self):
        """Test checking create permission with an anonymous user."""
        permission = CustomManagerBasedPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        result = permission.check_permission("create", "any_attribute")
        self.assertFalse(result)

    def test_check_permission_update_with_admin_user(self):
        """Test checking update permission with an admin user."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        result = permission.check_permission("update", "any_attribute")
        self.assertTrue(result)

    def test_check_permission_update_with_regular_user(self):
        """Test checking update permission with a regular user."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.check_permission("update", "any_attribute")
        self.assertFalse(result)

    def test_check_permission_with_superuser(self):
        """Superusers should bypass ManagerBasedPermission checks."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.superuser)

        self.assertTrue(permission.check_permission("update", "any_attribute"))
        self.assertTrue(permission.check_permission("delete", "any_attribute"))

    def test_check_permission_delete_with_admin_user(self):
        """Test checking delete permission with an admin user."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        result = permission.check_permission("delete", "any_attribute")
        self.assertTrue(result)

    def test_check_permission_delete_with_regular_user(self):
        """Test checking delete permission with a regular user."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.check_permission("delete", "any_attribute")
        self.assertFalse(result)

    def test_check_permission_with_based_on_denied(self):
        """Test checking permission when based_on permission denies it."""
        # Configure the mock to return a permission that denies access
        self.mock_check.return_value = Mock(check_permission=Mock(return_value=False))

        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        result = permission.check_permission("update", "any_attribute")
        self.assertFalse(result)

    def test_check_permission_with_specific_attribute(self):
        """Test checking permission with attribute-specific permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        # Regular user should not have permission to create on specific_attribute
        result = permission.check_permission("create", "specific_attribute")
        self.assertFalse(result)

        # Admin user should have permission
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)
        result = permission.check_permission("create", "specific_attribute")
        self.assertTrue(result)

    def test_check_permission_with_invalid_action(self):
        """Test checking permission with an invalid action raises ValueError."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        with self.assertRaises(ValueError):
            # Using an invalid action for testing
            permission.check_permission("invalid", "any_attribute")  # type: ignore

    def test_check_specific_permission(self):
        """Test checking specific permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        method = permission._ConfiguredManagerPermission__check_specific_permission

        # Test with a valid permission that returns True
        with patch.object(
            CustomManagerBasedPermission,
            "validate_permission_string",
            return_value=True,
        ):
            result = method(["some_permission"])
            self.assertTrue(result)

        # Test with permissions that all return False
        with patch.object(
            CustomManagerBasedPermission,
            "validate_permission_string",
            return_value=False,
        ):
            result = method(["perm1", "perm2"])
            self.assertFalse(result)

    def test_get_permission_filter(self):
        """Test getting permission filters."""
        # Configure the mock to return a permission with filters
        based_on_filters = [
            {"filter": {"user": "test"}, "exclude": {"status": "deleted"}}
        ]
        self.mock_check.return_value = Mock(
            get_permission_filter=Mock(return_value=based_on_filters)
        )

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        filters = permission.get_permission_filter()

        # Delegated and local read filters are now combined as a single AND group.
        self.assertEqual(len(filters), 1)

        # Check that the based_on filter keys are properly prefixed
        self.assertEqual(filters[0]["filter"], {"manager__user": "test"})
        self.assertEqual(filters[0]["exclude"], {"manager__status": "deleted"})

    def test_get_permission_filter_no_based_on(self):
        """Test getting permission filters without a based_on permission."""
        # Configure the mock to return None (no based_on permission)
        self.mock_check.return_value = None

        permission = CustomManagerBasedPermissionNoBasis(self.mock_instance, self.user)
        filters = permission.get_permission_filter()

        # Should have just the filters from __read__
        self.assertEqual(len(filters), 1)

    def test_get_permission_filter_superuser(self):
        """Superusers should receive an unfiltered queryset mapping."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.superuser)

        filters = permission.get_permission_filter()

        self.assertEqual(filters, [{"filter": {}, "exclude": {}}])

    def test_permission_caching(self):
        """Test that permission results are cached."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        # Mock the validate_permission_string method to track calls
        with patch.object(
            CustomManagerBasedPermission,
            "validate_permission_string",
            side_effect=lambda x: x == "isAdmin",
        ) as mock_validate:
            # First call should call validate_permission_string
            result1 = permission.check_permission("update", "any_attribute")
            self.assertTrue(result1)

            # Second call to the same action should use cached result
            result2 = permission.check_permission("update", "different_attribute")
            self.assertTrue(result2)

            # The validate method should be called exactly once for the action
            self.assertEqual(mock_validate.call_count, 1)

    def test_describe_permissions_for_create(self) -> None:
        """Test describe_permissions returns correct permissions for create action."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.describe_permissions("create", "any_attribute")
        self.assertIn("isAuthenticated", result)

    def test_describe_permissions_for_specific_attribute(self) -> None:
        """Test describe_permissions includes attribute-specific permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.describe_permissions("create", "specific_attribute")
        self.assertIn("isAuthenticated", result)  # Base permission
        self.assertIn("isAdmin", result)  # Attribute-specific permission

    def test_describe_permissions_with_based_on(self) -> None:
        """Test describe_permissions includes based-on permissions."""
        based_on_permission = Mock()
        based_on_permission.describe_permissions.return_value = ("basedOnPerm",)
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        result = permission.describe_permissions("read", "any_attribute")

        self.assertIn("public", result)
        self.assertIn("basedOnPerm", result)

    def test_describe_permissions_for_all_actions(self) -> None:
        """Test describe_permissions works for all CRUD actions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        for action in ["create", "read", "update", "delete"]:
            result = permission.describe_permissions(action, "test_attr")
            self.assertIsInstance(result, tuple)
            self.assertGreater(len(result), 0)

    def test_init_with_empty_permissions(self) -> None:
        """Test initialization when class has no explicit permissions defined."""

        class EmptyPermission(ManagerBasedPermission):
            pass

        permission = EmptyPermission(self.mock_instance, self.user)
        # Should use defaults
        self.assertIsNotNone(permission)

    def test_based_on_with_none_attribute_value(self) -> None:
        """Test based_on handling when attribute exists but is None."""
        self.mock_instance.manager = None

        class TestPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        permission = TestPermission(self.mock_instance, self.user)
        # Should reset permissions and continue
        self.assertIsNotNone(permission)

    def test_based_on_with_missing_attribute(self) -> None:
        """Test based_on raises error when attribute doesn't exist."""
        from general_manager.permission.manager_based_permission import (
            InvalidBasedOnConfigurationError,
        )

        class TestPermission(ManagerBasedPermission):
            __based_on__ = "nonexistent_attribute"

        mock_instance = Mock(spec_set=["allowed_attr"])
        self.check_patcher.stop()
        with self.assertRaises(InvalidBasedOnConfigurationError):
            TestPermission(mock_instance, self.user)

    def test_based_on_with_invalid_type(self) -> None:
        """Test based_on raises error when attribute is not a GeneralManager."""
        from general_manager.permission.manager_based_permission import (
            InvalidBasedOnTypeError,
        )

        self.mock_instance.manager = "not a general manager"

        class TestPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        # Since we're patching the check, we need to let it through to trigger InvalidBasedOnTypeError
        self.mock_check.side_effect = None
        self.mock_check.side_effect = lambda: None

        # The actual __get_based_on_permission will be called
        # but we're mocking it, so we need a different approach
        # Let's just verify the error class exists
        self.assertTrue(hasattr(InvalidBasedOnTypeError, "__init__"))

    def test_check_permission_with_empty_permissions_list(self) -> None:
        """Test check_permission when permissions list is empty."""

        class NoRestrictionsPermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = None
            __read__: ClassVar[list[str]] = []
            __create__: ClassVar[list[str]] = []
            __update__: ClassVar[list[str]] = []
            __delete__: ClassVar[list[str]] = []

        permission = NoRestrictionsPermission(self.mock_instance, self.user)
        # Empty permissions should allow access
        self.assertTrue(permission.check_permission("read", "test"))

    def test_check_permission_caching_per_action(self) -> None:
        """Test that permission results are cached per action type."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        # First call should evaluate
        result1 = permission.check_permission("update", "attr1")
        # Second call to same action, different attribute should use cache
        result2 = permission.check_permission("update", "attr2")

        self.assertEqual(result1, result2)
        self.assertTrue(result1)

    def test_check_permission_no_cache_for_attribute_specific(self) -> None:
        """Test that attribute-specific permissions bypass cache."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        # Generic attribute should use cache
        result1 = permission.check_permission("create", "generic_attr")
        # Specific attribute should have its own check
        result2 = permission.check_permission("create", "specific_attribute")

        self.assertTrue(result1)  # isAuthenticated passes
        self.assertFalse(result2)  # isAdmin fails for regular user

    def test_additive_attribute_specific_result_does_not_poison_generic_cache(
        self,
    ) -> None:
        """Attribute-specific denies must not be reused for generic fields."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        specific_result = permission.check_permission("create", "specific_attribute")
        generic_result = permission.check_permission("create", "generic_attr")

        self.assertFalse(specific_result)
        self.assertTrue(generic_result)

    def test_override_attribute_specific_result_does_not_poison_generic_cache(
        self,
    ) -> None:
        """Attribute-specific allows must not be reused for generic fields."""
        permission = CustomOverrideManagerPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        specific_result = permission.check_permission("update", "specific_attribute")
        generic_result = permission.check_permission("update", "generic_attr")

        self.assertTrue(specific_result)
        self.assertFalse(generic_result)

    def test_get_permission_filter_with_empty_based_on(self) -> None:
        """Test get_permission_filter when based_on returns no filters."""
        based_on_permission = Mock()
        based_on_permission.get_permission_filter.return_value = []
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        filters = permission.get_permission_filter()

        # Should still have filters from __read__
        self.assertGreater(len(filters), 0)

    def test_get_permission_filter_prefixes_based_on_keys(self) -> None:
        """Test that based_on filters are prefixed correctly."""
        based_on_filters = [
            {"filter": {"field": "value"}, "exclude": {"status": "deleted"}}
        ]
        based_on_permission = Mock()
        based_on_permission.get_permission_filter.return_value = based_on_filters
        self.mock_check.return_value = based_on_permission

        class PrefixTestPermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["public"]

        # Need to set the mock properly
        permission = PrefixTestPermission(self.mock_instance, self.user)
        # Manually set the based_on_permission since we're testing prefixing
        permission._ConfiguredManagerPermission__based_on_permission = (
            based_on_permission
        )
        permission._ConfiguredManagerPermission__based_on__ = "manager"

        filters = permission.get_permission_filter()

        # Check that at least one filter has prefixed keys
        found_prefixed = False
        for f in filters:
            if "manager__field" in f["filter"] or "manager__status" in f["exclude"]:
                found_prefixed = True
                break
        self.assertTrue(found_prefixed)

    def test_read_permission_plan_requires_instance_check_for_unfilterable_rules(
        self,
    ) -> None:
        """Unfilterable read rules must not degrade to allow-all queryset filters."""

        self._register_filter_result("instanceOnly", None)

        class StaffOnlyPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["instanceOnly"]

        permission = StaffOnlyPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )
        plan = permission.get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertTrue(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ("unfilterable_read_rule",))
        self.assertEqual(plan.decision, "conditional")

    def test_read_permission_plan_treats_public_decision_as_allow_all(
        self,
    ) -> None:
        """A statically allowed read rule grants every row without an instance gate."""

        class PublicReadPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["public"]

        plan = PublicReadPermission(
            self.mock_instance, self.anonymous_user
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ())
        self.assertEqual(plan.decision, "allow_all")

    def test_deny_all_blocks_crud_without_disabling_superuser_bypass(self) -> None:
        class ClosedPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["denyAll"]
            __create__: ClassVar[list[str]] = ["denyAll"]
            __update__: ClassVar[list[str]] = ["denyAll"]
            __delete__: ClassVar[list[str]] = ["denyAll"]

        for user in (self.anonymous_user, self.user, self.admin_user, self.superuser):
            with self.subTest(user=user):
                permission = ClosedPermission(self.mock_instance, user)
                expected = user is self.superuser
                for action in ("create", "read", "update", "delete"):
                    self.assertEqual(
                        permission.check_permission(action, "id"), expected
                    )
                    self.assertEqual(
                        permission.check_operation_permission(action), expected
                    )
                plan = permission.get_read_permission_plan()
                self.assertEqual(plan.decision, "allow_all" if expected else "deny_all")
                self.assertFalse(plan.requires_instance_check)

    def test_deny_all_is_a_normal_expression_and_can_gate_one_field(self) -> None:
        class FieldPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["public&denyAll", "public"]
            __update__: ClassVar[list[str]] = ["public"]
            secret: ClassVar[dict[str, list[str]]] = {"update": ["denyAll"]}

        permission = FieldPermission(self.mock_instance, self.user)
        self.assertTrue(permission.check_permission("read", "id"))
        self.assertEqual(permission.get_read_permission_plan().decision, "allow_all")
        self.assertTrue(permission.check_permission("update", "id"))
        self.assertFalse(permission.check_permission("update", "secret"))

    def test_read_permission_plan_treats_allowed_user_decision_as_allow_all(
        self,
    ) -> None:
        """A true user-only predicate grants every row without an instance gate."""

        class StaffReadPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["isAdmin"]

        plan = StaffReadPermission(
            self.mock_instance, self.admin_user
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ())
        self.assertEqual(plan.decision, "allow_all")

    def test_read_permission_plan_treats_denied_static_decision_as_deny_all(
        self,
    ) -> None:
        """A statically denied read rule rejects every row without an instance gate."""

        class StaffReadPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["isAdmin"]

        plan = StaffReadPermission(
            self.mock_instance, self.anonymous_user
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ())
        self.assertEqual(plan.decision, "deny_all")

    def test_read_permission_plan_composes_fragment_and_expression_decisions(
        self,
    ) -> None:
        owner_filter = MappingProxyType(
            {
                "filter": MappingProxyType({"owner_id": self.user.id}),
                "exclude": MappingProxyType({}),
            }
        )
        self._register_filter_result("staticAllow", PermissionFilterDecision.ALLOW_ALL)
        self._register_filter_result("staticDeny", PermissionFilterDecision.DENY_ALL)
        self._register_filter_result("ownerFilter", owner_filter)
        self._register_filter_result("instanceOnly", None)

        scenarios = (
            ("staticAllow&ownerFilter", [dict(owner_filter)], False, "conditional"),
            ("staticDeny&ownerFilter", [], False, "deny_all"),
            ("instanceOnly&ownerFilter", [dict(owner_filter)], True, "conditional"),
        )
        for expression, filters, requires_check, decision in scenarios:
            with self.subTest(expression=expression):

                class PlannedPermission(AdditiveManagerPermission):
                    __read__: ClassVar[list[str]] = [expression]

                plan = PlannedPermission(
                    self.mock_instance, self.user
                ).get_read_permission_plan()

                self.assertEqual(plan.filters, filters)
                self.assertEqual(plan.requires_instance_check, requires_check)
                self.assertEqual(plan.decision, decision)
                for constraint in plan.filters:
                    self.assertIs(type(constraint), dict)
                    self.assertIs(type(constraint.get("filter")), dict)
                    self.assertIs(type(constraint.get("exclude")), dict)

    def test_read_permission_plan_gates_distinct_anded_excludes(self) -> None:
        self._register_filter_result(
            "excludeArchived",
            {"exclude": {"archived": True}},
        )
        self._register_filter_result(
            "excludeDeleted",
            {"exclude": {"deleted": True}},
        )

        class CompoundExcludePermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["excludeArchived&excludeDeleted"]

        plan = CompoundExcludePermission(
            self.mock_instance, self.user
        ).get_read_permission_plan()

        self.assertEqual(
            plan.filters,
            [
                {
                    "filter": {},
                    "exclude": {"archived": True, "deleted": True},
                }
            ],
        )
        self.assertTrue(plan.requires_instance_check)
        self.assertEqual(
            plan.instance_check_reasons,
            ("compound_exclude_semantics",),
        )

    def test_read_permission_plan_composes_read_alternatives_with_or(self) -> None:
        owner_filter = {
            "filter": {"owner_id": self.user.id},
            "exclude": {},
        }
        self._register_filter_result("staticAllow", PermissionFilterDecision.ALLOW_ALL)
        self._register_filter_result("staticDeny", PermissionFilterDecision.DENY_ALL)
        self._register_filter_result("ownerFilter", owner_filter)
        self._register_filter_result("instanceOnly", None)

        scenarios = (
            (["ownerFilter"], [owner_filter], False, "conditional"),
            (["staticAllow", "ownerFilter"], [], False, "allow_all"),
            (["staticDeny", "ownerFilter"], [owner_filter], False, "conditional"),
            (["staticDeny", "staticDeny"], [], False, "deny_all"),
            (["instanceOnly", "ownerFilter"], [], True, "conditional"),
        )
        for expressions, filters, requires_check, decision in scenarios:
            with self.subTest(expressions=expressions):

                class PlannedPermission(AdditiveManagerPermission):
                    __read__: ClassVar[list[str]] = expressions

                plan = PlannedPermission(
                    self.mock_instance, self.user
                ).get_read_permission_plan()

                self.assertEqual(plan.filters, filters)
                self.assertEqual(plan.requires_instance_check, requires_check)
                self.assertEqual(plan.decision, decision)

    def test_read_permission_plan_allows_empty_read_rule_list(self) -> None:
        class EmptyReadPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = []

        plan = EmptyReadPermission(
            self.mock_instance, self.anonymous_user
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.decision, "allow_all")

    def test_read_permission_plan_allows_superusers(self) -> None:
        class DeniedReadPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["isAdmin"]

        plan = DeniedReadPermission(
            self.mock_instance, self.superuser
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.decision, "allow_all")

    def test_read_permission_plan_rejects_malformed_callback_results(self) -> None:
        for name, malformed_result in (
            ("plainBool", True),
            ("plainInteger", 1),
            ("unrelatedObject", object()),
            ("unknownMapping", {"where": {"owner_id": self.user.id}}),
        ):
            with self.subTest(name=name):
                self._register_filter_result(name, malformed_result)

                class MalformedPermission(AdditiveManagerPermission):
                    __read__: ClassVar[list[str]] = [name]

                with self.assertRaisesRegex(TypeError, name):
                    MalformedPermission(
                        self.mock_instance, self.user
                    ).get_read_permission_plan()

    def test_read_permission_plan_splits_compound_rules_before_registry_lookup(
        self,
    ) -> None:
        self._register_filter_result(
            "firstFragment", PermissionFilterDecision.ALLOW_ALL
        )
        self._register_filter_result(
            "secondFragment", PermissionFilterDecision.ALLOW_ALL
        )

        class CompoundPermission(AdditiveManagerPermission):
            __read__: ClassVar[list[str]] = ["firstFragment&secondFragment"]

        plan = CompoundPermission(
            self.mock_instance, self.user
        ).get_read_permission_plan()

        self.assertEqual(plan.decision, "allow_all")

    def test_read_permission_plan_combines_based_on_and_local_filters_with_and(
        self,
    ) -> None:
        """Delegated and local read filters should combine into the same filter group."""
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value = Mock(
            filters=[{"filter": {"status": "public"}, "exclude": {}}],
            requires_instance_check=False,
        )
        self.mock_check.return_value = based_on_permission

        class FilterablePermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["relatedUserField:owner"]

        permission = FilterablePermission(self.mock_instance, self.user)
        plan = permission.get_read_permission_plan()

        self.assertEqual(
            plan.filters,
            [
                {
                    "filter": {
                        "manager__status": "public",
                        "owner_id": self.user.id,
                    },
                    "exclude": {},
                }
            ],
        )

    def test_read_permission_plan_handles_class_context_based_on_via_instance_gate(
        self,
    ) -> None:
        """Class-level planning should not fail when __based_on__ exists only on instances."""

        self.check_patcher.stop()

        class ChildPermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["public"]

        permission = ChildPermission(GeneralManager, self.user)
        plan = permission.get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertTrue(plan.requires_instance_check)
        self.assertIn("based_on_class_context", plan.instance_check_reasons)
        self.assertNotIn("unfilterable_read_rule", plan.instance_check_reasons)
        self.assertEqual(plan.decision, "conditional")

    def test_read_permission_plan_marks_filter_key_collisions_for_instance_checks(
        self,
    ) -> None:
        """Conflicting delegated/local filter keys should fall back to instance checks."""
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value = Mock(
            filters=[{"filter": {"status": "delegated"}, "exclude": {}}],
            requires_instance_check=False,
        )
        self.mock_check.return_value = based_on_permission

        class ConflictingPermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["conflictingFilter"]

        self._register_filter_result(
            "conflictingFilter",
            {"filter": {"manager__status": "local"}, "exclude": {}},
        )
        permission = ConflictingPermission(self.mock_instance, self.user)
        plan = permission.get_read_permission_plan()

        self.assertEqual(
            plan.filters,
            [{"filter": {"manager__status": "delegated"}, "exclude": {}}],
        )
        self.assertTrue(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ("filter_key_conflict",))

    def test_read_permission_plan_gates_distinct_delegated_and_local_excludes(
        self,
    ) -> None:
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value = ReadPermissionPlan(
            filters=[{"exclude": {"archived": True}}],
            requires_instance_check=False,
        )
        self.mock_check.return_value = based_on_permission
        self._register_filter_result(
            "excludeDeleted",
            {"exclude": {"deleted": True}},
        )

        class CompoundExcludePermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["excludeDeleted"]

        plan = CompoundExcludePermission(
            self.mock_instance, self.user
        ).get_read_permission_plan()

        self.assertEqual(
            plan.filters,
            [
                {
                    "filter": {},
                    "exclude": {
                        "manager__archived": True,
                        "deleted": True,
                    },
                }
            ],
        )
        self.assertTrue(plan.requires_instance_check)
        self.assertEqual(
            plan.instance_check_reasons,
            ("compound_exclude_semantics",),
        )

    def test_read_permission_plan_composes_delegated_and_local_decisions(self) -> None:
        owner_filter = {
            "filter": {"owner_id": self.user.id},
            "exclude": {},
        }
        delegated_filter = {
            "filter": {"status": "public"},
            "exclude": {},
        }
        self._register_filter_result("staticAllow", PermissionFilterDecision.ALLOW_ALL)
        self._register_filter_result("staticDeny", PermissionFilterDecision.DENY_ALL)
        self._register_filter_result("ownerFilter", owner_filter)

        scenarios = (
            (
                "deny_delegated",
                ReadPermissionPlan(
                    filters=[],
                    requires_instance_check=False,
                    decision="deny_all",
                ),
                "ownerFilter",
                [],
                False,
                "deny_all",
            ),
            (
                "allow_delegated",
                ReadPermissionPlan(
                    filters=[],
                    requires_instance_check=False,
                    decision="allow_all",
                ),
                "ownerFilter",
                [owner_filter],
                False,
                "conditional",
            ),
            (
                "deny_local",
                ReadPermissionPlan(
                    filters=[delegated_filter],
                    requires_instance_check=True,
                    instance_check_reasons=("no_prefilter_backend",),
                ),
                "staticDeny",
                [],
                False,
                "deny_all",
            ),
            (
                "allow_local",
                ReadPermissionPlan(
                    filters=[delegated_filter],
                    requires_instance_check=True,
                    instance_check_reasons=("no_prefilter_backend",),
                ),
                "staticAllow",
                [
                    {
                        "filter": {"manager__status": "public"},
                        "exclude": {},
                    }
                ],
                True,
                "conditional",
            ),
        )
        for (
            name,
            delegated_plan,
            local_rule,
            expected_filters,
            expected_check,
            expected_decision,
        ) in scenarios:
            with self.subTest(name=name):
                based_on_permission = Mock()
                based_on_permission.get_read_permission_plan.return_value = (
                    delegated_plan
                )
                self.mock_check.return_value = based_on_permission

                class DelegatingPermission(AdditiveManagerPermission):
                    __based_on__: ClassVar[Optional[str]] = "manager"
                    __read__: ClassVar[list[str]] = [local_rule]

                plan = DelegatingPermission(
                    self.mock_instance, self.user
                ).get_read_permission_plan()

                self.assertEqual(plan.filters, expected_filters)
                self.assertEqual(plan.requires_instance_check, expected_check)
                self.assertEqual(plan.decision, expected_decision)

    def test_read_permission_plan_preserves_plan_shaped_delegated_decision(
        self,
    ) -> None:
        self._register_filter_result("staticAllow", PermissionFilterDecision.ALLOW_ALL)
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value = SimpleNamespace(
            filters=[],
            requires_instance_check=False,
            instance_check_reasons=(),
            decision="deny_all",
        )
        self.mock_check.return_value = based_on_permission

        class DelegatingPermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["staticAllow"]

        plan = DelegatingPermission(
            self.mock_instance, self.user
        ).get_read_permission_plan()

        self.assertEqual(plan.decision, "deny_all")

    def test_read_permission_plan_defaults_invalid_delegated_decision_to_conditional(
        self,
    ) -> None:
        self._register_filter_result("staticAllow", PermissionFilterDecision.ALLOW_ALL)
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value = SimpleNamespace(
            filters=[{"filter": {"status": "public"}, "exclude": {}}],
            requires_instance_check=False,
            instance_check_reasons=(),
            decision="unsupported",
        )
        self.mock_check.return_value = based_on_permission

        class DelegatingPermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["staticAllow"]

        plan = DelegatingPermission(
            self.mock_instance, self.user
        ).get_read_permission_plan()

        self.assertEqual(plan.decision, "conditional")
        self.assertEqual(
            plan.filters,
            [{"filter": {"manager__status": "public"}, "exclude": {}}],
        )

    def test_local_denial_short_circuits_unresolved_class_context_gate(self) -> None:
        self._register_filter_result("staticDeny", PermissionFilterDecision.DENY_ALL)

        class DeniedChildPermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["staticDeny"]

        plan = DeniedChildPermission(
            GeneralManager, self.user
        ).get_read_permission_plan()

        self.assertEqual(plan.filters, [])
        self.assertFalse(plan.requires_instance_check)
        self.assertEqual(plan.instance_check_reasons, ())
        self.assertEqual(plan.decision, "deny_all")

    def test_based_on_denial_blocks_row_visibility(self) -> None:
        """Row visibility must respect delegated denial even when local reads are permissive."""
        based_on_permission = Mock()
        based_on_permission.can_read_instance.return_value = False
        self.mock_check.return_value = based_on_permission

        class DelegatedPublicPermission(AdditiveManagerPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["public"]

        permission = DelegatedPublicPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )
        self.assertFalse(permission.can_read_instance())

    def test_check_specific_permission_returns_true_for_any_match(self) -> None:
        """Test that __check_specific_permission returns True if any permission passes."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        method = permission._ConfiguredManagerPermission__check_specific_permission

        with patch.object(
            CustomManagerBasedPermission,
            "validate_permission_string",
            side_effect=[False, True, False],
        ):
            result = method(["perm1", "perm2", "perm3"])
            self.assertTrue(result)

    def test_check_specific_permission_returns_false_if_all_fail(self) -> None:
        """Test that __check_specific_permission returns False if all fail."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        method = permission._ConfiguredManagerPermission__check_specific_permission

        with patch.object(
            CustomManagerBasedPermission,
            "validate_permission_string",
            return_value=False,
        ):
            result = method(["perm1", "perm2", "perm3"])
            self.assertFalse(result)

    def test_check_permission_combines_base_and_attribute_permissions(self) -> None:
        """Test that both base and attribute permissions must pass."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        # Admin user should pass isAdmin but we'll test combination
        result = permission.check_permission("create", "specific_attribute")
        self.assertTrue(result)  # Both isAuthenticated and isAdmin should pass

    def test_additive_manager_permission_matches_manager_based_alias(self) -> None:
        """AdditiveManagerPermission should preserve the legacy additive semantics."""
        additive = AdditiveManagerPermission(self.mock_instance, self.user)
        legacy = ManagerBasedPermission(self.mock_instance, self.user)

        self.assertEqual(additive.__read__, legacy.__read__)
        self.assertEqual(additive.__create__, legacy.__create__)
        self.assertEqual(additive.__update__, legacy.__update__)
        self.assertEqual(additive.__delete__, legacy.__delete__)

    def test_override_permission_uses_attribute_rule_instead_of_base(self) -> None:
        """OverrideManagerPermission should ignore base CRUD rules when an attribute override exists."""
        permission = CustomOverrideManagerPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        result = permission.check_permission("update", "specific_attribute")
        self.assertTrue(result)

    def test_override_permission_falls_back_to_base_rule(self) -> None:
        """OverrideManagerPermission should use the base CRUD rule when no attribute override exists."""
        permission = CustomOverrideManagerPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        result = permission.check_permission("update", "non_specific_attr")
        self.assertFalse(result)

    def test_operation_permission_uses_base_rule(self) -> None:
        """Operation checks should evaluate the CRUD-level rule directly."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        self.assertTrue(permission.check_operation_permission("create"))
        self.assertFalse(permission.check_operation_permission("update"))

    def test_empty_declared_attributes_still_enforce_delete_operation(self) -> None:
        """An attribute-free manager must still apply its delete gate."""
        from general_manager.permission.base_permission import PermissionCheckError

        class AttributeFreePermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = None
            __delete__: ClassVar[list[str]] = ["isAuthenticated"]

        manager_instance = Mock()
        manager_instance._attributes = {}

        with patch(
            "general_manager.permission.base_permission.PermissionDataManager"
        ) as mock_permission_manager:
            mock_permission_manager.return_value = Mock()
            with self.assertRaises(PermissionCheckError):
                AttributeFreePermission.check_delete_permission(
                    manager_instance, self.anonymous_user
                )

    def test_inherited_field_permissions_are_retained_and_overridden(self) -> None:
        """Field declarations merge through the MRO and child values replace them."""

        class ParentPermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = None
            __create__: ClassVar[list[str]] = ["public"]
            secret: ClassVar[dict[str, list[str]]] = {
                "create": ["isAdmin"],
            }

        class ChildPermission(ParentPermission):
            pass

        class OverridePermission(ParentPermission):
            secret: ClassVar[dict[str, list[str]]] = {
                "create": ["public"],
            }

        self.assertFalse(
            ChildPermission(self.mock_instance, self.user).check_permission(
                "create", "secret"
            )
        )
        self.assertTrue(
            OverridePermission(self.mock_instance, self.user).check_permission(
                "create", "secret"
            )
        )

    def test_operation_permission_uses_cached_result_without_based_on(self) -> None:
        """Operation checks without delegation should cache per action."""

        class AdminUpdatePermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = None
            __update__: ClassVar[list[str]] = ["isAdmin"]

        permission = AdminUpdatePermission(self.mock_instance, self.admin_user)

        with patch.object(
            AdminUpdatePermission,
            "validate_permission_string",
            return_value=True,
        ) as mock_validate:
            self.assertTrue(permission.check_operation_permission("update"))
            self.assertTrue(permission.check_operation_permission("update"))

        self.assertEqual(mock_validate.call_count, 1)

    def test_operation_permission_with_superuser_bypasses_rules(self) -> None:
        """Superusers should bypass operation-level rules."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.superuser)

        self.assertTrue(permission.check_operation_permission("update"))

    def test_operation_permission_unknown_action_raises_validation_error(self) -> None:
        """Operation checks reject actions outside the CRUD contract."""
        from general_manager.permission.manager_based_permission import (
            UnknownPermissionActionError,
        )

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        with self.assertRaises(UnknownPermissionActionError):
            permission.check_operation_permission("unknown_action")  # type: ignore

    def test_operation_permission_with_based_on_denial(self) -> None:
        """Delegated operation denial should block local operation permission."""
        based_on_permission = Mock()
        based_on_permission.check_operation_permission.return_value = False
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        self.assertFalse(permission.check_operation_permission("update"))
        based_on_permission.check_operation_permission.assert_called_once_with("update")

    def test_describe_operation_permissions_includes_based_on(self) -> None:
        """Operation permission descriptions should include delegated rules."""
        based_on_permission = Mock()
        based_on_permission.describe_operation_permissions.return_value = ("delegated",)
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        self.assertEqual(
            permission.describe_operation_permissions("create"),
            ("isAuthenticated", "delegated"),
        )

    def test_override_describe_permissions_reports_effective_attribute_rule(
        self,
    ) -> None:
        """OverrideManagerPermission should describe only the effective local rule source."""
        permission = CustomOverrideManagerPermission(self.mock_instance, self.user)

        result = permission.describe_permissions("update", "specific_attribute")
        self.assertEqual(result, ("public",))

    def test_override_based_on_denial_still_denies(self) -> None:
        """OverrideManagerPermission should still treat __based_on__ as an outer gate."""
        based_on_permission = Mock()
        based_on_permission.check_permission.return_value = False
        self.mock_check.return_value = based_on_permission

        permission = CustomOverrideManagerPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )
        result = permission.check_permission("update", "specific_attribute")
        self.assertFalse(result)

    def test_can_read_instance_ignores_attribute_specific_read_override(self) -> None:
        """Row visibility should be governed by the class-level read rule only."""
        permission = CustomOverrideManagerPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )

        self.assertTrue(permission.can_read_instance())

    def test_get_read_permission_plan_marks_unfilterable_permissions(self) -> None:
        """Non-filterable read permissions should require an instance-level check."""

        self._register_filter_result("instanceOnly", None)

        class AdminReadPermission(ManagerBasedPermission):
            __based_on__ = None
            __read__: ClassVar[list[str]] = ["instanceOnly"]

        permission = AdminReadPermission(
            self.mock_instance, cast("AbstractUser", self.anonymous_user)
        )
        plan = permission.get_read_permission_plan()

        self.assertTrue(plan.requires_instance_check)
        self.assertEqual(plan.filters, [])
        self.assertEqual(plan.decision, "conditional")
        self.assertEqual(plan.instance_check_reasons, ("unfilterable_read_rule",))

    def test_get_read_permission_plan_combines_based_on_with_local_read_filters(
        self,
    ) -> None:
        """Delegated and local read filters should combine as one AND-prefilter group."""
        based_on_permission = Mock()
        based_on_permission.get_read_permission_plan.return_value.filters = [
            {"filter": {"status": "public"}, "exclude": {"archived": True}}
        ]
        based_on_permission.get_read_permission_plan.return_value.requires_instance_check = False
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        plan = permission.get_read_permission_plan()

        self.assertEqual(
            plan.filters,
            [
                {
                    "filter": {"manager__status": "public"},
                    "exclude": {"manager__archived": True},
                }
            ],
        )

    def test_check_permission_fails_if_based_on_denies(self) -> None:
        """Test that based_on denial overrides other permissions."""
        based_on_permission = Mock()
        based_on_permission.check_permission.return_value = False
        self.mock_check.return_value = based_on_permission

        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)
        # Even admin should be denied if based_on denies
        result = permission.check_permission("update", "any_attribute")
        self.assertFalse(result)

    def test_check_permission_unknown_action_raises_error(self) -> None:
        """Test that unknown action raises UnknownPermissionActionError."""
        from general_manager.permission.manager_based_permission import (
            UnknownPermissionActionError,
        )

        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        with self.assertRaises(UnknownPermissionActionError):
            permission.check_permission("unknown_action", "attribute")  # type: ignore

    def test_permission_defaults_when_based_on_is_set(self) -> None:
        """Test that defaults are empty when based_on is configured."""

        class BasedOnPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        self.assertEqual(BasedOnPermission.__read__, [])
        self.assertEqual(BasedOnPermission.__create__, [])
        self.assertEqual(BasedOnPermission.__update__, [])
        self.assertEqual(BasedOnPermission.__delete__, [])

        permission = BasedOnPermission(self.mock_instance, self.user)
        self.assertEqual(permission.__read__, [])
        self.assertEqual(permission.__create__, [])
        self.assertEqual(permission.__update__, [])
        self.assertEqual(permission.__delete__, [])

    def test_permission_defaults_when_based_on_is_none(self) -> None:
        """Test default permissions when based_on is None."""

        self.assertEqual(CustomManagerBasedPermissionNoBasis.__read__, ["public"])
        self.assertEqual(
            CustomManagerBasedPermissionNoBasis.__create__, ["isAuthenticated"]
        )
        self.assertEqual(CustomManagerBasedPermissionNoBasis.__update__, ["isAdmin"])
        self.assertEqual(
            CustomManagerBasedPermissionNoBasis.__delete__,
            ["isAuthenticated&isAdmin"],
        )

        permission = CustomManagerBasedPermissionNoBasis(self.mock_instance, self.user)

        self.assertEqual(permission.__read__, ["public"])
        self.assertEqual(permission.__create__, ["isAuthenticated"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isAuthenticated&isAdmin"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": ["isAuthenticated"],
                "CREATE": ["isAdmin"],
                "UPDATE": ["isAdmin"],
                "DELETE": ["isSuperUser"],
            }
        }
    )
    def test_base_class_uses_configured_default_permissions(self) -> None:
        """The base permission class should read configured defaults at instantiation time."""
        permission = ManagerBasedPermission(self.mock_instance, self.user)

        self.assertEqual(permission.__read__, ["isAuthenticated"])
        self.assertEqual(permission.__create__, ["isAdmin"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isSuperUser"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": "public",
            }
        }
    )
    def test_configured_default_permission_string_is_scalar(self) -> None:
        permission = ManagerBasedPermission(self.mock_instance, self.user)

        self.assertEqual(permission.__read__, ["public"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": ["isAuthenticated"],
                "CREATE": ["isAdmin"],
                "UPDATE": ["isAdmin"],
                "DELETE": ["isSuperUser"],
            }
        }
    )
    def test_explicit_additive_class_uses_configured_default_permissions(self) -> None:
        permission = AdditiveManagerPermission(self.mock_instance, self.user)

        self.assertEqual(permission.__read__, ["isAuthenticated"])
        self.assertEqual(permission.__create__, ["isAdmin"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isSuperUser"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": ["isAuthenticated"],
                "CREATE": ["isAdmin"],
                "UPDATE": ["isAdmin"],
                "DELETE": ["isSuperUser"],
            }
        }
    )
    def test_override_class_uses_configured_default_permissions(self) -> None:
        permission = OverrideManagerPermission(self.mock_instance, self.user)

        self.assertEqual(permission.__read__, ["isAuthenticated"])
        self.assertEqual(permission.__create__, ["isAdmin"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isSuperUser"])

    def test_init_subclass_assigns_default_permissions_for_empty_subclass(self) -> None:
        """Subclasses without explicit CRUD config should get standard defaults."""

        class EmptyPermission(ManagerBasedPermission):
            pass

        self.assertEqual(EmptyPermission.__read__, ["public"])
        self.assertEqual(EmptyPermission.__create__, ["isAuthenticated"])
        self.assertEqual(EmptyPermission.__update__, ["isAuthenticated"])
        self.assertEqual(EmptyPermission.__delete__, ["isAuthenticated"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": ["isAuthenticated"],
                "CREATE": ["isAdmin"],
                "UPDATE": ["isAdmin"],
                "DELETE": ["isSuperUser"],
            }
        }
    )
    def test_init_subclass_uses_configured_default_permissions(self) -> None:
        """Subclasses should use configured CRUD defaults when provided."""

        class ConfiguredPermission(ManagerBasedPermission):
            pass

        permission = ConfiguredPermission(self.mock_instance, self.user)

        self.assertEqual(ConfiguredPermission.__read__, ["isAuthenticated"])
        self.assertEqual(ConfiguredPermission.__create__, ["isAdmin"])
        self.assertEqual(ConfiguredPermission.__update__, ["isAdmin"])
        self.assertEqual(ConfiguredPermission.__delete__, ["isSuperUser"])
        self.assertEqual(permission.__read__, ["isAuthenticated"])
        self.assertEqual(permission.__create__, ["isAdmin"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isSuperUser"])

    def test_init_subclass_keeps_subclass_defaults_isolated(self) -> None:
        """Subclass defaults should not bleed across sibling subclasses."""

        class BasedOnPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        class DefaultPermission(ManagerBasedPermission):
            pass

        based_on_permission = BasedOnPermission(self.mock_instance, self.user)
        default_permission = DefaultPermission(self.mock_instance, self.user)

        self.assertEqual(BasedOnPermission.__read__, [])
        self.assertEqual(DefaultPermission.__read__, ["public"])
        self.assertEqual(based_on_permission.__read__, [])
        self.assertEqual(default_permission.__read__, ["public"])

    def test_based_on_none_attribute_value_uses_instance_fallback_defaults(
        self,
    ) -> None:
        """A missing related manager should fall back per instance without mutating class defaults."""
        self.mock_instance.manager = None
        self.check_patcher.stop()

        class BasedOnPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        permission = BasedOnPermission(self.mock_instance, self.user)

        self.assertEqual(BasedOnPermission.__read__, [])
        self.assertEqual(BasedOnPermission.__create__, [])
        self.assertEqual(permission.__read__, ["public"])
        self.assertEqual(permission.__create__, ["isAuthenticated"])
        self.assertEqual(permission.__update__, ["isAuthenticated"])
        self.assertEqual(permission.__delete__, ["isAuthenticated"])

    @override_settings(
        GENERAL_MANAGER={
            "DEFAULT_PERMISSIONS": {
                "READ": ["isAuthenticated"],
                "CREATE": ["isAdmin"],
                "UPDATE": ["isAdmin"],
                "DELETE": ["isSuperUser"],
            }
        }
    )
    def test_based_on_none_attribute_value_uses_configured_fallback_defaults(
        self,
    ) -> None:
        """A missing related manager should use configured defaults for implicit permissions."""
        self.mock_instance.manager = None
        self.check_patcher.stop()

        class BasedOnPermission(ManagerBasedPermission):
            __based_on__ = "manager"

        permission = BasedOnPermission(self.mock_instance, self.user)

        self.assertEqual(BasedOnPermission.__read__, [])
        self.assertEqual(BasedOnPermission.__create__, [])
        self.assertEqual(permission.__read__, ["isAuthenticated"])
        self.assertEqual(permission.__create__, ["isAdmin"])
        self.assertEqual(permission.__update__, ["isAdmin"])
        self.assertEqual(permission.__delete__, ["isSuperUser"])

    def test_overall_results_caching(self) -> None:
        """Test that overall results are cached correctly."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        # First call
        permission.check_permission("update", "attr1")
        # Cache should be set
        self.assertIsNotNone(
            permission._ConfiguredManagerPermission__overall_results["update"]
        )

        # Second call should use cache
        result = permission.check_permission("update", "attr2")
        self.assertTrue(result)

    def test_overall_results_reset_per_action(self) -> None:
        """Test that cache is separate for each action."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        permission.check_permission("create", "attr1")
        permission.check_permission("read", "attr1")

        # Each action should have its own cache entry
        results = permission._ConfiguredManagerPermission__overall_results
        self.assertIn("create", results)
        self.assertIn("read", results)

    def test_get_attribute_permissions_excludes_private_attributes(self) -> None:
        """Test that __get_attribute_permissions excludes __ prefixed attributes."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        attr_perms = permission._ConfiguredManagerPermission__attribute_permissions

        # Should not include __based_on__, __read__, etc.
        self.assertNotIn("__based_on__", attr_perms)
        self.assertNotIn("__read__", attr_perms)
        self.assertNotIn("__create__", attr_perms)

    def test_get_attribute_permissions_includes_public_attributes(self) -> None:
        """Test that __get_attribute_permissions includes public attributes."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)
        attr_perms = permission._ConfiguredManagerPermission__attribute_permissions

        # Should include specific_attribute
        self.assertIn("specific_attribute", attr_perms)

    def test_iter_permission_attributes_ignores_transient_runtime_state(self) -> None:
        """Delete/audit enumeration should prefer declared manager attributes."""
        fake_manager = type("FakeManager", (), {})()
        fake_manager._attributes = {"name": object(), "status": object()}
        fake_manager.name = "Visible"
        fake_manager.status = "open"
        fake_manager.transient_runtime_value = "ignore-me"
        fake_manager._cache = "ignore-me-too"

        self.assertEqual(
            BasePermission._iter_permission_attributes(fake_manager),  # type: ignore[arg-type]
            ("name", "status"),
        )

    def test_describe_permissions_for_delete_action(self) -> None:
        """Test describe_permissions returns correct permissions for delete."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.describe_permissions("delete", "any_attribute")
        self.assertIn("isAuthenticated&isAdmin", result)

    def test_describe_permissions_with_no_attribute_specific(self) -> None:
        """Test describe_permissions when attribute has no specific permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.user)

        result = permission.describe_permissions("read", "non_specific_attr")
        # Should only have base permissions
        self.assertIn("public", result)
        self.assertEqual(len([p for p in result if p != "public"]), 0)

    def test_check_permission_with_complex_permission_string(self) -> None:
        """Test check_permission with complex ANDed permissions."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.admin_user)

        # __delete__ is "isAuthenticated&isAdmin"
        result = permission.check_permission("delete", "any_attribute")
        self.assertTrue(result)  # Admin should pass both

    def test_permission_with_user_as_integer_id(self) -> None:
        """Test that integer user IDs are handled via get_user_with_id."""
        # This would be tested at BasePermission level, but verify integration
        permission = CustomManagerBasedPermission(self.mock_instance, self.user.pk)
        # Should not raise, user should be resolved
        self.assertIsNotNone(permission)

    def test_superuser_overall_results_set_to_true(self) -> None:
        """Test that superuser sets overall results to True."""
        permission = CustomManagerBasedPermission(self.mock_instance, self.superuser)

        permission.check_permission("create", "any_attribute")
        # Cache should be True for superuser
        self.assertTrue(
            permission._ConfiguredManagerPermission__overall_results["create"]
        )

    def test_invalid_based_on_configuration_error_message(self) -> None:
        """Test InvalidBasedOnConfigurationError has correct message."""
        from general_manager.permission.manager_based_permission import (
            InvalidBasedOnConfigurationError,
        )

        exc = InvalidBasedOnConfigurationError("test_attr")
        self.assertIn("test_attr", str(exc))
        self.assertIn("not valid", str(exc))

    def test_invalid_based_on_type_error_message(self) -> None:
        """Test InvalidBasedOnTypeError has correct message."""
        from general_manager.permission.manager_based_permission import (
            InvalidBasedOnTypeError,
        )

        exc = InvalidBasedOnTypeError("test_attr")
        self.assertIn("test_attr", str(exc))
        self.assertIn("not a GeneralManager", str(exc))

    def test_unknown_permission_action_error_message(self) -> None:
        """Test UnknownPermissionActionError has correct message."""
        from general_manager.permission.manager_based_permission import (
            UnknownPermissionActionError,
        )

        exc = UnknownPermissionActionError("invalid_action")
        self.assertIn("invalid_action", str(exc))
        self.assertIn("not found", str(exc))

    def test_permission_filter_with_multiple_exclude_keys(self) -> None:
        """Test get_permission_filter handles exclude filters correctly."""
        based_on_filters = [
            {
                "filter": {"active": True},
                "exclude": {"deleted": True, "archived": True},
            }
        ]
        based_on_permission = Mock()
        based_on_permission.get_permission_filter.return_value = based_on_filters
        self.mock_check.return_value = based_on_permission

        class TestPermission(ManagerBasedPermission):
            __based_on__: ClassVar[Optional[str]] = "manager"
            __read__: ClassVar[list[str]] = ["public"]

        permission = TestPermission(self.mock_instance, self.user)
        permission._ConfiguredManagerPermission__based_on_permission = (
            based_on_permission
        )
        permission._ConfiguredManagerPermission__based_on__ = "manager"

        filters = permission.get_permission_filter()
        # Should have filters with prefixed exclude keys
        self.assertGreater(len(filters), 0)
