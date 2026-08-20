# Version 1 Delivery Plan

## Objective

Deliver the narrow V1 defined in [v1_scope.md](v1_scope.md): an Arch-based,
terminal-first developer environment that safely performs approved local
developer tasks using Ollama, including project creation with GitHub, bounded
Python/FastAPI modification, and environment setup/verification.

## Rules for This Plan

- Do not add voice, dashboards, broad plugins, Docker guarantees, large-repo
  support, or multi-language support to the V1 critical path.
- Treat model-generated plans and edits as untrusted until validated, approved,
  and contained by the execution layer.
- A step is complete only when its stated acceptance evidence is retained.
- Work from `ai_core/` as the source of truth, then synchronize the ISO overlay
  with `scripts/sync_runtime.sh` before packaging.

## Progress

| Phase | Status | Current evidence |
|---|---|---|
| 0. Reproducible baseline | In progress | Python 3.13.14 virtual environment created; dependencies pass `pip check`; compilation passes; 196/196 tests pass. Arch/Linux pre-ISO validation remains pending. |
| 1. Execution safety | Pending | Starts only after the Phase 0 Arch gate passes. |
| 2. Codebase workflow | Pending | — |
| 3. Model lifecycle | Pending | — |
| 4. Required V1 workflows | Pending | — |
| 5. ISO/VM validation | Pending | — |
| 6. Release readiness | Pending | — |

## Phase 0 — Establish a Reproducible Baseline

**Goal:** Make the current state testable and repeatable on an Arch/Linux
development machine or CI runner.

1. Create a dedicated Python virtual environment with `requirements.txt` and
   `requirements-dev.txt` installed.
2. Install the Arch build/runtime prerequisites, including Bash, `archiso`,
   Ollama, and the VM tooling used by the repository scripts.
3. Record exact Python, package, Ollama, and hardware versions in a run log.
4. Run `python -m compileall -q ai_core` and the complete `pytest` suite.
5. Run `scripts/pre_iso_check.sh` after synchronizing the overlay.
6. Fix any baseline failures before changing V1 behavior.

**Acceptance gate:** Compilation, all tests, and pre-ISO checks pass from a
clean checkout; commands and output are retained in CI or release evidence.

## Phase 1 — Close the Execution-Safety Gaps

**Goal:** Ensure untrusted plans and model edits cannot escape the approved
workspace or bypass permissions.

1. Define one workspace-containment helper in the core/tool layer that resolves
   paths and rejects absolute paths or traversal outside the task workspace,
   unless a separately approved system tool explicitly needs another boundary.
2. Apply that helper to filesystem, Git destination, clone destination, and
   coding-edit targets. Preserve explicit safe locations required by the
   installer as a separate, non-agent path.
3. Route CodingAgent write actions through the same permission and approval
   decision used by executor tools. Do not allow direct registry execution to
   become an approval bypass.
4. Decide the coding-edit approval interaction: present the affected files and
   generated diff before the first write, then bind approval to the task and
   exact proposed action set.
5. Add a hard timeout to shell execution from configuration, retain argument-list
   execution (never `shell=True`), and define a command policy suitable for V1.
6. Document exact rollback limits for files, packages, Git, GitHub, shell, and
   Docker operations.

**Tests:** path traversal, absolute path, symlink escape, denied/prompt/allow
policy, coding approval, timeout, and rollback-boundary tests.

**Acceptance gate:** No model-produced executor or coding action can mutate a
path outside the task workspace or mutate without the required approval.

## Phase 2 — Complete the Supported Codebase Workflow

**Goal:** Make code understanding reliable for small and medium Python/FastAPI
repositories—the V1 supported scope.

1. Define supported repository criteria: maximum files/bytes, permitted file
   extensions, Python/FastAPI detection, ignored paths, and clear rejection
   messages.
2. Replace full-file indexing with deterministic bounded chunks containing file,
   line-range, chunk identifier, repository path, framework hint, and indexed
   timestamp metadata.
3. Implement freshness checks and re-index/invalidate behavior when indexed
   files change.
4. Make an explicit dependency decision: install and require FAISS, or revise
   V1 documentation to the chosen supported retrieval backend. Remove unused
   ChromaDB if it is not part of the chosen implementation.
5. Add a fixture small FastAPI project and acceptance tests for indexing,
   retrieval, accepted bounded modification, Python syntax/import validation,
   optional project tests, diff review, and rollback.
6. Reject unsupported repository shapes instead of attempting broad edits.

