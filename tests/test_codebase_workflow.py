"""Acceptance tests for complete codebase workflow."""

from pathlib import Path
import shutil
import time

import pytest

from ai_core.memory.repository_validator import RepositoryValidator, RepositoryRejection
from ai_core.memory.vector_store import VectorStore


@pytest.fixture
def fastapi_project(tmp_path: Path) -> Path:
    """Copy FastAPI fixture to temporary directory for modification tests."""
    fixture_path = Path(__file__).parent / "fixtures" / "fastapi_project"
    project_path = tmp_path / "project"
    shutil.copytree(fixture_path, project_path)
    return project_path


@pytest.fixture
def vector_store(tmp_path: Path) -> VectorStore:
    """Create a VectorStore instance for testing."""
    return VectorStore(db_path=tmp_path / "vectors.db")


class TestRepositoryValidationWorkflow:
    """Test repository validation workflow."""

    def test_accept_valid_python_fastapi_repository(self, fastapi_project: Path) -> None:
        """Valid Python/FastAPI repositories should be accepted."""
        validator = RepositoryValidator()
        result = validator.validate(fastapi_project)

        assert result.valid is True
        assert "Python/FastAPI" in result.framework
        assert result.file_count > 0
        assert result.total_size_mb < 50

    def test_reject_repository_with_too_many_files(self, tmp_path: Path) -> None:
        """Repositories with too many files should be rejected."""
        repo = tmp_path / "large_repo"
        repo.mkdir()

        # Create 600 Python files
        for i in range(600):
            (repo / f"file{i}.py").write_text(f"# File {i}\n", encoding="utf-8")

        validator = RepositoryValidator(max_files=500)
        result = validator.validate(repo)

        assert result.valid is False
        assert "too many files" in result.reason.lower()

    def test_reject_non_python_repository(self, tmp_path: Path) -> None:
        """Non-Python repositories should be rejected."""
        repo = tmp_path / "node_project"
        repo.mkdir()
        (repo / "index.js").write_text("console.log('hello');", encoding="utf-8")
        (repo / "package.json").write_text('{"name": "test"}', encoding="utf-8")

        validator = RepositoryValidator()
        result = validator.validate(repo)

        assert result.valid is False
        assert "not a Python project" in result.reason

    def test_reject_oversized_repository(self, tmp_path: Path) -> None:
        """Oversized repositories should be rejected."""
        repo = tmp_path / "large_repo"
        repo.mkdir()

        # Create files totaling > 50MB
        large_content = "x" * (10 * 1024 * 1024)  # 10MB each
        for i in range(6):
            (repo / f"large{i}.py").write_text(large_content, encoding="utf-8")

        validator = RepositoryValidator(max_total_size_mb=50)
        result = validator.validate(repo)

        assert result.valid is False
        assert "too large" in result.reason.lower()


