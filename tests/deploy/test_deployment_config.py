"""Deployment configuration smoke tests (no Docker required)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_docker_compose_defines_core_services() -> None:
    compose = (REPO_ROOT / "docker" / "docker-compose.yml").read_text()
    for service in ("api", "postgres", "redis", "worker", "beat"):
        assert f"  {service}:" in compose
    assert "ports:" in compose
    assert '"8000:8000"' in compose


def test_ci_workflow_runs_lint_and_tests() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "ruff check" in workflow
    assert "pytest" in workflow
    assert "docker/Dockerfile" in workflow


def test_release_workflow_publishes_on_tags() -> None:
    workflow = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text()
    assert "tags:" in workflow
    assert "ghcr.io" in workflow
    assert "push: true" in workflow


def test_dockerignore_excludes_dev_artifacts() -> None:
    dockerignore = (REPO_ROOT / ".dockerignore").read_text()
    assert ".venv" in dockerignore
    assert "tests/" in dockerignore
    assert ".env" in dockerignore
