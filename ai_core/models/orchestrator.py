"""Model-backed orchestrator for intent classification and conversation."""

from __future__ import annotations

import json
import logging
from typing import Any

from ai_core.core.session import SessionManager
from ai_core.models.manager import ModelManager


logger = logging.getLogger(__name__)

VALID_MODES = {"conversation", "execution"}
VALID_TASK_TYPES = {"planning", "coding", "analysis", "system"}
VALID_AGENTS = {"planning", "coding", "analysis"}


class Orchestrator:
    """Classify user input and generate conversation responses with a model."""

    def __init__(
        self,
        model_manager: ModelManager | None = None,
        timeout_seconds: float = 5.0,
        session_manager: SessionManager | None = None,
    ) -> None:
        self.model_manager = model_manager or ModelManager()
        self.timeout_seconds = timeout_seconds
        self.session_manager = session_manager

    def classify_input(
        self,
        user_input: str,
        context: dict[str, Any] | None = None,
        *,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """Return a validated model-generated routing decision."""
        cleaned = user_input.strip()
        merged_context = self._merge_context(session_id, context or {})
        response = self.model_manager.run_role_model(
            "orchestrator",
            self._build_prompt(cleaned, merged_context),
            timeout_seconds=self.timeout_seconds,
        )
        decision = self._normalize_decision(self._parse_and_validate_response(response))
        self._record_session(session_id, cleaned, decision)
        logger.info("Orchestrator model decision: %s", decision)
        return decision

    def _build_prompt(self, user_input: str, context: dict[str, Any]) -> str:
        recent_messages = context.get("recent_messages", [])
        current_task_state = context.get("current_task_state")
        related_tasks = self._related_tasks(context)
        return f"""
You are the lightweight orchestrator for a local AI-native operating environment.

Return valid JSON only.
Do not explain.
Do not use markdown.
Do not add extra keys.

Allowed values:
- mode: conversation | execution
- task_type: planning | coding | analysis | system
- agent: planning | coding | analysis

Use the prior context to detect continuation of the same task.
If the user says things like "continue", "now add", "modify this", "implement it", or "fix bug in login",
and the recent context indicates an active or evolving task, treat it as continuation instead of resetting the task.

Examples:
Input: Let's discuss my project idea
Output: {{"mode":"conversation","task_type":"planning","agent":"planning","confidence":0.92}}

Input: Add JWT authentication to this project
Output: {{"mode":"execution","task_type":"coding","agent":"coding","confidence":0.97}}

Context:
last_mode={context.get("last_mode")}
last_task_type={context.get("last_task_type")}
recent_messages={recent_messages}
current_task_state={current_task_state}
related_tasks={related_tasks}

User input:
{user_input}
""".strip()

    def _parse_and_validate_response(self, response: str) -> dict[str, Any]:
        payload = json.loads(response)
        if not isinstance(payload, dict):
            raise ValueError("orchestrator response must be a JSON object")

        mode = payload.get("mode")
        task_type = payload.get("task_type")
        agent = payload.get("agent")
        confidence = payload.get("confidence")
        if mode not in VALID_MODES:
            raise ValueError(f"invalid orchestrator mode: {mode}")
        if task_type not in VALID_TASK_TYPES:
            raise ValueError(f"invalid orchestrator task_type: {task_type}")
        if agent not in VALID_AGENTS:
            raise ValueError(f"invalid orchestrator agent: {agent}")
        if not isinstance(confidence, (int, float)):
            raise ValueError("orchestrator confidence must be numeric")
        confidence_value = float(confidence)
        if not 0.0 <= confidence_value <= 1.0:
            raise ValueError("orchestrator confidence must be between 0 and 1")
        return {
            "mode": mode,
            "task_type": task_type,
            "agent": agent,
            "confidence": confidence_value,
        }

    def generate_conversation_response(
        self,
        user_input: str,
        context: dict[str, Any] | None = None,
        *,
        session_id: str | None = None,
    ) -> str:
        """Generate a model-backed conversation response."""
        cleaned = user_input.strip()
        merged_context = self._merge_context(session_id, context or {})
        response = self.model_manager.run_role_model(
            "orchestrator",
            self._build_conversation_prompt(cleaned, merged_context),
            timeout_seconds=self.timeout_seconds,
        )
        if not isinstance(response, str) or not response.strip():
            raise ValueError("conversation response must be a non-empty string")
        return response.strip()

    def _build_conversation_prompt(self, user_input: str, context: dict[str, Any]) -> str:
        recent_messages = context.get("recent_messages", [])
        current_task_state = context.get("current_task_state")
        return f"""
You are the conversation interface for a local AI-native operating environment.

Respond in plain text only.
Do not return JSON.
Do not mention planners, tools, or pipelines.
Be concise and helpful.
If the user is greeting you, greet them back naturally.
If the user asks a general question, answer it directly.
If the user is vague, ask one clarifying question.

Current context:
cwd={context.get("cwd")}
last_mode={context.get("last_mode")}
last_task_type={context.get("last_task_type")}
last_agent={context.get("last_agent")}
recent_messages={recent_messages}
current_task_state={current_task_state}

User input:
{user_input}
""".strip()

    @staticmethod
    def _normalize_decision(decision: dict[str, Any]) -> dict[str, Any]:
        return decision

    def _merge_context(self, session_id: str | None, context: dict[str, Any]) -> dict[str, Any]:
        merged = {}
        if session_id is not None and self.session_manager is not None:
            merged.update(self.session_manager.get_context(session_id))
        merged.update(context)
        return merged

    def _record_session(self, session_id: str | None, user_input: str, decision: dict[str, Any]) -> None:
        if session_id is None or self.session_manager is None:
            return
        self.session_manager.update(
            session_id,
            user_input,
            mode=str(decision["mode"]),
            task_type=str(decision["task_type"]),
            agent=str(decision["agent"]),
            current_task_state=self._decision_task_state(user_input, decision),
        )

    @staticmethod
    def _decision_task_state(user_input: str, decision: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": "conversation" if str(decision["mode"]) == "conversation" else "execution",
            "task_type": str(decision["task_type"]),
            "agent": str(decision["agent"]),
            "active_command": user_input,
        }

    @staticmethod
    def _related_tasks(context: dict[str, Any]) -> list[dict[str, str]]:
        related_tasks = context.get("related_tasks")
        if not isinstance(related_tasks, list):
            return []
        normalized: list[dict[str, str]] = []
        for item in related_tasks:
            if not isinstance(item, dict):
                continue
            task_id = item.get("task_id")
            summary = item.get("summary")
            if isinstance(task_id, str) and task_id.strip() and isinstance(summary, str) and summary.strip():
                normalized.append({"task_id": task_id.strip(), "summary": summary.strip()})
        return normalized[:3]
