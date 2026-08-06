"""Repository retrieval store with optional FAISS support."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable

from ai_core.memory.embeddings import EmbeddingProvider
from ai_core.memory.repository_validator import (
    RepositoryValidator,
    RepositoryRejection,
)

try:
    import faiss  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    faiss = None


SUPPORTED_EXTENSIONS = {".py", ".md", ".txt", ".toml", ".yaml", ".yml", ".json"}


class VectorStore:
    """Persist and search repository chunks."""

    def __init__(
        self,
        db_path: str | Path = "ai_core_vectors.db",
        embedding_provider: EmbeddingProvider | None = None,
        validator: RepositoryValidator | None = None,
        validate_on_index: bool = True,
    ) -> None:
        self.db_path = Path(db_path).expanduser().resolve()
        self.embedding_provider = embedding_provider or EmbeddingProvider()
        self.validator = validator or RepositoryValidator()
        self.validate_on_index = validate_on_index
        self._initialize()

    def index_repository(self, repo_path: str | Path, chunk_size: int = 50, force: bool = False) -> int:
        """
        Index repository with freshness checks.
        
        Args:
            repo_path: Path to repository
            chunk_size: Lines per chunk
            force: If True, re-index all files regardless of freshness
            
        Returns:
            Number of chunks indexed
            
        Raises:
            RepositoryRejection: If repository fails validation
        """
        repo_root = Path(repo_path).expanduser().resolve()
        
        # Validate repository before indexing
        if self.validate_on_index:
            validation_result = self.validator.validate(repo_root)
            if not validation_result.valid:
                raise RepositoryRejection(validation_result)
        
        if force:
            # Force full re-index
            return self._index_all_files(repo_root, chunk_size)
        
        # Get stale files that need re-indexing
        stale_files = self._get_stale_files(repo_root)
        
        if not stale_files:
            # Nothing to re-index
            return 0
        
        # Re-index only stale files
        return self._index_files(repo_root, stale_files, chunk_size)

    def _index_all_files(self, repo_root: Path, chunk_size: int) -> int:
        """Index all files in repository (full re-index)."""
        chunks = list(self._iter_chunks(repo_root, chunk_size))
        embeddings = self.embedding_provider.embed_texts([chunk["content"] for chunk in chunks])

        indexed_at = time.time()

        with self._connect() as connection:
            connection.execute("DELETE FROM indexed_chunks WHERE repo_path = ?", (str(repo_root),))
            for chunk, embedding in zip(chunks, embeddings):
                connection.execute(
                    """
                    INSERT INTO indexed_chunks
                        (repo_path, file_path, chunk_id, content, embedding_json, start_line, end_line, indexed_at)
                    VALUES
                        (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(repo_root),
                        chunk["file_path"],
                        chunk["chunk_id"],
                        chunk["content"],
                        json.dumps(embedding),
                        chunk["start_line"],
                        chunk["end_line"],
                        indexed_at,
                    ),
                )
            connection.commit()
        return len(chunks)

    def _index_files(self, repo_root: Path, file_paths: set[str], chunk_size: int) -> int:
        """Index specific files in repository (incremental re-index)."""
        chunks = list(self._iter_chunks(repo_root, chunk_size, only_files=file_paths))
        
        if not chunks:
            return 0
            
        embeddings = self.embedding_provider.embed_texts([chunk["content"] for chunk in chunks])
        indexed_at = time.time()

        with self._connect() as connection:
            # Delete old chunks for these files
            for file_path in file_paths:
                connection.execute(
                    "DELETE FROM indexed_chunks WHERE repo_path = ? AND file_path = ?",
                    (str(repo_root), file_path)
                )
            
            # Insert new chunks
            for chunk, embedding in zip(chunks, embeddings):
                connection.execute(
                    """
                    INSERT INTO indexed_chunks
                        (repo_path, file_path, chunk_id, content, embedding_json, start_line, end_line, indexed_at)
                    VALUES
                        (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(repo_root),
                        chunk["file_path"],
                        chunk["chunk_id"],
                        chunk["content"],
                        json.dumps(embedding),
                        chunk["start_line"],
                        chunk["end_line"],
                        indexed_at,
                    ),
                )
            connection.commit()
        return len(chunks)

    def search(self, repo_path: str | Path, query: str, limit: int = 5) -> list[dict[str, Any]]:
        repo_root = Path(repo_path).expanduser().resolve()
        query_vector = self.embedding_provider.embed_text(query)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT file_path, chunk_id, content, embedding_json, start_line, end_line
                FROM indexed_chunks
                WHERE repo_path = ?
                """,
                (str(repo_root),),
            ).fetchall()

        if not rows:
            return []

        if faiss is not None:
            return self._search_with_faiss(
                rows,
                query_vector,
                limit,
                lambda row, score: {
                    "file_path": row["file_path"],
                    "chunk_id": row["chunk_id"],
                    "content": row["content"],
                    "start_line": row["start_line"],
                    "end_line": row["end_line"],
                    "score": score,
                },
            )

        ranked: list[dict[str, Any]] = []
        for row in rows:
            embedding = json.loads(row["embedding_json"])
            score = self.embedding_provider.cosine_similarity(query_vector, embedding)
            ranked.append(
                {
                    "file_path": row["file_path"],
                    "chunk_id": row["chunk_id"],
                    "content": row["content"],
                    "start_line": row["start_line"],
                    "end_line": row["end_line"],
                    "score": score,
                }
            )
        return sorted(ranked, key=lambda item: item["score"], reverse=True)[:limit]

    def index_task_summary(self, task_id: str, cwd: str, summary: str) -> None:
        """Persist an embedding for a completed task summary."""
        cleaned_task_id = task_id.strip()
        cleaned_cwd = str(Path(cwd).expanduser().resolve())
        cleaned_summary = summary.strip()
        if not cleaned_task_id or not cleaned_summary:
            return

        embedding = self.embedding_provider.embed_text(cleaned_summary)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO task_summary_embeddings
                    (task_id, cwd, summary, embedding_json)
                VALUES
                    (?, ?, ?, ?)
                """,
                (
                    cleaned_task_id,
                    cleaned_cwd,
                    cleaned_summary,
                    json.dumps(embedding),
                ),
            )
            connection.commit()

    def get_related_tasks(self, query: str, cwd: str, limit: int = 3) -> list[dict[str, str]]:
        """Return top matching task summaries, preferring the current workspace."""
        cleaned_query = query.strip()
        if not cleaned_query or limit <= 0:
            return []

        query_vector = self.embedding_provider.embed_text(cleaned_query)
        if not any(query_vector):
            return []

        cleaned_cwd = str(Path(cwd).expanduser().resolve())
        with self._connect() as connection:
            workspace_rows = connection.execute(
                """
                SELECT task_id, cwd, summary, embedding_json
                FROM task_summary_embeddings
                WHERE cwd = ?
                """,
                (cleaned_cwd,),
            ).fetchall()
            global_rows = connection.execute(
                """
                SELECT task_id, cwd, summary, embedding_json
                FROM task_summary_embeddings
                WHERE cwd != ?
                """,
                (cleaned_cwd,),
            ).fetchall()

        ranked: list[dict[str, Any]] = []
        seen_task_ids: set[str] = set()
        for rows in (workspace_rows, global_rows):
            for item in self._rank_task_rows(rows, query_vector, limit=limit):
                task_id = str(item["task_id"])
                if task_id in seen_task_ids:
                    continue
                seen_task_ids.add(task_id)
                ranked.append(
                    {
                        "task_id": task_id,
                        "summary": str(item["summary"]),
                    }
                )
                if len(ranked) >= limit:
                    return ranked
        return ranked

    def _search_with_faiss(
        self,
        rows: list[sqlite3.Row],
        query_vector: list[float],
        limit: int,
        row_mapper: Callable[[sqlite3.Row, float], dict[str, Any]],
    ) -> list[dict[str, Any]]:
        import numpy as np  # type: ignore

        vectors = [json.loads(row["embedding_json"]) for row in rows]
        matrix = np.array(vectors, dtype="float32")
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        distances, indices = index.search(np.array([query_vector], dtype="float32"), min(limit, len(rows)))

        results: list[dict[str, Any]] = []
        for score, row_index in zip(distances[0], indices[0]):
            row = rows[int(row_index)]
            results.append(row_mapper(row, float(score)))
        return results

    def _initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS indexed_chunks (
                    repo_path TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    chunk_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    indexed_at REAL NOT NULL,
                    PRIMARY KEY (repo_path, file_path, chunk_id)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS task_summary_embeddings (
                    task_id TEXT PRIMARY KEY,
                    cwd TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    embedding_json TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _get_stale_files(self, repo_root: Path) -> set[str]:
        """
        Get files that are stale and need re-indexing.
        
        Returns:
            Set of relative file paths that are stale
        """
        with self._connect() as connection:
            # Get indexed files with their timestamps
            rows = connection.execute(
                """
                SELECT DISTINCT file_path, MAX(indexed_at) as indexed_at
                FROM indexed_chunks
                WHERE repo_path = ?
                GROUP BY file_path
                """,
                (str(repo_root),),
            ).fetchall()
        
        indexed_files = {row["file_path"]: row["indexed_at"] for row in rows}
        stale_files: set[str] = set()
        
        # Check all files in repository
        for file_path in repo_root.rglob("*"):
            if not file_path.is_file() or file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
                
            relative_path = file_path.relative_to(repo_root).as_posix()
            
            # Check if file is new (not indexed)
            if relative_path not in indexed_files:
                stale_files.add(relative_path)
                continue
            
            # Check if file was modified after indexing
            try:
                file_mtime = file_path.stat().st_mtime
                indexed_at = indexed_files[relative_path]
                
                if file_mtime > indexed_at:
                    stale_files.add(relative_path)
            except Exception:
                # If we can't check, assume stale
                stale_files.add(relative_path)
        
        # Check for deleted files (indexed but no longer exist)
        current_files = {
            f.relative_to(repo_root).as_posix()
            for f in repo_root.rglob("*")
            if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
        }
        
        deleted_files = set(indexed_files.keys()) - current_files
        if deleted_files:
            # Remove chunks for deleted files
            with self._connect() as connection:
                for file_path in deleted_files:
                    connection.execute(
                        "DELETE FROM indexed_chunks WHERE repo_path = ? AND file_path = ?",
                        (str(repo_root), file_path)
                    )
                connection.commit()
        
        return stale_files

    def is_repository_indexed(self, repo_path: str | Path) -> bool:
        """Check if repository has any indexed chunks."""
        repo_root = Path(repo_path).expanduser().resolve()
        
        with self._connect() as connection:
            count = connection.execute(
                "SELECT COUNT(*) as count FROM indexed_chunks WHERE repo_path = ?",
                (str(repo_root),),
            ).fetchone()["count"]
        
        return count > 0

    def get_indexed_file_count(self, repo_path: str | Path) -> int:
        """Get count of indexed files."""
        repo_root = Path(repo_path).expanduser().resolve()
        
        with self._connect() as connection:
            count = connection.execute(
                "SELECT COUNT(DISTINCT file_path) as count FROM indexed_chunks WHERE repo_path = ?",
                (str(repo_root),),
            ).fetchone()["count"]
        
        return count

    def validate_repository(self, repo_path: str | Path) -> tuple[bool, str]:
        """
        Validate repository without indexing.
        
        Args:
            repo_path: Path to repository
            
        Returns:
            Tuple of (is_valid, message)
        """
        repo_root = Path(repo_path).expanduser().resolve()
        result = self.validator.validate(repo_root)
        
        if result.valid:
            return True, f"Repository is valid: {result.framework}, {result.file_count} files, {result.total_size_mb:.2f}MB"
        else:
            return False, result.reason

    def _iter_chunks(self, repo_root: Path, chunk_size: int = 50, only_files: set[str] | None = None) -> list[dict[str, Any]]:
        """
        Iterate files and split into bounded chunks.
        
        Args:
            repo_root: Repository root path
            chunk_size: Number of lines per chunk (default: 50)
            only_files: If provided, only chunk these specific files (relative paths)
            
        Returns:
            List of chunks with metadata
        """
        chunks: list[dict[str, Any]] = []
        for file_path in sorted(repo_root.rglob("*")):
            if not file_path.is_file() or file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            relative_path = file_path.relative_to(repo_root).as_posix()
            
            # Skip if only_files is provided and this file is not in the set
            if only_files is not None and relative_path not in only_files:
                continue
            
            try:
                content = file_path.read_text(encoding="utf-8", errors="replace")
                lines = content.splitlines(keepends=True)
                
                # Split into chunks
                total_lines = len(lines)
                for start_idx in range(0, total_lines, chunk_size):
                    end_idx = min(start_idx + chunk_size, total_lines)
                    chunk_lines = lines[start_idx:end_idx]
                    chunk_content = "".join(chunk_lines)
                    
                    # Create deterministic chunk_id: "L<start>-<end>"
                    start_line = start_idx + 1  # 1-indexed
                    end_line = end_idx
                    chunk_id = f"L{start_line}-{end_line}"
                    
                    chunks.append(
                        {
                            "file_path": relative_path,
                            "chunk_id": chunk_id,
                            "content": chunk_content,
                            "start_line": start_line,
                            "end_line": end_line,
                        }
                    )
            except Exception:
                # Skip files that can't be read
                continue
                
        return chunks

    def _rank_task_rows(self, rows: list[sqlite3.Row], query_vector: list[float], limit: int) -> list[dict[str, Any]]:
        if not rows:
            return []

        if faiss is not None:
            ranked = self._search_with_faiss(
                rows,
                query_vector,
                min(limit, len(rows)),
                lambda row, score: {
                    "task_id": row["task_id"],
                    "cwd": row["cwd"],
                    "summary": row["summary"],
                    "score": score,
                },
            )
        else:
            ranked = []
            for row in rows:
                summary = str(row["summary"]).strip()
                if not summary:
                    continue
                embedding = json.loads(row["embedding_json"])
                score = self.embedding_provider.cosine_similarity(query_vector, embedding)
                if score <= 0.0:
                    continue
                ranked.append(
                    {
                        "task_id": row["task_id"],
                        "cwd": row["cwd"],
                        "summary": summary,
                        "score": score,
                    }
                )
            ranked = sorted(ranked, key=lambda item: item["score"], reverse=True)[:limit]

        filtered: list[dict[str, Any]] = []
        for item in ranked:
            summary = str(item.get("summary", "")).strip()
            if not summary:
                continue
            score = float(item.get("score", 0.0))
            if score <= 0.0:
                continue
            filtered.append(item)
        return filtered[:limit]
