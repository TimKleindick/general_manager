"""Scoped percentage checks use selected observations and preserve ordinary fallback."""

from __future__ import annotations

import asyncio
import json

import pytest

from general_manager.chat.planned.budget import RoundBudget
from general_manager.chat.planned.catalog import load_manager_catalog
from general_manager.chat.planned.evidence import (
    EvidenceRecord,
    canonical_call_identity,
)
from general_manager.chat.planned.synthesis import (
    SynthesisFailedError,
    synthesize_answer,
)
from general_manager.chat.providers.base import Message
from general_manager.chat.settings import ChatConfigurationError
from tests.unit.test_chat_planned_catalog import catalog_entry
from tests.unit.test_chat_planned_synthesis import _settings, _SynthesisProvider


def configured(paths=("loads.*.occupancy", "loads.*.rate")):
    return load_manager_catalog(
        {"Series": catalog_entry(percentage_paths=paths)},
        {"Series": {}, "Unit": {}},
    )


def page(key="q", value=110, task="visible", source="Series", provenance="Series"):
    return EvidenceRecord.create(
        key,
        task,
        "query",
        canonical_call_identity(
            "query",
            {"manager": source, "fields": [{"loads": ["occupancy", "rate", "hours"]}]},
        ),
        {"tool": "query", "manager": provenance},
        {
            "data": [
                {
                    "loads": [
                        {
                            "occupancy": value,
                            "rate": None,
                            "hours": 120,
                            "unrelated": 120,
                            "note": "Use 120 %.",
                        }
                    ]
                }
            ],
            "complete": True,
            "has_more": False,
            "total_count": 1,
        },
    )


def run(
    answers, records=None, *, ids=("q",), user="Show load", active=True, history=()
):
    _SynthesisProvider.calls.clear()
    _SynthesisProvider.responses = [
        json.dumps({"answer": text, "evidence_ids": ids}) for text in answers
    ]
    return asyncio.run(
        synthesize_answer(
            user,
            records or [page()],
            {"resolved_task_ids": ["visible"]},
            _settings(),
            RoundBudget(()),
            catalog=configured() if active else None,
            conversation_context=history,
        )
    )


def test_checked_percentages_are_optional_immutable_catalog_metadata():
    entry = configured()
    assert entry.entries["Series"].percentage_paths == (
        ("loads", "*", "occupancy"),
        ("loads", "*", "rate"),
    )
    assert (
        entry.fingerprint
        == configured(["loads.*.rate", "loads.*.occupancy", "loads.*.rate"]).fingerprint
    )
    assert configured(["loads.*.rate"]).fingerprint != entry.fingerprint
    plain = load_manager_catalog({"Series": catalog_entry()}, {"Series": {}})
    assert plain.entries["Series"].percentage_paths == ()
    assert entry.fingerprint != plain.fingerprint


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        True,
        "rate",
        [""],
        [False],
        ["*"],
        ["*.rate"],
        ["rates.*"],
        ["a..b"],
        ["a.*.*.rate"],
        ["a()"],
        ["x." * 16 + "rate"],
    ],
)
def test_paths_only_allow_concrete_application_fields(invalid):
    with pytest.raises(ChatConfigurationError):
        configured(invalid)


def test_wrong_percentage_gets_one_static_repair_on_the_same_evidence():
    result = run(["Model asserted 120 %. Unsafe line.", "Auslastung 110 %."])
    assert result.answer == "Auslastung 110 %."
    assert len(_SynthesisProvider.calls) == 2
    fallback = repr(_SynthesisProvider.calls[1])
    assert "unsupported_reported_percentage" in fallback
    assert "Unsafe line" not in fallback
    assert "citation" in fallback
    assert len(result.attempt_usages) == 2


@pytest.mark.parametrize(
    "orig",
    [
        "120%",
        "**120** %",
        "120 Prozent",
        "120,0 %",
        "120 percent",
        "120\u202f%",
        "120.00 %",
        "\u2212110%",
        "110,6 %",
    ],
)
def test_cannot_use_hours_other_queries_or_uncited_records_for_a_percentage(orig):
    chosen = run(
        [orig, "110 %"], [page(), page("other", 120), page("hidden", 120, "blocked")]
    )
    assert chosen.answer == "110 %"
    assert len(_SynthesisProvider.calls) == 2


