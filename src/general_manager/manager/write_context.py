"""Operation-local metadata during canonical GeneralManager writes."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from general_manager.manager.general_manager import GeneralManager


@dataclass(frozen=True)
class ManagerWriteContext:
    """Trusted metadata supplied by the canonical manager write, not its payload."""

    action: Literal["create", "update", "delete"]
    manager_class: type[GeneralManager]
    instance: GeneralManager | None
    actor_id: int | None
    ignore_permission: bool
    database_alias: str | None


@dataclass
class _ActiveWrite:
    context: ManagerWriteContext
    active: bool = True


_active_write: ContextVar[_ActiveWrite | None] = ContextVar(
    "general_manager_active_write", default=None
)


def current_manager_write() -> ManagerWriteContext | None:
    """Return the innermost active canonical write, including in relation signals."""
    active = _active_write.get()
    return active.context if active is not None and active.active else None


@contextmanager
def _bind_manager_write(
    context: ManagerWriteContext,
) -> Iterator[ManagerWriteContext]:
    active = _ActiveWrite(context)
    token = _active_write.set(active)
    try:
        yield context
    finally:
        active.active = False
        _active_write.reset(token)