class TestIndexingWorkflow:
    """Test repository indexing workflow."""

    def test_initial_indexing_creates_chunks(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Initial indexing should create bounded chunks."""
        chunk_count = vector_store.index_repository(fastapi_project, force=True)

        assert chunk_count > 0
        assert vector_store.is_repository_indexed(fastapi_project)
        assert vector_store.get_indexed_file_count(fastapi_project) >= 5

    def test_incremental_indexing_skips_unchanged_files(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Incremental indexing should skip unchanged files."""
        # Initial index
        initial_count = vector_store.index_repository(fastapi_project, force=True)
        assert initial_count > 0

        # Incremental index without changes
        incremental_count = vector_store.index_repository(fastapi_project, force=False)
        assert incremental_count == 0

    def test_incremental_indexing_detects_modified_files(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Incremental indexing should detect and re-index modified files."""
        # Initial index
        vector_store.index_repository(fastapi_project, force=True)

        # Wait to ensure mtime difference
        time.sleep(0.1)

        # Modify a file
        main_py = fastapi_project / "main.py"
        content = main_py.read_text(encoding="utf-8")
        main_py.write_text(content + "\n# Modified\n", encoding="utf-8")

        # Incremental index should re-index only main.py
        incremental_count = vector_store.index_repository(fastapi_project, force=False)
        assert incremental_count > 0

    def test_indexing_creates_bounded_chunks_with_metadata(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Indexed chunks should have line range metadata."""
        vector_store.index_repository(fastapi_project, chunk_size=30, force=True)

        results = vector_store.search(fastapi_project, "user", limit=10)
        assert len(results) > 0

        for result in results:
            assert "file_path" in result
            assert "chunk_id" in result
            assert "start_line" in result
            assert "end_line" in result
            assert "content" in result
            assert result["start_line"] > 0
            assert result["end_line"] >= result["start_line"]

    def test_force_reindex_recreates_all_chunks(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Force reindex should recreate all chunks."""
        # Initial index
        count1 = vector_store.index_repository(fastapi_project, force=True)

        # Force reindex should index same number of chunks
        count2 = vector_store.index_repository(fastapi_project, force=True)
        assert count2 == count1


class TestRetrievalWorkflow:
    """Test code retrieval workflow."""

    def test_retrieve_relevant_user_endpoint_code(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Should retrieve relevant code for user endpoint queries."""
        vector_store.index_repository(fastapi_project, force=True)

        results = vector_store.search(
            fastapi_project, "create user endpoint POST", limit=5
        )

        assert len(results) > 0
        # Should find main.py which has the create_user endpoint
        main_results = [r for r in results if "main.py" in r["file_path"]]
        assert len(main_results) > 0
        # Content should contain relevant code
        assert any("create_user" in r["content"] for r in main_results)

    def test_retrieve_pydantic_models(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Should retrieve Pydantic model definitions."""
        vector_store.index_repository(fastapi_project, force=True)

        results = vector_store.search(
            fastapi_project, "user model pydantic BaseModel", limit=5
        )

        assert len(results) > 0
        # Should find models.py
        model_results = [r for r in results if "models.py" in r["file_path"]]
        assert len(model_results) > 0

    def test_retrieve_utility_functions(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Should retrieve utility functions."""
        vector_store.index_repository(fastapi_project, force=True)

        results = vector_store.search(
            fastapi_project, "email validation utility", limit=5
        )

        assert len(results) > 0
        # Should find utils.py
        util_results = [r for r in results if "utils.py" in r["file_path"]]
        assert len(util_results) > 0

    def test_retrieve_configuration(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Should retrieve configuration code."""
        vector_store.index_repository(fastapi_project, force=True)

        results = vector_store.search(fastapi_project, "settings configuration", limit=5)

        assert len(results) > 0
        # Should find config.py
        config_results = [r for r in results if "config.py" in r["file_path"]]
        assert len(config_results) > 0

    def test_retrieval_returns_chunks_not_full_files(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Retrieval should return bounded chunks, not full files."""
        vector_store.index_repository(fastapi_project, chunk_size=50, force=True)

        results = vector_store.search(fastapi_project, "fastapi", limit=10)

        for result in results:
            # Each result should be a bounded chunk
            lines = result["content"].count("\n")
            # Chunks should be <= 50 lines (chunk_size)
            assert lines <= 50
            # Verify line range metadata
            line_range = result["end_line"] - result["start_line"] + 1
            assert line_range <= 50


class TestModificationWorkflow:
    """Test bounded modification workflow."""

    def test_modify_single_function_preserves_rest_of_file(
        self, fastapi_project: Path
    ) -> None:
        """Modifying a single function should preserve the rest of the file."""
        main_py = fastapi_project / "main.py"
        original_content = main_py.read_text(encoding="utf-8")
        original_lines = original_content.splitlines()

        # Find the health_check function
        health_start = None
        for i, line in enumerate(original_lines):
            if "def health_check" in line:
                health_start = i
                break

        assert health_start is not None

        # Modify only the health_check function
        modified_lines = original_lines.copy()
        # Change the return statement
        for i in range(health_start, len(modified_lines)):
            if 'return {"status": "healthy"}' in modified_lines[i]:
                modified_lines[i] = '    return {"status": "healthy", "version": "1.0.0"}'
                break

        modified_content = "\n".join(modified_lines) + "\n"
        main_py.write_text(modified_content, encoding="utf-8")

        # Verify modification
        new_content = main_py.read_text(encoding="utf-8")
        assert '"version": "1.0.0"' in new_content
        # Verify other functions are unchanged
        assert "def create_user" in new_content
        assert "def get_user" in new_content

    def test_add_new_endpoint_to_existing_file(self, fastapi_project: Path) -> None:
        """Should be able to add a new endpoint to existing FastAPI app."""
        main_py = fastapi_project / "main.py"
        original_content = main_py.read_text(encoding="utf-8")

        # Add a new endpoint
        new_endpoint = '''

@app.get("/version")
async def get_version() -> dict[str, str]:
    """Get API version."""
    return {"version": "1.0.0", "api": "Test API"}
'''

        modified_content = original_content + new_endpoint
        main_py.write_text(modified_content, encoding="utf-8")

        # Verify addition
        new_content = main_py.read_text(encoding="utf-8")
        assert "def get_version" in new_content
        assert "/version" in new_content

    def test_modification_triggers_reindexing(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Modifying a file should trigger re-indexing on next incremental index."""
        # Initial index
        vector_store.index_repository(fastapi_project, force=True)

        # Modify a file
        time.sleep(0.1)
        utils_py = fastapi_project / "utils.py"
        content = utils_py.read_text(encoding="utf-8")
        utils_py.write_text(content + "\n# Modified\n", encoding="utf-8")

        # Incremental index should detect change
        reindexed_count = vector_store.index_repository(fastapi_project, force=False)
        assert reindexed_count > 0


class TestEndToEndWorkflow:
    """End-to-end acceptance tests."""

    def test_complete_workflow_validation_index_retrieve_modify(
        self, fastapi_project: Path, vector_store: VectorStore
    ) -> None:
        """Complete workflow: validate -> index -> retrieve -> modify."""
        # Step 1: Validate repository
        validator = RepositoryValidator()
        validation_result = validator.validate(fastapi_project)
        assert validation_result.valid is True

        # Step 2: Index repository
        chunk_count = vector_store.index_repository(fastapi_project, force=True)
        assert chunk_count > 0

        # Step 3: Retrieve relevant code
        results = vector_store.search(fastapi_project, "create user", limit=5)
        assert len(results) > 0

        # Find the chunk with create_user function
        create_user_chunk = next(
            (r for r in results if "create_user" in r["content"]), None
        )
        assert create_user_chunk is not None

        # Step 4: Make bounded modification
        main_py = fastapi_project / "main.py"
        content = main_py.read_text(encoding="utf-8")

        # Add a simple validation to create_user
        modified_content = content.replace(
            "def create_user(request: CreateUserRequest) -> User:",
            """def create_user(request: CreateUserRequest) -> User:
    # Validate input
    if not request.name.strip():
        raise HTTPException(status_code=400, detail="Name cannot be empty")""",
        )

        main_py.write_text(modified_content, encoding="utf-8")

        # Step 5: Verify modification
        new_content = main_py.read_text(encoding="utf-8")
        assert "Name cannot be empty" in new_content

        # Step 6: Re-index to capture changes
        time.sleep(0.1)
        reindexed_count = vector_store.index_repository(fastapi_project, force=False)
        assert reindexed_count > 0

    def test_reject_invalid_repository_before_indexing(self, tmp_path: Path) -> None:
        """Invalid repositories should be rejected before indexing."""
        # Create a non-Python repository
        repo = tmp_path / "invalid_repo"
        repo.mkdir()
        (repo / "index.html").write_text("<html></html>", encoding="utf-8")

        validator = RepositoryValidator()
        result = validator.validate(repo)

        assert result.valid is False

        # Attempting to raise RepositoryRejection
        with pytest.raises(RepositoryRejection):
            if not result.valid:
                raise RepositoryRejection(result)
