"""Regression tests for release-related GitHub Actions workflows."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast
import tomllib

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
DATABASE_MATRIX = [
    {
        "name": "PostgreSQL 18",
        "selector": "postgresql",
        "image": "postgres:18",
        "port": "5432",
        "user": "postgres",
        "driver": "psycopg[binary]>=3.3,<4",
        "health-command": "pg_isready -U postgres -d general_manager",
    },
    {
        "name": "MariaDB 11.8 LTS",
        "selector": "mariadb",
        "image": "mariadb:11.8",
        "port": "3306",
        "user": "root",
        "driver": "mysqlclient>=2.2,<3",
        "health-command": "healthcheck.sh --connect --innodb_initialized",
    },
]


def load_workflow(name: str) -> dict[str, Any]:
    """Load a workflow without YAML 1.1 coercing the ``on`` key to a boolean."""
    path = WORKFLOWS / name
    assert path.exists(), f"Expected workflow to exist: {path}"
    loaded = yaml.load(
        path.read_text(),
        Loader=yaml.BaseLoader,  # noqa: S506 - Preserve the workflow's `on` key.
    )
    assert isinstance(loaded, dict)
    return cast(dict[str, Any], loaded)


def run_commands(job: Mapping[str, Any]) -> str:
    """Join shell commands from a job's run steps for semantic assertions."""
    steps = cast(list[dict[str, Any]], job["steps"])
    return "\n".join(str(step["run"]) for step in steps if "run" in step)


def action_step(job: Mapping[str, Any], action: str) -> dict[str, Any]:
    """Return the step that invokes a specific action."""
    steps = cast(list[dict[str, Any]], job["steps"])
    return next(step for step in steps if step.get("uses") == action)


def step_by_id(job: Mapping[str, Any], step_id: str) -> dict[str, Any]:
    """Return the step with a specific workflow identifier."""
    steps = cast(list[dict[str, Any]], job["steps"])
    return next(step for step in steps if step.get("id") == step_id)


def assert_database_backend_caller(job: Mapping[str, Any]) -> None:
    """Assert a job calls the reusable database workflow with matrix inputs."""
    assert job["uses"] == "./.github/workflows/database-backend-tests.yml"
    assert {
        key: value for key, value in job["with"].items() if key != "include-experiments"
    } == {
        "python-version": "${{ matrix.python-version }}",
        "database-label": "${{ matrix.database.name }}",
        "database-selector": "${{ matrix.database.selector }}",
        "database-image": "${{ matrix.database.image }}",
        "database-port": "${{ matrix.database.port }}",
        "database-user": "${{ matrix.database.user }}",
        "database-driver": "${{ matrix.database.driver }}",
        "database-health-command": "${{ matrix.database.health-command }}",
    }


def test_quality_workflow_has_reusable_least_privilege_triggers() -> None:
    workflow = load_workflow("quality.yml")

    assert set(workflow["on"]) == {
        "pull_request",
        "workflow_call",
        "workflow_dispatch",
    }
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {
        "monitoring-runtime",
        "test",
        "test-core",
        "test-experiments",
        "coverage",
        "database-pr-gates",
        "database-release",
        "lint-and-mypy",
        "docs",
    }


def test_monitoring_runtime_job_requires_docker_and_read_only_checkout() -> None:
    workflow = load_workflow("quality.yml")
    job = workflow["jobs"]["monitoring-runtime"]

    assert job.get("permissions", workflow["permissions"]) == {"contents": "read"}
    assert job["runs-on"] == "ubuntu-latest"
    assert job["timeout-minutes"] == "10"
    assert "secrets" not in job
    assert "if" not in job
    assert job.get("continue-on-error", "false") == "false"
    assert action_step(job, "actions/checkout@v4")["with"] == {
        "persist-credentials": "false"
    }
    run_steps = [step for step in job["steps"] if "run" in step]
    assert [step["run"] for step in run_steps] == [
        "docker info",
        "python3 tests/packaging/smoke_example_monitoring.py -v",
    ]
    for step in job["steps"]:
        assert "if" not in step
        assert step.get("continue-on-error", "false") == "false"


