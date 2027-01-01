"""Explicit task completion selections and their verified arithmetic ancestry."""

from collections.abc import Sequence
import json
from general_manager.chat.planned.calculations import (
    CalculationError,
    CalculationOperand,
    calculate_evidence,
)
from general_manager.chat.planned.evidence import EvidenceRecord, EvidenceStore
from general_manager.chat.planned.models import EvidenceRequirement


def selected_evidence(
    store: EvidenceStore, task_id: str, identifiers: Sequence[str]
) -> tuple[EvidenceRecord, ...]:
    """Return selected snapshots and necessary sources, never all task history."""
    selected: set[str] = set()
    pending = list(identifiers)
    while pending:
        evidence_id = pending.pop()
        if evidence_id in selected:
            continue
        record = store.get(evidence_id)
        if (
            record is None
            or record.task_id != task_id
            or not store.is_linked(task_id, evidence_id)
            or not store.schema_current(record)
        ):
            message = "selected evidence must be linked to the current task."
            raise CalculationError(message)
        if record.kind == "calculation":
            # This verifies the entire ancestry, including identity, task and links.
            calculate_evidence(
                "selection-validation",
                task_id,
                "sum",
                [CalculationOperand(evidence_id, ("value",))],
                store,
                require_linked=True,
            )
            pending.extend(item["evidence_id"] for item in record.payload()["operands"])
            binding = record.payload().get("binding", {})
            for mode in ("cross_query", "conversion"):
                if mode in binding:
                    pending.extend(binding[mode]["schema_evidence_ids"])
        selected.add(evidence_id)
    return tuple(record for record in store.records if record.evidence_id in selected)


def requirement_coverage(
    store: EvidenceStore,
    task_id: str,
    requirement: EvidenceRequirement,
    selected: Sequence[EvidenceRecord],
) -> tuple[bool, dict[str, object]]:
    """Describe the same exact coverage check using verified selected ancestry."""
    from collections import Counter
    from general_manager.chat.planned.calculation_scope import (
        has_child_group,
        selected_child_groups,
        selected_root_groups,
    )

    diagnostic: dict[str, object] = {
        "requirement_id": requirement.requirement_id,
        "kind": requirement.kind,
    }
    records = [
        record
        for record in selected
        if record in store.for_requirement(task_id, requirement)
    ]
    if not records:
        diagnostic["code"] = "missing_selected_evidence"
        if requirement.query_field is not None:
            diagnostic["query_field"] = requirement.query_field.as_mapping()
        return False, diagnostic
    if requirement.schema is not None and requirement.schema.view == "detail":
        covered = {
            name for record in records for name in record.payload().get("types", {})
        }
        missing = sorted(set(requirement.schema.types) - covered)
        diagnostic.update(code="missing_schema_types", missing_types=missing)
        return not missing, diagnostic
    binding = requirement.binding
    if binding is None or binding.value_path is None:
        return True, diagnostic
    scopes = [record.payload().get("scope") for record in records]
    if any(not isinstance(scope, dict) for scope in scopes):
        diagnostic["code"] = "missing_verified_scope"
        return False, diagnostic
    query_ids = {scope["query_evidence_id"] for scope in scopes}
    if len(query_ids) != 1:
        diagnostic["code"] = "incompatible_query_populations"
        return False, diagnostic
    source = store.get(next(iter(query_ids)))
    if source is None:
        diagnostic["code"] = "missing_query_population"
        return False, diagnostic
    rows = source.payload()["data"]
    expected = (
        set(selected_child_groups(rows, binding))
        if has_child_group(binding)
        else set(selected_root_groups(rows, binding))
    )
    if not rows and requirement.operation == "count":
        expected = {"[]"}
    observed = [
        json.dumps(group, sort_keys=True)
        for scope in scopes
        for group in scope["groups"]
    ]
    counts = Counter(observed)
    diagnostic.update(
        code="incomplete_group_coverage",
        query_evidence_id=source.evidence_id,
        missing_groups=[json.loads(key) for key in sorted(expected - set(observed))],
        duplicate_groups=[json.loads(key) for key in sorted(counts) if counts[key] > 1],
        unexpected_groups=[json.loads(key) for key in sorted(set(observed) - expected)],
    )
    return len(observed) == len(expected) and set(observed) == expected, diagnostic


