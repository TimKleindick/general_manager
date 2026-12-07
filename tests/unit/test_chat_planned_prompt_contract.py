"""Preserve the reviewed role instructions and verbatim application context."""

from dataclasses import replace
from hashlib import sha256

import pytest

from general_manager.chat.planned.evidence import EvidenceStore
from general_manager.chat.planned.models import EvidenceRequirement, SchemaBinding
from general_manager.chat.planned.planner import _request_messages
from general_manager.chat.planned.scheduler import _executor_messages
from general_manager.chat.planned.synthesis import _messages
from general_manager.chat.providers.base import Message
from tests.unit.test_chat_planned_scheduler import _task


APPLICATION = "Application calendar and business definitions must remain verbatim."
HISTORY = [
    Message("user", "Assess the selected records."),
    Message("assistant", "Which metric should I use?"),
    Message("user", "Use the observed shipment quantities."),
]


def role_messages(role):
    request = HISTORY[-1].content
    if role == "planner":
        return _request_messages(
            request, HISTORY, {}, correction=False, configured_context=APPLICATION
        )
    if role == "synthesis":
        return _messages(request, (), {}, APPLICATION, HISTORY)
    task = replace(
        _task("read"),
        requirements=(
            EvidenceRequirement(
                "schema",
                "schema",
                "Observe selected definitions",
                None,
                schema=SchemaBinding("Shipment", "detail", (), "current"),
            ),
            EvidenceRequirement("rows", "query", "Read complete quantities", None),
            EvidenceRequirement(
                "total", "calculation", "Sum quantities", "sum", binding_required=True
            ),
        ),
        completion_criteria=("schema", "rows", "total"),
    )
    return _executor_messages(
        request,
        task,
        EvidenceStore(),
        configured_context=APPLICATION,
        conversation_context=HISTORY,
    )


@pytest.mark.parametrize(
    "role,expected_digest",
    [
        ("planner", "57e9a5da5d3ef011c281a05974a277ca4ebc102ea5b57ab38be0807872999205"),
        (
            "executor",
            "82a2fed659f22a4af9ffde9465f095e400a0d26fedd090c989d6d7d5450b53e8",
        ),
        (
            "synthesis",
            "fca48c9cd131ef61afd554ced30875fb1a62e73ff52d5d44cef468ca94b3877e",
        ),
    ],
)
def test_role_system_instructions_match_reviewed_contract(role, expected_digest):
    # The scalar-schema A/B at b75c0ab7 predates the readable-label policy.
    # Pin readable labels and targeted guidance for schema parameter and filter
    # descriptions. This does not substitute for a live evaluation.
    messages = role_messages(role)
    systems = [message.content for message in messages if message.role == "system"]
    assert systems.count(APPLICATION) == 1
    instructions = [text for text in systems if text != APPLICATION]
    assert sha256("\n".join(instructions).encode()).hexdigest() == expected_digest


def test_executor_mentions_local_filter_descriptions():
    instructions = " ".join(
        message.content
        for message in role_messages("executor")
        if message.role == "system"
    )
    assert "follow any filter_descriptions for their argument values" in instructions
