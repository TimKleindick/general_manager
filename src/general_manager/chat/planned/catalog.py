"""Validation and normalization for application manager catalogs."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from inspect import iscoroutinefunction, isfunction
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re
from types import MappingProxyType
from typing import Any, cast, TYPE_CHECKING

if TYPE_CHECKING:
    from general_manager.chat.planned.read_options import ReadOption

from django.utils.module_loading import import_string

from general_manager.chat.settings import ChatConfigurationError


_REQUIRED_FIELDS = ("domain", "aliases", "use_when", "distinguish_from")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_NON_ALPHANUMERIC = re.compile(r"(?:_|[^\w])+", re.UNICODE)
_SOURCE_INVALID = "catalog must be a mapping or importable callable."
_SOURCE_CALL_FAILED = "catalog callable could not be loaded."
_SOURCE_NOT_MAPPING = "catalog must be a mapping or callable returning a mapping."
_NON_EMPTY_TEXT = "catalog {field} must be a non-empty string."
_SEQUENCE_REQUIRED = "catalog {field} must be a sequence."
_ALIASES_INVALID = "catalog aliases must contain non-empty strings."
_DISTINGUISH_INVALID = "catalog distinguish_from must contain manager names."
_SELF_DISTINGUISH = "catalog manager cannot distinguish itself."
_DISTINGUISH_HIDDEN = "catalog distinguish_from target {target!r} is not chat-exposed."
_MANAGER_NAME_INVALID = "catalog manager names must be non-empty strings."
_MANAGER_HIDDEN = "catalog manager {manager_name!r} is not chat-exposed in the schema."
_ENTRY_MAPPING = "catalog entry for {manager_name!r} must be a mapping."
_ENTRY_MISSING_FIELDS = (
    "catalog entry for {manager_name!r} is missing fields: {fields}."
)


@dataclass(frozen=True)
class SourceAvailability:
    """Trusted registry mapping a manager name to a direct availability flag."""

    manager: str
    key: str
    flag: str


@dataclass(frozen=True)
class ReportedSum:
    """Sibling measurements already returned by one authorized query."""

    total: tuple[str, ...]
    terms: tuple[str, ...]


@dataclass(frozen=True)
class ManagerCatalogEntry:
    """Normalized metadata used to rank one chat-exposed manager."""

    domain: str
    aliases: tuple[str, ...]
    use_when: str
    distinguish_from: tuple[str, ...]
    answer_guidance: str | None = None
    availability: SourceAvailability | None = None
    percentage_paths: tuple[tuple[str, ...], ...] = ()
    reported_sum: ReportedSum | None = None
    read_options: Callable[[tuple[str, ...]], tuple[ReadOption, ...]] | None = None
    percentage_change_paths: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class ManagerCatalog:
    """Immutable validated catalog and its canonical content fingerprint."""

    entries: Mapping[str, ManagerCatalogEntry]
    fingerprint: str


def normalize_match_text(value: str) -> str:
    """Normalize free text into comparable case-insensitive words."""
    spaced = _CAMEL_BOUNDARY.sub(" ", value)
    return " ".join(_NON_ALPHANUMERIC.sub(" ", spaced).casefold().split())


def _error(detail: str) -> ChatConfigurationError:
    return ChatConfigurationError.invalid_planned_settings(detail)


def _load_source(source: object) -> Mapping[object, object]:
    if source is None:
        return {}
    resolved = source
    if isinstance(source, str):
        try:
            resolved = import_string(source)
        except Exception as exc:
            raise _error(_SOURCE_INVALID) from exc
        if not callable(resolved):
            raise _error(_SOURCE_INVALID)
    if callable(resolved):
        try:
            resolved = resolved()
        except Exception as exc:
            raise _error(_SOURCE_CALL_FAILED) from exc
    if not isinstance(resolved, Mapping):
        raise _error(_SOURCE_NOT_MAPPING)
    return cast(Mapping[object, object], resolved)


def _normalized_text(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise _error(_NON_EMPTY_TEXT.format(field=field))
    normalized = " ".join(value.split())
    if not normalized:
        raise _error(_NON_EMPTY_TEXT.format(field=field))
    return normalized


def _sequence(value: object, field: str) -> Sequence[object]:
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        raise _error(_SEQUENCE_REQUIRED.format(field=field))
    return value


def _normalize_aliases(value: object) -> tuple[str, ...]:
    aliases: set[str] = set()
    for alias in _sequence(value, "aliases"):
        if not isinstance(alias, str):
            raise _error(_ALIASES_INVALID)
        normalized = normalize_match_text(alias)
        if not normalized:
            raise _error(_ALIASES_INVALID)
        aliases.add(normalized)
    return tuple(sorted(aliases))


def _normalize_distinguish_from(
    value: object,
    manager_name: str,
    exposed_names: set[str],
) -> tuple[str, ...]:
    targets: set[str] = set()
    for target in _sequence(value, "distinguish_from"):
        if not isinstance(target, str) or not target:
            raise _error(_DISTINGUISH_INVALID)
        if target == manager_name:
            raise _error(_SELF_DISTINGUISH)
        if target not in exposed_names:
            raise _error(_DISTINGUISH_HIDDEN.format(target=target))
        targets.add(target)
    return tuple(sorted(targets))


def _field_path(raw: object, field: str) -> tuple[str, ...]:
    """Accept only explicit paths below the result rows."""
    parts = tuple(raw.split(".")) if isinstance(raw, str) else ()
    if (
        not 1 <= len(parts) <= 12
        or parts[0] == "*"
        or parts[-1] == "*"
        or any(
            (part == "*" and parts[index - 1] == "*")
            or (part != "*" and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part))
            for index, part in enumerate(parts)
        )
    ):
        detail = f"catalog {field} expects field paths with explicit list segments."
        raise _error(detail)
    return parts


def _percentage_paths(
    value: object, key: str = "percentage_paths"
) -> tuple[tuple[str, ...], ...]:
    paths = {_field_path(raw, key) for raw in _sequence(value, key)}
    return tuple(sorted(paths))


def _reported_sum(value: object) -> ReportedSum:
    detail = "catalog reported_sum requires a total and a sibling list of terms."
    if not isinstance(value, Mapping) or set(value) != {"total", "terms"}:
        raise _error(detail)
    total = _field_path(value["total"], "reported_sum")
    terms = _field_path(value["terms"], "reported_sum")
    if (
        "*" in total
        or len(terms) != len(total) + 2
        or terms[:-3] != total[:-1]
        or terms[-3] in ("*", total[-1])
        or terms[-2] != "*"
    ):
        raise _error(detail)
    return ReportedSum(total, terms)


def _availability(
    value: object, target: str, exposed_names: set[str]
) -> SourceAvailability:
    """Reject arbitrary predicates, nested paths and unexposed registries."""
    if (
        not isinstance(value, Mapping)
        or set(value) != {"manager", "key", "flag"}
        or not all(
            isinstance(v, str) and re.fullmatch(r"[a-zA-Z][_a-zA-Z0-9]*", v)
            for v in value.values()
        )
        or value["manager"] == target
        or value["manager"] not in exposed_names
        or value["key"] == value["flag"]
    ):
        detail = "Invalid catalog availability registry, key or flag."
        raise _error(detail)
    return SourceAvailability(value["manager"], value["key"], value["flag"])


def _canonical_fingerprint(entries: Mapping[str, ManagerCatalogEntry]) -> str:
    payload = {
        manager: {
            "aliases": entry.aliases,
            "distinguish_from": entry.distinguish_from,
            "domain": entry.domain,
            "use_when": entry.use_when,
            **(
                {
                    "read_options": f"{entry.read_options.__module__}.{entry.read_options.__qualname__}"
                }
                if entry.read_options is not None
                else {}
            ),
            **(
                {"answer_guidance": entry.answer_guidance}
                if entry.answer_guidance is not None
                else {}
            ),
            **(
                {"percentage_paths": entry.percentage_paths}
                if entry.percentage_paths
                else {}
            ),
            **(
                {"percentage_change_paths": entry.percentage_change_paths}
                if entry.percentage_change_paths
                else {}
            ),
            **(
                {"reported_sum": asdict(entry.reported_sum)}
                if entry.reported_sum is not None
                else {}
            ),
            **(
                {"availability": asdict(entry.availability)}
                if entry.availability is not None
                else {}
            ),
        }
        for manager, entry in sorted(entries.items())
    }
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(serialized.encode("utf-8")).hexdigest()


def load_manager_catalog(
    source: object,
    schema_index: Mapping[str, Mapping[str, Any]],
) -> ManagerCatalog:
    """Load a catalog without changing the live chat schema index.

    Validation intentionally trusts only ``schema_index`` membership. Catalog
    metadata can improve ranking, but cannot expose a hidden manager.
    """
    raw_entries = _load_source(source)
    exposed_names = set(schema_index)
    entries: dict[str, ManagerCatalogEntry] = {}
    for manager_name, raw_entry in raw_entries.items():
        if not isinstance(manager_name, str) or not manager_name:
            raise _error(_MANAGER_NAME_INVALID)
        if manager_name not in exposed_names:
            raise _error(_MANAGER_HIDDEN.format(manager_name=manager_name))
        if not isinstance(raw_entry, Mapping):
            raise _error(_ENTRY_MAPPING.format(manager_name=manager_name))
        missing = [field for field in _REQUIRED_FIELDS if field not in raw_entry]
        if missing:
            raise _error(
                _ENTRY_MISSING_FIELDS.format(
                    manager_name=manager_name, fields=", ".join(missing)
                )
            )
        read_options = raw_entry.get("read_options")
        if "read_options" in raw_entry and (
            not isfunction(read_options) or iscoroutinefunction(read_options)
        ):
            detail = "catalog read_options requires a synchronous Python function."
            raise _error(detail)
        paths = _percentage_paths(raw_entry.get("percentage_paths", ()))
        changes = _percentage_paths(
            raw_entry.get("percentage_change_paths", ()), "percentage_change_paths"
        )
        if not set(changes).issubset(paths):
            detail = "percentage_change_paths must be a subset of percentage_paths."
            raise _error(detail)
        entries[manager_name] = ManagerCatalogEntry(
            read_options=read_options,
            domain=_normalized_text(raw_entry["domain"], "domain"),
            aliases=_normalize_aliases(raw_entry["aliases"]),
            use_when=_normalized_text(raw_entry["use_when"], "use_when"),
            answer_guidance=(
                _normalized_text(raw_entry["answer_guidance"], "answer_guidance")
                if "answer_guidance" in raw_entry
                else None
            ),
            percentage_paths=paths,
            percentage_change_paths=changes,
            reported_sum=(
                _reported_sum(raw_entry["reported_sum"])
                if "reported_sum" in raw_entry
                else None
            ),
            availability=(
                _availability(raw_entry["availability"], manager_name, exposed_names)
                if "availability" in raw_entry
                else None
            ),
            distinguish_from=_normalize_distinguish_from(
                raw_entry["distinguish_from"], manager_name, exposed_names
            ),
        )
    frozen_entries = MappingProxyType(dict(sorted(entries.items())))
    return ManagerCatalog(
        entries=frozen_entries,
        fingerprint=_canonical_fingerprint(frozen_entries),
    )
