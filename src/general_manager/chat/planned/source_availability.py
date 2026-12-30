"""Evaluate narrowly declared source prerequisites before scheduling new reads."""

from __future__ import annotations

from collections.abc import Sequence

from general_manager.chat.planned.catalog import ManagerCatalog
from general_manager.chat.planned.evidence import EvidenceRecord, EvidenceStore
from general_manager.chat.planned.models import PlannedTask


def _single_source(task: PlannedTask) -> str | None:
    schemas = [req.schema for req in task.requirements if req.kind == "schema"]
    if not schemas or any(schema is None for schema in schemas):
        return None
    managers = {schema.manager for schema in schemas if schema is not None}
    if len(managers) != 1:
        return None
    manager = next(iter(managers))
    if not any(req.kind == "query" for req in task.requirements):
        return None
    for req in task.requirements:
        if req.kind not in {"query", "schema", "calculation"}:
            return None
        if req.query_field is not None and req.query_field.manager != manager:
            return None
        if req.binding is not None and req.binding.cross_query is not None:
            return None
    return manager


def unavailable_source(
    task: PlannedTask,
    prerequisite: PlannedTask,
    store: EvidenceStore,
    selected: Sequence[EvidenceRecord],
    catalog: ManagerCatalog,
) -> str | None:
    """Return a selected registry evidence ID only for a proven unavailable source.

    A declaration comes from the application. Neither an unverified planner
    condition nor the absence of matching data establishes unavailability.
    """
    if (
        task.parent_id is not None
        or prerequisite.parent_id is not None
        or prerequisite.depends_on
        or task.depends_on != (prerequisite.task_id,)
    ):
        return None
    manager = _single_source(task)
    if not manager:
        return None
    entry = catalog.entries.get(manager)
    rule = entry.availability if entry else None
    if rule is None:
        return None
    queries = [r for r in prerequisite.requirements if r.kind == "query"]
    if len(queries) != 1 or any(
        req.kind != "query"
        and (
            req.kind != "schema"
            or req.schema is None
            or req.schema.manager != rule.manager
        )
        for req in prerequisite.requirements
    ):
        return None
    rows = [r for r in store.for_task(prerequisite.task_id) if r.kind == "query"]
    if len(rows) != 1 or rows[0] not in selected:
        return None
    record = rows[0]
    if record not in store.for_requirement(prerequisite.task_id, queries[0]):
        return None
    args = record.manager_arguments("query")
    if (
        args is None
        or args["manager"] != rule.manager
        or set(args) - {"manager", "root", "fields", "filters", "limit"}
        or args.get("filters") != {f"{rule.key}_Exact": manager}
        or args.get("fields") not in ([rule.key, rule.flag], [rule.flag, rule.key])
    ):
        return None
    page = record.payload()
    if (
        not isinstance(page, dict)
        or page.get("complete") is not True
        or page.get("has_more") is not False
        or type(page.get("total_count")) is not int
        or page["total_count"] != 1
        or page.get("errors")
        or page.get("error")
    ):
        return None
    data = page.get("data")
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        return None
    row = data[0]
    if (
        set(row) != {rule.key, rule.flag}
        or row[rule.key] != manager
        or row[rule.flag] is not False
    ):
        return None
    return record.evidence_id
