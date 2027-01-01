"""Schema indexing helpers for chat."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator, Mapping
import re
from typing import Any


from general_manager.chat.graphql_contract import (
    _compiled_index_view,
    compact_index,
    clear_contract_cache,
    manager_schema,
)

DEFAULT_SEARCH_LIMIT = 10


def clear_schema_index_cache() -> None:
    clear_contract_cache()


def build_schema_index() -> dict[str, dict[str, Any]]:
    return compact_index()


def _tokenize_search_text(value: str) -> list[str]:
    spaced = re.sub(r"(?<!^)(?=[A-Z])", " ", value)
    normalized = re.sub(r"[^a-zA-Z0-9]+", " ", spaced).lower()
    return [term for term in normalized.split() if term]


def _singularize(term: str) -> str:
    if len(term) > 3 and term.endswith("ies"):
        return f"{term[:-3]}y"
    if len(term) > 3 and term.endswith("s"):
        return term[:-1]
    return term


def _search_term_groups(query: str) -> list[set[str]]:
    terms = _tokenize_search_text(query)
    groups: list[set[str]] = []
    for term in terms:
        variants = {term}
        singular = _singularize(term)
        if singular != term:
            variants.add(singular)
        groups.append(variants)
    return groups


def _summary_search_tokens(manager_name: str, summary: dict[str, Any]) -> list[str]:
    relation_names = [relation["name"] for relation in summary["relations"]]
    return _tokenize_search_text(
        " ".join(
            [
                manager_name,
                summary["description"],
                " ".join(summary["fields"]),
                " ".join(relation_names),
                " ".join(summary["filters"]),
            ]
        )
    )


def search_manager_summaries(
    query: str, *, limit: int = DEFAULT_SEARCH_LIMIT
) -> list[dict[str, Any]]:
    """Search the schema index by manager name, description, and field names."""
    index = build_schema_index()
    query_term_groups = _search_term_groups(query)
    if not query_term_groups:
        return []
    scored: list[tuple[int, int, str, dict[str, Any]]] = []
    for manager_name, summary in index.items():
        tokens = _summary_search_tokens(manager_name, summary)
        token_set = set(tokens)
        haystack = " ".join(tokens)
        score = sum(
            any(term in token_set or term in haystack for term in variants)
            for variants in query_term_groups
        )
        if score:
            scored.append(
                (score, len(_tokenize_search_text(manager_name)), manager_name, summary)
            )
    full_score = len(query_term_groups)
    full_matches = [item for item in scored if item[0] == full_score]
    if full_matches:
        scored = full_matches
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [summary for _, _, _, summary in scored[:limit]]


def get_manager_schema_summary(manager_name: str) -> dict[str, Any] | None:
    """Return the indexed schema summary for one exposed manager."""
    return manager_schema(manager_name)


def find_exposed_path(from_manager: str, to_manager: str) -> list[str] | None:
    index = _compiled_index_view()
    if from_manager not in index or to_manager not in index:
        return None
    return _find_relational_path(from_manager, to_manager, index)


def _output_paths(summary: Mapping[str, Any]) -> Iterator[tuple[str, list[str]]]:
    """Traverse visible object fields up to each manager boundary, once per type."""
    definitions = summary["types"]
    pending: deque[tuple[str, list[str]]] = deque([(summary["type"], [])])
    seen: set[str] = set()
    while pending:
        current, prefix = pending.popleft()
        if current in seen:
            continue
        seen.add(current)
        for name, field in definitions[current]["fields"].items():
            nested = field["type"].strip("[]!")
            definition = definitions[nested]
            if definition["kind"] == "reference":
                yield definition["manager"], [*prefix, name]
            elif definition["kind"] == "object" and nested not in seen:
                pending.append((nested, [*prefix, name]))


def _find_relational_path(
    from_manager: str,
    to_manager: str,
    index: Mapping[str, Mapping[str, Any]],
) -> list[str] | None:
    """Find a manager path from exposed schema relations, including reverse hops."""
    if from_manager == to_manager:
        return []
    queue: deque[tuple[str, list[str]]] = deque([(from_manager, [])])
    visited = {from_manager}

    while queue:
        current, path = queue.popleft()
        summary = index.get(current)
        if summary is None:
            continue

        for target, hops in _output_paths(summary):
            if target in visited:
                continue
            next_path = [*path, *hops]
            if target == to_manager:
                return next_path
            visited.add(target)
            queue.append((target, next_path))

    return None


def planner_catalog_summary(settings: Any) -> dict[str, Any]:
    """One compact transport-independent discovery view; detail is tool-loaded."""
    from general_manager.chat.planned.catalog import load_manager_catalog

    index = build_schema_index()
    catalog = load_manager_catalog(getattr(settings, "catalog_source", None), index)
    return {
        "contract_version": 2,
        "catalog": {
            name: {
                "domain": entry.domain,
                "aliases": list(entry.aliases),
                "use_when": entry.use_when,
                "distinguish_from": list(entry.distinguish_from),
            }
            for name, entry in catalog.entries.items()
        },
        "schema": {
            name: {key: summary[key] for key in ("type", "roots")}
            for name, summary in index.items()
        },
    }
