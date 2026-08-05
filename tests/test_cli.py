from __future__ import annotations

import json
import socket

from ai_core.cli import main as cli_main
from ai_core.cli.model_setup import setup_models
from ai_core.cli import tui


def test_cli_runtime_show(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "get_runtime_status",
        lambda base_url: {
            "configured_runtime": "auto",
            "selected_runtime_by_role": {"planning": "airllm"},
            "issues": {},
            "detected_ram_gb": 8.0,
            "low_memory_threshold_gb": 12.0,
        },
    )

    exit_code = cli_main.main(["runtime"])

    assert exit_code == 0
    stdout = capsys.readouterr().out
    payload = json.loads(stdout)
    assert payload["configured_runtime"] == "auto"
    assert "Conversation mode active" not in stdout


def _model_progress_response() -> dict[str, object]:
    return {
        "runtime": "ollama",
        "intent": {
            "model_name": "phi3:mini",
            "state": "INSTALLED",
            "progress": {"status": "complete", "percent": 100.0},
        },
        "planning": {
            "model_name": "gemma:2b",
            "state": "DOWNLOADING",
            "progress": {"status": "downloading", "percent": 42.5},
        },
        "coding": {
            "model_name": "qwen2.5-coder:7b",
            "state": "NOT_INSTALLED",
        },
        "analysis": {
            "model_name": "mistral:7b",
            "state": "FAILED",
            "progress": {"status": "retrying", "percent": 18},
        },
    }


