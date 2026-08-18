"""Tests for FastAPI fixture project."""

from pathlib import Path

import pytest

from ai_core.memory.repository_validator import RepositoryValidator
from ai_core.memory.vector_store import VectorStore


def test_fastapi_fixture_exists() -> None:
    """FastAPI fixture project should exist."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    assert fixture_path.exists()
    assert fixture_path.is_dir()
    
    # Check key files
    assert (fixture_path / "main.py").exists()
    assert (fixture_path / "models.py").exists()
    assert (fixture_path / "database.py").exists()
    assert (fixture_path / "utils.py").exists()
    assert (fixture_path / "config.py").exists()
    assert (fixture_path / "requirements.txt").exists()
    assert (fixture_path / "README.md").exists()


def test_fastapi_fixture_passes_validation() -> None:
    """FastAPI fixture should pass repository validation."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    validator = RepositoryValidator()
    result = validator.validate(fixture_path)
    
    assert result.valid is True
    assert result.framework == "Python/FastAPI"
    assert result.file_count <= 10  # Small fixture project
    assert result.total_size_mb < 1  # Should be tiny


def test_fastapi_fixture_can_be_indexed(tmp_path: Path) -> None:
    """FastAPI fixture should be indexable."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    store = VectorStore(db_path=tmp_path / "test_vectors.db")
    chunk_count = store.index_repository(fixture_path, force=True)
    
    # Should have multiple chunks from the Python files
    assert chunk_count > 0
    assert store.is_repository_indexed(fixture_path)
    assert store.get_indexed_file_count(fixture_path) >= 5


def test_fastapi_fixture_search_finds_user_endpoint(tmp_path: Path) -> None:
    """Should be able to search for user endpoints."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    store = VectorStore(db_path=tmp_path / "test_vectors.db")
    store.index_repository(fixture_path, force=True)
    
    # Search for user creation functionality
    results = store.search(fixture_path, "create user endpoint", limit=5)
    
    assert len(results) > 0
    # Should find main.py since it has create_user function
    assert any("main.py" in r["file_path"] for r in results)


def test_fastapi_fixture_search_finds_models(tmp_path: Path) -> None:
    """Should be able to search for Pydantic models."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    store = VectorStore(db_path=tmp_path / "test_vectors.db")
    store.index_repository(fixture_path, force=True)
    
    # Search for model definitions
    results = store.search(fixture_path, "pydantic model user", limit=5)
    
    assert len(results) > 0
    # Should find models.py
    assert any("models.py" in r["file_path"] for r in results)


def test_fastapi_fixture_has_bounded_chunks(tmp_path: Path) -> None:
    """Fixture files should be split into bounded chunks."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    store = VectorStore(db_path=tmp_path / "test_vectors.db")
    store.index_repository(fixture_path, chunk_size=50, force=True)
    
    # Search for any content
    results = store.search(fixture_path, "fastapi", limit=20)
    
    # Verify chunks have line range metadata
    for result in results:
        assert "start_line" in result
        assert "end_line" in result
        assert "chunk_id" in result
        assert result["start_line"] > 0
        assert result["end_line"] >= result["start_line"]
        # Chunk ID should follow L{start}-{end} pattern
        assert result["chunk_id"].startswith("L")
        assert "-" in result["chunk_id"]


def test_fastapi_fixture_file_structure() -> None:
    """Verify fixture has expected file structure."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    
    files = [f.name for f in fixture_path.iterdir() if f.is_file()]
    
    # Should have Python files
    python_files = [f for f in files if f.endswith(".py")]
    assert len(python_files) >= 5
    
    # Should have configuration files
    assert "requirements.txt" in files or "pyproject.toml" in files
    assert "README.md" in files
