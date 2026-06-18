"""Workspace boundary validation for untrusted model-generated paths."""

from __future__ import annotations

from pathlib import Path


class WorkspaceBoundaryViolation(Exception):
    """Raised when a path would escape the workspace boundary."""
    pass


def validate_path_within_workspace(
    raw_path: str | Path,
    workspace_root: str | Path,
    context_description: str = "",
) -> Path:
    """
    Validate that a path stays within the workspace boundary.
    
    Args:
        raw_path: The path to validate (can be relative or absolute)
        workspace_root: The workspace root directory
        context_description: Optional context for error messages
        
    Returns:
        Resolved Path object within the workspace
        
    Raises:
        WorkspaceBoundaryViolation: If path escapes workspace
    """
    workspace = Path(workspace_root).expanduser().resolve()
    
    # Check for Unix-style absolute paths on Windows (e.g., /etc/passwd)
    # These are treated as relative by pathlib on Windows, which is dangerous
    if isinstance(raw_path, str) and raw_path.startswith('/') and workspace.drive:
        context = f" ({context_description})" if context_description else ""
        raise WorkspaceBoundaryViolation(
            f"refusing absolute path outside workspace{context}: {raw_path}"
        )
    
    target = Path(raw_path).expanduser()
    
    # Reject absolute paths that are not already under workspace
    if target.is_absolute():
        resolved = target.resolve()
        try:
            # Check if the absolute path is under workspace
            resolved.relative_to(workspace)
        except ValueError:
            context = f" ({context_description})" if context_description else ""
            raise WorkspaceBoundaryViolation(
                f"refusing absolute path outside workspace{context}: {raw_path}"
            )
        return resolved
    
    # Resolve relative path against workspace
    resolved = (workspace / target).resolve()
    
    # Verify the resolved path is still under workspace
    # (catches .. traversal and symlink escapes)
    try:
        resolved.relative_to(workspace)
    except ValueError:
        context = f" ({context_description})" if context_description else ""
        raise WorkspaceBoundaryViolation(
            f"refusing path outside workspace{context}: {raw_path} -> {resolved}"
        )
    
    return resolved


def validate_optional_path(
    raw_path: str | Path | None,
    workspace_root: str | Path,
    context_description: str = "",
) -> Path:
    """
    Validate an optional path, defaulting to workspace root if empty.
    
    Args:
        raw_path: The path to validate, or None/empty for workspace root
        workspace_root: The workspace root directory
        context_description: Optional context for error messages
        
    Returns:
        Resolved Path object within the workspace
    """
    if not raw_path or (isinstance(raw_path, str) and not raw_path.strip()):
        return Path(workspace_root).expanduser().resolve()
    
    return validate_path_within_workspace(raw_path, workspace_root, context_description)
