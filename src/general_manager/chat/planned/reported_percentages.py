"""Verify numerical support for displayed percentages on explicitly configured sources."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal
import re
from typing import Literal

from general_manager.chat.planned.catalog import ManagerCatalog
from general_manager.chat.planned.evidence import EvidenceRecord


class UnsupportedPercentage(ValueError):
    """A displayed percentage has no witness in the cited evidence."""


_PERCENT = re.compile(
    r"(?<![\d.,])(?:(?P<sign>[+\-\u2212])[^\S\n]*[*_]{0,2})?"
    r"(?P<number>\d{1,15}(?:[.,]\d{1,12})?)"
    r"(?:\*{1,2}|__)?\s*[-\u2010\u2011]?(?:%|Prozent\b|percent\b)",
    re.IGNORECASE,
)
_BOUND = re.compile(
    r"(?:[<>]=?|[≤≥]|\b(?:ab|über|unter|mehr als|weniger als|mindestens|höchstens|"
    r"Schwelle(?: von)?|Grenze(?: von)?|over|above|below|under|at least|at most|"
    r"more than|less than|threshold(?: of)?))\s*[*_]*$",
    re.IGNORECASE,
)


_BOUND_AFTER = re.compile(
    r"^(?:\*{1,2}|__)?\s*(?:[-\u2010\u2011]?\s*"
    r"(?:Schwelle|Grenze|Marke|threshold|limit)|oder (?:weniger|mehr|höher|darüber|darunter)|"
    r"or (?:more|less|higher|above|below))\b",
    re.IGNORECASE,
)


_CHANGE_WORDS = re.compile(
    r"^(?:\*{1,2}|__)?\s+(?:"
    r"(?P<lower>darunter|weniger|niedriger|geringer|less|lower)|"
    r"(?P<higher>darüber|mehr|höher|more|higher)|"
    r"(?P<relation>unter(?:halb)?|über|oberhalb|below|above)\s+(?:der|dem|den|des|dieser|diesem|"
    r"ihrem|seinem|vorjahr|vorjahreswert|plan|budget|the|last|this|our)"
    r")\b",
    re.IGNORECASE,
)
_CHANGE_BEFORE = re.compile(
    r"\b(?:"
    r"(?P<lower>sank|sinkt|fiel|fällt|zurückging|rückläufig|verringerte?|reduzierte?|"
    r"(?:rückgang|abnahme|rückgangsrate|minderung|minus)(?:\s+von)?|"
    r"decrease[ds]?|decline[ds]?|fell|dropped|down)"
    r"|(?P<higher>stieg|steigt|wuchs|wächst|erhöhte?|"
    r"(?:zunahme|anstieg|zuwachs|steigerung|plus)(?:\s+von)?|"
    r"increase[ds]?|rose|grew|growth|up)"
    r")\b(?:\s+(?:nicht|not))?(?:\s+of)?[:\s]*",
    re.IGNORECASE,
)
_CHANGE_AFTER = re.compile(
    r"^\s+(?:(?P<lower>gesunken|gefallen|gesenkt|abgenommen|zurückgegangen|"
    r"zurück|reduziert|geschrumpft)|"
    r"(?P<higher>gestiegen|angestiegen|erhöht|zugenommen|gewachsen))\b",
    re.IGNORECASE,
)
_APPROXIMATION = re.compile(
    r"\b(?:rund|etwa|ca\.?|circa|knapp|ungefähr|annähernd|about|approximately|roughly)\s+$",
    re.IGNORECASE,
)
_AMOUNT = re.compile(r"\b(?:um|by)\s*$", re.IGNORECASE)
_CHANGE_LABEL = re.compile(
    r"\b(?:veränderung|änderung|abweichung|differenz|change|difference|delta)"
    r"(?:\s+(?:beträgt|von|is|of))?[:\s]*$",
    re.IGNORECASE,
)
_LEVEL_PREFIX = re.compile(r"\b(?:bei|mit|at|with)\s*[*_]*$", re.IGNORECASE)
_NEGATED = re.compile(
    r"\b(?:nicht|kein\w*|weder|not|never|no)\b[^.!?;\n]{0,62}$", re.IGNORECASE
)


def _sign(match: re.Match[str]) -> str:
    """Preserve spaced and formatted signs, excluding Markdown list markers."""
    sign = match["sign"] or ""
    if sign in ("+", "-") and match[0][1].isspace():
        line_start = match.string.rfind("\n", 0, match.start()) + 1
        if not match.string[line_start : match.start()].strip():
            return ""
    return sign


def _percentage_claim(
    match: re.Match[str], value: Decimal, bound: bool, previous_end: int
) -> tuple[Decimal, Literal["level", "change", "either"]]:
    """Distinguish a measured level from a distance and preserve the sign."""
    prefix = match.string[max(previous_end, match.start() - 70) : match.start()]
    suffix = match.string[match.end() : match.end() + 72]
    # Formatting can surround a verb or the entire phrase. Keep offsets on
    # the original text for sign and list handling.
    prefix = _APPROXIMATION.sub("", prefix.replace("*", "").replace("_", ""))
    suffix = suffix.replace("*", "").replace("_", "")
    # In "sank die Menge um ...", the subject may intervene. Never cross
    # a clause or use an earlier percentage to infer this direction.
    clause = re.split(r"[.!?;,\n%]", prefix)[-1]
    amount = _AMOUNT.search(clause)
    candidates = [
        word
        for word in _CHANGE_BEFORE.finditer(clause)
        if amount or word.end() == len(clause)
    ]
    if len(candidates) > 1:
        raise UnsupportedPercentage
    before = candidates[0] if candidates else None
    after = _CHANGE_WORDS.match(suffix)
    # "mit 72 % darunter" names the observed level. "72 % darunter" and
    # "mit 72 % weniger" both describe the magnitude of a decrease.
    if (
        after
        and _LEVEL_PREFIX.search(prefix)
        and (
            after["relation"] or after[0].strip().casefold() in {"darunter", "darüber"}
        )
    ):
        return value, "level"
    # "auf 65 % gesunken" states a level, "um 65 % gesunken" a change.
    if re.search(r"\b(?:von|from)\s*$", prefix, re.I) and re.match(
        r"^\s+(?:auf|to)\b", suffix, re.I
    ):
        return value, "either"
    if amount:
        after = after or _CHANGE_AFTER.match(suffix)
    particle = (
        re.match(r"^\s+(ab|zu)\b", suffix, re.I)
        if amount and re.search(r"\b(?:nahm|nimmt|nehmen|nahmen)\b", clause, re.I)
        else None
    )
    if not before and not after and not particle:
        if amount:
            # Missing direction is not evidence for a positive change.
            raise UnsupportedPercentage
        if _CHANGE_LABEL.search(prefix):
            if bound or _NEGATED.search(prefix):
                raise UnsupportedPercentage
            return value, "change"
        return value, "either"
    lower = bool(
        (before and before["lower"])
        or (particle and particle[1].casefold() == "ab")
        or (
            after
            and (
                after["lower"]
                or (after.groupdict().get("relation") or "").casefold()
                in {"unter", "unterhalb", "below"}
            )
        )
    )
    if (
        bound
        or (before and (after or particle))
        or _NEGATED.search(prefix)
        or _sign(match) in ("-", "\u2212")
        or (lower and _sign(match) == "+")
        or re.search(r"[+\-\u2212]\s*[*_]*$", prefix)
        or not value
    ):
        raise UnsupportedPercentage
    return (-value if lower else value), "change"


def _numbers(text: str) -> Iterator[tuple[Decimal, bool, re.Match[str]]]:
    for match in _PERCENT.finditer(text):
        value = Decimal(match["number"].replace(",", "."))
        if _sign(match) in ("-", "\u2212"):
            value = -value
        prefix = text[max(0, match.start() - 36) : match.start()]
        suffix = text[match.end() : match.end() + 36]
        yield value, bool(_BOUND.search(prefix) or _BOUND_AFTER.match(suffix)), match


def _bounds(current: str, previous: Sequence[str]) -> set[Decimal]:
    """Reuse only the latest user comparison. Never promote old observations."""
    for text in (current, *reversed(previous)):
        numbers = list(_numbers(text))
        if numbers:
            return {value for value, comparison, _ in numbers if comparison}
    return set()


def _values(data: object, path: tuple[str, ...]) -> Iterator[object]:
    if not path:
        yield data
    elif path[0] == "*" and isinstance(data, list):
        for item in data:
            yield from _values(item, path[1:])
    elif isinstance(data, Mapping) and path[0] in data:
        yield from _values(data[path[0]], path[1:])


def _quantity(raw: object) -> Decimal | None:
    if type(raw) not in (str, int, float):
        return None
    text = str(raw)
    if not re.fullmatch(
        r"[+-]?[0-9]{1,24}(?:\.[0-9]{1,36})?(?:[eE][+-]?[0-9]{1,3})?", text
    ):
        return None
    return Decimal(text)


def _computed(record: EvidenceRecord) -> Decimal | None:
    payload = record.payload()
    if (
        not isinstance(payload, dict)
        or record.provenance.get("calculator") != "framework"
    ):
        return None
    op = payload.get("operation")
    if not isinstance(op, str) or op != record.provenance.get("operation"):
        return None
    scope = payload.get("scope")
    if op == "percentage" or (
        isinstance(scope, dict)
        and scope.get("unit") in ("%", "percent")
        and op in ("sum", "average", "minimum", "maximum")
    ):
        return _quantity(payload.get("value"))
    return None


def _reported(
    records: Sequence[EvidenceRecord],
    cited: frozenset[str],
    catalog: ManagerCatalog,
) -> tuple[bool, set[Decimal], set[Decimal]]:
    levels: set[Decimal] = set()
    changes: set[Decimal] = set()
    active = False
    for record in records:
        included = record.evidence_id in cited
        if record.kind == "calculation" and included:
            result = _computed(record)
            if result is not None:
                levels.add(result)
            continue
        if record.kind != "query":
            continue
        args = record.manager_arguments("query")
        entry = catalog.entries.get(args["manager"]) if args is not None else None
        if entry is None or not entry.percentage_paths:
            continue
        page = record.payload()
        if not isinstance(page, dict):
            continue
        rows = page.get("data")
        if not isinstance(rows, list):
            continue
        for path in entry.percentage_paths:
            for raw in _values(rows, ("*", *path)):
                active = True
                change = path in entry.percentage_change_paths
                number = _quantity(raw)
                if included and number is not None:
                    if change:
                        changes.add(number)
                    else:
                        levels.add(number)
    return active, levels, changes


def only_unavailable_rates(
    records: Sequence[EvidenceRecord], catalog: ManagerCatalog | None
) -> bool:
    """A checked field is present but no eligible result supplies a numeric rate."""
    if catalog is None:
        return False
    active, levels, changes = _reported(
        records, frozenset(record.evidence_id for record in records), catalog
    )
    return active and not (levels or changes)


def verify_percentages(
    answer: str,
    user_text: str,
    records: Sequence[EvidenceRecord],
    evidence_ids: tuple[str, ...],
    catalog: ManagerCatalog | None,
    *,
    previous_user_texts: Sequence[str] = (),
) -> None:
    """Check displayed percent literals, including rounded values.

    A matching number alone cannot prove attribution, completeness or causation.
    User-provided bounds can be repeated as comparisons, never as observations.
    """
    if catalog is None or not evidence_ids or not _PERCENT.search(answer):
        return
    active, levels, changes = _reported(records, frozenset(evidence_ids), catalog)
    if not active:
        return
    bounds = _bounds(user_text, previous_user_texts)
    witnesses = {"level": levels, "change": changes, "either": levels | changes}
    previous_end = 0
    for number, is_bound, match in _numbers(answer):
        number, kind = _percentage_claim(match, number, is_bound, previous_end)
        previous_end = match.end()
        supported = witnesses[kind]
        if number in supported or (is_bound and (number == 100 or number in bounds)):
            continue
        tolerance = Decimal("0.5").scaleb(int(number.as_tuple().exponent))
        if number and any(abs(number - v) <= tolerance for v in supported):
            continue
        raise UnsupportedPercentage