def covers_requirement(
    store: EvidenceStore,
    task_id: str,
    requirement: EvidenceRequirement,
    selected: Sequence[EvidenceRecord],
) -> bool:
    """Require every declared query group, not merely one valid group result."""
    return requirement_coverage(store, task_id, requirement, selected)[0]


def empty_source_aggregate(
    store: EvidenceStore,
    task_id: str,
    requirements: Sequence[EvidenceRequirement],
    selected: Sequence[EvidenceRecord],
) -> str | None:
    """Identify a scalar reduction that has no operands in a proven empty read."""
    query = [req for req in requirements if req.kind == "query"]
    calculations = [req for req in requirements if req.kind == "calculation"]
    if (
        len(query) != 1
        or len(calculations) != 1
        or any(
            req.kind not in {"schema", "query", "calculation"} for req in requirements
        )
    ):
        return None
    aggregate = calculations[0]
    if aggregate.operation not in {"sum", "average", "minimum", "maximum"}:
        return None
    binding = aggregate.binding
    if binding is not None and (
        binding.value_path is None
        or binding.source_requirement_ids != (query[0].requirement_id,)
        or binding.cross_query is not None
        or binding.conversion is not None
        or binding.selected_groups
    ):
        return None
    queries = [item for item in selected if item.kind == "query"]
    if len(queries) != 1 or queries[0] not in store.for_requirement(task_id, query[0]):
        return None
    record = queries[0]
    payload = record.payload()
    if (
        not isinstance(payload, dict)
        or payload.get("data") != []
        or payload.get("complete") is not True
        or payload.get("has_more") is not False
        or type(payload.get("total_count")) is not int
        or payload["total_count"] != 0
    ):
        return None

    call = json.loads(record.call_identity)
    if (
        not isinstance(call.get("args", {}).get("filters"), dict)
        or not call["args"]["filters"]
    ):
        return None
    return aggregate.requirement_id


def _available_group_receipts(
    store: EvidenceStore,
    task_id: str,
    requirement: EvidenceRequirement,
    selected: Sequence[EvidenceRecord],
    detail: dict[str, object],
) -> list[str]:
    """Suggest existing receipts only when they prove the exact missing coverage."""
    groups = detail.get("missing_groups")
    if (
        detail.get("code") != "incomplete_group_coverage"
        or detail.get("duplicate_groups")
        or detail.get("unexpected_groups")
        or not isinstance(groups, list)
        or not 1 <= len(groups) <= 8
    ):
        return []
    missing = {json.dumps(group, sort_keys=True) for group in groups}
    chosen = {record.evidence_id for record in selected}
    by_group: dict[str, list[str]] = {}
    for record in store.for_requirement(task_id, requirement):
        if record.evidence_id in chosen or record.kind != "calculation":
            continue
        scope = record.payload().get("scope")
        if (
            not isinstance(scope, dict)
            or scope.get("query_evidence_id") != detail.get("query_evidence_id")
            or not isinstance(scope.get("groups"), list)
            or len(scope["groups"]) != 1
        ):
            continue
        key = json.dumps(scope["groups"][0], sort_keys=True)
        if key in missing:
            by_group.setdefault(key, []).append(record.evidence_id)
    if set(by_group) != missing or any(len(ids) != 1 for ids in by_group.values()):
        return []
    identifiers = [by_group[key][0] for key in sorted(missing)]
    try:
        combined = selected_evidence(store, task_id, [*chosen, *identifiers])
        if covers_requirement(store, task_id, requirement, combined):
            return identifiers
    except CalculationError:
        pass
    return []


def completion_requirement_diagnostics(
    store: EvidenceStore,
    task_id: str,
    requirements: Sequence[EvidenceRequirement],
    selected: Sequence[EvidenceRecord],
) -> str:
    """Name unmet requirements without interpreting business text or relations."""
    results = []
    for requirement in requirements:
        covered, detail = requirement_coverage(store, task_id, requirement, selected)
        if covered:
            continue
        receipts = _available_group_receipts(
            store, task_id, requirement, selected, detail
        )
        if receipts:
            detail["available_evidence_ids"] = receipts
        results.append(detail)
    return json.dumps({"requirements": results})