def test_quality_test_job_preserves_supported_matrix_and_test_services() -> None:
    jobs = load_workflow("quality.yml")["jobs"]
    job = jobs["test-core"]

    assert job["strategy"]["matrix"] == {"python-version": ["3.12", "3.13", "3.14"]}
    assert job["services"]["meilisearch"] == {
        "image": "getmeili/meilisearch:v1.30.0",
        "ports": ["7700:7700"],
        "env": {"MEILI_NO_ANALYTICS": "true"},
        "options": (
            '--health-cmd="wget -qO- http://127.0.0.1:7700/health" '
            "--health-interval=5s --health-timeout=5s --health-retries=10"
        ),
    }

    commands = run_commands(job)
    assert 'pip install -e ".[file-upload-image]"' in commands
    assert "pip install pytest pytest-django pytest-cov meilisearch==0.40.0" in commands
    assert "--ignore=tests/experiments" in commands
    assert "--cov=general_manager --cov-report=" in commands
    gate = jobs["test"]
    assert gate["name"] == "🧪 Run Tests"
    assert gate["strategy"]["matrix"] == job["strategy"]["matrix"]
    assert gate["if"] == "${{ always() }}"
    assert set(gate["needs"]) == {"test-core", "test-experiments", "coverage"}
    for check in gate["needs"]:
        assert (
            f"needs.{check}.result == 'success'"
            in gate["steps"][0]["env"]["TESTS_PASSED"]
        )
    assert action_step(job, "actions/setup-python@v5")["with"] == {
        "python-version": "${{ matrix.python-version }}"
    }
    assert action_step(job, "actions/checkout@v4")["with"] == {
        "persist-credentials": "false"
    }
    assert action_step(
        jobs["coverage"],
        "codecov/codecov-action@e79a6962e0d4c0c17b229090214935d2e33f8354",
    )["with"] == {
        "files": "coverage.xml",
        "flags": "unittests",
        "version": "v11.2.7",
        "fail_ci_if_error": "false",
    }


def test_offline_experiments_run_once_on_the_minimum_python_version() -> None:
    jobs = load_workflow("quality.yml")["jobs"]
    experiments = jobs["test-experiments"]
    assert experiments["strategy"]["matrix"] == {"shard": ["first", "remaining"]}
    assert action_step(experiments, "actions/setup-python@v5")["with"] == {
        "python-version": "3.12"
    }
    assert "services" not in experiments
    cohort = experiments["env"]["FIRST_EXPERIMENT_SHARD"].split()
    assert len(set(cohort)) == len(cohort) > 0
    assert all(
        path.startswith("tests/experiments/") and (ROOT / path).is_file()
        for path in cohort
    )
    commands = run_commands(experiments)
    assert 'args+=("--ignore=$path")' in commands
    assert "args=(tests/experiments)" in commands
    assert 'args=("${split_files[@]}")' in commands
    assert 'pytest "${args[@]}" --cov=general_manager' in commands
    assert "coverage combine coverage-data" in run_commands(jobs["coverage"])


