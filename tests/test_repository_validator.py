"""Tests for repository validation."""

from pathlib import Path

import pytest

from ai_core.memory.repository_validator import RepositoryValidator, RepositoryRejection


def test_validator_accepts_small_python_repository(tmp_path: Path) -> None:
    """Small Python repositories should pass validation."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("print('hello')", encoding="utf-8")
    (repo / "requirements.txt").write_text("fastapi", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is True
    assert result.file_count == 2
    assert result.framework == "Python"


def test_validator_detects_fastapi_repository(tmp_path: Path) -> None:
    """FastAPI repositories should be detected correctly."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("from fastapi import FastAPI\napp = FastAPI()", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is True
    assert result.framework == "Python/FastAPI"


def test_validator_rejects_too_many_files(tmp_path: Path) -> None:
    """Repositories exceeding file limit should be rejected."""
    repo = tmp_path / "repo"
    repo.mkdir()

    # Create more files than the limit
    for i in range(550):
        (repo / f"file{i}.py").write_text(f"# File {i}", encoding="utf-8")

    validator = RepositoryValidator(max_files=500)
    result = validator.validate(repo)

    assert result.valid is False
    assert "too many files" in result.reason.lower()
    assert result.file_count > 500


def test_validator_rejects_too_large_repository(tmp_path: Path) -> None:
    """Repositories exceeding size limit should be rejected."""
    repo = tmp_path / "repo"
    repo.mkdir()

    # Create a large file (2MB)
    large_content = "x" * (2 * 1024 * 1024)
    (repo / "large1.py").write_text(large_content, encoding="utf-8")
    (repo / "large2.py").write_text(large_content, encoding="utf-8")
    (repo / "large3.py").write_text(large_content, encoding="utf-8")

    validator = RepositoryValidator(max_total_size_mb=5)
    result = validator.validate(repo)

    assert result.valid is False
    assert "too large" in result.reason.lower()
    assert result.total_size_mb > 5


def test_validator_rejects_oversized_single_file(tmp_path: Path) -> None:
    """Files exceeding single file size limit should cause rejection."""
    repo = tmp_path / "repo"
    repo.mkdir()

    # Create a file larger than 500KB
    large_content = "x" * (600 * 1024)
    (repo / "huge.py").write_text(large_content, encoding="utf-8")

    validator = RepositoryValidator(max_single_file_size_kb=500)
    result = validator.validate(repo)

    assert result.valid is False
    assert "exceed" in result.reason.lower()
    assert "huge.py" in result.reason


def test_validator_rejects_non_python_repository(tmp_path: Path) -> None:
    """Non-Python repositories should be rejected in V1."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "index.html").write_text("<html></html>", encoding="utf-8")
    (repo / "style.css").write_text("body {}", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is False
    assert "not a Python project" in result.reason


def test_validator_ignores_venv_and_pycache(tmp_path: Path) -> None:
    """Validator should ignore .venv, __pycache__, etc."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("print('hello')", encoding="utf-8")

    # Create ignored directories
    venv = repo / ".venv"
    venv.mkdir()
    (venv / "lib.py").write_text("# ignored", encoding="utf-8")

    pycache = repo / "__pycache__"
    pycache.mkdir()
    (pycache / "main.pyc").write_text("# ignored", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is True
    assert result.file_count == 1  # Only main.py
    assert "main.py" in result.supported_files
    assert ".venv/lib.py" not in result.supported_files


def test_validator_tracks_unsupported_extensions(tmp_path: Path) -> None:
    """Validator should track files with unsupported extensions."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("print('hello')", encoding="utf-8")
    (repo / "data.csv").write_text("col1,col2", encoding="utf-8")
    (repo / "image.png").write_bytes(b"fake image")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is True
    assert result.file_count == 1  # Only main.py
    assert "data.csv" in result.rejected_files
    assert "image.png" in result.rejected_files


def test_validator_rejects_nonexistent_path(tmp_path: Path) -> None:
    """Validator should reject non-existent paths."""
    fake_path = tmp_path / "nonexistent"

    validator = RepositoryValidator()
    result = validator.validate(fake_path)

    assert result.valid is False
    assert "does not exist" in result.reason


def test_validator_rejects_file_as_repository(tmp_path: Path) -> None:
    """Validator should reject file paths (must be directory)."""
    file_path = tmp_path / "file.py"
    file_path.write_text("print('hello')", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(file_path)

    assert result.valid is False
    assert "not a directory" in result.reason


def test_repository_rejection_exception(tmp_path: Path) -> None:
    """RepositoryRejection should carry validation result."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file.txt").write_text("not python", encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    with pytest.raises(RepositoryRejection) as exc_info:
        if not result.valid:
            raise RepositoryRejection(result)

    assert exc_info.value.result.valid is False
    assert "not a Python project" in str(exc_info.value)


def test_validator_with_custom_limits(tmp_path: Path) -> None:
    """Validator should respect custom limits."""
    repo = tmp_path / "repo"
    repo.mkdir()

    for i in range(15):
        (repo / f"file{i}.py").write_text(f"# File {i}", encoding="utf-8")

    # Should fail with max_files=10
    validator = RepositoryValidator(max_files=10)
    result = validator.validate(repo)
    assert result.valid is False
    assert result.file_count == 15

    # Should pass with max_files=20
    validator = RepositoryValidator(max_files=20)
    result = validator.validate(repo)
    assert result.valid is True


def test_validator_supports_yaml_toml_json_files(tmp_path: Path) -> None:
    """Validator should support YAML, TOML, JSON, and other config files."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("print('hello')", encoding="utf-8")
    (repo / "config.yaml").write_text("key: value", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[tool.poetry]", encoding="utf-8")
    (repo / "data.json").write_text('{"key": "value"}', encoding="utf-8")

    validator = RepositoryValidator()
    result = validator.validate(repo)

    assert result.valid is True
    assert result.file_count == 4
    assert all(
        f in result.supported_files
        for f in ["main.py", "config.yaml", "pyproject.toml", "data.json"]
    )
