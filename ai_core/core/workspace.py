"""Workspace containment for model-originated filesystem targets."""

from __future__ import annotations

from pathlib import Path


class WorkspacePathError(ValueError):
    """Raised when a model-originated path escapes its task workspace."""


def resolve_workspace_path(workspace: str | Path, raw_path: str | Path) -> Path:
    """Resolve a relative path inside *workspace* without allowing escapes."""
    root = Path(workspace).expanduser().resolve()
    candidate = Path(raw_path).expanduser()
    if candidate.is_absolute():
        raise WorkspacePathError("absolute paths are not permitted for task tools")
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise WorkspacePathError(f"path escapes task workspace: {raw_path}") from exc
    return resolved


def require_workspace_path(workspace: str | Path, path: str | Path) -> Path:
    """Validate an already-resolved tool result remains in the workspace."""
    root = Path(workspace).expanduser().resolve()
    resolved = Path(path).expanduser().resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise WorkspacePathError(f"path escapes task workspace: {path}") from exc
    return resolved
