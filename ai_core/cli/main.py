"""CLI entrypoint for the ai-os terminal."""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
from typing import Any
from urllib import error, request

from ai_core.core.config import API_BASE_URL
from ai_core.cli.tui import render_tui_selector
from ai_core.cli.model_setup import setup_models


class CliError(RuntimeError):
    """Raised when the CLI cannot complete a daemon request."""


DEFAULT_HTTP_TIMEOUT_SECONDS = float(os.environ.get("AI_OS_HTTP_TIMEOUT_SECONDS", "60"))
DEFAULT_TASK_TIMEOUT_SECONDS = float(os.environ.get("AI_OS_TASK_TIMEOUT_SECONDS", "300"))
GREETING_TOKENS = {"hi", "hello", "hey", "hii", "yo"}
MODEL_PROGRESS_ROLES = ("intent", "planning", "coding", "analysis")


def _build_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _http_get_json(url: str) -> dict[str, Any]:
    try:
        with request.urlopen(url, timeout=DEFAULT_HTTP_TIMEOUT_SECONDS) as response:
            payload = response.read().decode("utf-8")
    except error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise CliError(f"daemon returned HTTP {exc.code}: {details}") from exc
    except error.URLError as exc:
        raise CliError(f"could not reach daemon at {url}: {exc.reason}") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise CliError(f"request to daemon timed out after {int(DEFAULT_HTTP_TIMEOUT_SECONDS)} seconds: {url}") from exc

    try:
        return json.loads(payload)
    except json.JSONDecodeError as exc:
        raise CliError(f"daemon returned invalid JSON: {payload}") from exc


