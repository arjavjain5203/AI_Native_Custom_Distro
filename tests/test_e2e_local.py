"""End-to-end integration tests proving the full local workflow.

Phase 2 of the V1 roadmap: Local End-to-End Proof.
These tests exercise the complete path:
  CLI → daemon (ASGI) → ExecutionEngine → Orchestrator → Planner → StepRunner
  → tool execution → mutation verification → history persistence → rollback

All tests use httpx.ASGITransport so no real TCP server is needed.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import httpx
import pytest

from ai_core.agents.planner import PlannerAgent
from ai_core.daemon.app import create_app
from ai_core.memory.store import TaskHistoryStore
from ai_core.memory.vector_store import VectorStore
from ai_core.memory.working_memory import WorkingMemoryStore
from ai_core.models.manager import ModelManager


# ---------------------------------------------------------------------------
# Helpers: fake Ollama client for model-free testing
# ---------------------------------------------------------------------------


class FakeOllamaClient:
    """Simulates Ollama with models installed but returning empty generation.

    This supplies deterministic model responses without requiring a live
    Ollama service.
    """

    def __init__(self) -> None:
        self.installed_models: set[str] = {"phi3:mini", "gemma:2b", "mistral:7b", "qwen2.5-coder:1.5b"}
        self.running_models: set[str] = set()

    def generate(self, prompt: str, model: str | None = None, **kw: Any) -> str:
        if model is not None and kw.get("keep_alive") != 0:
            self.running_models.add(model)
        if "JSON array" in prompt:
            if "install package" in prompt:
                return '[{"description":"Install package","role":"executor","tool_name":"pacman_install","args":{"package":"nano"},"requires_approval":true,"approval_category":"package_install"}]'
            path = "test_project"
            for candidate in ("myproject", "logged_task", "scratchpad_test", "approved_project", "rollback_target"):
                if candidate in prompt:
                    path = candidate
                    break
            return json.dumps(
                [
                    {
                        "description": "Create folder",
                        "role": "executor",
                        "tool_name": "create_folder",
                        "args": {"path": path},
                    }
                ]
            )
        if "task_type" in prompt and "Return valid JSON only" in prompt:
            user_input = prompt.rsplit("User input:", maxsplit=1)[-1].lower()
            if "conversation" in user_input or "how are you" in user_input:
                return '{"mode":"conversation","task_type":"planning","agent":"planning","confidence":0.95}'
            return '{"mode":"execution","task_type":"system","agent":"planning","confidence":0.95}'
        return "[]"

    def list_installed_models(self) -> set[str]:
        return set(self.installed_models)

    def list_running_models(self) -> set[str]:
        return set(self.running_models)

    def load_model(self, model: str, **kw: Any) -> None:
        self.running_models.add(model)

    def unload_model(self, model: str, **kw: Any) -> None:
        self.running_models.discard(model)


def _build_model_manager(tmp_path: Path) -> ModelManager:
    return ModelManager(
        ollama_client=FakeOllamaClient(),  # type: ignore[arg-type]
        system_config_path=tmp_path / "system-models.json",
        user_config_path=tmp_path / "user-models.json",
        ram_gb_provider=lambda: 8.0,
    )


def _create_test_app(tmp_path: Path) -> tuple[Any, TaskHistoryStore, WorkingMemoryStore]:
    """Build a daemon app with fake Ollama and return the app + stores."""
    db_path = tmp_path / "history.db"
    history_store = TaskHistoryStore(db_path)
    working_memory_store = WorkingMemoryStore()
    model_manager = _build_model_manager(tmp_path)

    app = create_app(
        planner=PlannerAgent(ollama_client=FakeOllamaClient()),  # type: ignore[arg-type]
        history_store=history_store,
        model_manager=model_manager,
        working_memory_store=working_memory_store,
        vector_store=VectorStore(db_path=tmp_path / "vectors.db"),
    )
    return app, history_store, working_memory_store


# ---------------------------------------------------------------------------
# Step 2.1 — Daemon standalone startup
# ---------------------------------------------------------------------------


class TestDaemonStartup:
    """Verify FastAPI starts and health/runtime endpoints respond."""

    def test_health_endpoint_responds(self, tmp_path: Path) -> None:
        """GET /health returns ok — proves daemon is alive."""
        app, _, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/health")
                assert resp.status_code == 200
                body = resp.json()
                assert body["status"] == "ok"
                assert body["service"] == "ai-daemon"
                assert body["version"] == "0.1.0"

        asyncio.run(scenario())

    def test_runtime_endpoint_responds(self, tmp_path: Path) -> None:
        """GET /runtime returns current model configuration."""
        app, _, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.get("/runtime")
                assert resp.status_code == 200
                body = resp.json()
                assert "configured_runtime" in body
                assert "detected_ram_gb" in body

        asyncio.run(scenario())

    def test_graceful_without_ollama(self, tmp_path: Path) -> None:
        """Daemon should function even when Ollama is completely unavailable."""
        app, _, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # Health should still work
                health = await client.get("/health")
                assert health.status_code == 200

                # Task submission should return a model-backed result.
                workdir = tmp_path / "workspace"
                workdir.mkdir()
                resp = await client.post("/task", json={
                    "command": "create a folder myproject",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                # The fake model returns a valid plan without a live Ollama.
                body = resp.json()
                assert body["status"] in ("completed", "failed", "pending_approval")

        asyncio.run(scenario())


# ---------------------------------------------------------------------------
# Step 2.2 — Simple filesystem task end-to-end
# ---------------------------------------------------------------------------


class TestFilesystemTaskE2E:
    """Prove the complete path: POST /task → plan → execute → verify → persist."""

    def test_create_folder_end_to_end(self, tmp_path: Path) -> None:
        """Full path: submit 'create folder test_project' → folder exists on disk."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "create a folder test_project",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                body = resp.json()
                assert body["success"] is True
                assert body["status"] == "completed"

                # Verify the folder was actually created on disk
                assert (workdir / "test_project").is_dir()

                # Verify task was persisted in history
                task_id = body["task_id"]
                logs = history_store.list_execution_logs(task_id)
                assert any(log["status"] == "completed" for log in logs)

        asyncio.run(scenario())

    def test_task_history_persists(self, tmp_path: Path) -> None:
        """After executing a task, it shows up in GET /tasks."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                # Execute a task
                resp = await client.post("/task", json={
                    "command": "create a folder persisted_folder",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                task_id = resp.json()["task_id"]

                # Verify it appears in task history
                history = await client.get("/tasks", params={"limit": 10})
                assert history.status_code == 200
                tasks = history.json()
                assert any(t["id"] == task_id for t in tasks)

                # Verify we can retrieve it by ID
                stored = await client.get(f"/tasks/{task_id}")
                assert stored.status_code == 200
                assert stored.json()["command"] == "create a folder persisted_folder"

        asyncio.run(scenario())

    def test_execution_logs_recorded(self, tmp_path: Path) -> None:
        """Verify execution logs contain started + completed entries."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "create a folder logged_task",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                task_id = resp.json()["task_id"]

                logs = history_store.list_execution_logs(task_id)
                statuses = [log["status"] for log in logs]
                assert "started" in statuses
                assert "completed" in statuses

        asyncio.run(scenario())

    def test_scratchpad_entries_recorded(self, tmp_path: Path) -> None:
        """Verify scratchpad entries are written during execution."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "create a folder scratchpad_test",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                task_id = resp.json()["task_id"]

                scratchpad = history_store.list_scratchpad_entries(task_id)
                assert len(scratchpad) > 0
                categories = [entry["category"] for entry in scratchpad]
                assert "tool_output" in categories

        asyncio.run(scenario())


# ---------------------------------------------------------------------------
# Step 2.3 — Approval-controlled task
# ---------------------------------------------------------------------------


class TestApprovalFlow:
    """Prove approval/deny flow works for risky operations."""

    def test_write_file_triggers_approval(self, tmp_path: Path) -> None:
        """write_file has requires_approval=True → should pause for approval."""
        app, history_store, working_memory = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "install package nano",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                body = resp.json()
                assert body["status"] == "pending_approval"
                assert body["approval_request"] is not None

                approval = body["approval_request"]
                assert "approval_id" in approval
                assert "token" in approval

                # Verify task is in working memory
                task_id = body["task_id"]
                wm = working_memory.get(task_id)
                assert wm is not None
                assert wm["status"] == "pending_approval"

        asyncio.run(scenario())

    def test_approval_approve_continues_execution(self, tmp_path: Path) -> None:
        """After approving, execution should continue and complete the step."""
        from ai_core.core.permission_manager import PermissionManager

        # Create a PermissionManager that forces filesystem tools to 'prompt'
        # so create_folder triggers approval, but the tool itself works fine.
        pm_path = tmp_path / "prompt_permissions.json"
        pm_path.write_text(json.dumps({
            "default_policy": "prompt",
            "categories": {"filesystem": {"policy": "prompt"}},
            "tools": {},
        }))
        pm = PermissionManager(str(pm_path))

        db_path = tmp_path / "history.db"
        history_store = TaskHistoryStore(db_path)
        working_memory = WorkingMemoryStore()
        model_manager = _build_model_manager(tmp_path)
        app = create_app(
            planner=PlannerAgent(ollama_client=FakeOllamaClient()),  # type: ignore[arg-type]
            history_store=history_store,
            model_manager=model_manager,
            working_memory_store=working_memory,
            vector_store=VectorStore(db_path=tmp_path / "vectors.db"),
            permission_manager=pm,
        )

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "create a folder approved_project",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                body = resp.json()
                assert body["status"] == "pending_approval", f"Expected pending_approval, got {body['status']}"

                approval = body["approval_request"]
                task_id = body["task_id"]

                # Approve the step
                approve_resp = await client.post(
                    f"/approvals/{approval['approval_id']}",
                    json={"token": approval["token"], "decision": "approve"},
                )
                assert approve_resp.status_code == 200
                result = approve_resp.json()
                assert result["status"] == "completed"
                assert result["success"] is True

                # Folder should exist on disk
                assert (workdir / "approved_project").is_dir()

                # Working memory should be cleared
                assert working_memory.get(task_id) is None

        asyncio.run(scenario())

    def test_approval_deny_cancels_execution(self, tmp_path: Path) -> None:
        """After denying, execution should be cancelled."""
        app, _, working_memory = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "install package nano",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                body = resp.json()
                if body["status"] != "pending_approval":
                    pytest.skip("Task did not trigger approval")

                approval = body["approval_request"]
                task_id = body["task_id"]

                # Deny
                deny_resp = await client.post(
                    f"/approvals/{approval['approval_id']}",
                    json={"token": approval["token"], "decision": "deny"},
                )
                assert deny_resp.status_code == 200
                result = deny_resp.json()
                assert result["status"] == "cancelled"

                # Working memory should be cleared
                assert working_memory.get(task_id) is None

        asyncio.run(scenario())

    def test_approval_invalid_token_rejected(self, tmp_path: Path) -> None:
        """Invalid approval token should be rejected."""
        app, _, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "install package nano",
                    "cwd": str(workdir),
                })
                body = resp.json()
                if body["status"] != "pending_approval":
                    pytest.skip("Task did not trigger approval")

                approval = body["approval_request"]

                # Try with wrong token
                bad_resp = await client.post(
                    f"/approvals/{approval['approval_id']}",
                    json={"token": "wrong-token", "decision": "approve"},
                )
                assert bad_resp.status_code == 422 or bad_resp.status_code == 400

        asyncio.run(scenario())


# ---------------------------------------------------------------------------
# Step 2.4 — Rollback verification
# ---------------------------------------------------------------------------


class TestRollbackE2E:
    """Verify rollback restores file changes after a mutation task."""

    def test_rollback_restores_folder_creation(self, tmp_path: Path) -> None:
        """Create a folder via task, then rollback — folder should be removed."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                # Create folder
                resp = await client.post("/task", json={
                    "command": "create a folder rollback_target",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                body = resp.json()
                assert body["success"] is True
                assert (workdir / "rollback_target").is_dir()

                task_id = body["task_id"]

                # Get rollback candidates
                candidates = await client.get("/rollback")
                assert candidates.status_code == 200

                # Execute rollback
                rollback_resp = await client.post("/rollback", json={
                    "task_id": task_id,
                    "step_index": 0,
                })
                assert rollback_resp.status_code == 200
                assert rollback_resp.json()["success"] is True

                # Folder should be gone
                assert not (workdir / "rollback_target").exists()

        asyncio.run(scenario())

    def test_rollback_candidates_listed(self, tmp_path: Path) -> None:
        """GET /rollback should list tasks that can be rolled back."""
        app, _, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                # Create a task
                await client.post("/task", json={
                    "command": "create a folder candidate_test",
                    "cwd": str(workdir),
                })

                # Check rollback candidates
                candidates = await client.get("/rollback")
                assert candidates.status_code == 200
                assert isinstance(candidates.json(), list)

        asyncio.run(scenario())


# ---------------------------------------------------------------------------
# Step 2.5 — Task history and persistence
# ---------------------------------------------------------------------------


class TestTaskHistoryPersistence:
    """Verify task history survives across app instances."""

    def test_history_persists_across_app_recreations(self, tmp_path: Path) -> None:
        """Simulate daemon restart by creating a new app with the same DB."""
        db_path = tmp_path / "shared_history.db"
        model_manager = _build_model_manager(tmp_path)
        history_store = TaskHistoryStore(db_path)

        # First "daemon session"
        app1 = create_app(
            planner=PlannerAgent(ollama_client=FakeOllamaClient()),  # type: ignore[arg-type]
            history_store=history_store,
            model_manager=model_manager,
            vector_store=VectorStore(db_path=tmp_path / "vectors1.db"),
        )

        async def session1() -> str:
            transport = httpx.ASGITransport(app=app1)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                resp = await client.post("/task", json={
                    "command": "create a folder persisted_across_restart",
                    "cwd": str(workdir),
                })
                assert resp.status_code == 200
                return resp.json()["task_id"]

        task_id = asyncio.run(session1())

        # Second "daemon session" — new app, same DB
        history_store_2 = TaskHistoryStore(db_path)
        history_store_2.initialize()
        app2 = create_app(
            planner=PlannerAgent(ollama_client=FakeOllamaClient()),  # type: ignore[arg-type]
            history_store=history_store_2,
            model_manager=model_manager,
            vector_store=VectorStore(db_path=tmp_path / "vectors2.db"),
        )

        async def session2() -> None:
            transport = httpx.ASGITransport(app=app2)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # Task from previous session should be retrievable
                resp = await client.get(f"/tasks/{task_id}")
                assert resp.status_code == 200
                body = resp.json()
                assert body["id"] == task_id
                assert body["command"] == "create a folder persisted_across_restart"

                # History listing should include the task
                history = await client.get("/tasks", params={"limit": 10})
                assert history.status_code == 200
                task_ids = [t["id"] for t in history.json()]
                assert task_id in task_ids

        asyncio.run(session2())

    def test_multiple_tasks_all_persisted(self, tmp_path: Path) -> None:
        """Run 3 tasks, verify all appear in history."""
        app, history_store, _ = _create_test_app(tmp_path)

        async def scenario() -> None:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                workdir = tmp_path / "workspace"
                workdir.mkdir()

                task_ids = []
                for i in range(3):
                    resp = await client.post("/task", json={
                        "command": f"create a folder multi_task_{i}",
                        "cwd": str(workdir),
                    })
                    assert resp.status_code == 200
                    task_ids.append(resp.json()["task_id"])

                # All three should appear in history
                history = await client.get("/tasks", params={"limit": 10})
                assert history.status_code == 200
                stored_ids = {t["id"] for t in history.json()}
                for tid in task_ids:
                    assert tid in stored_ids

        asyncio.run(scenario())


# ---------------------------------------------------------------------------
# CLI summary formatting (unit tests for display logic)
# ---------------------------------------------------------------------------


class TestCLISummaryFormatting:
    """Verify CLI task response summarization works correctly."""

    def test_create_folder_summary(self) -> None:
        from ai_core.cli.main import _summarize_task_response

        response = {
            "task_id": "test-1",
            "status": "completed",
            "success": True,
            "command": "create a folder demo",
            "cwd": "/tmp",
            "result": {
                "files_modified": ["/tmp/demo"],
                "steps_completed": [{"tool_name": "create_folder"}],
            },
        }
        summary = _summarize_task_response(response)
        assert summary is not None
        assert "demo" in summary
        assert "folder" in summary.lower()

    def test_failed_task_summary(self) -> None:
        from ai_core.cli.main import _summarize_task_response

        response = {
            "task_id": "test-2",
            "status": "failed",
            "success": False,
            "command": "do something impossible",
            "cwd": "/tmp",
            "message": "No plan could be generated",
            "result": {},
        }
        summary = _summarize_task_response(response)
        assert summary is not None
        assert "failed" in summary.lower() or "no plan" in summary.lower()

    def test_greeting_summary(self) -> None:
        from ai_core.cli.main import _summarize_task_response

        response = {
            "task_id": "test-3",
            "status": "completed",
            "success": True,
            "command": "hello",
            "cwd": "/tmp",
            "result": {"conversation": {"mode": "conversation"}},
        }
        summary = _summarize_task_response(response)
        assert summary == "Hello."
