from __future__ import annotations

from ai_core.tools.register_tools import build_tool_registry
from ai_core.tools.registry import ToolExecutionContext


def test_build_tool_registry_registers_all_builtin_local_tools() -> None:
    registry = build_tool_registry()

    tool_names = {tool.name for tool in registry.list_tools()}
    assert {
        "create_folder",
        "create_file",
        "read_file",
        "write_file",
        "update_file",
        "list_files",
        "git_init",
        "git_commit",
        "clone_repo",
        "create_branch",
        "push_changes",
        "create_repository",
        "create_branch_reference",
        "push_file_contents",
        "pacman_install",
        "pacman_remove",
        "pacman_query",
        "docker_check",
        "docker_run_command",
        "run_shell_command",
    }.issubset(tool_names)


def test_build_tool_registry_assigns_expected_metadata() -> None:
    registry = build_tool_registry()

    push_tool = registry.require("push_changes")
    assert push_tool.category == "git"
    assert push_tool.requires_approval is True
    assert push_tool.rollback_supported is True
    assert push_tool.source == "local"

    read_tool = registry.require("read_file")
    assert read_tool.requires_approval is False
    assert read_tool.rollback_supported is False


def test_registered_filesystem_tool_uses_context_cwd(tmp_path, monkeypatch) -> None:
    called: dict[str, str] = {}

    def fake_create_folder(path: str) -> str:
        called["path"] = path
        return path

    monkeypatch.setattr("ai_core.tools.register_tools.create_folder", fake_create_folder)

    registry = build_tool_registry()
    result = registry.execute(
        "create_folder",
        {"path": "demo"},
        ToolExecutionContext(cwd=str(tmp_path)),
    )

    assert result.success is True
    assert called["path"] == str((tmp_path / "demo").resolve())


