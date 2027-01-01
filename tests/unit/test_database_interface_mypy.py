"""Integration contracts for the opt-in DatabaseInterface MyPy plugin."""

from pathlib import Path
import re

from mypy import api

ROOT = Path(__file__).resolve().parents[2]

SOURCE = """\
from datetime import datetime
from django.db import models
from general_manager.interface import DatabaseInterface


class Arrival:
    seen_at: datetime | None

    class Interface(DatabaseInterface):
        todo = models.ForeignKey("todo.Todo", on_delete=models.CASCADE)
        seen_at = models.DateTimeField(null=True, blank=True)


def domain_annotation_is_still_checked(arrival: Arrival) -> int:
    return arrival.seen_at
"""

INVALID = """\
from django.db import models
from general_manager.interface import DatabaseInterface


class Interface(DatabaseInterface):
    todo = models.ForeignKey("todo.Todo", on_delete=123)


class Plain:
    todo = models.ForeignKey("todo.Todo", on_delete=models.CASCADE)
"""


def check_source(
    tmp_path: Path, source: str, *, plugin: bool, basename: str = "consumer"
) -> tuple[str, str, int]:
    config = tmp_path / "mypy.ini"
    config.write_text(
        "[mypy]\n"
        "python_version = 3.12\n"
        f"mypy_path = {ROOT / 'src'}\n"
        "follow_imports = silent\n"
        "ignore_missing_imports = True\n"
        "show_error_codes = True\n"
        + ("plugins = general_manager.mypy_plugin\n" if plugin else ""),
        encoding="utf-8",
    )
    consumer = tmp_path / f"{basename}.py"
    consumer.write_text(source, encoding="utf-8")
    return api.run(
        [
            "--config-file",
            str(config),
            "--cache-dir",
            str(tmp_path / "cache"),
            str(consumer),
        ]
    )


def test_plugin_keeps_domain_annotation_checks(tmp_path: Path) -> None:
    plain, no_error, status = check_source(tmp_path, SOURCE, plugin=False)
    assert status == 1, (plain, no_error)
    assert "[return-value]" in plain
    assert "[var-annotated]" in plain

    output, errors, status = check_source(tmp_path, SOURCE, plugin=True)
    assert status == 1, (output, errors)
    assert not errors
    assert "[return-value]" in output
    assert "[var-annotated]" not in output


def test_plugin_does_not_change_invalid_field_arguments(tmp_path: Path) -> None:
    baseline, baseline_errors, baseline_status = check_source(
        tmp_path, INVALID, plugin=False
    )
    output, errors, status = check_source(tmp_path, INVALID, plugin=True)
    assert (output, errors, status) == (baseline, baseline_errors, baseline_status)
    assert status == 1 and not errors
    assert "ForeignKey" in output and (
        "[call-overload]" in output or "[arg-type]" in output
    )
    assert "consumer.py:10:" in output and "[var-annotated]" in output


def test_preserves_generic_context_explicit_arguments_and_method_scope(
    tmp_path: Path,
) -> None:
    source = """\
from typing import TypeVar, Generic, Never, assert_type
from django.db import models
from general_manager.interface import DatabaseInterface

T = TypeVar("T")
ReadOnly = models.Field[Never, str]
class Interface(DatabaseInterface, Generic[T]):
    typed: models.Field[T, T] = models.Field()
    contextual: models.Field[Never, Never] = models.Field()
    aliased = ReadOnly()
    assert_type(aliased, models.Field[Never, str])
    direct = models.Field[Never, str]()
    assert_type(direct, models.Field[Never, str])
    explicit = models.Field[str, str]()
    assert_type(explicit, models.Field[str, str])
    def method(self) -> None:
        local = models.ForeignKey("app.Model", on_delete=models.CASCADE)
"""
    output, errors, status = check_source(tmp_path, source, plugin=True)
    assert status == 1 and not errors, (output, errors)
    assert output.count("error:") == 1, output
    assert 'Need type annotation for "local"' in output


def test_defers_to_django_stubs_field_hooks_in_either_order() -> None:
    from mypy.options import Options
    from general_manager.mypy_plugin import DatabaseInterfacePlugin

    for plugins in (
        ["general_manager.mypy_plugin", "mypy_django_plugin.main"],
        ["mypy_django_plugin.main:plugin", "general_manager.mypy_plugin"],
    ):
        options = Options()
        options.plugins = plugins
        assert (
            DatabaseInterfacePlugin(options).get_function_hook(
                "django.db.models.fields.CharField"
            )
            is None
        )


def test_documented_skip_overrides_resolve_both_public_imports(tmp_path: Path) -> None:
    guide = (ROOT / "docs/howto/type_database_interface_fields.md").read_text(
        encoding="utf-8"
    )
    settings, overrides = re.findall(r"```toml\n(.*?)```", guide, re.DOTALL)
    config = tmp_path / "pyproject.toml"
    config.write_text(
        settings
        + 'follow_imports = "skip"\n'
        + f'mypy_path = ["{(ROOT / "src").as_posix()}"]\n'
        + overrides,
        encoding="utf-8",
    )
    source = re.findall(r"```python\n(.*?)```", guide, re.DOTALL)[0]
    root = tmp_path / "root_consumer.py"
    interface = tmp_path / "interface_consumer.py"
    root.write_text(source, encoding="utf-8")
    interface.write_text(
        source.replace(
            "from general_manager import", "from general_manager.interface import"
        ),
        encoding="utf-8",
    )
    output, errors, status = api.run(
        [
            "--config-file",
            str(config),
            "--cache-dir",
            str(tmp_path / "cache"),
            str(root),
            str(interface),
        ]
    )
    assert status == 0, (output, errors)
