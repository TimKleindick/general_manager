"""Calculation parameters bind a result without expanding the selected population."""

from datetime import date, datetime, timedelta, tzinfo
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import patch

import pytest
from django.db.models import CharField

from general_manager.api.graphql import GraphQL
from general_manager.api.property import graph_ql_property
from general_manager.bucket.calculation_bucket import CalculationBucket
from general_manager.cache.run_context import ensure_calculation_run_context
from general_manager.interface import CalculationInterface, DatabaseInterface
from general_manager.interface.base_interface import MissingInputArgumentsError
from general_manager.manager import CalculationParameter, GeneralManager, Input
from general_manager.manager.input import InvalidCalculationParameterError
from general_manager.permission import OverrideManagerPermission
from general_manager.utils.testing import GeneralManagerTransactionTestCase


class TestCalculationParameters(GeneralManagerTransactionTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        class ParameterPlant(GeneralManager):
            class Interface(DatabaseInterface):
                name = CharField(max_length=100)

        class ParameterSeries(GeneralManager):
            class Interface(CalculationInterface):
                plant = Input(
                    ParameterPlant, possible_values=lambda: ParameterPlant.all()
                )
                edition = Input(int, possible_values=(2026, 2027))
                start_month = CalculationParameter(date)
                end_month = CalculationParameter(date)
                factor = CalculationParameter(int, default=1)
                label = CalculationParameter(str, default="")

            class Permission(OverrideManagerPermission):
                __read__: ClassVar[list[str]] = ["public"]

            @graph_ql_property
            def values(self) -> list[int]:
                first = self.start_month.month if self.start_month else 1
                last = self.end_month.month if self.end_month else 6
                return [self.factor * i for i in range(first, last + 1)]

            @graph_ql_property
            def totals(self) -> int:
                return sum(self.values)

        class RequiredWindow(GeneralManager):
            class Interface(CalculationInterface):
                edition = Input(int, possible_values=(2026,))
                start_month = CalculationParameter(date, required=True)

        cls.Plant = ParameterPlant
        cls.Series = ParameterSeries
        cls.Required = RequiredWindow
        cls.general_manager_classes = [ParameterPlant, ParameterSeries, RequiredWindow]
        super().setUpClass()

    def test_python_parameters_bind_without_changing_population(self) -> None:
        plant = self.Plant.Factory.create(name="Plant one")
        default = self.Series(plant=plant, edition=2026)
        assert default.totals == 21
        base = CalculationBucket(self.Series).filter(edition=2026)
        window = base.with_parameters(
            start_month=date(2026, 3, 1), end_month=date(2026, 4, 1)
        )
        assert window.count() == base.count() == 1
        assert window[0].values == [3, 4]
        assert window[0].totals == 7
        assert window.all()[0].totals == 7
        assert window.filter(edition=2026)[0].totals == 7
        assert window.with_parameters(factor=3)[0].totals == 21
        assert base[0].totals == 21
        with pytest.raises(ValueError, match="start_month"):
            base.filter(start_month=date(2026, 3, 1))

    def test_required_parameter_is_never_an_empty_list(self) -> None:
        with pytest.raises(MissingInputArgumentsError, match="start_month"):
            CalculationBucket(self.Required).count()
        assert CalculationBucket(self.Required).with_parameters(
            start_month=date(2026, 1, 1)
        )[0].start_month == date(2026, 1, 1)

    def test_deriving_explicitly_empty_bucket_does_not_enumerate_inputs(self) -> None:
        class ManualWindow(GeneralManager):
            class Interface(CalculationInterface):
                edition = Input(int)
                start_month = CalculationParameter(date, required=True)

        empty = CalculationBucket(ManualWindow).none()
        assert empty.with_parameters(start_month=date(2026, 1, 1)).count() == 0
        assert empty.filter(edition=2026).count() == 0

    def test_rebinding_reevaluates_a_cached_empty_property_filter(self) -> None:
        self.Plant.Factory.create(name="Plant one")
        series = CalculationBucket(self.Series).filter(edition=2026, totals=3)
        assert series.count() == 0
        assert series.with_parameters(end_month=date(2026, 2, 1)).count() == 1

    def test_index_and_projection_do_not_confuse_equal_raw_parameters(self) -> None:
        self.Plant.Factory.create(name="Plant one")
        base = CalculationBucket(self.Series).filter(edition=2026)
        integer = base.with_parameters(label=1)
        decimal = base.with_parameters(label=1.0)
        assert integer != decimal
        with ensure_calculation_run_context():
            integer_index = integer.index_by("edition")
            assert integer_index[2026].label == "1"
            assert decimal.index_by("edition")[2026].label == "1.0"
            assert base.with_parameters(label=1).index_by("edition") is integer_index
            assert integer.values_list("label", flat=True) == ("1",)
            assert decimal.values_list("label", flat=True) == ("1.0",)

    def test_root_and_reverse_relation_with_two_independent_windows(self) -> None:
        plant = self.Plant.Factory.create(name="Plant one")
        self.Plant.Factory.create(name="Other plant")
        result = GraphQL.get_schema().execute(
            """
            query {
              parameterPlantList(filter: {name: "Plant one"}) {
                items {
                  a: parameterSeriesList(filter: {edition: 2026}, parameters: {startMonth: "2026-03-01", endMonth: "2026-04-01"}) {
                    pageInfo { totalCount }
                    items { values totals }
                  }
                  b: parameterSeriesList(filter: {edition: 2026}, parameters: {endMonth: "2026-02-01"}) {
                    items { values totals }
                  }
                  c: parameterSeriesList(filter: {edition: 2026}) { items { totals } }
                }
              }
              parameterSeriesList(filter: {edition: 2026}, parameters: {endMonth: "2026-01-01"}) {
                pageInfo { totalCount }
                items { totals }
              }
            }
            """,
            context_value=SimpleNamespace(user=1),
        )
        assert not result.errors, result.errors
        assert result.data == {
            "parameterPlantList": {
                "items": [
                    {
                        "a": {
                            "pageInfo": {"totalCount": 1},
                            "items": [{"values": [3, 4], "totals": 7}],
                        },
                        "b": {"items": [{"values": [1, 2], "totals": 3}]},
                        "c": {"items": [{"totals": 21}]},
                    }
                ]
            },
            "parameterSeriesList": {
                "pageInfo": {"totalCount": 2},
                "items": [{"totals": 1}, {"totals": 1}],
            },
        }
        assert plant.name == "Plant one"

    def test_graphql_parameter_is_not_a_filter_and_detail_stays_flat(self) -> None:
        plant = self.Plant.Factory.create(name="Plant one")
        schema = GraphQL.get_schema()
        context = SimpleNamespace(user=1)
        result = schema.execute(
            """
            query($plant: ID!) {
              parameterSeries(plantId: $plant, edition: 2026, endMonth: "2026-03-01") {
                totals
              }
            }
            """,
            variable_values={"plant": str(plant.id)},
            context_value=context,
        )
        assert not result.errors
        assert result.data == {"parameterSeries": {"totals": 6}}
        former_filter = schema.execute(
            '{ parameterSeriesList(filter: {startMonth: "2026-02-01"}) { items { totals } } }',
            context_value=context,
        )
        assert former_filter.errors
        assert "startMonth" in former_filter.errors[0].message
        with pytest.raises(ValueError, match="typo"):
            CalculationBucket(self.Series).with_parameters(typo=1)

    def test_parameters_do_not_restore_denied_series(self) -> None:
        self.Plant.Factory.create(name="Plant one")
        with patch.object(self.Series.Permission, "__read__", ["isAuthenticated"]):
            result = GraphQL.get_schema().execute(
                """
                query {
                  parameterSeriesList(parameters: {endMonth: "2026-03-01"}) {
                    pageInfo { totalCount }
                    items { totals }
                  }
                }
                """,
                context_value=SimpleNamespace(user=None),
            )
        assert not result.errors
        assert result.data == {
            "parameterSeriesList": {"pageInfo": {"totalCount": 0}, "items": []}
        }

    def test_invalid_parameter_declarations_fail_at_definition(self) -> None:
        with pytest.raises(InvalidCalculationParameterError, match="expected a scalar"):
            CalculationParameter(self.Plant)
        with pytest.raises(
            InvalidCalculationParameterError, match="cannot have defaults"
        ):
            CalculationParameter(int, required=True, default=2026)
        with pytest.raises(
            InvalidCalculationParameterError,
            match=r"edition.*cannot depend on a parameter",
        ):

            class InvalidSeries(GeneralManager):
                class Interface(CalculationInterface):
                    start_month = CalculationParameter(date)
                    edition = Input(int, depends_on=["start_month"])

    def test_empty_binding_preserves_parameters_and_filters(self) -> None:
        self.Plant.Factory.create(name="Plant one")
        bound = (
            CalculationBucket(self.Series)
            .filter(edition=2027)
            .with_parameters(factor=2)
        )
        copied = bound.with_parameters()
        assert copied is not bound
        assert copied == bound
        assert copied[0].edition == 2027
        assert copied[0].totals == 42
        assert copied.with_parameters(factor=3)[0].totals == 63
        assert bound[0].totals == 42

    def test_unencodable_raw_values_do_not_share_same_run_indexes(self) -> None:
        class CustomUtc(tzinfo):
            def utcoffset(self, dt: datetime | None) -> timedelta:
                return timedelta(0)

        self.Plant.Factory.create(name="Plant one")
        base = CalculationBucket(self.Series).filter(edition=2026)
        for value in (
            b"source",
            float("nan"),
            datetime(2026, 1, 1, tzinfo=CustomUtc()),
        ):
            with self.subTest(value=value), ensure_calculation_run_context():
                first = base.with_parameters(label=value)
                second = base.with_parameters(label=value)
                assert first == first
                first_index = first.index_by("edition")
                second_index = second.index_by("edition")
                assert first_index is not second_index
                assert first_index[2026].label == second_index[2026].label == str(value)

    def test_graphql_parameters_reject_materialized_series(self) -> None:
        plant = self.Plant.Factory.create(name="Plant one")
        bound = CalculationBucket(self.Series).filter(edition=2026)
        snapshot = bound.with_instances([self.Series(plant=plant, edition=2026)])
        schema = GraphQL.get_schema()
        with patch.object(self.Series, "all", return_value=snapshot):
            result = schema.execute(
                "{ parameterSeriesList(parameters: {factor: 2}) { items { totals } } }",
                context_value=SimpleNamespace(user=1),
            )
        assert result.errors
        assert (
            result.errors[0].message
            == "Parameters require a lazy calculation relation."
        )