def test_registered_shell_tool_accepts_optional_cwd(tmp_path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run_shell_command(command: list[str], cwd: str | None = None) -> str:
        captured["command"] = command
        captured["cwd"] = cwd
        return "ok"

    monkeypatch.setattr("ai_core.tools.register_tools.run_shell_command", fake_run_shell_command)

    registry = build_tool_registry()
    result = registry.execute(
        "run_shell_command",
        {"command": ["pwd"], "cwd": "nested"},
        ToolExecutionContext(cwd=str(tmp_path)),
    )

    assert result.success is True
    assert captured["command"] == ["pwd"]
    assert captured["cwd"] == str((tmp_path / "nested").resolve())


def test_registered_git_tool_uses_default_repo_path_from_context(tmp_path, monkeypatch) -> None:
    captured: dict[str, str] = {}

    def fake_git_init(path: str) -> str:
        captured["path"] = path
        return "initialized"

    monkeypatch.setattr("ai_core.tools.register_tools.git_init", fake_git_init)

    registry = build_tool_registry()
    result = registry.execute("git_init", {}, ToolExecutionContext(cwd=str(tmp_path)))

    assert result.success is True
    assert captured["path"] == str(tmp_path.resolve())


def test_registered_create_repository_infers_name_from_context(tmp_path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    project_dir = tmp_path / "demo-project"
    project_dir.mkdir()

    def fake_create_repo(name: str, private: bool = False) -> dict[str, object]:
        captured["name"] = name
        captured["private"] = private
        return {"name": name, "private": private}

    monkeypatch.setattr("ai_core.tools.register_tools.create_repo", fake_create_repo)

    registry = build_tool_registry()
    result = registry.execute("create_repository", {}, ToolExecutionContext(cwd=str(project_dir)))

    assert result.success is True
    assert captured == {"name": "demo-project", "private": False}


def test_registered_push_changes_uses_github_workflow_without_remote(tmp_path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_github_push_changes(repo_path: str, repo_name: str | None = None, branch: str = "main") -> dict[str, object]:
        captured["repo_path"] = repo_path
        captured["repo_name"] = repo_name
        captured["branch"] = branch
        return {"owner": "octocat", "repo": repo_name or "demo", "branch": branch}

    monkeypatch.setattr("ai_core.tools.register_tools.github_push_changes", fake_github_push_changes)
    monkeypatch.setattr("ai_core.tools.register_tools.infer_repo_name", lambda path: "demo")

    registry = build_tool_registry()
    result = registry.execute("push_changes", {}, ToolExecutionContext(cwd=str(tmp_path)))

    assert result.success is True
    assert captured == {
        "repo_path": str(tmp_path.resolve()),
        "repo_name": "demo",
        "branch": "main",
    }
    assert result.output == "Pushed changes to GitHub repository octocat/demo on branch main."


def test_registered_push_changes_uses_plain_git_when_remote_is_provided(tmp_path, monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_git_push_changes(
        repo_path: str,
        remote: str = "origin",
        branch: str | None = None,
        *,
        set_upstream: bool = False,
        secrets: tuple[str, ...] = (),
    ) -> str:
        captured["repo_path"] = repo_path
        captured["remote"] = remote
        captured["branch"] = branch
        captured["set_upstream"] = set_upstream
        captured["secrets"] = secrets
        return "pushed"

    monkeypatch.setattr("ai_core.tools.register_tools.git_push_changes", fake_git_push_changes)

    registry = build_tool_registry()
    result = registry.execute(
        "push_changes",
        {"remote": "origin", "branch": "main"},
        ToolExecutionContext(cwd=str(tmp_path)),
    )

    assert result.success is True
    assert result.output == "pushed"
    assert captured == {
        "repo_path": str(tmp_path.resolve()),
        "remote": "origin",
        "branch": "main",
        "set_upstream": False,
        "secrets": (),
    }


def test_build_tool_registry_optionally_registers_mcp_tools() -> None:
    class FakeMCPClient:
        def call_tool(self, tool_name: str, args: dict[str, object]) -> dict[str, object]:
            return {
                "success": True,
                "tool_name": tool_name,
                "result": {"tool_name": tool_name, "args": args},
                "error": None,
            }

    registry = build_tool_registry(mcp_client=FakeMCPClient())  # type: ignore[arg-type]

    tool = registry.require("github.create_repo")
    assert tool.source == "mcp"

    result = registry.execute(
        "github.create_repo",
        {"name": "demo"},
        ToolExecutionContext(cwd="/tmp"),
    )
    assert result.success is True
    assert result.output == {"tool_name": "github.create_repo", "args": {"name": "demo"}}


def test_filesystem_tools_reject_path_traversal(tmp_path) -> None:
    """Filesystem tools must reject .. traversal attempts."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    registry = build_tool_registry()

    # Test read_file
    result = registry.execute(
        "read_file",
        {"path": "../outside.txt"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()

    # Test write_file
    result = registry.execute(
        "write_file",
        {"path": "../../etc/passwd", "content": "malicious"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()

    # Test create_folder
    result = registry.execute(
        "create_folder",
        {"path": "../outside_folder"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_filesystem_tools_reject_absolute_paths(tmp_path) -> None:
    """Filesystem tools must reject absolute paths outside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    registry = build_tool_registry()

    # Test read_file with absolute path
    result = registry.execute(
        "read_file",
        {"path": "/etc/passwd"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "absolute path outside workspace" in str(result.error).lower()

    # Test create_file with absolute path
    result = registry.execute(
        "create_file",
        {"path": "/tmp/malicious.txt", "content": "bad"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_filesystem_tools_accept_relative_paths_within_workspace(tmp_path, monkeypatch) -> None:
    """Filesystem tools should accept safe relative paths."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    called: dict[str, str] = {}

    def fake_read_file(path: str) -> str:
        called["path"] = path
        return "content"

    monkeypatch.setattr("ai_core.tools.register_tools.read_file", fake_read_file)

    registry = build_tool_registry()
    result = registry.execute(
        "read_file",
        {"path": "safe/file.txt"},
        ToolExecutionContext(cwd=str(workspace)),
    )

    assert result.success is True
    assert called["path"] == str((workspace / "safe/file.txt").resolve())


def test_shell_tool_validates_cwd_within_workspace(tmp_path, monkeypatch) -> None:
    """Shell tool must reject cwd outside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def fake_run_shell_command(command: list[str], cwd: str | None = None) -> str:
        return "ok"

    monkeypatch.setattr("ai_core.tools.register_tools.run_shell_command", fake_run_shell_command)

    registry = build_tool_registry()

    # Test with path traversal in cwd
    result = registry.execute(
        "run_shell_command",
        {"command": ["ls"], "cwd": "../outside"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_git_clone_rejects_destination_outside_workspace(tmp_path, monkeypatch) -> None:
    """Git clone must reject destination paths outside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def fake_clone_repo(repo_url: str, destination: str | None = None) -> str:
        return f"cloned to {destination}"

    monkeypatch.setattr("ai_core.tools.register_tools.clone_repo", fake_clone_repo)

    registry = build_tool_registry()

    # Test with path traversal
    result = registry.execute(
        "clone_repo",
        {"repo_url": "https://github.com/test/repo.git", "destination": "../outside"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()

    # Test with absolute path outside workspace
    result = registry.execute(
        "clone_repo",
        {"repo_url": "https://github.com/test/repo.git", "destination": "/tmp/malicious"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_git_clone_accepts_destination_inside_workspace(tmp_path, monkeypatch) -> None:
    """Git clone should accept destination paths inside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    called: dict[str, str] = {}

    def fake_clone_repo(repo_url: str, destination: str | None = None) -> str:
        called["destination"] = destination or ""
        return f"cloned to {destination}"

    monkeypatch.setattr("ai_core.tools.register_tools.clone_repo", fake_clone_repo)

    registry = build_tool_registry()

    result = registry.execute(
        "clone_repo",
        {"repo_url": "https://github.com/test/repo.git", "destination": "myrepo"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is True
    assert called["destination"] == str((workspace / "myrepo").resolve())


def test_git_push_rejects_repo_path_outside_workspace(tmp_path, monkeypatch) -> None:
    """Git push must reject repo paths outside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def fake_git_push_changes(repo_path: str, remote: str = "origin", branch: str | None = None, **kwargs) -> str:
        return "pushed"

    monkeypatch.setattr("ai_core.tools.register_tools.git_push_changes", fake_git_push_changes)

    registry = build_tool_registry()

    # Test with path traversal
    result = registry.execute(
        "push_changes",
        {"path": "../outside", "remote": "origin"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_create_repository_rejects_path_outside_workspace(tmp_path, monkeypatch) -> None:
    """Create repository must reject paths outside workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    def fake_create_repo(name: str, private: bool = False) -> dict[str, Any]:
        return {"name": name, "private": private}

    monkeypatch.setattr("ai_core.tools.register_tools.create_repo", fake_create_repo)
    monkeypatch.setattr("ai_core.tools.register_tools.infer_repo_name", lambda path: "test")

    registry = build_tool_registry()

    # Test with path traversal
    result = registry.execute(
        "create_repository",
        {"path": "../../etc"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is False
    assert "outside workspace" in str(result.error).lower()


def test_git_operations_accept_valid_workspace_paths(tmp_path, monkeypatch) -> None:
    """Git operations should accept valid paths within workspace."""
    from ai_core.tools.registry import ToolExecutionContext

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    called: dict[str, str] = {}

    def fake_git_init(path: str) -> str:
        called["path"] = path
        return "initialized"

    def fake_git_commit(path: str, message: str) -> str:
        called["path"] = path
        called["message"] = message
        return "committed"

    def fake_create_branch(path: str, branch_name: str) -> str:
        called["path"] = path
        called["branch"] = branch_name
        return "branch created"

    monkeypatch.setattr("ai_core.tools.register_tools.git_init", fake_git_init)
    monkeypatch.setattr("ai_core.tools.register_tools.git_commit", fake_git_commit)
    monkeypatch.setattr("ai_core.tools.register_tools.create_branch", fake_create_branch)

    registry = build_tool_registry()

    # Test git_init with relative path
    result = registry.execute(
        "git_init",
        {"path": "project"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is True
    assert called["path"] == str((workspace / "project").resolve())

    # Test git_commit with relative path
    result = registry.execute(
        "git_commit",
        {"path": "project", "message": "Initial commit"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is True
    assert called["message"] == "Initial commit"

    # Test create_branch
    result = registry.execute(
        "create_branch",
        {"path": "project", "branch_name": "feature"},
        ToolExecutionContext(cwd=str(workspace)),
    )
    assert result.success is True
    assert called["branch"] == "feature"
