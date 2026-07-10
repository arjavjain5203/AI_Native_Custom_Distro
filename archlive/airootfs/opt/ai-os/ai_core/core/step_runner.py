"""Isolated single-step execution lifecycle."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from ai_core.agents import AnalysisAgent, CodingAgent, ExecutorAgent
from ai_core.core.approvals import ApprovalStore
from ai_core.core.file_verifier import is_filesystem_mutating_tool, resolve_tool_targets, snapshot_paths, verify_path_mutations
from ai_core.core.permission_manager import PermissionManager
from ai_core.core.rollback import RollbackManager
from ai_core.core.types import ExecutionState, PlanStep, StepRunResult
from ai_core.memory.store import TaskHistoryStore
from ai_core.tools import ToolDefinition, ToolExecutionContext, ToolRegistry, ToolRegistryError, build_tool_registry


class StepRunner:
    """Handle approval, retry, rollback, and execution for one plan step."""

    def __init__(
        self,
        *,
        executor: ExecutorAgent,
        coding_agent: CodingAgent,
        analysis_agent: AnalysisAgent,
        approval_store: ApprovalStore,
        history_store: TaskHistoryStore,
        rollback_manager: RollbackManager,
        tool_registry: ToolRegistry | None = None,
        permission_manager: PermissionManager | None = None,
        max_retries: int = 2,
    ) -> None:
        self.executor = executor
        self.coding_agent = coding_agent
        self.analysis_agent = analysis_agent
        self.approval_store = approval_store
        self.history_store = history_store
        self.rollback_manager = rollback_manager
        self.tool_registry = tool_registry or build_tool_registry()
        self.permission_manager = permission_manager
        self.max_retries = max_retries
        
        # Inject permission_manager into coding_agent if it doesn't have one
        if permission_manager is not None and hasattr(coding_agent, 'permission_manager'):
            if coding_agent.permission_manager is None:
                coding_agent.permission_manager = permission_manager

    def run(self, state: ExecutionState, step: PlanStep, *, skip_approval: bool = False) -> StepRunResult:
        """Execute one step using the current execution state."""
        step_index = state.step_index
        tool_definition: ToolDefinition | None = None

        if step.role == "executor":
            try:
                tool_definition = self._prepare_executor_tool(step)
            except ToolRegistryError as exc:
                return self._build_failure_result(
                    state=state,
                    step=step,
                    error=str(exc),
                    attempt=0,
                )

        if step.requires_approval and not skip_approval:
            approval = self.approval_store.create(state=state)
            self.history_store.record_execution_log(
                task_id=state.task_id,
                step_index=step_index,
                role=step.role,
                tool_name=step.tool_name,
                status="pending_approval",
                payload={"approval_category": step.approval_category},
            )
            self.history_store.record_scratchpad(
                task_id=state.task_id,
                step_index=step_index,
                category="validation",
                payload={"approval_required": True, "approval_category": step.approval_category},
            )
            return StepRunResult(
                status="pending_approval",
                step_index=step_index,
                step=step,
                approval_request=approval,
            )

        snapshot = None
        if step.role == "coding" or (tool_definition is not None and tool_definition.rollback_supported):
            snapshot = self.rollback_manager.maybe_create_snapshot(state.task_id, step_index, step, state.cwd)
        if snapshot is not None:
            self.history_store.record_scratchpad(
                task_id=state.task_id,
                step_index=step_index,
                category="validation",
                payload={"rollback_snapshot": snapshot},
            )

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 2):
            self.history_store.record_execution_log(
                task_id=state.task_id,
                step_index=step_index,
                role=step.role,
                tool_name=step.tool_name,
                status="started",
                payload={
                    "description": step.description,
                    "args": step.args,
                    "attempt": attempt,
                },
            )
            try:
                step_output = self._dispatch_step(step, state.cwd, tool_definition=tool_definition)
                output_payload = self._normalize_payload(step_output)
                files_modified = self._extract_files_modified(step, output_payload)
                verification = self._extract_verification(output_payload)
                if step.role == "coding" and output_payload.get("success") is False:
                    self.history_store.record_execution_log(
                        task_id=state.task_id,
                        step_index=step_index,
                        role=step.role,
                        tool_name=step.tool_name,
                        status="failed",
                        payload=output_payload,
                    )
                    self.history_store.record_scratchpad(
                        task_id=state.task_id,
                        step_index=step_index,
                        category="tool_output",
                        payload=output_payload,
                    )
                    failure_result = self._build_failure_result(
                        state=state,
                        step=step,
                        error=str(output_payload.get("error") or "coding step failed"),
                        attempt=attempt,
                    )
                    failure_result.step_result_entry = {
                        "step": step.description,
                        "role": step.role,
                        "tool_name": step.tool_name,
                        "result": output_payload,
                    }
                    return failure_result
                if self._requires_verified_mutation(step, tool_definition) and not files_modified:
                    error = "no verified file changes detected"
                    self.history_store.record_execution_log(
                        task_id=state.task_id,
                        step_index=step_index,
                        role=step.role,
                        tool_name=step.tool_name,
                        status="failed",
                        payload={
                            "error": error,
                            "output": output_payload,
                            "verification": verification,
                        },
                    )
                    self.history_store.record_scratchpad(
                        task_id=state.task_id,
                        step_index=step_index,
                        category="validation",
                        payload={"verification": verification, "files_modified": files_modified},
                    )
                    return self._build_failure_result(
                        state=state,
                        step=step,
                        error=error,
                        attempt=attempt,
                    )
                self.history_store.record_execution_log(
                    task_id=state.task_id,
                    step_index=step_index,
                    role=step.role,
                    tool_name=step.tool_name,
                    status="completed",
                    payload=output_payload,
                )
                self.history_store.record_scratchpad(
                    task_id=state.task_id,
                    step_index=step_index,
                    category="tool_output",
                    payload=output_payload,
                )
                return StepRunResult(
                    status="completed",
                    step_index=step_index,
                    step=step,
                    result=step_output,
                    files_modified=files_modified,
                    verification=verification,
                    step_result_entry={
                        "step": step.description,
                        "role": step.role,
                        "tool_name": step.tool_name,
                        "result": step_output,
                    },
                )
            except Exception as exc:
                last_error = exc
                self.history_store.record_execution_log(
                    task_id=state.task_id,
                    step_index=step_index,
                    role=step.role,
                    tool_name=step.tool_name,
                    status="retrying" if attempt <= self.max_retries else "failed",
                    payload={"error": str(exc), "attempt": attempt},
                )
                if snapshot is not None and attempt <= self.max_retries:
                    self.rollback_manager.restore_snapshot_payload(snapshot["type"], snapshot["state"])
                if attempt <= self.max_retries:
                    continue

                return self._build_failure_result(
                    state=state,
                    step=step,
                    error=str(exc),
                    attempt=attempt,
                )

        if last_error is not None:
            raise last_error
        raise RuntimeError("step runner ended without producing a result")

    def _dispatch_step(self, step: PlanStep, cwd: str, *, tool_definition: ToolDefinition | None) -> Any:
        instruction = str(step.args.get("instruction", step.description))
        model_role_overrides = step.args.get("_model_role_override")
        if model_role_overrides is not None and not isinstance(model_role_overrides, str):
            raise ValueError("step model-role override must be a string when provided")
        model_role = model_role_overrides or step.role
        if step.role == "coding":
            return asdict(self.coding_agent.execute_step(instruction, cwd, step.args))
        if step.role == "analysis":
            return asdict(self.analysis_agent.execute_step(instruction, step.args, model_role=model_role))
        return self._execute_tool_step(step, cwd, tool_definition=tool_definition)

    def _prepare_executor_tool(self, step: PlanStep) -> ToolDefinition:
        if not step.tool_name:
            raise ToolRegistryError(f"missing tool for step: {step.description}")
        if not isinstance(step.args, dict):
            raise ToolRegistryError("executor step args must be an object")

        tool_definition = self.tool_registry.require(step.tool_name)
        self.tool_registry.validate_args(step.tool_name, step.args)

        if self.permission_manager is not None:
            policy = self.permission_manager.check_permission(
                tool_definition.name, tool_definition.category,
            )
            if policy == "deny":
                raise ToolRegistryError(
                    f"tool '{tool_definition.name}' is denied by permission policy"
                )
            if policy == "prompt":
                step.requires_approval = True
                if not step.approval_category:
                    step.approval_category = tool_definition.category
            # policy == "allow" → no approval needed, leave requires_approval as-is (False)
        elif tool_definition.requires_approval:
            step.requires_approval = True
            if not step.approval_category:
                step.approval_category = tool_definition.category

        return tool_definition

    def _execute_tool_step(self, step: PlanStep, cwd: str, *, tool_definition: ToolDefinition | None) -> dict[str, Any]:
        if tool_definition is None:
            raise ToolRegistryError("executor step missing tool definition")

        target_paths = resolve_tool_targets(tool_definition.name, step.args, cwd)
        snapshots = snapshot_paths(target_paths) if is_filesystem_mutating_tool(tool_definition.name) else {}
        result = self.tool_registry.execute(
            tool_definition.name,
            step.args,
            ToolExecutionContext(
                cwd=cwd,
                metadata={
                    "role": step.role,
                    "tool_name": step.tool_name,
                },
            ),
        )
        if not result.success:
            raise RuntimeError(result.error or f"tool execution failed: {tool_definition.name}")

        if is_filesystem_mutating_tool(tool_definition.name):
            if result.output is None or (isinstance(result.output, str) and not result.output.strip()):
                raise RuntimeError(f"tool execution returned no valid output: {tool_definition.name}")
            for resolved_path in resolve_tool_targets(tool_definition.name, step.args, cwd, output=result.output):
                snapshots.setdefault(str(resolved_path), {"exists": False, "kind": "missing", "digest": None})
            verification = verify_path_mutations(snapshots, cwd=cwd)
            files_modified = list(verification["files_modified"])
        else:
            verification = {"verified": False, "files_modified": [], "details": []}
            files_modified = []

        return {
            "success": True,
            "tool_name": tool_definition.name,
            "output": result.output,
            "files_modified": files_modified,
            "verification": verification,
            "validation": {
                "cwd": cwd,
                "args_validated": True,
                "tool_supported": True,
                "tool_source": tool_definition.source,
                "tool_category": tool_definition.category,
                "requires_approval": step.requires_approval,
                "rollback_supported": tool_definition.rollback_supported,
            },
        }

    def _build_failure_result(
        self,
        *,
        state: ExecutionState,
        step: PlanStep,
        error: str,
        attempt: int,
    ) -> StepRunResult:
        failure_context = {
            "error": error,
            "attempts": attempt,
            "tool_name": step.tool_name,
            "role": step.role,
            "args": step.args,
        }
        try:
            failure_analysis = asdict(
                self.analysis_agent.execute_step(
                    f"Analyze failure for step: {step.description}",
                    failure_context,
                )
            )
        except Exception as exc:
            failure_analysis = {
                "success": False,
                "analysis": "",
                "error": str(exc),
                "context": failure_context,
                "validation": {},
            }
        return StepRunResult(
            status="failed",
            step_index=state.step_index,
            step=step,
            result={
                "error": error,
                "retry_attempts": attempt,
                "analysis": failure_analysis,
            },
            step_result_entry={
                "step": step.description,
                "role": step.role,
                "tool_name": step.tool_name,
                "result": {
                    "error": error,
                    "retry_attempts": attempt,
                    "analysis": failure_analysis,
                },
            },
            failure_analysis=failure_analysis,
        )

    @staticmethod
    def _normalize_payload(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        return {"value": value}

    @staticmethod
    def _extract_files_modified(step: PlanStep, payload: dict[str, Any]) -> list[str]:
        if step.role == "coding":
            changed_files = payload.get("changed_files", [])
            if isinstance(changed_files, list):
                return [str(item) for item in changed_files if isinstance(item, str) and item.strip()]
            return []
        files_modified = payload.get("files_modified", [])
        if isinstance(files_modified, list):
            return [str(item) for item in files_modified if isinstance(item, str) and item.strip()]
        return []

    @staticmethod
    def _extract_verification(payload: dict[str, Any]) -> dict[str, Any]:
        verification = payload.get("verification", {})
        if isinstance(verification, dict):
            return verification
        return {}

    @staticmethod
    def _requires_verified_mutation(step: PlanStep, tool_definition: ToolDefinition | None) -> bool:
        if step.role == "coding":
            return True
        if tool_definition is None:
            return False
        return is_filesystem_mutating_tool(tool_definition.name)