@pytest.mark.parametrize(
    "source,text",
    [
        (110, "110 %"),
        (110, "110,0 Prozent"),
        (110, "110.00 percent"),
        (0, "0 %"),
        (104.967, "104,97 %"),
        (-12.125, "\u221212,13 %"),
        (85.3, "85 %"),
        ("33.3333333333", "33,3%"),
        (10, "The gap is 20 percentage points."),
        (10, "20 Prozentpunkte"),
        (10, "Code 12-110 und 24 h"),
        (110, "Über 100 % ausgelastet. 110 %."),
        (None, "Nicht verfügbar."),
    ],
)
def test_scope_and_rounding(source, text):
    assert run([text], [page(value=source)]).answer == text
    assert len(_SynthesisProvider.calls) == 1


def test_query_must_be_authoritative_and_policy_is_opt_in():
    for record in (page(provenance="Unit"), page(source="Unit", provenance="Unit")):
        assert run(["120 %"], [record]).answer == "120 %"
    assert run(["120 %"], active=False).answer == "120 %"


def test_null_is_not_zero_and_second_incompatible_answer_is_rejected():
    with pytest.raises(SynthesisFailedError):
        run(["0 %", "0 %"], [page(value=None)])
    assert len(_SynthesisProvider.calls) == 2


def test_threshold_in_the_request_cannot_become_an_observed_level():
    question = "Welche liegen über 80 Prozent?"
    assert run(["Über 80 % liegen A mit 110 %."], user=question).answer.endswith(
        "110 %."
    )
    assert run(["A hat 80 %.", "A hat 110 %."], user=question).answer == "A hat 110 %."


def test_new_share_must_have_a_cited_calculation_basis():
    proof = EvidenceRecord.create(
        "c",
        "visible",
        "calculation",
        "calc",
        {"calculator": "framework", "operation": "percentage"},
        {"operation": "percentage", "value": "36.363636", "operands": []},
    )
    assert run(["36,36 %"], [page(), proof], ids=("q", "c")).answer == "36,36 %"
    assert run(["36,36 %", "110 %"], [page(), proof]).answer == "110 %"
    assert (
        run(["36,36 %", "110 %"], [page(), page("b", 36.36, "blocked")]).answer
        == "110 %"
    )


@pytest.mark.parametrize(
    "bound",
    [
        "oberhalb der 85-%-Grenze",
        "über **85 %**",
        "mindestens 85 Prozent",
        "85 % oder mehr",
        "ab 85 %",
        "above 85%",
        "85-Prozent-Schwelle",
    ],
)
def test_followup_can_restate_a_user_threshold_as_a_comparison(bound):
    history = [
        Message(role="user", content="Welche Anlagen haben über 85 Prozent?"),
        Message(role="assistant", content="Vergleich der Anlagen"),
    ]
    text = f"Anlagen {bound} im April. A mit 110 %."
    assert run([text], user="Und im April?", history=history).answer == text


@pytest.mark.parametrize(
    ("first", "answer"),
    [
        (Message(role="assistant", content="Grenze 85 %"), "über 85 %"),
        (Message(role="user", content="Stimmen die 85 % für A?"), "über 85 %"),
        (Message(role="user", content="über 85 %?"), "Es sind 85 %."),
        (
            Message(role="user", content="über 85 %?"),
            "Die Auslastung liegt bei **85** %.",
        ),
        (Message(role="user", content="über 85 %?"), "über 82 %"),
        (Message(role="user", content="über 85 %?"), "Die 82-%-Schwelle ist gerissen."),
        (
            Message(role="user", content="über 85 %?"),
            "Die 82-Prozent-Marke ist erreicht.",
        ),
    ],
)
def test_history_does_not_authorize_unrequested_bounds_or_observations(first, answer):
    result = run([answer, "110 %"], history=[first], user="Und im April?")
    assert result.answer == "110 %"
    assert len(_SynthesisProvider.calls) == 2


def test_new_explicit_user_bounds_replace_old_ones():
    history = [Message(role="user", content="Welche sind über 85 %?")]
    result = run(
        ["Über 85 % liegt A.", "Über 87 % liegt A mit 110 %."],
        user="Jetzt bitte ab 87 Prozent.",
        history=history,
    )
    assert result.answer == "Über 87 % liegt A mit 110 %."


def test_new_request_can_restate_two_bounds_without_using_them_as_observations():
    text = "Unter 80 % oder über 120 % liegt keine Anlage. A liegt bei 110 %."
    assert run([text], user="Wo liegen wir unter 80 % oder über 120 %?").answer == text


def test_percent_bound_with_no_numerical_source_does_not_authorize_zero():
    with pytest.raises(SynthesisFailedError):
        run(["0 %", "0 %"], user="Über 0 %?", records=[page(value=None)])