**Acceptance gate:** A real model-backed edit to the fixture FastAPI repository
retrieves relevant chunks, changes only approved files, validates successfully,
and rolls back cleanly.

## Phase 3 — Prove Model Lifecycle and Local Task Execution

**Goal:** Validate the real Ollama path rather than only fake-client tests.

1. Start Ollama in the target Linux environment and verify daemon connectivity.
2. Run the hardware detector and model recommender; record the selected profile.
3. Exercise interactive model selection and user role overrides.
4. Download each configured role model through the production download path.
5. Verify model inventory, load/unload behavior, role routing, and daemon
   restart behavior.
6. Test unavailable/download-in-progress/failed model states and ensure the
   daemon blocks unsafe work with understandable recovery guidance.
7. Execute a real simple terminal task through CLI → daemon → model routing →
   planner → approval → tool → history.

**Acceptance gate:** A fresh machine can select/download models and complete a
real approved local task with task history and observable recovery behavior.

## Phase 4 — Prove the Three Required V1 Workflows

**Goal:** Turn V1’s demo workflows into repeatable acceptance scenarios.

### A. Project creation plus GitHub integration

1. Use a disposable GitHub account, organization, or repository naming scheme;
   inject `AI_OS_GITHUB_TOKEN` only through the environment or secret store.
2. Create a minimal supported project locally through the terminal workflow.
3. Require and record approvals for commit, remote repository creation, and
   push.
4. Verify remote repository contents, branch state, failure messages, and token
   redaction in history/logs.
5. Clean up external test repositories through a controlled test teardown.

### B. Supported codebase modification

1. Index the FastAPI fixture from Phase 2.
2. Request one bounded feature through the CLI, review the plan and diff, and
   approve it.
3. Verify only declared files changed, syntax/import/project checks pass, task
   history records retrieval and actions, and rollback restores the baseline.

### C. Development-environment setup and verification

1. In an Arch VM, request a supported package query/install task.
2. Confirm deny/prompt/allow policy behavior and explicit approval before an
   installation.
3. Verify the installed tool is callable, capture command output, and document
   whether a safe rollback is available.
4. Test package-manager failure and interrupted-install recovery messaging.

**Acceptance gate:** Each scenario passes in automation or a repeatable manual
runbook, with logs and assertions checked into or linked from release evidence.

## Phase 5 — Package and Validate the Arch ISO

**Goal:** Prove the product is an installable environment, not only a runtime.

1. Synchronize the source runtime into `archlive/airootfs/opt/ai-os/`.
2. Run the pre-ISO validation script.
3. Build the ISO from a clean Arch build environment; record its checksum and
   source revision.
4. Boot it in the configured VM test environment.
5. Verify installer network setup, persistent Ollama storage, model setup,
   daemon service startup, health endpoint, CLI health, simple task, planning
   task, coding task gating, and post-install markers.
6. Reboot the VM and verify daemon persistence, task-history persistence, and
   model configuration persistence.
7. Treat any skipped marker or manually ignored failure as a release blocker or
   explicitly remove it from the V1 contract before release.

**Acceptance gate:** ISO build, first boot, post-install health checks, and
reboot verification pass in a VM with logs retained.

## Phase 6 — Release Readiness and Documentation

**Goal:** Publish a truthful, reproducible V1.

1. Re-run all unit, integration, workflow, and ISO acceptance gates from the
   release candidate commit.
2. Perform a focused security review of permissions, workspace containment,
   model-output validation, secret handling, shell execution, and rollback.
3. Update `roadmap.md`, `current_project_status.md`, installation instructions,
   and security/tool/codebase documentation to reflect verified—not intended—
   behavior.
4. Publish the supported-repository limits, hardware/model requirements,
   known rollback limits, and excluded scope.
5. Create a release tag only after the V1 Definition of Done in
   `current_project_status.md` has evidence for every item.

**Acceptance gate:** The release notes, documentation, ISO artifact, test
report, and workflow evidence all refer to the same tagged source revision.

## Suggested Delivery Order

1. Phase 0: reproducible baseline.
2. Phase 1: security boundaries.
3. Phase 2: retrieval and bounded editing.
4. Phase 3: real Ollama lifecycle.
5. Phase 4: three V1 workflows.
6. Phase 5: ISO/VM proof.
7. Phase 6: release gate and documentation.

Do not start a later phase when an earlier phase’s acceptance gate is failing;
the order intentionally makes safety and determinism prerequisites for external
side effects and ISO release work.
