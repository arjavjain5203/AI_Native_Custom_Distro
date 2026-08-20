from __future__ import annotations

from pathlib import Path

import pytest

from ai_core.core.workspace import WorkspacePathError, require_workspace_path, resolve_workspace_path


def test_resolve_workspace_path_accepts_relative_target(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    assert resolve_workspace_path(workspace, "src/app.py") == workspace / "src" / "app.py"


@pytest.mark.parametrize("path", ["../outside.txt", "/tmp/outside.txt"])
def test_resolve_workspace_path_rejects_escape_paths(tmp_path: Path, path: str) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    with pytest.raises(WorkspacePathError):
        resolve_workspace_path(workspace, path)


def test_resolve_workspace_path_rejects_symlink_escape(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (workspace / "linked").symlink_to(outside, target_is_directory=True)

    with pytest.raises(WorkspacePathError):
        resolve_workspace_path(workspace, "linked/secret.txt")


def test_require_workspace_path_rejects_resolved_escape(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()

    with pytest.raises(WorkspacePathError):
        require_workspace_path(workspace, outside)
