import pytest

from ai_core.core.session import SessionManager
from ai_core.models.orchestrator import Orchestrator
from ai_core.models.ollama import OllamaError


class FakeModelManager:
    def __init__(self, response: str | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict[str, object]] = []

    def get_model_for_role(self, role: str) -> str:
        assert role in {"orchestrator", "intent"}
        return "gemma:2b"

    def run_role_model(
        self,
        role: str,
        prompt: str,
        timeout_seconds: float | None = None,
    ) -> str:
        self.calls.append(
            {
                "role": role,
                "prompt": prompt,
                "timeout_seconds": timeout_seconds,
            }
        )
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


def test_orchestrator_accepts_valid_model_json() -> None:
    manager = FakeModelManager(
        response='{"mode":"execution","task_type":"coding","agent":"coding","confidence":0.97}'
    )
    orchestrator = Orchestrator(model_manager=manager, timeout_seconds=4)

    decision = orchestrator.classify_input("Add JWT authentication to this project", {})

    assert decision["mode"] == "execution"
    assert decision["task_type"] == "coding"
    assert manager.calls[0]["role"] == "orchestrator"
    assert manager.calls[0]["timeout_seconds"] == 4
    assert "current_task_state=" in str(manager.calls[0]["prompt"])
    assert "related_tasks=" in str(manager.calls[0]["prompt"])


def test_orchestrator_rejects_invalid_model_json() -> None:
    manager = FakeModelManager(response='{"mode":"execution","task_type":"nope","agent":"coding","confidence":0.9}')
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(ValueError, match="invalid orchestrator task_type"):
        orchestrator.classify_input("create folder test", {})


def test_orchestrator_propagates_model_timeout() -> None:
    manager = FakeModelManager(error=TimeoutError("timed out"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(TimeoutError, match="timed out"):
        orchestrator.classify_input("Let's discuss my project idea", {})


def test_orchestrator_defaults_low_confidence_model_decision_to_conversation() -> None:
    manager = FakeModelManager(
        response='{"mode":"execution","task_type":"coding","agent":"coding","confidence":0.21}'
    )
    orchestrator = Orchestrator(model_manager=manager)

    decision = orchestrator.classify_input("what is python?", {})

    assert decision["mode"] == "execution"
    assert decision["task_type"] == "coding"
    assert decision["agent"] == "coding"
    assert decision["confidence"] == 0.21


def test_orchestrator_requires_model_for_analysis() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("debug this error from the logs", {})


def test_orchestrator_requires_model_for_coding() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("create a fastapi app", {})


def test_orchestrator_requires_model_for_system_tasks() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("list files in current directory", {})


def test_orchestrator_requires_model_for_greeting() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("hi", {})


def test_orchestrator_requires_model_for_general_question() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("what is python?", {})


def test_orchestrator_updates_session_context_when_session_id_is_provided() -> None:
    manager = FakeModelManager(
        response='{"mode":"conversation","task_type":"planning","agent":"planning","confidence":0.92}'
    )
    sessions = SessionManager()
    orchestrator = Orchestrator(model_manager=manager, session_manager=sessions)

    decision = orchestrator.classify_input("Let's discuss my project idea", {"cwd": "/tmp/project"}, session_id="project")

    assert decision["mode"] == "conversation"
    context = sessions.get_context("project")
    assert context["last_mode"] == "conversation"
    assert context["last_task_type"] == "planning"
    assert context["last_agent"] == "planning"
    assert context["recent_messages"] == ["Let's discuss my project idea"]
    assert context["current_task_state"] == {
        "status": "conversation",
        "task_type": "planning",
        "agent": "planning",
        "active_command": "Let's discuss my project idea",
    }


def test_orchestrator_continues_task_across_follow_up_commands() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    sessions = SessionManager()
    sessions.update(
        "project",
        "create a project",
        mode="execution",
        task_type="system",
        agent="planning",
        current_task_state={
            "status": "completed",
            "task_type": "system",
            "agent": "planning",
            "active_command": "create a project",
        },
    )
    orchestrator = Orchestrator(model_manager=manager, session_manager=sessions)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("add authentication", {"cwd": "/tmp/project"}, session_id="project")


def test_orchestrator_switches_from_conversation_to_execution_on_follow_up() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    sessions = SessionManager()
    sessions.update(
        "project",
        "Let's discuss my project idea",
        mode="conversation",
        task_type="planning",
        agent="planning",
        current_task_state={
            "status": "conversation",
            "task_type": "planning",
            "agent": "planning",
            "active_command": "Let's discuss my project idea",
        },
    )
    orchestrator = Orchestrator(model_manager=manager, session_manager=sessions)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("now create the structure", {"cwd": "/tmp/project"}, session_id="project")


def test_orchestrator_generates_conversation_response_with_model() -> None:
    manager = FakeModelManager(response="I'm doing well. How can I help you today?")
    orchestrator = Orchestrator(model_manager=manager, timeout_seconds=4)

    response = orchestrator.generate_conversation_response("how are you", {"cwd": "/tmp/project"})

    assert response == "I'm doing well. How can I help you today?"
    assert manager.calls[0]["role"] == "orchestrator"
    assert manager.calls[0]["timeout_seconds"] == 4
    assert "Respond in plain text only." in str(manager.calls[0]["prompt"])


def test_orchestrator_propagates_conversation_model_failure() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.generate_conversation_response("how are you", {"cwd": "/tmp/project"})


def test_orchestrator_propagates_failure_without_continuation_fallback() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    sessions = SessionManager()
    sessions.update(
        "project",
        "create a project",
        mode="execution",
        task_type="planning",
        agent="planning",
        current_task_state={
            "status": "completed",
            "task_type": "planning",
            "agent": "planning",
            "active_command": "create a project",
        },
    )
    orchestrator = Orchestrator(model_manager=manager, session_manager=sessions)

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("implement it", {"cwd": "/tmp/project"}, session_id="project")


def test_orchestrator_requires_model_for_unclear_context() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager, session_manager=SessionManager())

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input("continue", {"cwd": "/tmp"}, session_id="workspace")


def test_orchestrator_requires_model_for_related_tasks() -> None:
    manager = FakeModelManager(error=OllamaError("ollama unavailable"))
    orchestrator = Orchestrator(model_manager=manager, session_manager=SessionManager())

    with pytest.raises(OllamaError, match="ollama unavailable"):
        orchestrator.classify_input(
            "create similar project",
            {
                "cwd": "/tmp/project",
                "related_tasks": [
                    {
                        "task_id": "task-1",
                        "summary": "Completed: create a Flask app with JWT authentication",
                    }
                ],
            },
            session_id="project",
        )
