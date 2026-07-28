"""Repository validation for V1 supported scope."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


# V1 Supported Repository Criteria
MAX_FILES = 500
MAX_TOTAL_SIZE_MB = 50
MAX_SINGLE_FILE_SIZE_KB = 500
SUPPORTED_EXTENSIONS = {".py", ".md", ".txt", ".toml", ".yaml", ".yml", ".json", ".ini", ".cfg"}
IGNORED_PATHS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    ".mypy_cache",
    ".tox",
    "dist",
    "build",
    ".eggs",
    "*.egg-info",
    ".coverage",
    "htmlcov",
}


@dataclass
class RepositoryValidationResult:
    """Result of repository validation."""

    valid: bool
    reason: str
    file_count: int
    total_size_mb: float
    framework: str | None
    rejected_files: list[str]
    supported_files: list[str]


class RepositoryValidator:
    """Validate repositories against V1 supported criteria."""

    def __init__(
        self,
        max_files: int = MAX_FILES,
        max_total_size_mb: int = MAX_TOTAL_SIZE_MB,
        max_single_file_size_kb: int = MAX_SINGLE_FILE_SIZE_KB,
        supported_extensions: set[str] | None = None,
        ignored_paths: set[str] | None = None,
    ) -> None:
        self.max_files = max_files
        self.max_total_size_mb = max_total_size_mb
        self.max_single_file_size_kb = max_single_file_size_kb
        self.supported_extensions = supported_extensions or SUPPORTED_EXTENSIONS
        self.ignored_paths = ignored_paths or IGNORED_PATHS

    def validate(self, repo_path: str | Path) -> RepositoryValidationResult:
        """
        Validate repository against V1 criteria.
        
        Args:
            repo_path: Path to repository root
            
        Returns:
            RepositoryValidationResult with validation status and details
        """
        repo_root = Path(repo_path).expanduser().resolve()

        if not repo_root.exists():
            return RepositoryValidationResult(
                valid=False,
                reason=f"Repository path does not exist: {repo_root}",
                file_count=0,
                total_size_mb=0.0,
                framework=None,
                rejected_files=[],
                supported_files=[],
            )

        if not repo_root.is_dir():
            return RepositoryValidationResult(
                valid=False,
                reason=f"Repository path is not a directory: {repo_root}",
                file_count=0,
                total_size_mb=0.0,
                framework=None,
                rejected_files=[],
                supported_files=[],
            )

        # Collect files
        all_files = list(self._iter_files(repo_root))
        supported_files = [f for f in all_files if self._is_supported_extension(f)]
        rejected_files = [f for f in all_files if not self._is_supported_extension(f)]

        # Check file count
        if len(supported_files) > self.max_files:
            return RepositoryValidationResult(
                valid=False,
                reason=f"Repository has too many files: {len(supported_files)} > {self.max_files} (V1 limit)",
                file_count=len(supported_files),
                total_size_mb=0.0,
                framework=None,
                rejected_files=rejected_files,
                supported_files=supported_files,
            )

        # Check total size
        total_size_bytes = sum((repo_root / f).stat().st_size for f in supported_files)
        total_size_mb = total_size_bytes / (1024 * 1024)

        if total_size_mb > self.max_total_size_mb:
            return RepositoryValidationResult(
                valid=False,
                reason=f"Repository is too large: {total_size_mb:.1f}MB > {self.max_total_size_mb}MB (V1 limit)",
                file_count=len(supported_files),
                total_size_mb=total_size_mb,
                framework=None,
                rejected_files=rejected_files,
                supported_files=supported_files,
            )

        # Check individual file sizes
        max_file_size_bytes = self.max_single_file_size_kb * 1024
        oversized_files = []
        for file_path in supported_files:
            file_size = (repo_root / file_path).stat().st_size
            if file_size > max_file_size_bytes:
                oversized_files.append(f"{file_path} ({file_size // 1024}KB)")

        if oversized_files:
            return RepositoryValidationResult(
                valid=False,
                reason=f"Files exceed {self.max_single_file_size_kb}KB limit: {', '.join(oversized_files[:3])}{'...' if len(oversized_files) > 3 else ''}",
                file_count=len(supported_files),
                total_size_mb=total_size_mb,
                framework=None,
                rejected_files=rejected_files,
                supported_files=supported_files,
            )

        # Detect framework
        framework = self._detect_framework(repo_root, supported_files)

        # Check if Python/FastAPI repository (V1 requirement)
        if not framework or "python" not in framework.lower():
            return RepositoryValidationResult(
                valid=False,
                reason=f"Repository is not a Python project (V1 supports Python/FastAPI only). Detected: {framework or 'unknown'}",
                file_count=len(supported_files),
                total_size_mb=total_size_mb,
                framework=framework,
                rejected_files=rejected_files,
                supported_files=supported_files,
            )

        # Repository is valid
        return RepositoryValidationResult(
            valid=True,
            reason="Repository meets V1 supported criteria",
            file_count=len(supported_files),
            total_size_mb=total_size_mb,
            framework=framework,
            rejected_files=rejected_files,
            supported_files=supported_files,
        )

    def _iter_files(self, repo_root: Path) -> list[str]:
        """Iterate all files, excluding ignored paths."""
        files: list[str] = []
        for file_path in repo_root.rglob("*"):
            if not file_path.is_file():
                continue

            # Check if file is in ignored path
            relative_path = file_path.relative_to(repo_root)
            if any(self._should_ignore_path(part) for part in relative_path.parts):
                continue

            files.append(relative_path.as_posix())

        return files

    def _should_ignore_path(self, path_part: str) -> bool:
        """Check if path component should be ignored."""
        for ignored in self.ignored_paths:
            if ignored.startswith("*"):
                # Wildcard pattern
                if path_part.endswith(ignored[1:]):
                    return True
            else:
                if path_part == ignored:
                    return True
        return False

    def _is_supported_extension(self, file_path: str) -> bool:
        """Check if file extension is supported."""
        suffix = Path(file_path).suffix.lower()
        return suffix in self.supported_extensions

    def _detect_framework(self, repo_root: Path, files: list[str]) -> str | None:
        """
        Detect framework from repository structure.
        
        Returns framework string or None if not detected.
        """
        # Check for Python
        has_python = any(f.endswith(".py") for f in files)
        if not has_python:
            return None

        # Check for FastAPI
        has_fastapi = False
        for file_path in files:
            if file_path.endswith(".py"):
                try:
                    content = (repo_root / file_path).read_text(encoding="utf-8", errors="replace")
                    if "from fastapi import" in content or "import fastapi" in content:
                        has_fastapi = True
                        break
                except Exception:
                    continue

        # Check for requirements.txt or pyproject.toml
        has_requirements = any(f in files for f in ["requirements.txt", "pyproject.toml"])

        if has_fastapi:
            return "Python/FastAPI"
        if has_requirements:
            return "Python"
        if has_python:
            return "Python (basic)"

        return None


class RepositoryRejection(Exception):
    """Raised when repository is rejected by validator."""

    def __init__(self, result: RepositoryValidationResult) -> None:
        self.result = result
        super().__init__(result.reason)