def test_database_backend_runner_preserves_services_and_test_contract() -> None:
    workflow = load_workflow("database-backend-tests.yml")

    assert workflow["on"] == {
        "workflow_call": {
            "inputs": {
                "include-experiments": {"default": "true", "type": "boolean"},
                "python-version": {"required": "true", "type": "string"},
                "database-label": {"required": "true", "type": "string"},
                "database-selector": {"required": "true", "type": "string"},
                "database-image": {"required": "true", "type": "string"},
                "database-port": {"required": "true", "type": "number"},
                "database-user": {"required": "true", "type": "string"},
                "database-driver": {"required": "true", "type": "string"},
                "database-health-command": {
                    "required": "true",
                    "type": "string",
                },
            }
        }
    }
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"backend-test"}

    job = workflow["jobs"]["backend-test"]
    assert job["name"] == "Backend test"
    assert job["runs-on"] == "ubuntu-latest"
    assert job["services"]["database"] == {
        "image": "${{ inputs.database-image }}",
        "ports": ["${{ inputs.database-port }}:${{ inputs.database-port }}"],
        "env": {
            "POSTGRES_DB": "general_manager",
            "POSTGRES_USER": "postgres",
            "POSTGRES_PASSWORD": "general_manager",
            "MARIADB_DATABASE": "general_manager",
            "MARIADB_ROOT_PASSWORD": "general_manager",
        },
        "options": (
            '--health-cmd="${{ inputs.database-health-command }}" '
            "--health-interval=5s --health-timeout=5s --health-retries=20"
        ),
    }
    assert job["services"]["workflow-broker"] == {
        "image": "${{ inputs.database-selector == 'postgresql' && 'redis:7.2-alpine' || '' }}",
        "ports": ["6379:6379"],
        "options": (
            '--health-cmd="redis-cli ping" '
            "--health-interval=5s --health-timeout=5s --health-retries=10"
        ),
    }
    assert job["services"]["meilisearch"] == {
        "image": "getmeili/meilisearch:v1.30.0",
        "ports": ["7700:7700"],
        "env": {"MEILI_NO_ANALYTICS": "true"},
        "options": (
            '--health-cmd="wget -qO- http://127.0.0.1:7700/health" '
            "--health-interval=5s --health-timeout=5s --health-retries=10"
        ),
    }

    assert action_step(job, "actions/checkout@v4")["with"] == {
        "persist-credentials": "false"
    }
    assert action_step(job, "actions/setup-python@v5")["with"] == {
        "python-version": "${{ inputs.python-version }}"
    }
    commands = run_commands(job)
    assert 'pip install -e ".[file-upload-image]"' in commands
    assert "pip install pytest pytest-django meilisearch==0.40.0" in commands
    assert 'pip install "${{ inputs.database-driver }}"' in commands

    broker_install = next(
        step
        for step in job["steps"]
        if step.get("name") == "Install Redis client for the workflow recovery smoke"
    )
    assert broker_install == {
        "name": "Install Redis client for the workflow recovery smoke",
        "if": "inputs.database-selector == 'postgresql'",
        "run": 'pip install "celery[redis]"',
    }

    test_step = next(
        step
        for step in job["steps"]
        if step.get("name") == "Run ${{ inputs.database-label }} backend test suite"
    )
    assert 'python -m pytest -m "not perf"' in test_step["run"]
    assert "args+=(--ignore=tests/experiments)" in test_step["run"]
    assert test_step["env"] == {
        "GENERAL_MANAGER_TEST_DATABASE": "${{ inputs.database-selector }}",
        "GENERAL_MANAGER_TEST_DATABASE_NAME": "general_manager",
        "GENERAL_MANAGER_TEST_SECONDARY_DATABASE_NAME": "general_manager_secondary",
        "GENERAL_MANAGER_TEST_DATABASE_USER": "${{ inputs.database-user }}",
        "GENERAL_MANAGER_TEST_DATABASE_PASSWORD": "general_manager",
        "GENERAL_MANAGER_TEST_DATABASE_HOST": "127.0.0.1",
        "GENERAL_MANAGER_TEST_DATABASE_PORT": "${{ inputs.database-port }}",
        "MEILISEARCH_URL": "http://127.0.0.1:7700",
        "INCLUDE_EXPERIMENTS": "${{ inputs.include-experiments }}",
        "GM_WORKFLOW_TEST_REDIS_URL": (
            "${{ inputs.database-selector == 'postgresql' && 'redis://127.0.0.1:6379/12' || '' }}"
        ),
    }


def test_quality_pr_database_caller_gates_pull_requests() -> None:
    job = load_workflow("quality.yml")["jobs"]["database-pr-gates"]

    assert job["name"] == (
        "🗄️ PR ${{ matrix.database.name }} / Python ${{ matrix.python-version }}"
    )
    assert job["if"] == "${{ github.event_name == 'pull_request' }}"
    assert job["strategy"] == {
        "fail-fast": "false",
        "matrix": {
            "python-version": ["3.14"],
            "database": DATABASE_MATRIX,
        },
    }
    assert_database_backend_caller(job)
    assert job["with"]["include-experiments"] == "false"


def test_quality_release_database_caller_covers_full_supported_matrix() -> None:
    job = load_workflow("quality.yml")["jobs"]["database-release"]

    assert job["name"] == (
        "🗄️ Release ${{ matrix.database.name }} / Python ${{ matrix.python-version }}"
    )
    assert job["if"] == "${{ github.event_name == 'push' }}"
    assert job["strategy"] == {
        "fail-fast": "false",
        "matrix": {
            "python-version": ["3.12", "3.13", "3.14"],
            "database": DATABASE_MATRIX,
        },
    }
    assert_database_backend_caller(job)
    assert "include-experiments" not in job["with"]


def test_quality_lint_job_runs_all_static_quality_gates() -> None:
    job = load_workflow("quality.yml")["jobs"]["lint-and-mypy"]
    commands = run_commands(job)

    assert job["name"] == "lint-and-mypy"
    assert action_step(job, "actions/checkout@v4")["with"] == {
        "persist-credentials": "false"
    }
    assert "ruff check --config pyproject.toml src tests scripts" in commands
    assert "ruff format --config pyproject.toml --check ." in commands
    assert "mypy --strict" in commands
    assert "pre-commit run --all-files" in commands


