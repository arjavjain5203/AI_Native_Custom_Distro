from pathlib import Path
import time

import pytest

from ai_core.memory.vector_store import VectorStore
from ai_core.memory.repository_validator import RepositoryRejection


def test_vector_store_indexes_and_searches_repository(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "main.py").write_text("def create_user():\n    return 'ok'\n", encoding="utf-8")
    (repo / "notes.txt").write_text("docker setup instructions", encoding="utf-8")

    store = VectorStore(db_path=tmp_path / "vectors.db")
    indexed_count = store.index_repository(repo, force=True)
    results = store.search(repo, "create user function", limit=2)

    assert indexed_count == 2
    assert results
    assert results[0]["file_path"] == "main.py"
    assert "start_line" in results[0]
    assert "end_line" in results[0]


def test_vector_store_chunks_large_files(tmp_path: Path) -> None:
    """Large files should be split into multiple chunks."""
    repo = tmp_path / "repo"
    repo.mkdir()
    
    # Create a file with 120 lines
    lines = [f"def function_{i}():\n    pass\n" for i in range(60)]
    (repo / "large.py").write_text("".join(lines), encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    indexed_count = store.index_repository(repo, chunk_size=50, force=True)
    
    # Should create 3 chunks: L1-50, L51-100, L101-120
    assert indexed_count == 3


def test_vector_store_chunk_metadata(tmp_path: Path) -> None:
    """Chunks should have deterministic IDs with line ranges."""
    repo = tmp_path / "repo"
    repo.mkdir()
    
    # Create a file with 80 lines
    lines = [f"# Line {i}\n" for i in range(1, 81)]
    (repo / "test.py").write_text("".join(lines), encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    store.index_repository(repo, chunk_size=50, force=True)
    
    results = store.search(repo, "Line", limit=10)
    
    # Should have chunks with proper metadata
    assert len(results) == 2  # L1-50, L51-80
    
    chunk1 = next(r for r in results if r["chunk_id"] == "L1-50")
    assert chunk1["start_line"] == 1
    assert chunk1["end_line"] == 50
    
    chunk2 = next(r for r in results if r["chunk_id"] == "L51-80")
    assert chunk2["start_line"] == 51
    assert chunk2["end_line"] == 80


def test_vector_store_small_files_single_chunk(tmp_path: Path) -> None:
    """Small files should create a single chunk."""
    repo = tmp_path / "repo"
    repo.mkdir()
    
    (repo / "small.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    indexed_count = store.index_repository(repo, chunk_size=50, force=True)
    
    assert indexed_count == 1
    
    results = store.search(repo, "hello", limit=5)
    assert len(results) == 1
    assert results[0]["chunk_id"] == "L1-2"
    assert results[0]["start_line"] == 1
    assert results[0]["end_line"] == 2


def test_vector_store_freshness_checks_skip_unchanged_files(tmp_path: Path) -> None:
    """Freshness checks should skip unchanged files."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file1.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    (repo / "file2.py").write_text("def bar():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    # Initial index
    count1 = store.index_repository(repo, force=True)
    assert count1 == 2
    
    # Re-index without changes - should skip all files
    count2 = store.index_repository(repo, force=False)
    assert count2 == 0


def test_vector_store_freshness_detects_modified_files(tmp_path: Path) -> None:
    """Freshness checks should detect modified files."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file1.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    (repo / "file2.py").write_text("def bar():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    # Initial index
    store.index_repository(repo, force=True)
    
    # Wait to ensure mtime difference
    time.sleep(0.1)
    
    # Modify one file
    (repo / "file1.py").write_text("def foo():\n    return 'modified'\n", encoding="utf-8")
    
    # Re-index - should only re-index file1.py
    count = store.index_repository(repo, force=False)
    assert count == 1


def test_vector_store_freshness_detects_new_files(tmp_path: Path) -> None:
    """Freshness checks should detect new files."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file1.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    # Initial index
    store.index_repository(repo, force=True)
    assert store.get_indexed_file_count(repo) == 1
    
    # Add new file
    (repo / "file2.py").write_text("def bar():\n    pass\n", encoding="utf-8")
    
    # Re-index - should index new file
    count = store.index_repository(repo, force=False)
    assert count == 1
    assert store.get_indexed_file_count(repo) == 2


def test_vector_store_freshness_removes_deleted_files(tmp_path: Path) -> None:
    """Freshness checks should remove deleted files from index."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file1.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    (repo / "file2.py").write_text("def bar():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    # Initial index
    store.index_repository(repo, force=True)
    assert store.get_indexed_file_count(repo) == 2
    
    # Delete one file
    (repo / "file2.py").unlink()
    
    # Re-index - should remove deleted file from index
    store.index_repository(repo, force=False)
    assert store.get_indexed_file_count(repo) == 1


def test_vector_store_is_repository_indexed(tmp_path: Path) -> None:
    """Should detect if repository is indexed."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    assert store.is_repository_indexed(repo) is False
    
    store.index_repository(repo, force=True)
    
    assert store.is_repository_indexed(repo) is True


def test_vector_store_force_reindex(tmp_path: Path) -> None:
    """Force flag should re-index all files."""
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "file.py").write_text("def foo():\n    pass\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    # Initial index
    count1 = store.index_repository(repo, force=True)
    assert count1 == 1
    
    # Force re-index without changes
    count2 = store.index_repository(repo, force=True)
    assert count2 == 1


def test_vector_store_indexes_and_recalls_task_summaries_workspace_first(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    other_workspace = tmp_path / "other"
    workspace.mkdir()
    other_workspace.mkdir()

    store = VectorStore(db_path=tmp_path / "vectors.db")
    store.index_task_summary("task-1", str(workspace), "Completed: create a Flask app with auth")
    store.index_task_summary("task-2", str(other_workspace), "Completed: create a Django blog")
    store.index_task_summary("task-3", str(workspace), "Completed: add JWT authentication to Flask app")

    results = store.get_related_tasks("create similar Flask auth project", str(workspace), limit=3)

    assert [item["task_id"] for item in results[:2]] == ["task-1", "task-3"]
    assert all(set(item) == {"task_id", "summary"} for item in results)


def test_vector_store_rejects_non_python_repository(tmp_path: Path) -> None:
    """Non-Python repositories should be rejected during indexing."""
    repo = tmp_path / "node_project"
    repo.mkdir()
    (repo / "index.js").write_text("console.log('hello');", encoding="utf-8")
    (repo / "package.json").write_text('{"name": "test"}', encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    with pytest.raises(RepositoryRejection) as exc_info:
        store.index_repository(repo, force=True)
    
    assert "not a Python project" in str(exc_info.value)


def test_vector_store_rejects_oversized_repository(tmp_path: Path) -> None:
    """Oversized repositories should be rejected during indexing."""
    repo = tmp_path / "large_repo"
    repo.mkdir()
    
    # Create files exceeding size limit
    large_content = "x" * (20 * 1024 * 1024)  # 20MB
    for i in range(4):
        (repo / f"large{i}.py").write_text(large_content, encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    with pytest.raises(RepositoryRejection) as exc_info:
        store.index_repository(repo, force=True)
    
    assert "too large" in str(exc_info.value).lower()


def test_vector_store_rejects_too_many_files(tmp_path: Path) -> None:
    """Repositories with too many files should be rejected."""
    repo = tmp_path / "many_files"
    repo.mkdir()
    
    # Create more than 500 files
    for i in range(550):
        (repo / f"file{i}.py").write_text(f"# File {i}\n", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    
    with pytest.raises(RepositoryRejection) as exc_info:
        store.index_repository(repo, force=True)
    
    assert "too many files" in str(exc_info.value).lower()


def test_vector_store_validate_repository_method(tmp_path: Path) -> None:
    """validate_repository should return validation status and message."""
    # Valid repository
    valid_repo = tmp_path / "valid"
    valid_repo.mkdir()
    (valid_repo / "main.py").write_text("print('hello')", encoding="utf-8")
    
    store = VectorStore(db_path=tmp_path / "vectors.db")
    is_valid, message = store.validate_repository(valid_repo)
    
    assert is_valid is True
    assert "valid" in message.lower()
    assert "Python" in message
    
    # Invalid repository
    invalid_repo = tmp_path / "invalid"
    invalid_repo.mkdir()
    (invalid_repo / "index.html").write_text("<html></html>", encoding="utf-8")
    
    is_valid, message = store.validate_repository(invalid_repo)
    
    assert is_valid is False
    assert "not a Python project" in message


def test_vector_store_can_disable_validation(tmp_path: Path) -> None:
    """VectorStore can disable validation for testing purposes."""
    repo = tmp_path / "node_project"
    repo.mkdir()
    (repo / "index.js").write_text("console.log('hello');", encoding="utf-8")
    
    # With validation disabled, should not raise
    store = VectorStore(db_path=tmp_path / "vectors.db", validate_on_index=False)
    
    # Should not raise RepositoryRejection
    # (will index 0 files since no Python files, but won't reject)
    count = store.index_repository(repo, force=True)
    assert count == 0


