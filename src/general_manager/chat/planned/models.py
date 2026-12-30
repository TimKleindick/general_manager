"""Immutable domain types for validated planned-chat task graphs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

from general_manager.chat.planned.contract import (
    CALCULATION_OPERATIONS as CALCULATION_OPERATIONS,
    REQUIREMENT_KINDS as REQUIREMENT_KINDS,
    ROUTING_FEATURE_VALUES as ROUTING_FEATURE_VALUES,
    PlanIntent as PlanIntent,
    RequirementKind as RequirementKind,
    RoutingFeature as RoutingFeature,
)


TaskStatus: TypeAlias = Literal[
    "pending",
    "running",
    "awaiting_clarification",
    "not_applicable",
    "resolved",
    "blocked",
    "budget_exhausted",
]

TerminalReason: TypeAlias = Literal[
    "invalid_plan",
    "manager_unresolved",
    "dependency_blocked",
    "budget_exhausted",
    "deadline_exceeded",
    "provider_failed",
    "synthesis_failed",
]


@dataclass(frozen=True)
class ConversionBinding:
    """Observed rowwise factor and exact task-linked schema witnesses."""

    factor_path: tuple[str, ...]
    factor_identity_path: tuple[str, ...]
    schema_requirement_ids: tuple[str, ...]
    schema_evidence_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        values = (
            self.factor_path,
            self.factor_identity_path,
            self.schema_requirement_ids,
            self.schema_evidence_ids,
        )
        if (
            any(
                not isinstance(items, tuple)
                or not items
                or any(not isinstance(item, str) or not item.strip() for item in items)
                for items in values
            )
            or len(self.schema_requirement_ids) != len(self.schema_evidence_ids)
            or len(set(self.schema_requirement_ids)) != len(self.schema_requirement_ids)
            or len(set(self.schema_evidence_ids)) != len(self.schema_evidence_ids)
            or len(self.schema_evidence_ids) > 6
        ):
            message = "invalid conversion source/path/schema binding"
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        return {
            "factor_path": list(self.factor_path),
            "factor_identity_path": list(self.factor_identity_path),
            "schema_requirement_ids": list(self.schema_requirement_ids),
            "schema_evidence_ids": list(self.schema_evidence_ids),
        }

    @classmethod
    def from_mapping(cls, value: object) -> ConversionBinding:
        from collections.abc import Mapping

        keys = {
            "factor_path",
            "factor_identity_path",
            "schema_requirement_ids",
            "schema_evidence_ids",
        }
        if (
            not isinstance(value, Mapping)
            or set(value) != keys
            or any(not isinstance(value[key], list) for key in keys)
        ):
            message = "invalid conversion binding shape"
            raise ValueError(message)
        return cls(
            tuple(value["factor_path"]),
            tuple(value["factor_identity_path"]),
            tuple(value["schema_requirement_ids"]),
            tuple(value["schema_evidence_ids"]),
        )


@dataclass(frozen=True)
class CrossQuerySourceBinding:
    """Exact predecessor and observed executable entity/period selectors."""

    source_requirement_id: str
    calculation_evidence_id: str
    entity_path: tuple[str, ...]
    period_path: tuple[str, ...]
    entity_filter_path: tuple[str, ...]
    period_start_filter_path: tuple[str, ...]
    period_end_filter_path: tuple[str, ...]

    def __post_init__(self) -> None:
        if any(
            not isinstance(item, str) or not item.strip()
            for item in (self.source_requirement_id, self.calculation_evidence_id)
        ) or any(
            not isinstance(path, tuple)
            or not path
            or any(not isinstance(part, str) or not part.strip() for part in path)
            for path in (
                self.entity_path,
                self.period_path,
                self.entity_filter_path,
                self.period_start_filter_path,
                self.period_end_filter_path,
            )
        ):
            message = "invalid cross-query source selectors"
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        return {
            "source_requirement_id": self.source_requirement_id,
            "calculation_evidence_id": self.calculation_evidence_id,
            **{
                key: list(getattr(self, key))
                for key in (
                    "entity_path",
                    "period_path",
                    "entity_filter_path",
                    "period_start_filter_path",
                    "period_end_filter_path",
                )
            },
        }

    @classmethod
    def from_mapping(cls, value: object) -> CrossQuerySourceBinding:
        from collections.abc import Mapping

        paths = (
            "entity_path",
            "period_path",
            "entity_filter_path",
            "period_start_filter_path",
            "period_end_filter_path",
        )
        if (
            not isinstance(value, Mapping)
            or set(value)
            != {"source_requirement_id", "calculation_evidence_id", *paths}
            or any(not isinstance(value[key], list) for key in paths)
        ):
            message = "invalid cross-query source shape"
            raise ValueError(message)
        return cls(
            value["source_requirement_id"],
            value["calculation_evidence_id"],
            *(tuple(value[key]) for key in paths),
        )


@dataclass(frozen=True)
class CrossQueryBinding:
    """Two ordered direct sums with exact current task-owned schema witnesses."""

    sources: tuple[CrossQuerySourceBinding, CrossQuerySourceBinding]
    schema_requirement_ids: tuple[str, ...]
    schema_evidence_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.sources, tuple)
            or len(self.sources) != 2
            or any(
                not isinstance(item, CrossQuerySourceBinding) for item in self.sources
            )
            or len({item.source_requirement_id for item in self.sources}) != 2
            or len({item.calculation_evidence_id for item in self.sources}) != 2
            or any(
                not isinstance(items, tuple)
                or not items
                or len(items) > 6
                or any(not isinstance(item, str) or not item.strip() for item in items)
                or len(set(items)) != len(items)
                for items in (self.schema_requirement_ids, self.schema_evidence_ids)
            )
            or len(self.schema_requirement_ids) != len(self.schema_evidence_ids)
        ):
            message = "invalid cross-query source/schema binding"
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        return {
            "sources": [source.as_mapping() for source in self.sources],
            "schema_requirement_ids": list(self.schema_requirement_ids),
            "schema_evidence_ids": list(self.schema_evidence_ids),
        }

    @classmethod
    def from_mapping(cls, value: object) -> CrossQueryBinding:
        from collections.abc import Mapping

        keys = {"sources", "schema_requirement_ids", "schema_evidence_ids"}
        if (
            not isinstance(value, Mapping)
            or set(value) != keys
            or any(not isinstance(value[key], list) for key in keys)
            or len(value["sources"]) != 2
        ):
            message = "invalid cross-query binding shape"
            raise ValueError(message)
        return cls(
            (
                CrossQuerySourceBinding.from_mapping(value["sources"][0]),
                CrossQuerySourceBinding.from_mapping(value["sources"][1]),
            ),
            tuple(value["schema_requirement_ids"]),
            tuple(value["schema_evidence_ids"]),
        )


@dataclass(frozen=True)
class CalculationBinding:
    """A declared source/field/group contract, never an asserted business label."""

    source_requirement_ids: tuple[str, ...]
    value_path: tuple[str, ...] | None
    group_by: tuple[tuple[str, ...], ...] = ()
    unit_path: tuple[str, ...] | None = None
    utc_year_by: tuple[tuple[str, ...], ...] = ()
    conversion: ConversionBinding | None = None
    cross_query: CrossQueryBinding | None = None
    selected_groups: tuple[tuple[str | int, ...], ...] = ()
    combine_groups: bool = False
    rollup_prefix: int | None = None

    def __post_init__(self) -> None:
        paths = (
            *self.group_by,
            *self.utc_year_by,
            *((self.value_path,) if self.value_path is not None else ()),
            *((self.unit_path,) if self.unit_path is not None else ()),
        )
        if (
            (
                self.cross_query is not None
                and (
                    not isinstance(self.cross_query, CrossQueryBinding)
                    or self.conversion is not None
                    or self.value_path is not None
                    or self.source_requirement_ids
                    != tuple(
                        source.source_requirement_id
                        for source in self.cross_query.sources
                    )
                )
            )
            or (
                self.conversion is not None
                and (
                    not isinstance(self.conversion, ConversionBinding)
                    or not self.value_path
                    or self.unit_path is None
                )
            )
            or not isinstance(self.source_requirement_ids, tuple)
            or not self.source_requirement_ids
            or any(
                not isinstance(item, str) or not item.strip()
                for item in self.source_requirement_ids
            )
            or len(set(self.source_requirement_ids)) != len(self.source_requirement_ids)
            or not isinstance(self.group_by, tuple)
            or not isinstance(self.utc_year_by, tuple)
            or any(
                not isinstance(path, tuple)
                or any(not isinstance(part, str) or not part.strip() for part in path)
                for path in paths
            )
            or any(not path for path in (*self.group_by, *self.utc_year_by))
            or self.unit_path == ()
            or (
                self.value_path is None
                and (self.group_by or self.utc_year_by or self.unit_path is not None)
            )
        ):
            message = "invalid calculation source/field/group binding."
            raise ValueError(message)
        if type(self.combine_groups) is not bool or (
            self.combine_groups and not self.selected_groups
        ):
            message = "combined groups require an explicit child group selection."
            raise ValueError(message)
        if self.rollup_prefix is not None and (
            self.combine_groups
            or not self.selected_groups
            or type(self.rollup_prefix) is not int
            or not 1 <= self.rollup_prefix < len(self.group_by) + len(self.utc_year_by)
        ):
            message = "rollup requires explicit groups and a valid grouping prefix."
            raise ValueError(message)
        if not isinstance(self.selected_groups, tuple) or (
            self.selected_groups
            and (
                self.conversion is not None
                or self.cross_query is not None
                or not self.value_path
                or not (self.group_by or self.utc_year_by)
                or (
                    any("*" in path for path in (*self.group_by, *self.utc_year_by))
                    and "*" not in self.value_path
                )
                or (
                    not any("*" in path for path in (*self.group_by, *self.utc_year_by))
                    and (
                        self.rollup_prefix is not None
                        or (
                            self.combine_groups
                            and (
                                not self.group_by
                                or "*" in self.value_path
                                or not self.unit_path
                                or "*" in self.unit_path
                                or any("*" in path for path in self.utc_year_by)
                            )
                        )
                    )
                )
                or len(self.selected_groups) > 48
                or any(
                    not isinstance(key, tuple)
                    or len(key) != len(self.group_by) + len(self.utc_year_by)
                    or any(
                        type(value) not in (str, int)
                        or (isinstance(value, str) and not value.strip())
                        for value in key
                    )
                    for key in self.selected_groups
                )
                or len(set(self.selected_groups)) != len(self.selected_groups)
            )
        ):
            message = "invalid explicit group selection."
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        return {
            **({"combine_groups": True} if self.combine_groups else {}),
            **(
                {"rollup_prefix": self.rollup_prefix}
                if self.rollup_prefix is not None
                else {}
            ),
            **(
                {"selected_groups": [list(group) for group in self.selected_groups]}
                if self.selected_groups
                else {}
            ),
            **(
                {"cross_query": self.cross_query.as_mapping()}
                if self.cross_query is not None
                else {}
            ),
            **(
                {"conversion": self.conversion.as_mapping()}
                if self.conversion is not None
                else {}
            ),
            **(
                {"utc_year_by": [list(path) for path in self.utc_year_by]}
                if self.utc_year_by
                else {}
            ),
            "source_requirement_ids": list(self.source_requirement_ids),
            "value_path": None if self.value_path is None else list(self.value_path),
            "group_by": [list(path) for path in self.group_by],
            "unit_path": None if self.unit_path is None else list(self.unit_path),
        }

    @classmethod
    def from_mapping(cls, value: object) -> "CalculationBinding":
        from collections.abc import Mapping

        conversion = None
        cross_query = None
        selected_groups: tuple[tuple[str | int, ...], ...] = ()
        combine_groups = False
        rollup_prefix = None
        if isinstance(value, Mapping) and "rollup_prefix" in value:
            rollup_prefix = value["rollup_prefix"]
            if type(rollup_prefix) is not int:
                message = "rollup_prefix must be an integer."
                raise ValueError(message)
            value = {key: item for key, item in value.items() if key != "rollup_prefix"}
        if isinstance(value, Mapping) and "combine_groups" in value:
            combine_groups = value["combine_groups"]
            value = {
                key: item for key, item in value.items() if key != "combine_groups"
            }
        if isinstance(value, Mapping) and "selected_groups" in value:
            groups = value["selected_groups"]
            if (
                not isinstance(groups, list)
                or not groups
                or any(not isinstance(group, list) for group in groups)
            ):
                message = "invalid explicit group selection."
                raise ValueError(message)
            selected_groups = tuple(tuple(group) for group in groups)
            value = {
                key: item for key, item in value.items() if key != "selected_groups"
            }
        if isinstance(value, Mapping) and "cross_query" in value:
            cross_query = CrossQueryBinding.from_mapping(value["cross_query"])
            value = {key: item for key, item in value.items() if key != "cross_query"}
        if isinstance(value, Mapping) and "conversion" in value:
            conversion = ConversionBinding.from_mapping(value["conversion"])
            value = {key: item for key, item in value.items() if key != "conversion"}
        if (
            not isinstance(value, Mapping)
            or set(value)
            not in (
                {"source_requirement_ids", "value_path", "group_by", "unit_path"},
                {
                    "source_requirement_ids",
                    "value_path",
                    "group_by",
                    "unit_path",
                    "utc_year_by",
                },
            )
            or not isinstance(value.get("utc_year_by", []), list)
            or any(not isinstance(path, list) for path in value.get("utc_year_by", []))
            or not isinstance(value["source_requirement_ids"], list)
            or not isinstance(value["group_by"], list)
            or any(not isinstance(path, list) for path in value["group_by"])
            or any(
                value[key] is not None and not isinstance(value[key], list)
                for key in ("value_path", "unit_path")
            )
        ):
            message = "invalid calculation binding shape."
            raise ValueError(message)
        return cls(
            tuple(value["source_requirement_ids"]),
            None if value["value_path"] is None else tuple(value["value_path"]),
            tuple(tuple(path) for path in value["group_by"]),
            None if value["unit_path"] is None else tuple(value["unit_path"]),
            tuple(tuple(path) for path in value.get("utc_year_by", [])),
            conversion,
            cross_query,
            selected_groups,
            combine_groups,
            rollup_prefix,
        )


@dataclass(frozen=True)
class SchemaBinding:
    """Exact manager/view/type/snapshot scope, independent of prose descriptions."""

    manager: str
    view: str
    types: tuple[str, ...]
    snapshot: str

    def __post_init__(self) -> None:
        from general_manager.chat.schema_inspection import (
            SCHEMA_VIEWS,
            SNAPSHOT_PATTERN,
            TYPE_NAME_PATTERN,
        )

        if (
            not isinstance(self.manager, str)
            or not self.manager.strip()
            or not isinstance(self.view, str)
            or self.view not in SCHEMA_VIEWS
            or not isinstance(self.types, tuple)
            or any(
                not isinstance(name, str) or not TYPE_NAME_PATTERN.fullmatch(name)
                for name in self.types
            )
            or len(set(self.types)) != len(self.types)
            or (self.view != "detail" and bool(self.types))
            or (self.view == "detail" and not self.types and self.snapshot != "current")
            or not isinstance(self.snapshot, str)
            or (
                self.snapshot != "current"
                and not SNAPSHOT_PATTERN.fullmatch(self.snapshot)
            )
        ):
            message = "invalid schema manager/view/type/snapshot binding."
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        return {
            "manager": self.manager,
            "view": self.view,
            "types": list(self.types),
            "snapshot": self.snapshot,
        }

    @classmethod
    def from_mapping(cls, value: object) -> "SchemaBinding":
        from collections.abc import Mapping

        if (
            not isinstance(value, Mapping)
            or set(value) != {"manager", "view", "types", "snapshot"}
            or not isinstance(value["types"], list)
        ):
            message = "invalid schema binding shape."
            raise ValueError(message)
        return cls(
            value["manager"], value["view"], tuple(value["types"]), value["snapshot"]
        )


@dataclass(frozen=True)
class QueryFieldBinding:
    """One scalar on the root or a named to-one relation. Ordering is root-only."""

    manager: str
    field: str
    direction: Literal["ASC", "DESC"] | None = None
    relation: str | None = None

    def __post_init__(self) -> None:
        from general_manager.chat.schema_inspection import TYPE_NAME_PATTERN

        if (
            any(
                not isinstance(name, str) or not TYPE_NAME_PATTERN.fullmatch(name)
                for name in (
                    (self.manager, self.field)
                    if self.relation is None
                    else (self.manager, self.relation, self.field)
                )
            )
            or self.direction not in ("ASC", "DESC", None)
            or (self.direction is not None and self.relation is not None)
        ):
            message = "invalid query manager/field/ordering binding."
            raise ValueError(message)

    def as_mapping(self) -> dict[str, object]:
        result: dict[str, object] = {"manager": self.manager, "field": self.field}
        if self.relation is not None:
            result["relation"] = self.relation
        if self.direction is not None:
            result["direction"] = self.direction
        return result

    @classmethod
    def from_mapping(cls, value: object) -> QueryFieldBinding:
        from collections.abc import Mapping

        if (
            not isinstance(value, Mapping)
            or set(value)
            not in (
                {"manager", "field"},
                {"manager", "field", "direction"},
                {"manager", "relation", "field"},
            )
            or ("relation" in value and not isinstance(value["relation"], str))
            or ("direction" in value and value["direction"] not in ("ASC", "DESC"))
        ):
            message = "invalid query field binding shape."
            raise ValueError(message)
        return cls(
            value["manager"],
            value["field"],
            value.get("direction"),
            value.get("relation"),
        )


@dataclass(frozen=True)
class EvidenceRequirement:
    """One explicit piece of evidence needed to resolve a planned task."""

    requirement_id: str
    kind: RequirementKind
    description: str
    operation: str | None
    binding: CalculationBinding | None = None
    binding_required: bool = False
    schema: SchemaBinding | None = None
    query_field: QueryFieldBinding | None = None


@dataclass(frozen=True)
class PlannedTask:
    """A validated root or bounded dynamic child task."""

    task_id: str
    objective: str
    depends_on: tuple[str, ...]
    requirements: tuple[EvidenceRequirement, ...]
    completion_criteria: tuple[str, ...]
    routing_features: tuple[RoutingFeature, ...]
    parent_id: str | None = None


@dataclass(frozen=True)
class ValidatedPlan:
    """An immutable plan accepted by the planned-chat validator."""

    intent: PlanIntent
    tasks: tuple[PlannedTask, ...]
    clarification_language: str | None = None
    clarification_topic: str | None = None