def _http_post_json(url: str, payload: dict[str, Any], *, timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    http_request = request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(http_request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise CliError(f"daemon returned HTTP {exc.code}: {details}") from exc
    except error.URLError as exc:
        raise CliError(f"could not reach daemon at {url}: {exc.reason}") from exc
    except (TimeoutError, socket.timeout) as exc:
        raise CliError(f"request to daemon timed out after {int(timeout_seconds)} seconds: {url}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CliError(f"daemon returned invalid JSON: {raw}") from exc


def get_health(base_url: str) -> dict[str, Any]:
    return _http_get_json(_build_url(base_url, "/health"))


def get_task(task_id: str, base_url: str) -> dict[str, Any]:
    return _http_get_json(_build_url(base_url, f"/tasks/{task_id}"))


def list_tasks(base_url: str, limit: int) -> list[dict[str, Any]]:
    url = _build_url(base_url, f"/tasks?limit={limit}")
    response = _http_get_json(url)
    if not isinstance(response, list):
        raise CliError(f"daemon returned invalid task list payload: {response}")
    return response


def submit_task(
    command: str,
    base_url: str,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"command": command, "cwd": os.getcwd()}
    return _http_post_json(
        _build_url(base_url, "/task"),
        payload,
        timeout_seconds=DEFAULT_TASK_TIMEOUT_SECONDS,
    )


def get_runtime_status(base_url: str) -> dict[str, Any]:
    return _http_get_json(_build_url(base_url, "/runtime"))


def set_runtime_mode(runtime: str, base_url: str) -> dict[str, Any]:
    return _http_post_json(_build_url(base_url, "/runtime"), {"runtime": runtime})


def get_models(base_url: str) -> dict[str, Any]:
    return _http_get_json(_build_url(base_url, "/models"))


def get_model_progress(base_url: str) -> dict[str, Any]:
    """Return normalized model download progress for each public role."""
    response = get_models(base_url)
    models: list[dict[str, Any]] = []
    for role in MODEL_PROGRESS_ROLES:
        role_payload = response.get(role, {})
        if not isinstance(role_payload, dict):
            role_payload = {}
        state = str(role_payload.get("state", "NOT_INSTALLED")).upper()
        progress = role_payload.get("progress")
        if not isinstance(progress, dict):
            progress = {}
        raw_percent = progress.get("percent")
        if isinstance(raw_percent, (int, float)):
            percent = max(0.0, min(100.0, float(raw_percent)))
        elif state == "INSTALLED":
            percent = 100.0
        else:
            percent = 0.0
        models.append(
            {
                "role": role,
                "model": role_payload.get("model_name"),
                "state": state,
                "percent": percent,
                "progress": progress,
            }
        )
    return {"models": models}


def _format_model_progress(progress_payload: dict[str, Any]) -> str:
    lines = ["Model Download Progress"]
    for item in progress_payload.get("models", []):
        model_name = str(item.get("model") or "-")
        lines.append(
            f"{str(item.get('role', '-')):<10} {model_name:<24} "
            f"{str(item.get('state', 'UNKNOWN')):<14} {float(item.get('percent', 0.0)):6.2f}%"
        )
    return "\n".join(lines)


def set_model_role(role: str, runtime: str, model_name: str, base_url: str) -> dict[str, Any]:
    return _http_post_json(
        _build_url(base_url, "/models/roles"),
        {"role": role, "runtime": runtime, "model_name": model_name},
    )


def retry_model_downloads(role: str | None, base_url: str) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if role is not None:
        payload["role"] = role
    return _http_post_json(_build_url(base_url, "/models/downloads"), payload)


def configure_models(assignments: dict[str, str], base_url: str) -> dict[str, Any]:
    return _http_post_json(_build_url(base_url, "/models/setup"), {"roles": assignments})


def submit_approval(approval_id: str, token: str, decision: str, base_url: str) -> dict[str, Any]:
    return _http_post_json(
        _build_url(base_url, f"/approvals/{approval_id}"),
        {"token": token, "decision": decision},
    )


def list_rollback_candidates(base_url: str, limit: int = 20) -> list[dict[str, Any]]:
    url = _build_url(base_url, f"/rollback?limit={limit}")
    response = _http_get_json(url)
    if not isinstance(response, list):
        raise CliError(f"daemon returned invalid rollback list payload: {response}")
    return response


def rollback_task(task_id: str, step_index: int, base_url: str) -> dict[str, Any]:
    return _http_post_json(
        _build_url(base_url, "/rollback"),
        {"task_id": task_id, "step_index": step_index},
    )


def _print_json(response: Any) -> None:
    print(json.dumps(response, indent=2))


def _is_task_response(response: Any) -> bool:
    if not isinstance(response, dict):
        return False
    required_keys = {"task_id", "status", "success", "command", "cwd", "result"}
    return required_keys.issubset(response.keys())


def _print_task_summary_if_available(response: Any) -> None:
    summary = _summarize_task_response(response)
    if summary:
        print(summary)


def _summarize_task_response(response: Any) -> str | None:
    if not _is_task_response(response):
        return None
    assert isinstance(response, dict)

    command = str(response.get("command", "")).strip()
    result = response.get("result", {})
    if not isinstance(result, dict):
        result = {}

    conversation = result.get("conversation", {})
    if isinstance(conversation, dict):
        greeting = _greeting_summary(command)
        if greeting:
            return greeting
        message = conversation.get("message")
        if isinstance(message, str) and message.strip():
            return message.strip()

    success = bool(response.get("success"))
    files_modified = result.get("files_modified", [])
    if not isinstance(files_modified, list):
        files_modified = []
    files_modified = [str(path).strip() for path in files_modified if isinstance(path, str) and str(path).strip()]

    steps_completed = result.get("steps_completed", [])
    if not isinstance(steps_completed, list):
        steps_completed = []

    if success and files_modified:
        single_path = files_modified[0] if len(files_modified) == 1 else None
        if single_path is not None:
            if _is_create_folder_step(steps_completed):
                return f'I have successfully created the folder "{single_path}".'
            if _is_create_file_step(steps_completed):
                return f'I have successfully created the file "{single_path}".'
            return f'I have successfully updated "{single_path}".'

        joined = ", ".join(f'"{path}"' for path in files_modified[:3])
        if len(files_modified) > 3:
            return f'I have successfully updated {len(files_modified)} paths, including {joined}.'
        return f"I have successfully updated {joined}."

    message = response.get("message")
    if isinstance(message, str) and message.strip() and message.strip() != "Task completed successfully.":
        if success:
            return message.strip()
        return f"Task failed: {message.strip()}"

    errors = result.get("errors", [])
    if isinstance(errors, list):
        for error_entry in errors:
            if isinstance(error_entry, dict):
                error_message = error_entry.get("message")
                if isinstance(error_message, str) and error_message.strip():
                    return f"Task failed: {error_message.strip()}"

    if success:
        return "Task completed successfully."
    return "Task failed."


def _greeting_summary(command: str) -> str | None:
    normalized = " ".join(command.lower().split())
    if normalized in GREETING_TOKENS:
        return "Hello."
    return None


def _is_create_folder_step(steps_completed: list[Any]) -> bool:
    if len(steps_completed) != 1:
        return False
    step = steps_completed[0]
    return isinstance(step, dict) and step.get("tool_name") == "create_folder"


def _is_create_file_step(steps_completed: list[Any]) -> bool:
    if len(steps_completed) != 1:
        return False
    step = steps_completed[0]
    return isinstance(step, dict) and step.get("tool_name") == "create_file"


def _resolve_approval_if_needed(response: dict[str, Any], base_url: str) -> dict[str, Any]:
    current = response
    while current.get("status") == "pending_approval":
        approval = current.get("approval_request") or {}
        approval_id = approval.get("approval_id")
        token = approval.get("token")
        prompt = str(approval.get("prompt", "Approve this action?"))
        if not approval_id or not token:
            raise CliError("daemon returned a pending approval response without approval metadata")

        decision = render_tui_selector(
            title="Approval Required",
            message=prompt,
            options=[
                ("approve", "[Yes] Approve this action"),
                ("deny", "[No] Deny this action"),
            ],
            default_value="deny",
        )
        current = submit_approval(approval_id, token, decision, base_url)
    return current


MODEL_DOWNLOAD_FAILURE_MESSAGE = "Required model failed to install. Please retry installation."
MODEL_DOWNLOAD_RETRY_TITLE = "Model Download Failure"
MODEL_DOWNLOAD_RETRY_MESSAGE = (
    "Model download previously failed due to network interruption. "
    "Would you like to restart downloading the model bundle in the background now?"
)


def _is_model_download_failure(response: dict[str, Any]) -> bool:
    result = response.get("result")
    if isinstance(result, dict) and str(result.get("model_state", "")).upper() == "FAILED":
        return True
    if response.get("message") == MODEL_DOWNLOAD_FAILURE_MESSAGE:
        return True
    if isinstance(result, dict):
        errors = result.get("errors", [])
        if isinstance(errors, list):
            return any(
                isinstance(error_entry, dict)
                and error_entry.get("message") == MODEL_DOWNLOAD_FAILURE_MESSAGE
                for error_entry in errors
            )
    return False


def _submit_task_with_model_recovery(command: str, base_url: str) -> dict[str, Any]:
    response = submit_task(command, base_url)
    if not _is_model_download_failure(response):
        return _resolve_approval_if_needed(response, base_url)

    choice = render_tui_selector(
        title=MODEL_DOWNLOAD_RETRY_TITLE,
        message=MODEL_DOWNLOAD_RETRY_MESSAGE,
        options=[
            ("yes", "[Yes] Restart Model Download in Background"),
            ("no", "[No]  Continue with Rule-Based Fallback"),
        ],
        default_value="no",
    )
    if choice == "yes":
        retry_model_downloads("all", base_url)
        print("[✓] Model downloads resumed in background. You can run basic tasks while it downloads.")
        return _resolve_approval_if_needed(submit_task(command, base_url), base_url)

    return response


def _interactive_loop(base_url: str) -> int:
    print(f"ai-os terminal connected to {base_url}")
    print("Type a task, 'health', 'runtime', 'models', or 'exit'.")

    while True:
        try:
            command = input("ai-os> ").strip()
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            return 0

        if not command:
            continue
        if command.lower() in {"exit", "quit"}:
            return 0

        try:
            response = _dispatch_command(command.split(), base_url)
            _print_json(response)
            _print_task_summary_if_available(response)
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)


def _dispatch_command(tokens: list[str], base_url: str) -> Any:
    if not tokens:
        return {}

    if tokens[0] == "runtime":
        if len(tokens) == 1:
            return get_runtime_status(base_url)
        if len(tokens) == 2:
            return set_runtime_mode(tokens[1], base_url)
        raise CliError("usage is 'ai-os runtime [auto|ollama|airllm]'")

    if tokens[0] == "models":
        if len(tokens) == 1 or tokens[1] == "list":
            return get_models(base_url)
        if len(tokens) == 2 and tokens[1] == "setup":
            return setup_models(base_url, configure_models=configure_models)
        if len(tokens) == 2 and tokens[1] == "retry":
            return retry_model_downloads("all", base_url)
        if len(tokens) == 3 and tokens[1] == "retry":
            return retry_model_downloads(tokens[2], base_url)
        if len(tokens) == 5 and tokens[1] == "set-role":
            return set_model_role(tokens[2], tokens[3], tokens[4], base_url)
        raise CliError("usage is 'ai-os models [list|retry [role|all]|set-role <role> <runtime> <model>]'.")

    if tokens[0] == "health":
        return get_health(base_url)

    if tokens[0] == "rollback":
        if len(tokens) == 1 or (len(tokens) == 2 and tokens[1] == "list"):
            return list_rollback_candidates(base_url)
        if len(tokens) == 3:
            try:
                step_index = int(tokens[2])
            except ValueError as exc:
                raise CliError("rollback step_index must be an integer") from exc
            return rollback_task(tokens[1], step_index, base_url)
        raise CliError("usage is 'ai-os rollback [list|<task_id> <step_index>]'")

    return _submit_task_with_model_recovery(" ".join(tokens), base_url)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ai-os", description="AI developer terminal")
    parser.add_argument("command", nargs="*", help="Optional command to run.")
    parser.add_argument("--base-url", default=API_BASE_URL, help=f"Daemon base URL. Default: {API_BASE_URL}")
    parser.add_argument("--health", action="store_true", help="Check daemon health and exit.")
    parser.add_argument("--model-progress", action="store_true", help="Show model download progress and exit.")
    parser.add_argument("--json", action="store_true", help="Use JSON output with --model-progress.")
    parser.add_argument("--task-id", help="Fetch a previously stored task by ID and exit.")
    parser.add_argument("--history", type=int, metavar="LIMIT", help="Show recent task history and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.json and not args.model_progress:
        parser.error("--json requires --model-progress")

    if args.health:
        try:
            _print_json(get_health(args.base_url))
            return 0
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.model_progress:
        try:
            progress = get_model_progress(args.base_url)
            if args.json:
                _print_json(progress)
            else:
                print(_format_model_progress(progress))
            return 0
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.task_id:
        try:
            _print_json(get_task(args.task_id, args.base_url))
            return 0
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.history is not None:
        try:
            _print_json(list_tasks(args.base_url, args.history))
            return 0
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if args.command:
        try:
            response = _dispatch_command(args.command, args.base_url)
            _print_json(response)
            _print_task_summary_if_available(response)
            return 0
        except CliError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    return _interactive_loop(args.base_url)


if __name__ == "__main__":
    raise SystemExit(main())
