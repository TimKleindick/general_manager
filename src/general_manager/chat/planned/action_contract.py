"""Executor action structure and bounded, task-local rejection diagnostics."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, cast

from general_manager.chat.planned.contract import (
    CALCULATION_OPERATIONS,
    PLAN_SCHEMA,
    CALCULATION_BINDING_SCHEMA,
)
from general_manager.chat.planned.validation import MAX_CHILDREN_PER_ROOT


# Runtime failures are owned by the scheduler, provider or synthesizer.
EXECUTOR_BLOCK_REASONS = ("invalid_plan", "manager_unresolved", "dependency_blocked")

EXECUTOR_ACTION_FIELDS = {
    "complete": ("action", "evidence_ids"),
    "block": ("action", "reason"),
    "spawn_children": ("action", "children"),
    "calculate": ("action", "requirement_id", "operation", "operands"),
    "calculate_batch": ("action", "calculations"),
    "calculate_groups": ("action", "requests"),
    "bind_calculation": ("action", "requirement_id", "binding"),
    "bind_schema": ("action", "requirement_id", "types", "snapshot"),
    "clarify_selector": ("action", "requirement_id", "language", "selector"),
}
CALCULATION_EVIDENCE_RULE = (
    "Use this task's requirement-linked query evidence at valid structured paths, "
    'or requirement-linked framework calculation evidence at path ["value"]. '
    "Derived values are recomputed from all original sources; no arbitrary literals. "
    "Match this task's "
    "calculation requirement and operation. count takes one collection operand; "
    "difference, ratio and percentage take two numeric operands. Other operations "
    "take at least one numeric value, optionally from one sequence; a whole query row is not a numeric operand. Values must "
    "be finite numbers; division by zero is invalid. Respect the declared source, "
    "group and unit binding; query reductions include every row of one complete "
    "group. Use calculate_batch for related calculations: all are validated before "
    "any evidence is committed. Request independent read tools together when possible; "
    "the runtime executes those calls in their supplied order. "
    "A queried scalar needs no singleton sum unless a "
    "declared aggregate requirement needs that group result. For a deferred binding=null, use the "
    "allowed binding_actions and exact source/field/group binding from the inspected evidence. "
    "A binding is assigned once and cannot be changed."
    " multiply is binary numeric multiplication, without inferred units. sum_products "
    "requires an explicit conversion binding from complete current query/schema "
    "evidence; operands alternate each row's quantity then its observed factor, "
    "in original group-row order. Explicit cross_query supports only difference of two exact ordered "
    "direct complete ungrouped query sum calculation IDs. Require current full or selected "
    "detail schema definitions for all output/input paths, the same typed entity identity "
    "and gte/lt UTC interval, declared executable quantity units, and stable original "
    "query-time schema witnesses. Extra predicates, empty sums, conversions and chained "
    "cross-query predecessors are unsupported. Legacy different-query bindings remain "
    "incompatible. Every factor origin needs its observed same-object constructor "
    "identity_contract and own exposed schema. No scalar broadcasting or invented factors."
)
_MAX_DIAGNOSTIC_CHARACTERS = 1024


def executor_action_examples(
    *, bind_group_sums: bool = False
) -> list[dict[str, object]]:
    """Serialize nested bindings from their owning types, with explicit placeholders."""
    from general_manager.chat.planned.models import (
        CalculationBinding,
        ConversionBinding,
    )

    examples: list[dict[str, object]] = [
        {
            "action": "bind_calculation",
            "requirement_id": "calculation_requirement_id",
            "binding": CalculationBinding(
                source_requirement_ids=("query_requirement_id",),
                value_path=("quantity_field",),
                unit_path=("unit_field",),
                conversion=ConversionBinding(
                    factor_path=("relation_field", "factor_field"),
                    factor_identity_path=("relation_field", "identity_field"),
                    schema_requirement_ids=(
                        "source_schema_requirement_id",
                        "factor_schema_requirement_id",
                    ),
                    schema_evidence_ids=(
                        "source_schema_evidence_id",
                        "factor_schema_evidence_id",
                    ),
                ),
            ).as_mapping(),
        }
    ]
    if bind_group_sums:
        binding = CalculationBinding(
            source_requirement_ids=("query_requirement_id",),
            value_path=("items", "*", "amount"),
            group_by=(("entity_id",), ("source",), ("items", "*", "basis")),
            unit_path=("items", "*", "unit"),
            selected_groups=(
                ("entity_a", "requested_source", "requested_basis"),
                ("entity_b", "requested_source", "requested_basis"),
            ),
        )
        examples.append(
            {
                "action": "calculate_groups",
                "requests": [
                    {
                        "requirement_id": "sum_requirement_id",
                        "query_evidence_id": "query_evidence_id",
                        "binding": binding.as_mapping(),
                    }
                ],
            }
        )
    return examples


def executor_action_schema(*, bind_group_sums: bool = False) -> dict[str, Any]:
    """Publish existing action and child rules without changing their validators."""
    child = deepcopy(cast(dict[str, Any], PLAN_SCHEMA)["properties"]["tasks"]["items"])
    child["properties"]["task_id"]["description"] = (
        "Globally unique across existing tasks and this proposed child batch."
    )
    child["properties"]["depends_on"]["description"] = (
        "Distinct IDs of this child's owning root or sibling children only, "
        "including later siblings in the proposed batch or existing siblings. "
        "Never self, another subtree, or a dependency cycle."
    )
    from general_manager.chat.planned.selector_clarification import (
        SELECTOR_CLARIFICATION_SCHEMA,
    )

    selector = SELECTOR_CLARIFICATION_SCHEMA["properties"]["clarification"][
        "properties"
    ]
    properties: dict[str, dict[str, Any]] = {
        "bind_schema": {
            "requirement_id": {"type": "string", "minLength": 1},
            "types": {
                "type": "array",
                "minItems": 1,
                "uniqueItems": True,
                "items": {"type": "string", "pattern": "^[_A-Za-z][_0-9A-Za-z]*$"},
            },
            "snapshot": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        },
        "clarify_selector": {
            "requirement_id": {"type": "string", "minLength": 1},
            "language": deepcopy(selector["language"]),
            "selector": deepcopy(selector["selector"]),
        },
        "bind_calculation": {
            "requirement_id": {"type": "string", "minLength": 1},
            "binding": deepcopy(CALCULATION_BINDING_SCHEMA),
        },
        "complete": {
            "evidence_ids": {
                "type": "array",
                "minItems": 1,
                "items": {"type": "string", "minLength": 1},
                "description": (
                    "Every listed ID must identify evidence linked to a declared "
                    "requirement of this task. Select the final relevant results; earlier "
                    "unselected queries are not supplied to synthesis. Selected evidence "
                    "and its verified calculation sources must cover every requirement. "
                    "Operational feedback is not evidence."
                ),
            }
        },
        "block": {"reason": {"enum": list(EXECUTOR_BLOCK_REASONS)}},
        "spawn_children": {
            "children": {
                "type": "array",
                "maxItems": MAX_CHILDREN_PER_ROOT,
                "items": child,
                "description": (
                    "Only an existing root may create children; recursive children "
                    f"are invalid. The cumulative limit is {MAX_CHILDREN_PER_ROOT} "
                    "children per root, including existing children and this batch. "
                    "Use the parent requirement_id for a child requirement when several "
                    "parent requirements share its kind/operation; ambiguous child evidence "
                    "stays reference-only until explicitly linked by a parent read call. "
                    "An empty batch is allowed. parent_id is assigned internally; "
                    "do not supply it. Child acceptance supplies no evidence and "
                    "does not satisfy completion."
                ),
            }
        },
        "calculate": {
            "requirement_id": {
                "type": "string",
                "description": "The ID of this task's declared calculation requirement.",
            },
            "operation": {
                "enum": list(CALCULATION_OPERATIONS),
                "description": "Exactly the operation declared by that requirement.",
            },
            "operands": {
                "type": "array",
                "description": CALCULATION_EVIDENCE_RULE,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["evidence_id", "path"],
                    "properties": {
                        "evidence_id": {
                            "type": "string",
                            "minLength": 1,
                            "pattern": r"\S",
                        },
                        "path": {
                            "type": "array",
                            "items": {
                                "anyOf": [
                                    {"type": "string"},
                                    {"type": "integer", "minimum": 0},
                                ]
                            },
                        },
                    },
                },
            },
        },
    }
    properties["calculate_batch"] = {
        "calculations": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": list(EXECUTOR_ACTION_FIELDS["calculate"]),
                "properties": {
                    "action": {"const": "calculate"},
                    **deepcopy(properties["calculate"]),
                },
            },
        }
    }
    group_sum_admission = (
        "For a deferred ordinary direct sum whose binding_actions includes calculate_groups, "
        "include the exact binding in the same request. "
        "Use the requested scope and verified query selections to identify the basis, "
        "never row order or which values are numeric. For a subset, list every requested "
        "observed key in selected_groups in group_by then utc_year_by order. "
        "Unrequested groups may contain nulls. Keep measured zeros and never omit or "
        "replace a missing value within a requested group. Do not guess an unclear basis. "
        "For rates, match numerator and denominator scope. Sum distinct period amounts "
        "before dividing and count a shared denominator only once. "
        "Other deferred operations use bind_calculation first. "
        if bind_group_sums
        else "Deferred requirements must be bound before using this action. "
    )
    properties["calculate_groups"] = {
        "requests": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "description": (
                "Use calculate_groups for ordinary direct query sums of one earlier source. "
                "Select the task-owned complete nonempty query_evidence_id linked to "
                "each distinct requirement's bound source. Omit binding once it is assigned. "
                "The runtime expands the bound value_path across the selected groups; "
                "Without utc_year_by, group_by=[] means one ungrouped total. Do not enumerate query rows as operands. "
                "Select only the explicitly requested observed groups, or omit selected_groups "
                "for every observed group. All requests validate every selected row exactly "
                "once and commit atomically. Partial, empty, derived, conversion and cross-query "
                "reductions are unsupported. Ground units in source evidence. "
                + group_sum_admission
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["requirement_id", "query_evidence_id"],
                "properties": {
                    field: {"type": "string", "minLength": 1, "pattern": r"\S"}
                    for field in ("requirement_id", "query_evidence_id")
                },
            },
        }
    }
    if bind_group_sums:
        requests = properties["calculate_groups"]["requests"]
        requests["items"]["properties"]["binding"] = deepcopy(
            CALCULATION_BINDING_SCHEMA
        )
    return {
        "description": "Numeric field names and raw unit strings do not prove dimensions.",
        "oneOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "required": list(fields),
                "properties": {"action": {"const": action}, **properties[action]},
            }
            for action, fields in EXECUTOR_ACTION_FIELDS.items()
        ],
    }


def action_validation_feedback(
    code: str, path: str, expected: object, *, detail: str | None = None
) -> dict[str, object]:
    """Retain ordinary validator details verbatim, marking oversized excerpts."""
    feedback = {"code": code, "path": path, "expected": expected}
    if detail is not None:
        feedback["detail"] = detail
    for key, value in tuple(feedback.items()):
        if isinstance(value, str) and len(value) > _MAX_DIAGNOSTIC_CHARACTERS:
            feedback[key] = value[: _MAX_DIAGNOSTIC_CHARACTERS - 1] + "…"
            feedback["truncated"] = True
    return feedback
