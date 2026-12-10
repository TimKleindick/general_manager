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
    "take at least one numeric value, optionally from one sequence. Values must "
    "be finite numbers; division by zero is invalid. Respect the declared source, "
    "group and unit binding; query reductions include every row of one complete "
    "group. Use calculate_batch for related calculations: all are validated before "
    "any evidence is committed. For already bound ordinary direct query sum requirements, "
    "use calculate_groups with explicit requests naming requirement_id and query_evidence_id "
    "to calculate each group in the binding scope without enumerating operand paths. Each request "
    "selects one linked query for its declared source; all groups and requests are "
    "validated before any evidence is committed. This action does not select queries, "
    "assign bindings or infer units. Request independent read tools together when possible; "
    "the runtime executes those calls in their supplied order. "
    "A queried scalar needs no singleton sum unless a "
    "declared aggregate requirement needs that group result. For a deferred binding=null, "
    "inspect schema/query evidence, then use bind_calculation with the exact source/field/group "
    "binding before calculation. A binding is assigned once and cannot be changed."
    " multiply is binary numeric multiplication, without inferred units. sum_products "
    "requires an explicit conversion binding from complete current query/schema "
    "evidence; operands alternate each row's quantity then its observed factor, "
    "in original group-row order. Numeric field names and raw unit strings do not "
    "prove dimensions. Explicit cross_query supports only difference of two exact ordered "
    "direct complete ungrouped query sum calculation IDs. Require current full or selected "
    "detail schema definitions for all output/input paths, the same typed entity identity "
    "and gte/lt UTC interval, declared executable quantity units, and stable original "
    "query-time schema witnesses. Extra predicates, empty sums, conversions and chained "
    "cross-query predecessors are unsupported. Legacy different-query bindings remain "
    "incompatible. Numeric field names and raw unit strings do not "
    "prove dimensions. Every factor origin needs its observed same-object constructor "
    "identity_contract and own exposed schema. No scalar broadcasting or invented factors."
)
_MAX_DIAGNOSTIC_CHARACTERS = 1024


def executor_action_examples() -> list[dict[str, object]]:
    """Serialize nested bindings from their owning types, with explicit placeholders."""
    from general_manager.chat.planned.models import (
        CalculationBinding,
        ConversionBinding,
    )

    return [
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
    properties["calculate_groups"] = {
        "requests": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "description": (
                "Distinct already bound ordinary direct query sum requirements. "
                "Explicitly select task-owned query evidence linked to each sole earlier "
                "query source. Every bound group uses all its rows exactly once. "
                "Without an explicit binding selection, use every observed group. "
                "All requests commit atomically. Empty, partial, deferred, derived, "
                "conversion and cross-query reductions are unsupported."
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
        requests["description"] = (
            "For a deferred ordinary direct sum, include binding with the exact source "
            "paths and an explicit linked complete query_evidence_id. The runtime binds "
            "and computes the group sums atomically. Omit binding for already bound sums."
        )
        requests["items"]["properties"]["binding"] = deepcopy(
            CALCULATION_BINDING_SCHEMA
        )
    return {
        "oneOf": [
            {
                "type": "object",
                "additionalProperties": False,
                "required": list(fields),
                "properties": {"action": {"const": action}, **properties[action]},
            }
            for action, fields in EXECUTOR_ACTION_FIELDS.items()
        ]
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
