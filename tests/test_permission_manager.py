"""Tests for the permission manager and its integration with the step runner."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ai_core.core.permission_manager import PermissionManager
from ai_core.core.approvals import ApprovalStore
from ai_core.core.rollback import RollbackManager
from ai_core.core.step_runner import StepRunner
from ai_core.core.types import ExecutionState, PlanStep
from ai_core.memory.store import TaskHistoryStore
from ai_core.tools import ToolDefinition, ToolExecutionContext, ToolExecutionResult, ToolRegistry, ToolRegistryError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def permissions_file(tmp_path: Path) -> Path:
    """Write a standard permissions.json and return its path."""
    data = {
        "version": "1.0",
        "default_policy": "prompt",
        "tools": {
            "filesystem": {
                "read_file": {"policy": "allow", "description": "safe read"},
                "write_file": {"policy": "prompt", "description": "write needs confirmation"},
                "delete_file": {"policy": "deny", "description": "blocked"},
            },
            "git": {
                "git_status": {"policy": "allow"},
                "git_push": {"policy": "prompt"},
            },
            "system": {
                "install_package": {"policy": "deny"},
            },
        },
        "categories": {
            "filesystem": {"policy": "prompt"},
            "git": {"policy": "prompt"},
            "shell": {"policy": "prompt"},
            "system": {"policy": "deny"},
        },
    }
    path = tmp_path / "permissions.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture()
def manager(permissions_file: Path) -> PermissionManager:
    return PermissionManager(path=permissions_file)


def _noop_handler(args: dict[str, Any], ctx: ToolExecutionContext) -> str:
    return "ok"


def _build_registry_with_tool(
    name: str,
    category: str,
    *,
    requires_approval: bool = False,
) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolDefinition(
            name=name,
            handler=_noop_handler,
            args_schema={"path": {"type": "string", "required": True}},
            requires_approval=requires_approval,
            rollback_supported=False,
            category=category,
            source="local",
        )
    )
    return registry


class FakeExecutor:
    pass


class FakeCodingAgent:
    pass


class FakeAnalysisAgent:
    def execute_step(self, *a: Any, **kw: Any) -> Any:
        from ai_core.core.types import AnalysisStepResult
        return AnalysisStepResult(success=False, analysis="fake")


def _make_step_runner(
    registry: ToolRegistry,
    permission_manager: PermissionManager | None = None,
) -> StepRunner:
    history = TaskHistoryStore(":memory:")
    history.initialize()
    return StepRunner(
        executor=FakeExecutor(),  # type: ignore[arg-type]
        coding_agent=FakeCodingAgent(),  # type: ignore[arg-type]
        analysis_agent=FakeAnalysisAgent(),  # type: ignore[arg-type]
        approval_store=ApprovalStore(),
        history_store=history,
        rollback_manager=RollbackManager(history),
        tool_registry=registry,
        permission_manager=permission_manager,
    )


def _make_state(tool_name: str = "read_file") -> ExecutionState:
    return ExecutionState(
        task_id="test-task-1",
        command="test",
        cwd="/tmp",
        steps=[
            PlanStep(
                description=f"test step using {tool_name}",
                role="executor",
                tool_name=tool_name,
                args={"path": "/tmp/test.txt"},
            )
        ],
        step_index=0,
    )


# ---------------------------------------------------------------------------
# PermissionManager unit tests
# ---------------------------------------------------------------------------


class TestPermissionManagerResolution:
    """Test the 3-tier resolution: per-tool → category → default."""

    def test_per_tool_allow(self, manager: PermissionManager) -> None:
        assert manager.check_permission("read_file", "filesystem") == "allow"

    def test_per_tool_prompt(self, manager: PermissionManager) -> None:
        assert manager.check_permission("write_file", "filesystem") == "prompt"

    def test_per_tool_deny(self, manager: PermissionManager) -> None:
        assert manager.check_permission("delete_file", "filesystem") == "deny"

    def test_category_fallback(self, manager: PermissionManager) -> None:
        """Tool not listed in per-tool section, falls to category default."""
        assert manager.check_permission("unknown_tool", "system") == "deny"

    def test_default_fallback(self, manager: PermissionManager) -> None:
        """Neither tool nor category matched, falls to default_policy."""
        assert manager.check_permission("mystery_tool", "mystery_category") == "prompt"


class TestPermissionManagerEdgeCases:
    def test_missing_file_uses_safe_default(self, tmp_path: Path) -> None:
        pm = PermissionManager(path=tmp_path / "nonexistent.json")
        assert pm.check_permission("any_tool", "any_category") == "prompt"

    def test_malformed_json_uses_safe_default(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("not json at all", encoding="utf-8")
        pm = PermissionManager(path=bad_file)
        assert pm.check_permission("any_tool", "any_category") == "prompt"

    def test_non_object_root_uses_safe_default(self, tmp_path: Path) -> None:
        bad_file = tmp_path / "array.json"
        bad_file.write_text("[1, 2, 3]", encoding="utf-8")
        pm = PermissionManager(path=bad_file)
        assert pm.check_permission("any_tool", "any_category") == "prompt"

    def test_reload_picks_up_changes(self, permissions_file: Path) -> None:
        pm = PermissionManager(path=permissions_file)
        assert pm.check_permission("read_file", "filesystem") == "allow"

        # Overwrite with deny-all
        data = {"default_policy": "deny", "tools": {}, "categories": {}}
        permissions_file.write_text(json.dumps(data), encoding="utf-8")

        pm.reload()
        assert pm.check_permission("read_file", "filesystem") == "deny"

    def test_invalid_policy_value_ignored(self, tmp_path: Path) -> None:
        data = {
            "default_policy": "prompt",
            "tools": {
                "filesystem": {
                    "read_file": {"policy": "yolo"},  # invalid policy
                }
            },
            "categories": {},
        }
        path = tmp_path / "permissions.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        pm = PermissionManager(path=path)
        # "yolo" is invalid, skipped → falls through to default_policy "prompt"
        assert pm.check_permission("read_file", "filesystem") == "prompt"

    def test_empty_file_uses_safe_default(self, tmp_path: Path) -> None:
        empty_file = tmp_path / "empty.json"
        empty_file.write_text("{}", encoding="utf-8")
        pm = PermissionManager(path=empty_file)
        # No default_policy key → hard-coded safe default "prompt"
        assert pm.check_permission("any_tool", "any_category") == "prompt"


# ---------------------------------------------------------------------------
# StepRunner integration tests
# ---------------------------------------------------------------------------


class TestStepRunnerPermissionIntegration:
    """Test that the StepRunner respects PermissionManager policies."""

    def test_allow_policy_skips_approval(self, manager: PermissionManager) -> None:
        """Tool with 'allow' policy should execute without triggering approval."""
        registry = _build_registry_with_tool("read_file", "filesystem", requires_approval=True)
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("read_file")
        result = runner.run(state, state.steps[0])
        # Should complete, not pending_approval
        assert result.status == "completed"

    def test_prompt_policy_triggers_approval(self, manager: PermissionManager) -> None:
        """Tool with 'prompt' policy should trigger approval flow."""
        registry = _build_registry_with_tool("write_file", "filesystem", requires_approval=False)
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("write_file")
        result = runner.run(state, state.steps[0])
        assert result.status == "pending_approval"
        assert result.approval_request is not None

    def test_deny_policy_blocks_execution(self, manager: PermissionManager) -> None:
        """Tool with 'deny' policy should fail with clear error."""
        registry = _build_registry_with_tool("delete_file", "filesystem")
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("delete_file")
        result = runner.run(state, state.steps[0])
        assert result.status == "failed"
        assert "denied by permission policy" in str(result.result)

    def test_category_deny_blocks_unlisted_tool(self, manager: PermissionManager) -> None:
        """Tool not in per-tool section but in denied category → blocked."""
        registry = _build_registry_with_tool("dangerous_tool", "system")
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("dangerous_tool")
        result = runner.run(state, state.steps[0])
        assert result.status == "failed"
        assert "denied by permission policy" in str(result.result)

    def test_no_permission_manager_uses_tool_definition(self) -> None:
        """Without a PermissionManager, falls back to ToolDefinition.requires_approval."""
        registry = _build_registry_with_tool("read_file", "filesystem", requires_approval=True)
        runner = _make_step_runner(registry, permission_manager=None)
        state = _make_state("read_file")
        result = runner.run(state, state.steps[0])
        # ToolDefinition says requires_approval=True → should trigger approval
        assert result.status == "pending_approval"

    def test_allow_overrides_tool_definition_approval(self, manager: PermissionManager) -> None:
        """PermissionManager 'allow' should override ToolDefinition.requires_approval=True."""
        registry = _build_registry_with_tool("read_file", "filesystem", requires_approval=True)
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("read_file")
        result = runner.run(state, state.steps[0])
        # PermissionManager says "allow" → should NOT trigger approval
        assert result.status == "completed"

    def test_prompt_overrides_tool_definition_no_approval(self, manager: PermissionManager) -> None:
        """PermissionManager 'prompt' should override ToolDefinition.requires_approval=False."""
        registry = _build_registry_with_tool("write_file", "filesystem", requires_approval=False)
        runner = _make_step_runner(registry, permission_manager=manager)
        state = _make_state("write_file")
        result = runner.run(state, state.steps[0])
        # PermissionManager says "prompt" → should trigger approval even though tool says no
        assert result.status == "pending_approval"
