"""Display small, fully reported sums without inferring missing operands or totals."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal, localcontext
import re

from general_manager.chat.planned.catalog import ManagerCatalog, ReportedSum
from general_manager.chat.planned.evidence import EvidenceRecord


def _measurement(obj: object, unit: str) -> str | None:
    if not isinstance(obj, Mapping) or obj.get("unit") != unit:
        return None
    raw = obj.get("value")
    if type(raw) not in (str, int, float):
        return None
    # Keep display and equality exact. Do not round, convert or expand exponents.
    text = str(raw)
    return text if re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,12})?", text) else None


def _equation(row: object, spec: ReportedSum) -> tuple[str, str] | None:
    for field in spec.total[:-1]:
        if not isinstance(row, Mapping):
            return None
        row = row.get(field)
    if not isinstance(row, Mapping):
        return None
    total = row.get(spec.total[-1])
    items = row.get(spec.terms[-3])
    if (
        not isinstance(total, Mapping)
        or not isinstance(items, list)
        or not 2 <= len(items) <= 12
    ):
        return None
    unit = total.get("unit")
    if not isinstance(unit, str) or not re.fullmatch(r"[a-zA-Z]{1,32}", unit):
        return None
    amount = _measurement(total, unit)
    if amount is None:
        return None
    terms: list[str] = []
    for item in items:
        if not isinstance(item, Mapping):
            return None
        value = _measurement(item.get(spec.terms[-1]), unit)
        if value is None:
            return None
        terms.append(value)
    with localcontext(prec=28):
        if sum(map(Decimal, terms)) != Decimal(amount):
            return None
    return " + ".join(terms) + " = " + amount, unit


def reported_sums(
    catalog: ManagerCatalog | None, records: Sequence[EvidenceRecord]
) -> list[dict[str, str]]:
    """Provide one unambiguous equation for an eligible query, never a new citation."""
    if catalog is None:
        return []
    candidates: list[tuple[EvidenceRecord, ReportedSum]] = []
    for record in records:
        if record.kind != "query":
            continue
        args = record.manager_arguments("query")
        entry = catalog.entries.get(args["manager"]) if args is not None else None
        if entry is not None and entry.reported_sum is not None:
            candidates.append((record, entry.reported_sum))
    if len(candidates) != 1:
        return []
    record, spec = candidates[0]
    page = record.payload()
    if not isinstance(page, Mapping):
        return []
    rows = page.get("data")
    from general_manager.chat.graphql_contract import nested_complete

    if (
        page.get("complete") is not True
        or page.get("has_more") is not False
        or type(page.get("total_count")) is not int
        or page["total_count"] != 1
        or not isinstance(rows, list)
        or len(rows) != 1
        or not nested_complete(rows)
    ):
        return []
    display = _equation(rows[0], spec)
    if display is None:
        return []
    equation, unit = display
    return [
        {
            "evidence_id": record.evidence_id,
            "total_path": ".".join(spec.total),
            "terms_path": ".".join(spec.terms),
            "equation": equation,
            "unit": unit,
        }
    ]