def test_quality_docs_job_builds_strictly_with_existing_toolchain() -> None:
    job = load_workflow("quality.yml")["jobs"]["docs"]

    assert job == {
        "name": "Build MkDocs",
        "uses": "./.github/workflows/docs-build.yml",
    }

    workflow = load_workflow("docs-build.yml")
    assert workflow["on"] == {
        "workflow_call": {
            "inputs": {
                "upload_pages_artifact": {
                    "description": "Upload the built site for GitHub Pages deployment",
                    "required": "false",
                    "type": "boolean",
                    "default": "false",
                }
            }
        }
    }
    assert workflow["permissions"] == {"contents": "read"}
    build_job = workflow["jobs"]["build"]
    assert action_step(build_job, "actions/checkout@v4")["with"] == {
        "fetch-depth": "0",
        "persist-credentials": "false",
    }
    assert action_step(build_job, "actions/setup-python@v5")["with"] == {
        "python-version": "3.12"
    }
    assert action_step(build_job, "actions/cache@v4")["with"] == {
        "path": "~/.cache/pip",
        "key": (
            "${{ runner.os }}-pip-${{ "
            "hashFiles('pyproject.toml', 'mkdocs.yml', 'requirements/*.txt') }}"
        ),
        "restore-keys": "${{ runner.os }}-pip-\n",
    }
    commands = run_commands(build_job)
    assert "pip install -e ." in commands
    assert (
        "pip install mkdocs-material mkdocstrings[python] pymdown-extensions"
        in commands
    )
    assert "pip install -r requirements/development.txt" in commands
    assert "mkdocs build --strict" in commands
    upload_step = action_step(build_job, "actions/upload-pages-artifact@v3")
    assert upload_step["if"] == "${{ inputs.upload_pages_artifact }}"
    assert upload_step["with"] == {"path": "./site"}


def test_quality_required_python_312_leg_validates_built_artifacts() -> None:
    job = load_workflow("quality.yml")["jobs"]["test-core"]
    steps = cast(list[dict[str, Any]], job["steps"])
    required_condition = (
        "${{ matrix.python-version == '3.12' && "
        "(github.event_name == 'pull_request' || "
        "github.event_name == 'workflow_dispatch') }}"
    )
    distribution_steps = [
        step_by_id(job, "build_distribution"),
        step_by_id(job, "validate_distribution"),
        step_by_id(job, "smoke_distribution"),
    ]

    assert all(step["if"] == required_condition for step in distribution_steps)
    assert steps.index(distribution_steps[0]) < steps.index(distribution_steps[1])
    assert steps.index(distribution_steps[1]) < steps.index(distribution_steps[2])

    commands = "\n".join(str(step["run"]) for step in distribution_steps)
    venv_python = "/tmp/general-manager-quality-venv/bin/python"  # noqa: S108
    assert "python -m pip install build twine==6.0.1" in commands
    assert "python -m build" in commands
    assert "twine check dist/*" in commands
    assert 'configuration["project"]["version"]' in commands
    assert (
        'python scripts/validate_distribution.py archives dist "$EXPECTED_VERSION"'
        in commands
    )
    assert (
        "WHEEL=\"$(find dist -maxdepth 1 -type f -name '*.whl' -print -quit)\""
        in commands
    )
    assert (
        "SDIST=\"$(find dist -maxdepth 1 -type f -name '*.tar.gz' -print -quit)\""
        in commands
    )
    assert "python -m venv /tmp/general-manager-quality-venv" in commands
    assert f'{venv_python} -m pip install "$WHEEL"' in commands
    assert "cd /tmp" in commands
    assert (
        f'{venv_python} "$GITHUB_WORKSPACE/scripts/validate_distribution.py" installed'
        in commands
    )
    dynamic_smoke = (
        f'{venv_python} "$GITHUB_WORKSPACE/tests/packaging/'
        'smoke_chat_eval_distribution.py" '
        '"$GITHUB_WORKSPACE/$WHEEL" "$GITHUB_WORKSPACE/$SDIST"'
    )
    onboarding_smoke = (
        f'{venv_python} "$GITHUB_WORKSPACE/tests/packaging/'
        'smoke_readme_onboarding.py" "$GITHUB_WORKSPACE"'
    )
    assert dynamic_smoke in commands
    assert onboarding_smoke in commands
    assert "-m general_manager.chat.evals" not in commands
    assert commands.index("python -m build") < commands.index("twine check dist/*")
    assert commands.index("twine check dist/*") < commands.index(
        "scripts/validate_distribution.py archives"
    )
    assert commands.index("scripts/validate_distribution.py archives") < commands.index(
        'scripts/validate_distribution.py" installed'
    )
    assert commands.index(
        'scripts/validate_distribution.py" installed'
    ) < commands.index("smoke_readme_onboarding.py")
    assert commands.index("smoke_readme_onboarding.py") < commands.index(
        "smoke_chat_eval_distribution.py"
    )


def test_legacy_test_and_lint_workflows_are_removed() -> None:
    assert not (WORKFLOWS / "test.yml").exists()
    assert not (WORKFLOWS / "lint.yml").exists()


