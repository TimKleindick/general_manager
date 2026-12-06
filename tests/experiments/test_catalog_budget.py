"""Keep catalog budget measurement paired, deterministic and offline."""

from copy import deepcopy
from unittest.mock import patch

import pytest

from experiments.gm_eval.catalog_budget import compact_catalog, compare_planner_catalogs
from general_manager.chat.providers.base import Message


def _summary():
    return {
        "contract_version": 2,
        "catalog": {
            "Manager001": {"aliases": ["Projekte"], "domain": "projects"},
        },
        "schema": {
            f"Manager{i:03d}": {
                "type": f"Manager{i:03d}Type",
                "roots": [f"manager{i:03d}List"],
            }
            for i in range(250)
        },
    }


def test_compact_catalog_preserves_exposed_roots_and_curated_metadata():
    current = _summary()
    candidate = compact_catalog(current)

    assert dict(candidate["schema"]) == {
        manager: entry["roots"] for manager, entry in current["schema"].items()
    }
    assert candidate["catalog"] == current["catalog"]
    candidate["schema"][0][1].append("mutated")
    candidate["catalog"]["Manager001"]["aliases"].append("mutated")
    assert current == _summary()


def test_catalog_comparison_replays_identical_history_and_gets_a_smaller_request():
    current = _summary()
    question = "Nenne mir ein sichtbares Projekt."
    user = Message(role="user", content=question)
    cases = {
        "fresh": (question, [user]),
        "follow-up": (
            question,
            [
                Message(role="user", content="Welches Projekt meinst du?"),
                Message(role="assistant", content="Atlas."),
                user,
            ],
        ),
    }
    with patch(
        "socket.socket.connect", side_effect=AssertionError("network forbidden")
    ):
        first = compare_planner_catalogs(summary=current, scenarios=cases)
        again = compare_planner_catalogs(summary=deepcopy(current), scenarios=cases)

    assert first == again
    assert first["provider_requests"] == 0
    assert not first["model_quality_measured"]
    assert not first["provider_cache_measured"]
    assert len({pair["question_and_history_sha256"] for pair in first["pairs"]}) == 2
    for pair in first["pairs"]:
        a = pair["variants"]["current"]
        b = pair["variants"]["compact"]
        assert a["message_count"] == b["message_count"]
        assert (
            b["request_message_content"]["bytes"]
            < a["request_message_content"]["bytes"]
        )
        assert b["request_message_content"]["estimated_tokens"] is None


def test_counter_without_an_explicit_tokenizer_is_rejected():
    with pytest.raises(ValueError, match="identify its tokenizer"):
        compare_planner_catalogs(summary=_summary(), scenarios={}, token_counter=len)