def test_cli_model_progress_human_readable(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli_main, "get_models", lambda base_url: _model_progress_response())

    exit_code = cli_main.main(["--model-progress"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "Model Download Progress" in output
    assert "phi3:mini" in output
    assert "42.50%" in output
    assert "qwen2.5-coder:7b" in output
    assert "18.00%" in output


def test_cli_model_progress_json(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli_main, "get_models", lambda base_url: _model_progress_response())

    exit_code = cli_main.main(["--model-progress", "--json"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    by_role = {item["role"]: item for item in payload["models"]}
    assert by_role["planning"]["percent"] == 42.5
    assert by_role["coding"]["percent"] == 0.0
    assert by_role["intent"]["percent"] == 100.0
    assert by_role["analysis"]["percent"] == 18.0


def test_cli_model_progress_reports_daemon_error(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli_main, "get_models", lambda base_url: (_ for _ in ()).throw(cli_main.CliError("offline")))

    exit_code = cli_main.main(["--model-progress"])

    assert exit_code == 1
    assert "Error: offline" in capsys.readouterr().err


def test_cli_runtime_update(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "set_runtime_mode",
        lambda runtime, base_url: {
            "configured_runtime": runtime,
            "selected_runtime_by_role": {"planning": "ollama"},
            "issues": {},
            "detected_ram_gb": 16.0,
            "low_memory_threshold_gb": 12.0,
        },
    )

    exit_code = cli_main.main(["runtime", "ollama"])

    assert exit_code == 0
    stdout = capsys.readouterr().out
    payload = json.loads(stdout)
    assert payload["configured_runtime"] == "ollama"


def test_cli_models_set_role(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "set_model_role",
        lambda role, runtime, model_name, base_url: {
            role: {
                "configured": {runtime: model_name},
                "runtime": runtime,
                "model_name": model_name,
                "installed": True,
            },
            "runtime": "auto",
        },
    )

    exit_code = cli_main.main(["models", "set-role", "planning", "ollama", "mistral:7b"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["planning"]["configured"]["ollama"] == "mistral:7b"


def test_cli_models_retry(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "retry_model_downloads",
        lambda role, base_url: {
            "role": role or "all",
            "message": "Model mistral:7b is downloading. You can run basic tasks.",
        },
    )

    exit_code = cli_main.main(["models", "retry", "planning"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["role"] == "planning"


def test_model_setup_recommended_flow(monkeypatch) -> None:
    monkeypatch.setattr("ai_core.cli.model_setup._interactive_enabled", lambda: True)
    selections: list[dict[str, object]] = []

    def choose(**kwargs: object) -> str:
        selections.append(kwargs)
        return "recommended"

    configured: list[dict[str, str]] = []
    response = setup_models(
        "http://testserver",
        hardware_provider=lambda: {"ram_gb": 16.0, "cpu_cores": 8},
        selector=choose,
        configure_models=lambda assignments, base_url: configured.append(assignments) or {"queued_roles": ["intent"]},
    )

    assert response["profile"] == "mid_range_recommended"
    assert configured == [{
        "intent": "phi3:mini",
        "planning": "mistral:7b",
        "coding": "qwen2.5-coder:7b",
        "analysis": "mistral:7b",
    }]
    assert len(selections) == 1
    assert selections[0]["default_value"] == "recommended"


def test_model_setup_custom_selects_each_role(monkeypatch) -> None:
    monkeypatch.setattr("ai_core.cli.model_setup._interactive_enabled", lambda: True)
    choices = iter(["custom", "phi3:mini", "mistral:7b", "qwen2.5-coder:7b", "gemma:2b"])
    prompts: list[str] = []

    def choose(**kwargs: object) -> str:
        prompts.append(str(kwargs["title"]))
        return next(choices)

    configured: list[dict[str, str]] = []
    setup_models(
        "http://testserver",
        hardware_provider=lambda: {"ram_gb": 8.0, "cpu_cores": 4},
        selector=choose,
        configure_models=lambda assignments, base_url: configured.append(assignments) or {},
    )

    assert prompts == [
        "AI Model Setup & Installation",
        "Select Intent Model",
        "Select Planning Model",
        "Select Coding Model",
        "Select Analysis Model",
    ]
    assert configured[0] == {
        "intent": "phi3:mini",
        "planning": "mistral:7b",
        "coding": "qwen2.5-coder:7b",
        "analysis": "gemma:2b",
    }


def test_model_setup_noninteractive_uses_recommended(monkeypatch) -> None:
    monkeypatch.setenv("INTERACTIVE", "0")
    selector_called = False

    def choose(**kwargs: object) -> str:
        nonlocal selector_called
        selector_called = True
        return "skip"

    response = setup_models(
        "http://testserver",
        hardware_provider=lambda: {"ram_gb": 8.0, "cpu_cores": 2},
        selector=choose,
        configure_models=lambda assignments, base_url: {"assignments": assignments},
    )

    assert response["profile"] == "low_end_recommended"
    assert response["assignments"]["coding"] == "qwen2.5-coder:1.5b"
    assert selector_called is False


def test_render_tui_selector_uses_text_fallback(monkeypatch, capsys) -> None:
    monkeypatch.setattr(tui, "_is_interactive_terminal", lambda: False)
    monkeypatch.setattr(tui, "input", lambda prompt: "2", raising=False)

    selected = tui.render_tui_selector(
        "Choose a model",
        "Select a recovery action.",
        [("yes", "Restart"), ("no", "Continue")],
        default_value="no",
    )

    assert selected == "no"
    output = capsys.readouterr().out
    assert "Choose a model" in output
    assert "1. Restart" in output


def test_render_tui_selector_returns_default_on_eof(monkeypatch) -> None:
    monkeypatch.setattr(tui, "_is_interactive_terminal", lambda: False)

    def raise_eof(prompt: str) -> str:
        raise EOFError

    monkeypatch.setattr(tui, "input", raise_eof, raising=False)

    selected = tui.render_tui_selector(
        "Choose",
        "Message",
        [("yes", "Yes"), ("no", "No")],
        default_value="no",
    )

    assert selected == "no"


def _failed_model_response() -> dict[str, object]:
    return {
        "task_id": "task-failed",
        "status": "failed",
        "success": False,
        "message": cli_main.MODEL_DOWNLOAD_FAILURE_MESSAGE,
        "command": "create folder demo",
        "cwd": "/tmp",
        "steps": [],
        "result": {
            "status": "failed",
            "model_state": "FAILED",
            "errors": [{"message": cli_main.MODEL_DOWNLOAD_FAILURE_MESSAGE}],
        },
        "approval_request": None,
    }


def _successful_task_response() -> dict[str, object]:
    return {
        "task_id": "task-success",
        "status": "completed",
        "success": True,
        "message": "Task completed successfully.",
        "command": "create folder demo",
        "cwd": "/tmp",
        "steps": [],
        "result": {
            "status": "completed",
            "files_modified": ["demo"],
            "steps_completed": [],
            "errors": [],
        },
        "approval_request": None,
    }


def test_cli_failed_model_yes_retries_download_and_task(monkeypatch, capsys) -> None:
    responses = [_failed_model_response(), _successful_task_response()]
    calls: list[tuple[str, str, dict[str, object]]] = []

    def fake_submit(command: str, base_url: str, **kwargs: object) -> dict[str, object]:
        calls.append((command, base_url, kwargs))
        return responses.pop(0)

    retry_calls: list[tuple[str | None, str]] = []
    monkeypatch.setattr(cli_main, "submit_task", fake_submit)
    monkeypatch.setattr(cli_main, "render_tui_selector", lambda **kwargs: "yes")
    monkeypatch.setattr(
        cli_main,
        "retry_model_downloads",
        lambda role, base_url: retry_calls.append((role, base_url)) or {"queued_roles": ["intent"]},
    )

    exit_code = cli_main.main(["create", "folder", "demo"])

    assert exit_code == 0
    assert len(calls) == 2
    assert calls[1][2] == {}
    assert retry_calls == [("all", "http://127.0.0.1:8000")]
    assert "[✓] Model downloads resumed in background." in capsys.readouterr().out


def test_cli_failed_model_no_returns_model_failure(monkeypatch, capsys) -> None:
    response = _failed_model_response()
    calls: list[dict[str, object]] = []

    def fake_submit(command: str, base_url: str, **kwargs: object) -> dict[str, object]:
        calls.append(kwargs)
        return response

    monkeypatch.setattr(cli_main, "submit_task", fake_submit)
    monkeypatch.setattr(cli_main, "render_tui_selector", lambda **kwargs: "no")

    exit_code = cli_main.main(["create", "folder", "demo"])

    assert exit_code == 0
    assert calls == [{}]
    assert "Model downloads resumed" not in capsys.readouterr().out


def test_cli_rollback_list(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "list_rollback_candidates",
        lambda base_url: [{"task_id": "task-1", "step_index": 0, "snapshot_types": ["file"]}],
    )

    exit_code = cli_main.main(["rollback"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["task_id"] == "task-1"


def test_cli_rollback_execute(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "rollback_task",
        lambda task_id, step_index, base_url: {
            "success": True,
            "task_id": task_id,
            "step_index": step_index,
            "reverted_snapshots": 1,
        },
    )

    exit_code = cli_main.main(["rollback", "task-1", "0"])

    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["reverted_snapshots"] == 1


def test_cli_task_greeting_prints_json_then_hello(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "submit_task",
        lambda command, base_url: {
            "task_id": "task-1",
            "status": "completed",
            "success": True,
            "message": "Conversation mode active.",
            "command": command,
            "cwd": "/root",
            "steps": [],
            "result": {
                "status": "completed",
                "routing": {"task_type": "planning", "role": "planning"},
                "files_modified": [],
                "steps_completed": [],
                "errors": [],
                "model_notices": [],
                "conversation": {
                    "mode": "conversation",
                    "agent": "planning",
                    "message": "Conversation mode active. Clarify requirements or say what to execute next.",
                    "command": command,
                    "cwd": "/root",
                },
            },
            "approval_request": None,
        },
    )

    exit_code = cli_main.main(["hi"])

    assert exit_code == 0
    stdout_lines = capsys.readouterr().out.strip().splitlines()
    assert json.loads("\n".join(stdout_lines[:-1]))["command"] == "hi"
    assert stdout_lines[-1] == "Hello."


def test_cli_task_conversation_prints_json_then_conversation_message(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "submit_task",
        lambda command, base_url: {
            "task_id": "task-4",
            "status": "completed",
            "success": True,
            "message": "I'm doing well. How can I help you today?",
            "command": command,
            "cwd": "/root",
            "steps": [],
            "result": {
                "status": "completed",
                "routing": {"task_type": "planning", "role": "planning"},
                "files_modified": [],
                "steps_completed": [],
                "errors": [],
                "model_notices": [],
                "conversation": {
                    "mode": "conversation",
                    "agent": "planning",
                    "message": "I'm doing well. How can I help you today?",
                    "command": command,
                    "cwd": "/root",
                },
            },
            "approval_request": None,
        },
    )

    exit_code = cli_main.main(["how", "are", "you"])

    assert exit_code == 0
    stdout_lines = capsys.readouterr().out.strip().splitlines()
    assert json.loads("\n".join(stdout_lines[:-1]))["command"] == "how are you"
    assert stdout_lines[-1] == "I'm doing well. How can I help you today?"


def test_cli_task_folder_creation_prints_json_then_success_summary(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "submit_task",
        lambda command, base_url: {
            "task_id": "task-2",
            "status": "completed",
            "success": True,
            "message": "Task completed successfully.",
            "command": command,
            "cwd": "/root",
            "steps": [],
            "result": {
                "status": "completed",
                "routing": {"task_type": "system", "role": "planning"},
                "files_modified": ["test_project"],
                "steps_completed": [
                    {
                        "step_index": 0,
                        "step": "Create folder test_project",
                        "role": "executor",
                        "tool_name": "create_folder",
                    }
                ],
                "errors": [],
                "model_notices": [],
            },
            "approval_request": None,
        },
    )

    exit_code = cli_main.main(["create", "a", "folder", "test_project"])

    assert exit_code == 0
    stdout_lines = capsys.readouterr().out.strip().splitlines()
    assert json.loads("\n".join(stdout_lines[:-1]))["result"]["files_modified"] == ["test_project"]
    assert stdout_lines[-1] == 'I have successfully created the folder "test_project".'


def test_cli_task_failure_prints_json_then_failure_summary(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli_main,
        "submit_task",
        lambda command, base_url: {
            "task_id": "task-3",
            "status": "failed",
            "success": False,
            "message": "This task requires a more capable model. Please wait for the model to finish downloading.",
            "command": command,
            "cwd": "/root",
            "steps": [],
            "result": {
                "status": "failed",
                "routing": {"task_type": "coding", "role": "coding"},
                "files_modified": [],
                "steps_completed": [],
                "errors": [
                    {
                        "message": "This task requires a more capable model. Please wait for the model to finish downloading.",
                        "type": "model_unavailable",
                    }
                ],
                "model_notices": [],
            },
            "approval_request": None,
        },
    )

    exit_code = cli_main.main(["create", "a", "fastapi", "app"])

    assert exit_code == 0
    stdout_lines = capsys.readouterr().out.strip().splitlines()
    assert json.loads("\n".join(stdout_lines[:-1]))["status"] == "failed"
    assert stdout_lines[-1] == (
        "Task failed: This task requires a more capable model. Please wait for the model to finish downloading."
    )


def test_submit_task_uses_extended_task_timeout(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_post(url: str, payload: dict[str, object], *, timeout_seconds: float) -> dict[str, object]:
        captured["url"] = url
        captured["payload"] = payload
        captured["timeout_seconds"] = timeout_seconds
        return {"status": "completed"}

    monkeypatch.setattr(cli_main, "_http_post_json", fake_post)

    cli_main.submit_task("create folder demo", "http://127.0.0.1:8000")

    assert captured["url"] == "http://127.0.0.1:8000/task"
    assert captured["timeout_seconds"] == cli_main.DEFAULT_TASK_TIMEOUT_SECONDS


def test_http_post_json_wraps_socket_timeout(monkeypatch) -> None:
    def fake_urlopen(*args, **kwargs):
        raise socket.timeout("timed out")

    monkeypatch.setattr(cli_main.request, "urlopen", fake_urlopen)

    try:
        cli_main._http_post_json("http://127.0.0.1:8000/task", {"command": "hi"})
    except cli_main.CliError as exc:
        assert "timed out" in str(exc)
    else:
        raise AssertionError("expected CliError")