def test_docs_workflow_builds_on_main_or_dispatch_and_deploys_push_only() -> None:
    workflow = load_workflow("docs.yml")

    assert workflow["on"] == {
        "push": {"branches": ["main"]},
        "workflow_dispatch": "",
    }
    assert workflow["permissions"] == {
        "contents": "read",
        "pages": "write",
        "id-token": "write",
    }
    assert set(workflow["jobs"]) == {"build", "deploy"}
    assert workflow["jobs"]["build"] == {
        "name": "Build MkDocs",
        "uses": "./.github/workflows/docs-build.yml",
        "with": {"upload_pages_artifact": "${{ github.event_name == 'push' }}"},
    }
    deploy_job = workflow["jobs"]["deploy"]
    assert deploy_job["needs"] == "build"
    assert deploy_job["if"] == "${{ github.event_name == 'push' }}"
    action_step(deploy_job, "actions/deploy-pages@v4")


def test_publish_workflow_runs_every_exact_sha_through_quality_and_release() -> None:
    workflow = load_workflow("publish.yml")

    assert workflow["on"] == {"push": {"branches": ["main"]}}
    assert workflow["permissions"] == {"contents": "read"}
    assert "concurrency" not in workflow
    assert set(workflow["jobs"]) == {
        "quality",
        "artifact",
        "release",
        "verify-publication",
    }
    assert workflow["jobs"]["quality"] == {"uses": "./.github/workflows/quality.yml"}
    assert workflow["jobs"]["artifact"]["needs"] == "quality"
    assert workflow["jobs"]["release"]["needs"] == "artifact"
    assert workflow["jobs"]["release"]["concurrency"] == {
        "group": "${{ github.workflow }}-${{ github.repository }}-release",
        "cancel-in-progress": "false",
        "queue": "max",
    }


