"""Tests for agent execution flow."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


class TestPlannerAgent:
    """Validate PlannerAgent behavior."""

    def test_planner_handles_empty_command(self) -> None:
        """An empty command should raise ValueError."""
        from ai_core.agents.planner import PlannerAgent

        mock_manager = MagicMock()
        planner = PlannerAgent(model_manager=mock_manager)

        with pytest.raises(ValueError, match="cannot be empty"):
            planner.plan("")

    def test_planner_propagates_model_failure(self) -> None:
        """Planning must fail explicitly when model inference fails."""
        from ai_core.agents.planner import PlannerAgent
        from ai_core.models.manager import ModelManagerError

        mock_manager = MagicMock()
        mock_manager.run_role_model.side_effect = ModelManagerError("no model")
        planner = PlannerAgent(model_manager=mock_manager)

        with pytest.raises(ModelManagerError, match="no model"):
            planner.plan("create folder test_dir")


class TestExecutorAgent:
    """Validate ExecutorAgent behavior."""

    def test_executor_initializes(self) -> None:
        """The executor should initialize without errors."""
        from ai_core.agents.executor import ExecutorAgent

        executor = ExecutorAgent()
        assert executor is not None


class TestCodingAgent:
    """Validate CodingAgent behavior."""

    def test_coding_agent_initializes(self) -> None:
        """The coding agent should initialize with required dependencies."""
        from ai_core.agents.coding import CodingAgent

        mock_manager = MagicMock()
        mock_vector = MagicMock()
        mock_registry = MagicMock()

        agent = CodingAgent(
            model_manager=mock_manager,
            vector_store=mock_vector,
            tool_registry=mock_registry,
        )
        assert agent is not None


class TestAnalysisAgent:
    """Validate AnalysisAgent behavior."""

    def test_analysis_agent_initializes(self) -> None:
        """The analysis agent should initialize properly."""
        from ai_core.agents.analysis import AnalysisAgent

        mock_manager = MagicMock()
        agent = AnalysisAgent(model_manager=mock_manager)
        assert agent is not None
