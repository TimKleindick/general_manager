"""Field selection for resolved dependencies of read-only tasks."""

from __future__ import annotations

from collections.abc import Sequence
import json
from typing import Any

from general_manager.chat.planned.calculations import CalculationError
from general_manager.chat.planned.conversion import _identity, _source_hash
from general_manager.chat.planned.evidence import EvidenceRecord
from general_manager.chat.planned.models import PlannedTask


def complete_read(
    query: EvidenceRecord, manager: str, snapshot: str, *, allow_empty: bool = False
) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
    """Check a selection against its own query-time schema, nonempty by default."""
    try:
        args = _identity(query, "query")
        witness = json.loads(query.provenance.get("query_schema_witness", ""))
    except (CalculationError, ValueError, RecursionError):
        return None
    data = query.payload()
    if (
        query.kind != "query"
        or args.get("manager") != manager
        or not isinstance(witness, dict)
        or type(witness.get("version")) is not int
        or witness["version"] != 1
        or witness.get("stable") is not True
        or not isinstance(witness.get("before"), dict)
        or witness["before"] != witness.get("after")
        or witness["before"].get(manager) != snapshot
        or not isinstance(data, dict)
        or data.get("complete") is not True
        or data.get("has_more") is not False
        or "error" in data
        or not isinstance(rows := data.get("data"), list)
        or (not rows and not allow_empty)
        or not all(isinstance(row, dict) and row for row in rows)
        or type(data.get("total_count")) is not int
        or data["total_count"] != len(rows)
    ):
        return None
    return args, rows


def _overview_reference(
    record: EvidenceRecord, sources: Sequence[EvidenceRecord], task: PlannedTask
) -> dict[str, Any] | None:
    """Keep the upstream field meanings and provenance, not its discovery menu."""
    manager = record.provenance.get("manager")
    snapshot = record.provenance.get("snapshot")
    targets = [req.schema for req in task.requirements if req.kind == "schema"]
    if (
        not manager
        or not snapshot
        or not targets
        or any(binding is None or binding.manager == manager for binding in targets)
        or record.task_id not in task.depends_on
        or record.provenance.get("schema_view") != "overview"
    ):
        return None
    schema = record.payload()
    if (
        not isinstance(schema, dict)
        or schema.get("manager") != manager
        or schema.get("snapshot") != snapshot
        or schema.get("schema_view") != "overview"
        or schema.get("schema_complete") is not False
        or schema.get("contract_version") != 2
        or schema.get("inspection_version") != 3
        or not isinstance(fields := schema.get("output_fields"), dict)
        or "error" in schema
    ):
        return None
    try:
        args = _identity(record, "get_manager_schema")
    except CalculationError:
        return None
    if args not in ({"manager": manager}, {"manager": manager, "view": "overview"}):
        return None
    used: set[str] = set()
    for source in sources:
        if source.kind != "query" or source.provenance.get("manager") != manager:
            continue
        read = complete_read(source, manager, snapshot)
        if read is None or source.task_id != record.task_id:
            return None
        for row in read[1]:
            used.update(row)
    if not used or not used < fields.keys():
        return None
    return {
        "source_sha256": _source_hash(record),
        **{
            key: schema[key]
            for key in (
                "manager",
                "description",
                "snapshot",
                "filters",
                "filter_descriptions",
                "scalar_filter_types",
            )
            if key in schema
        },
        "output_fields": {key: value for key, value in fields.items() if key in used},
    }


def dependency_inputs(
    task: PlannedTask, sources: Sequence[EvidenceRecord]
) -> list[dict[str, object]]:
    """Project only a completed predecessor. The evidence store remains authoritative."""
    result: list[dict[str, object]] = []
    for record in sources:
        summary = (
            _overview_reference(record, sources, task)
            if record.kind == "schema"
            else None
        )
        result.append(
            {
                "evidence_id": record.evidence_id,
                "task_id": record.task_id,
                "kind": "schema_reference" if summary is not None else record.kind,
                "call_identity": record.call_identity,
                "provenance": dict(record.provenance),
                "payload": record.payload() if summary is None else summary,
            }
        )
    return result