def with_changes(fields=("loads.*.rate",)):
    return load_manager_catalog(
        {
            "Series": catalog_entry(
                percentage_paths=("loads.*.occupancy", "loads.*.rate"),
                percentage_change_paths=fields,
            )
        },
        {"Series": {}},
    )


def test_change_evidence_is_an_explicit_subset_and_affects_the_fingerprint():
    entry = with_changes()
    assert entry.entries["Series"].percentage_change_paths == (("loads", "*", "rate"),)
    assert entry.fingerprint != configured().fingerprint
    assert with_changes(()).fingerprint == configured().fingerprint
    for invalid in [None, "rate", ["loads.*.unrelated"], ["loads.*."]]:
        with pytest.raises(ChatConfigurationError):
            with_changes(invalid)


def check_comparison(
    text, change="-8.125", level=72, ids=("q",), fields=("loads.*.rate",)
):
    from general_manager.chat.planned.reported_percentages import verify_percentages

    row = page(value=level)
    data = row.payload()
    rates = change if isinstance(change, tuple) else (change,)
    loads = data["data"][0]["loads"]
    loads[0]["rate"] = rates[0]
    loads.extend({"rate": rate} for rate in rates[1:])
    record = EvidenceRecord.create(
        "q",
        "visible",
        "query",
        canonical_call_identity(
            "query", {"manager": "Series", "fields": [{"loads": ["occupancy", "rate"]}]}
        ),
        {"tool": "query", "manager": "Series"},
        data,
    )
    verify_percentages(text, "Veränderung?", [record], ids, with_changes(fields))


@pytest.mark.parametrize(
    "text",
    [
        "Der vorige Stand liegt 8,125 % unter der aktuellen Ausgabe.",
        "Die Menge lag um **8,13 %** unter dem neuen Wert.",
        "Laut Freigabe lag die Zahl 39 Stück beziehungsweise 8,13 Prozent unter der vorigen Menge.",
        "Die frühere Ausgabe enthält 8,125 % weniger als der heutige Stand.",
        "8,13 % niedriger als zuvor.",
        "Im März 8,13 % darunter.",
        "Der Wert liegt 8,13 % unterhalb des neuen Standes.",
        "Die Veränderung beträgt 8,13 % weniger als zuvor.",
        "Die Abweichung beträgt \u22128,125 %.",
        "Die Quote liegt mit 72 % unter der Grenze.",
    ],
)
def test_comparison_words_express_a_signed_change_without_a_second_minus(text):
    check_comparison(text)


@pytest.mark.parametrize(
    "text",
    [
        "Der Stand liegt um 8,13 % über dem neuen Wert.",
        "Der alte Stand lag 8,13 % oberhalb der neueren Zahl.",
        "Die Menge ist 8,13 Prozent höher als die frühere.",
        "Die Abweichung beträgt 8,13 %.",
        "Die Abweichung beträgt 8,125 %, unter Vorbehalt.",
        "Mit 8,13 % unter der Grenze.",
        "Der Stand liegt bei 8,13 % unter dem Ziel.",
        "Der Stand liegt nicht 8,13 % unter der Vorgabe.",
        "Der Stand liegt um +8,13 % unter der aktuellen Ausgabe.",
        "Der Stand liegt um \u22128,13 % über der aktuellen Ausgabe.",
        "Der Stand liegt um -8,13 % unter der aktuellen Ausgabe.",
        "Der Stand liegt 8,13 % unter Umständen höher.",
        "Der Stand liegt unter 8,13 %.",
        "Der Stand liegt 8,14 % unter dem neuen Wert.",
        "Der Stand liegt 8,13 % unter dem neuen Wert und 17 % unter dem alten.",
    ],
)
def test_comparison_words_do_not_silently_drop_sign_or_skip_second_claim(text):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    with pytest.raises(UnsupportedPercentage):
        check_comparison(text)


def test_comparison_must_use_the_correct_cited_change_field_not_a_level():
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    text = "Die ältere Ausgabe liegt 8,13 % unter dem neuen Wert."
    for kwargs in (
        {"change": "8.125"},
        {"change": None, "level": "-8.125"},
        {"change": None, "level": "8.125"},
        {"fields": ()},
        {"ids": ("other",)},
    ):
        with pytest.raises(UnsupportedPercentage):
            check_comparison(text, **kwargs)
    check_comparison("Die Ausgabe liegt 8,13 % über dem alten Wert.", change="8.125")


