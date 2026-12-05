"""Schema indexing helpers for chat."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
import re
from typing import Any


from general_manager.chat.graphql_contract import (
    _compiled_index_view,
    compact_index,
    clear_contract_cache,
    manager_schema,
)

DEFAULT_SEARCH_LIMIT = 10
_PLANNER_SHORTLIST_LIMIT = 12
_PLANNER_UNSCOPED_WORDS = frozenset(
    "and or also but then und oder sowie et ou puis schema catalog katalog "
    "catalogue capability manager table field tabelle feld datentyp".split()
)
# Domain-neutral equivalents only; applications can supply specific catalog aliases.
_PLANNER_ENTITY_TERMS = {
    alternative: canonical
    for canonical, alternatives in {
        "customer": "kunde kunden kundin kundinnen client clients",
        "project": "projekt projekte projekten projekts projet projets",
        "part": "bauteil bauteile bauteilen",
        "supplier": "lieferant lieferanten fournisseur fournisseurs",
        "order": "bestellung bestellungen",
    }.items()
    for alternative in alternatives.split()
}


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

        for relation in summary["relations"]:
            target = relation["target"]
            if target in visited:
                continue
            next_path = [*path, *relation["path"]]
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


def _planner_words(value: str) -> tuple[str, ...]:
    from general_manager.chat.planned.catalog import normalize_match_text

    return tuple(
        _PLANNER_ENTITY_TERMS.get(word, _singularize(word))
        for word in normalize_match_text(value).split()
    )


def _planner_shortlist_names(
    words: tuple[str, ...],
    schema: Mapping[str, Any],
    catalog: Mapping[str, Any],
) -> set[str]:
    phrase_space = " " + " ".join(words) + " "
    subjects: dict[tuple[str, ...], set[str]] = {}
    composed = set()
    terms = set(words)
    for manager in schema:
        native = _planner_words(manager)
        entity = native[:-1] if native[-1:] == ("manager",) else native
        metadata = catalog.get(manager, {})
        aliases = metadata.get("aliases", ()) if isinstance(metadata, Mapping) else ()
        phrases = {native, entity}
        if isinstance(aliases, (tuple, list)):
            phrases.update(
                _planner_words(alias) for alias in aliases if isinstance(alias, str)
            )
        for phrase in phrases:
            if phrase and " " + " ".join(phrase) + " " in phrase_space:
                subjects.setdefault(phrase, set()).add(manager)
        # Keep relevant composed names alongside explicit subjects, even when
        # separated by a preposition, e.g. a material's current price.
        if len(set(entity)) > 1 and set(entity) <= terms:
            composed.add(manager)
    if not subjects or any(len(names) > 1 for names in subjects.values()):
        return set()
    return {name for matched in subjects.values() for name in matched} | composed


def _expand_planner_shortlist(
    names: set[str],
    words: tuple[str, ...],
    schema: Mapping[str, Any],
    catalog: Mapping[str, Any],
) -> set[str]:
    phrase_space = " " + " ".join(words) + " "
    selected = set(names)
    index = _compiled_index_view()
    for name in names:
        metadata = catalog.get(name, {})
        distinctions = (
            metadata.get("distinguish_from", ())
            if isinstance(metadata, Mapping)
            else ()
        )
        if isinstance(distinctions, (list, tuple)):
            selected.update(
                rival
                for rival in distinctions
                if isinstance(rival, str) and rival in schema
            )
        relations = index.get(name, {}).get("relations", ())
        if not isinstance(relations, Sequence):
            continue
        for relation in relations:
            if not isinstance(relation, Mapping):
                continue
            relation_name, target = relation.get("name"), relation.get("target")
            if (
                isinstance(relation_name, str)
                and isinstance(target, str)
                and target in schema
                and " " + " ".join(_planner_words(relation_name)) + " " in phrase_space
            ):
                selected.add(target)
    return selected


def select_planner_catalog(user_text: str, summary: object) -> object:
    """Narrow native discovery hints without treating omitted managers as absent.

    Keep full discovery on unidentified or ambiguous language, explicit broad
    requests, small catalogs and custom summary shapes.
    """
    if (
        not isinstance(summary, Mapping)
        or set(summary) != {"contract_version", "catalog", "schema"}
        or summary["contract_version"] != 2
    ):
        return summary
    schema, catalog = summary["schema"], summary["catalog"]
    if (
        not isinstance(schema, Mapping)
        or not isinstance(catalog, Mapping)
        or len(schema) <= _PLANNER_SHORTLIST_LIMIT
        or any(not isinstance(name, str) for name in schema)
    ):
        return summary
    words = _planner_words(user_text)
    if (
        not words
        or set(words) & _PLANNER_UNSCOPED_WORDS
        or ";" in user_text
        or user_text.count("?") > 1
        or len(words) > 40
    ):
        return summary
    names = _planner_shortlist_names(words, schema, catalog)
    if not names or len(names) > _PLANNER_SHORTLIST_LIMIT:
        return summary
    selected = _expand_planner_shortlist(names, words, schema, catalog)
    if len(selected) > _PLANNER_SHORTLIST_LIMIT:
        return summary
    shortlisted_catalog = {}
    for name in sorted(selected):
        entry = catalog.get(name)
        if isinstance(entry, Mapping) and isinstance(
            entry.get("distinguish_from"), (list, tuple)
        ):
            shortlisted_catalog[name] = {
                **entry,
                "distinguish_from": [
                    rival
                    for rival in entry["distinguish_from"]
                    if isinstance(rival, str) and rival in selected
                ],
            }
    return {
        "contract_version": 2,
        "scope": "question_relevant_subset",
        "scope_note": (
            "Non-exhaustive discovery hints. Omission does not establish that a "
            "manager or field is unavailable; plan all requested work and let the "
            "task executor discover other managers using the live schema."
        ),
        "omitted_manager_count": len(schema) - len(selected),
        "catalog": shortlisted_catalog,
        "schema": {name: schema[name] for name in sorted(selected)},
    }
