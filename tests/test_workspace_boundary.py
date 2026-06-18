"""Tests for workspace boundary validation."""

from pathlib import Path
import pytest

from ai_core.core.workspace_boundary import (
    WorkspaceBoundaryViolation,
    validate_path_within_workspace,
    validate_optional_path,
)


def test_accepts_relative_paths_within_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    result = validate_path_within_workspace("subdir/file.txt", workspace)
    
    assert result == workspace / "subdir/file.txt"


def test_accepts_dot_and_dot_slash(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    assert validate_path_within_workspace(".", workspace) == workspace
    assert validate_path_within_workspace("./file.txt", workspace) == workspace / "file.txt"


def test_rejects_parent_directory_traversal(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    with pytest.raises(WorkspaceBoundaryViolation, match="outside workspace"):
        validate_path_within_workspace("../outside", workspace)


def test_rejects_deep_parent_traversal(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    with pytest.raises(WorkspaceBoundaryViolation, match="outside workspace"):
        validate_path_within_workspace("../../etc/passwd", workspace)


def test_rejects_absolute_paths_outside_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    with pytest.raises(WorkspaceBoundaryViolation, match="absolute path outside workspace"):
        validate_path_within_workspace("/etc/passwd", workspace)


def test_accepts_absolute_paths_within_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = workspace / "file.txt"
    
    result = validate_path_within_workspace(str(target), workspace)
    
    assert result == target


def test_rejects_symlink_escape(tmp_path: Path) -> None:
    """Test that symlinks pointing outside workspace are rejected."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    
    # Create symlink inside workspace pointing to outside
    symlink = workspace / "escape_link"
    try:
        symlink.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks not supported on this platform")
    
    with pytest.raises(WorkspaceBoundaryViolation, match="outside workspace"):
        validate_path_within_workspace("escape_link/file.txt", workspace)


def test_context_description_appears_in_error(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    with pytest.raises(WorkspaceBoundaryViolation, match="git_clone"):
        validate_path_within_workspace("../outside", workspace, "git_clone")


def test_optional_path_defaults_to_workspace_root(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    assert validate_optional_path(None, workspace) == workspace
    assert validate_optional_path("", workspace) == workspace
    assert validate_optional_path("  ", workspace) == workspace


def test_optional_path_validates_provided_path(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    result = validate_optional_path("subdir", workspace)
    assert result == workspace / "subdir"
    
    with pytest.raises(WorkspaceBoundaryViolation):
        validate_optional_path("../outside", workspace)