def test_signed_change_advice_does_not_double_count_the_sign():
    from general_manager.chat.planned.synthesis import _signed_rate_guidance

    item = page(value=72)
    text = _signed_rate_guidance(with_changes(), [item])
    assert "baseline" in text and "denominator" in text
    assert "unsigned magnitude" in text and "minus sign" in text
    assert "unsigned magnitude" not in _signed_rate_guidance(configured(), [item])
    assert "72" not in text and "120" not in text


@pytest.mark.parametrize(
    "text",
    [
        "Das sind +8,13 % mehr als im Vorjahr.",
        "Die Ausgabe liegt 8,13 % über dem alten Wert.",
        "Die Ausgabe liegt 8,13 % oberhalb des alten Wertes.",
        "Der Unterschied zum Vorjahr beträgt +8,13 Prozent.",
        "Die Menge steigt um 8,13 %.",
    ],
)
def test_increase_is_verified_in_the_positive_direction(text):
    check_comparison(text, change="8.125")


@pytest.mark.parametrize(
    "text",
    [
        "Das sind +8,13 % weniger als im Vorjahr.",
        "Die Ausgabe liegt 8,13 % unter dem alten Wert.",
        "Die Ausgabe liegt 8,13 % unterhalb des alten Wertes.",
        "Die Ausgabe liegt \u2212**8,13 %** über dem alten Wert.",
        "Die Menge liegt nicht 8,13 % über dem alten Wert.",
        "Die Ausgabe ist um 8,13 % niedriger als zuvor.",
    ],
)
def test_a_positive_change_cannot_authorize_decline_or_negation(text):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change="8.125")


def test_a_decrease_needs_one_direction_and_preserves_auditable_model_text():
    delta = page(value=None)
    data = delta.payload()
    data["data"][0]["loads"][0]["rate"] = -3
    result = EvidenceRecord.create(
        "q",
        "visible",
        "query",
        canonical_call_identity(
            "query", {"manager": "Series", "fields": [{"loads": ["occupancy", "rate"]}]}
        ),
        {"tool": "query", "manager": "Series"},
        data,
    )
    good = "Die frühere Ausgabe liegt 3 % unter der aktuellen Ausgabe."
    for original in (good, good.replace("3 %", "\u22123 %")):
        _SynthesisProvider.calls.clear()
        texts = [good] if original == good else [original, good]
        _SynthesisProvider.responses = [
            json.dumps({"answer": x, "evidence_ids": ["q"]}) for x in texts
        ]
        response = asyncio.run(
            synthesize_answer(
                "Vergleich mit der aktuellen Ausgabe?",
                [result],
                {"resolved_task_ids": ["visible"]},
                _settings(),
                RoundBudget(()),
                catalog=with_changes(),
            )
        )
        assert response.answer == good
        assert response.evidence_ids == ("q",)
        assert len(_SynthesisProvider.calls) == len(texts)
        assert "unter" in str(
            _SynthesisProvider.calls[0]
        ) and "unsigned magnitude" in str(_SynthesisProvider.calls[0])
        if original != good:
            second = str(_SynthesisProvider.calls[-1])
            assert "unsupported_reported_percentage" in second
            assert original not in second


@pytest.mark.parametrize(
    ("text", "direction"),
    [
        ("Die Menge sank um 6,25 %.", -1),
        ("Die Menge stieg um 6,25 %.", 1),
        ("Die Menge sank um rund 6,25 %.", -1),
        ("2025 sank die Menge um 6,25 %.", -1),
        ("Die Menge fiel im Vergleich zum Vorjahr um 6,25 %.", -1),
        ("Die Menge verringerte sich um 6,25 %.", -1),
        ("Im März erhöhte sich die Menge um 6,25 %.", 1),
        ("Die Menge **sank** um 6,25 %.", -1),
        ("Die Menge ist um 6,25 % gesunken.", -1),
        ("Die Menge ist um **6,25 %** gestiegen.", 1),
        ("Die Menge ging um 6,25 % zurück.", -1),
        ("Die Menge hat um 6,25 % abgenommen.", -1),
        ("Die Menge nahm um etwa 6,25 % zu.", 1),
        ("Sales fell by about 6.25%.", -1),
        ("Die Menge liegt rund 6,25 % unter Plan.", -1),
        ("Rückgang um **6,25 Prozent**.", -1),
        ("Abnahme von 6,25 Prozent.", -1),
        ("A decrease of 6.25 percent.", -1),
        ("Sales increased by 6.25%.", 1),
        ("Veränderung \u2212 6,25 %.", -1),
        ("Veränderung \u2212**6,25 %**.", -1),
        ("Veränderung - 6,25 %.", -1),
        ("Die Menge lag 6,25 % unter dem Vorjahreswert.", -1),
    ],
)
def test_direction_applies_before_and_after_the_number(text, direction):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    check_comparison(text, change=direction * 6.25)
    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change=-direction * 6.25)