def test_publish_artifact_job_builds_once_at_the_exact_commit() -> None:
    workflow = load_workflow("publish.yml")
    job = workflow["jobs"]["artifact"]
    steps = cast(list[dict[str, Any]], job["steps"])

    assert job["permissions"] == {"contents": "read"}
    assert job["outputs"] == {
        "released": "${{ steps.prepare.outputs.released || 'false' }}",
        "version": "${{ steps.prepare.outputs.version }}",
        "tag": "${{ steps.prepare.outputs.tag }}",
    }
    checkout = action_step(job, "actions/checkout@v4")
    assert checkout["with"] == {
        "ref": "${{ github.sha }}",
        "fetch-depth": "0",
        "persist-credentials": "false",
    }
    attach_branch = step_by_id(job, "attach_release_branch")
    assert str(attach_branch["run"]).strip() == (
        "set -euo pipefail\n"
        'git switch -C "$GITHUB_REF_NAME" "$GITHUB_SHA"\n'
        'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"'
    )
    assert action_step(job, "actions/setup-python@v5")["with"] == {
        "python-version": "3.12"
    }

    commands = run_commands(job)
    assert "python -m pip install --upgrade pip" in commands
    assert (
        "python -m pip install python-semantic-release==10.6.2 build twine==6.0.1"
    ) in commands
    prepare = step_by_id(job, "prepare")
    assert steps.index(checkout) < steps.index(attach_branch) < steps.index(prepare)
    assert prepare["env"] == {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
    prepare_command = str(prepare["run"])
    assert "semantic-release version" in prepare_command
    for flag in (
        "--no-commit",
        "--no-tag",
        "--no-push",
        "--no-vcs-release",
    ):
        assert flag in prepare_command
    assert "python -m build" not in commands


def test_publish_artifact_job_validates_before_uploading_sha_keyed_files() -> None:
    job = load_workflow("publish.yml")["jobs"]["artifact"]
    steps = cast(list[dict[str, Any]], job["steps"])
    released_condition = "${{ steps.prepare.outputs.released == 'true' }}"
    conditional_steps = [step for step in steps if step.get("if") == released_condition]

    assert len(conditional_steps) == 6
    commands = [str(step.get("run", "")) for step in conditional_steps]
    venv_python = "/tmp/general-manager-release-venv/bin/python"  # noqa: S108
    version_binding = conditional_steps[0]
    assert version_binding["env"] == {
        "EXPECTED_VERSION": "${{ steps.prepare.outputs.version }}"
    }
    assert "import os" in commands[0]
    assert "import tomllib" in commands[0]
    assert 'configuration["project"]["version"]' in commands[0]
    assert 'os.environ["EXPECTED_VERSION"]' in commands[0]
    assert commands[1].strip() == "twine check dist/*"
    archive_validation = conditional_steps[2]
    assert archive_validation["env"] == {
        "EXPECTED_VERSION": "${{ steps.prepare.outputs.version }}"
    }
    assert commands[2].strip() == (
        'python scripts/validate_distribution.py archives dist "$EXPECTED_VERSION"'
    )
    assert "python -m venv /tmp/general-manager-release-venv" in commands[3]
    assert (
        "WHEEL=\"$(find dist -maxdepth 1 -type f -name '*.whl' -print -quit)\""
        in commands[3]
    )
    assert (
        "SDIST=\"$(find dist -maxdepth 1 -type f -name '*.tar.gz' -print -quit)\""
        in commands[3]
    )
    assert f'{venv_python} -m pip install "$WHEEL"' in commands[3]
    assert "cd /tmp" in commands[3]
    assert (
        f'{venv_python} "$GITHUB_WORKSPACE/scripts/validate_distribution.py" installed'
    ) in commands[3]
    assert (
        f'{venv_python} "$GITHUB_WORKSPACE/tests/packaging/'
        'smoke_chat_eval_distribution.py" '
        '"$GITHUB_WORKSPACE/$WHEEL" "$GITHUB_WORKSPACE/$SDIST"'
    ) in commands[3]
    assert "-m general_manager.chat.evals" not in commands[3]
    assert commands[3].index('validate_distribution.py" installed') < commands[3].index(
        "smoke_chat_eval_distribution.py"
    )

    pypi_preflight = conditional_steps[4]
    assert pypi_preflight["env"] == {
        "EXPECTED_VERSION": "${{ steps.prepare.outputs.version }}"
    }
    assert str(pypi_preflight["run"]).strip() == (
        "python scripts/verify_pypi_artifacts.py "
        'GeneralManager "$EXPECTED_VERSION" dist'
    )

    upload = conditional_steps[5]
    assert upload["uses"] == "actions/upload-artifact@v4"
    assert upload["with"] == {
        "name": "validated-distributions-${{ github.sha }}",
        "path": "dist/*",
        "retention-days": "90",
        "if-no-files-found": "error",
    }


def test_publish_release_job_mutates_only_after_downloading_validated_files() -> None:
    workflow = load_workflow("publish.yml")
    job = workflow["jobs"]["release"]

    assert job["if"] == "${{ needs.artifact.outputs.released == 'true' }}"
    assert job["permissions"] == {"contents": "write"}
    checkout = action_step(job, "actions/checkout@v4")
    assert checkout["with"] == {
        "repository": "${{ github.repository }}",
        "ssh-key": "${{ secrets.SSH_DEPLOY_KEY }}",
        "ssh-strict": "true",
        "persist-credentials": "true",
        "fetch-depth": "0",
        "ref": "${{ github.sha }}",
    }

    commands = run_commands(job)
    assert 'git switch -C main "$GITHUB_SHA"' in commands
    assert (
        'git remote set-url origin "git@github.com:${GITHUB_REPOSITORY}.git"'
    ) in commands
    assert "git branch --set-upstream-to=origin/main main" in commands
    assert 'git config --global user.name "github-actions"' in commands
    assert (
        'git config --global user.email "actions@users.noreply.github.com"' in commands
    )
    assert action_step(job, "actions/setup-python@v5")["with"] == {
        "python-version": "3.12"
    }
    assert (
        "python -m pip install python-semantic-release==10.6.2 twine==6.0.1" in commands
    )
    assert "python -m build" not in commands

    download = action_step(job, "actions/download-artifact@v4")
    assert download["with"] == {
        "name": "validated-distributions-${{ github.sha }}",
        "path": "validated-dist",
    }
    final_release = step_by_id(job, "release")
    assert str(final_release["run"]).strip() == (
        "semantic-release version --skip-build"
    )
    assert final_release["env"] == {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}
    assert final_release["continue-on-error"] == "true"

    verify = step_by_id(job, "verify_release")
    assert verify["env"] == {
        "EXPECTED_VERSION": "${{ needs.artifact.outputs.version }}",
        "EXPECTED_TAG": "${{ needs.artifact.outputs.tag }}",
        "ACTUAL_VERSION": "${{ steps.release.outputs.version }}",
        "ACTUAL_TAG": "${{ steps.release.outputs.tag }}",
        "PSR_RELEASED": "${{ steps.release.outputs.released }}",
        "PSR_COMMIT_SHA": "${{ steps.release.outputs.commit_sha }}",
        "GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}",
    }
    verify_command = str(verify["run"])
    assert (
        'git fetch --force origin "refs/tags/$EXPECTED_TAG:'
        'refs/tags/$EXPECTED_TAG"' in verify_command
    )
    assert 'TAG_COMMIT="$(git rev-parse "$EXPECTED_TAG^{commit}")"' in verify_command
    assert '[ "$RELEASE_PARENTS" = "$GITHUB_SHA" ] || return 1' in verify_command
    assert "git diff-tree --no-commit-id --name-only -r" in verify_command
    assert '[ -n "$RELEASE_FILES" ] || return 1' in verify_command
    assert "tomllib.loads" in verify_command
    assert '[ "$TAG_VERSION" = "$EXPECTED_VERSION" ] || return 1' in verify_command
    assert 'awk -v heading="## $EXPECTED_TAG "' in verify_command
    assert 'test "$PSR_COMMIT_SHA" = "$TAG_COMMIT"' in verify_command
    assert 'if [ "$PSR_RELEASED" = "true" ]' in verify_command
    assert 'test -n "$PSR_COMMIT_SHA"' in verify_command
    released_commit_check = """if [ "$PSR_RELEASED" = "true" ]; then
  test -n "$PSR_COMMIT_SHA"
  test "$PSR_COMMIT_SHA" = "$TAG_COMMIT"
fi"""
    assert released_commit_check in verify_command
    assert 'if [ -n "$PSR_COMMIT_SHA" ]' not in verify_command
    assert 'gh release view "$EXPECTED_TAG"' in verify_command
    assert "gh release create" in verify_command
    assert "--verify-tag" in verify_command
    assert "--generate-notes" in verify_command
    assert 'test "$EXPECTED_VERSION" = "$ACTUAL_VERSION"' in verify_command
    assert 'test "$EXPECTED_TAG" = "$ACTUAL_TAG"' in verify_command

    steps = cast(list[dict[str, Any]], job["steps"])
    pre_upload = step_by_id(job, "verify_pypi_before")
    publish = step_by_id(job, "publish_pypi")
    verification_job = workflow["jobs"]["verify-publication"]
    post_upload = step_by_id(verification_job, "verify_pypi_after")
    assert steps.index(final_release) < steps.index(verify)
    assert steps.index(verify) < steps.index(pre_upload)
    assert steps.index(pre_upload) < steps.index(publish)
    assert "verify_pypi_after" not in [step.get("id") for step in steps]
    assert verification_job["needs"] == ["artifact", "release"]
    assert verification_job["if"] == "${{ needs.artifact.outputs.released == 'true' }}"
    assert verification_job["runs-on"] == "ubuntu-latest"
    assert verification_job["permissions"] == {"contents": "read"}
    assert action_step(verification_job, "actions/setup-python@v5")["with"] == {
        "python-version": "3.12"
    }
    assert action_step(verification_job, "actions/checkout@v4")["with"] == {
        "ref": "${{ github.sha }}",
        "persist-credentials": "false",
    }
    assert action_step(verification_job, "actions/download-artifact@v4")["with"] == {
        "name": "validated-distributions-${{ github.sha }}",
        "path": "validated-dist",
    }
    assert len(verification_job["steps"]) == 4

    assert pre_upload["env"] == {
        "EXPECTED_VERSION": "${{ needs.artifact.outputs.version }}"
    }
    assert str(pre_upload["run"]).strip() == (
        "python scripts/verify_pypi_artifacts.py "
        'GeneralManager "$EXPECTED_VERSION" validated-dist'
    )
    assert str(publish["run"]).strip() == (
        "twine upload --non-interactive --skip-existing validated-dist/*"
    )
    assert post_upload["env"] == pre_upload["env"]
    assert str(post_upload["run"]).strip() == (
        "python scripts/verify_pypi_artifacts.py "
        'GeneralManager "$EXPECTED_VERSION" validated-dist --require-all'
        " --wait-seconds 900"
    )
    assert post_upload["timeout-minutes"] == "17"
    assert not post_upload.get("continue-on-error", False)
    assert "twine upload dist/*" not in commands
    assert "semantic-release changelog" not in commands
    assert "git describe --tags" not in commands
    assert publish["env"] == {
        "TWINE_USERNAME": "__token__",
        "TWINE_PASSWORD": "${{ secrets.PYPI_API_TOKEN }}",
    }

    write_jobs = {
        name
        for name, candidate in workflow["jobs"].items()
        if candidate.get("permissions", {}).get("contents") == "write"
    }
    assert write_jobs == {"release"}


def test_publish_release_recovers_a_verified_branch_push_when_tag_is_missing() -> None:
    job = load_workflow("publish.yml")["jobs"]["release"]
    verify_command = str(step_by_id(job, "verify_release")["run"])

    fetch_main = 'git fetch origin "+refs/heads/main:refs/remotes/origin/main"'
    inspect_remote_tag = (
        'git ls-remote --exit-code --refs origin "refs/tags/$EXPECTED_TAG"'
    )
    ancestor_check = 'git merge-base --is-ancestor "$GITHUB_SHA" origin/main'
    assert fetch_main in verify_command
    assert ancestor_check in verify_command
    assert inspect_remote_tag in verify_command
    assert verify_command.index(fetch_main) < verify_command.index(ancestor_check)
    assert verify_command.index(ancestor_check) < verify_command.index(
        inspect_remote_tag
    )
    assert 'case "$REMOTE_TAG_STATUS" in' in verify_command
    assert "2)" in verify_command
    assert "*)" in verify_command
    validate_trigger = 'if validate_release_commit "$GITHUB_SHA"; then'
    use_trigger = 'CANDIDATE_COMMIT="$GITHUB_SHA"'
    assert validate_trigger in verify_command
    assert use_trigger in verify_command
    assert ancestor_check in verify_command
    assert verify_command.index(ancestor_check) < verify_command.index(validate_trigger)
    assert verify_command.index(validate_trigger) < verify_command.index(use_trigger)
    assert (
        'git rev-list --first-parent --reverse "$GITHUB_SHA..origin/main"'
        in verify_command
    )

    validate_candidate = 'validate_release_commit "$CANDIDATE_COMMIT"'
    create_tag = (
        'git tag --annotate --force --message "$EXPECTED_TAG" '
        '"$EXPECTED_TAG" "$CANDIDATE_COMMIT"'
    )
    push_tag = 'git push origin "refs/tags/$EXPECTED_TAG"'
    refetch_tag = (
        'git fetch --force origin "refs/tags/$EXPECTED_TAG:refs/tags/$EXPECTED_TAG"'
    )
    validate_remote_tag = 'validate_release_commit "$TAG_COMMIT"'
    assert validate_candidate in verify_command
    assert create_tag in verify_command
    assert push_tag in verify_command
    assert refetch_tag in verify_command
    assert validate_remote_tag in verify_command
    assert verify_command.index(validate_candidate) < verify_command.index(create_tag)
    assert verify_command.index(create_tag) < verify_command.index(push_tag)
    assert verify_command.index(push_tag) < verify_command.rindex(refetch_tag)
    assert verify_command.rindex(refetch_tag) < verify_command.index(
        validate_remote_tag
    )
    assert 'TAG_PUSH_STATUS="$?"' in verify_command
    assert '[ "$RELEASE_PARENTS" = "$GITHUB_SHA" ] || return 1' in verify_command
    assert '[ -n "$RELEASE_FILES" ] || return 1' in verify_command
    assert '[ "$TAG_VERSION" = "$EXPECTED_VERSION" ] || return 1' in verify_command


def test_publish_release_accepts_a_tag_on_the_prestamped_trigger() -> None:
    job = load_workflow("publish.yml")["jobs"]["release"]
    verify_command = str(step_by_id(job, "verify_release")["run"])

    version_check = '[ "$TAG_VERSION" = "$EXPECTED_VERSION" ] || return 1'
    changelog_check = 'awk -v heading="## $EXPECTED_TAG "'
    trigger_shape = 'if [ "$RELEASE_COMMIT" = "$GITHUB_SHA" ]; then'
    release_ancestry = (
        'git merge-base --is-ancestor "$RELEASE_COMMIT" origin/main || return 1'
    )
    assert release_ancestry in verify_command
    assert version_check in verify_command
    assert changelog_check in verify_command
    assert trigger_shape in verify_command
    assert verify_command.index(release_ancestry) < verify_command.index(trigger_shape)
    assert verify_command.index(version_check) < verify_command.index(trigger_shape)
    assert verify_command.index(changelog_check) < verify_command.index(trigger_shape)
    assert "return 0" in verify_command[verify_command.index(trigger_shape) :]


def test_publish_release_child_requires_a_nonempty_allowed_file_subset() -> None:
    job = load_workflow("publish.yml")["jobs"]["release"]
    verify_command = str(step_by_id(job, "verify_release")["run"])

    assert '[ -n "$RELEASE_FILES" ] || return 1' in verify_command
    assert "while IFS= read -r RELEASE_FILE; do" in verify_command
    assert "CHANGELOG.md|pyproject.toml)" in verify_command
    assert "*) return 1 ;;" in verify_command
    assert 'done <<< "$RELEASE_FILES"' in verify_command


def test_semantic_release_keeps_build_as_its_only_publish_artifact_path() -> None:
    configuration = tomllib.loads((ROOT / "pyproject.toml").read_text())
    semantic_release = configuration["tool"]["semantic_release"]

    assert semantic_release["build_command"] == "python -m build"
    assert "upload_to_pypi" not in semantic_release
    assert "upload_to_release" not in semantic_release
    assert "upload_to_repository" not in semantic_release

    publish_workflow = (WORKFLOWS / "publish.yml").read_text()
    assert "python -m build" not in publish_workflow