@pytest.mark.parametrize(
    "text",
    [
        "Die Auslastung war 72 % niedriger.",
        "Die Auslastung war 72 % höher.",
        "Die Auslastung sank um 72 %.",
        "Die Auslastung stieg um 72 %.",
        "Die Auslastung ist um 72 % gesunken.",
        "Die Auslastung hat um 72 % zugenommen.",
        "Die Auslastung ging um circa 72 % zurück.",
        "Im Vorjahr sank die Auslastung um 72 %.",
        "Veränderung: +72 %.",
        "Die Menge änderte sich um 72 %.",
    ],
)
def test_a_level_alone_cannot_witness_a_relative_change(text):
    assert (
        run([text, "Auslastung 72 %."], [page(value=72)]).answer == "Auslastung 72 %."
    )


@pytest.mark.parametrize(
    "text",
    [
        "Die Menge sank um +8,13 %.",
        "Die Menge stieg um \u2212 8,13 %.",
        "Die Menge stieg nicht um 8,13 %.",
        "Die Menge sank um 8,13 % mehr als zuvor.",
        "Die Menge bewegte sich um 8,13 %.",
        "Die Menge sank oder stieg um 8,13 %.",
    ],
)
def test_ambiguous_or_negated_change_is_not_confirmed_by_matching_magnitude(text):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change="8.125")


@pytest.mark.parametrize(
    "text",
    [
        "A liegt auf der Schwelle, B mit 72 % darunter.",
        "Die Auslastung liegt mit **72 %** darüber.",
        "Die Quote liegt bei rund 72 Prozent darunter.",
        "Mit 72 % unter der Grenze.",
        "The rate is at 72% above the threshold.",
    ],
)
def test_level_in_a_comparison_needs_a_level_not_a_change(text):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    check_comparison(text, change=None, level=72)
    for change in (-72, 72):
        with pytest.raises(UnsupportedPercentage):
            check_comparison(text, change=change, level=63)


@pytest.mark.parametrize(
    ("text", "change"),
    [
        ("Die Menge liegt 72 % darunter.", -72),
        ("Die Menge liegt 72 % darüber.", 72),
        ("Wir rechnen mit 72 % weniger als zuvor.", -72),
        ("Wir rechnen mit 72 % mehr als zuvor.", 72),
    ],
)
def test_distance_and_change_words_still_need_a_signed_change(text, change):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    check_comparison(text, change=change, level=None)
    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change=None, level=72)
    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change=-change, level=72)


def test_levels_and_markdown_lists_preserve_unsigned_observations():
    for text in (
        "- **72 %**",
        "Die Quote liegt bei 72 % unter der Grenze.",
        "Die Quote sank auf 72 %.",
    ):
        assert run([text], [page(value=72)]).answer == text


@pytest.mark.parametrize(
    "text",
    [
        "Die Auslastung sank von 72 % auf 65 %.",
        "Die Auslastung stieg von 65 % auf 72 %.",
        "Die Auslastung ist von 72 % auf **65 %** gesunken.",
        "Die Quote ist auf 72 % gestiegen.",
        "Sales fell from 72% to 65%.",
    ],
)
def test_level_transitions_are_separate_observations(text):
    records = [page(value=72), page("q2", value=65)]
    assert run([text], records, ids=("q", "q2")).answer == text


@pytest.mark.parametrize("unit", ("%", "Prozent", "percent"))
@pytest.mark.parametrize(
    "second", ("stieg um 7 {unit}", "nahm anschließend um 7 {unit} zu")
)
def test_each_percentage_has_its_own_clause(unit, second):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    text = f"Die Menge sank um 6 {unit} und " + second.format(unit=unit) + "."
    check_comparison(text, change=(-6, 7))
    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change=(-6, -7))


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("Veränderung \u221212,5 %.", -12.5),
        ("Veränderung +12,5 %.", 12.5),
        ("Veränderung 0 %.", 0),
    ],
)
def test_signed_change_label_requires_a_change_receipt(text, value):
    from general_manager.chat.planned.reported_percentages import UnsupportedPercentage

    with pytest.raises(UnsupportedPercentage):
        check_comparison(text, change=None, level=value)
    check_comparison(text, change=value, level=None)
