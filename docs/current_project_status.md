# Current Project Status

**Assessment date:** 2026-08-20
**Release target:** Version 1, defined by [v1_scope.md](v1_scope.md)
**Current delivery phase:** **Phase 0 ? reproducible baseline (blocked)**

## Executive Summary

The repository contains the major V1 architecture: Arch ISO profile and installe
assets, a FastAPI daemon and terminal CLI, model routing and Ollama integration,
Planner/Executor/Coding/Analysis agents, tool registration, approvals,
permissions, rollback, persistence, and repository retrieval.

V1 is not release-ready. The delivery plan requires a reproducible baseline
before Phase 1 safety work is accepted. The current checkout compiles afte
completing the local workspace-containment helper, but it does not currently
have a runnable project test environment and the pre-ISO validation gate fails.
No real Ollama, GitHub, pacman, ISO-build, or VM acceptance evidence exists fo
this checkout.

## Status Against the V1 Scope

| V1 area | Status | Current evidence | Remaining gate |
|---|---|---|---|
| Arch `archiso` image and i3 desktop | Implemented assets, unverified runtime | `archlive/` profile, packages, boot, installer, and systemd assets exist | Correct pre-ISO systemd asset failure; build and boot a fresh ISO in a VM. |
| Daemon, terminal UI, and local API | Implemented, unverified in target runtime | CLI, FastAPI app, and test modules exist | Restore test environment; run against real daemon and installed ISO runtime. |
| Ollama local execution and model lifecycle | Implemented, unverified | Client, manager, downloads, profiles, and installer flow exist | Real local Ollama setup, download, routing, failure, and restart acceptance. |
| Planner, Executor, Coding, and Analysis agents | Implemented, partially safety-hardened | Agent modules and execution engine exist; workspace path helper is wired into tool paths and coding target handling | Test containment; route coding writes through policy/approval; prove model-backed workflows. |
| Filesystem, Git, GitHub, and pacman tools | Implemented, partially safety-hardened | Local tool registry and tool modules exist | Containment tests, approval/policy coverage, and real controlled operations. |
| Python/FastAPI retrieval and bounded edits | Partial | SQLite vector store and CodingAgent exist | Bounded chunking, repository limits, freshness behavior, and fixture acceptance. |
| SQLite history and vector retrieval | Partial | SQLite stores exist; FAISS import is optional | Decide and declare the V1 retrieval dependency contract. |
| Hardware recommendations and post-install downloads | Implemented, unverified | Profiles, setup CLI, and installer assets exist | Exercise in a target Arch VM. |

## Verified in This Assessment

- `python3 --version` reports Python 3.14.4 in the available WSL environment.
- `python3 -m compileall -q ai_core` passes after completing the previously
  incomplete `ai_core/core/workspace.py` helper.
- `git diff --check` passes for the current source changes.
- Source runtime synchronization completed through `scripts/sync_runtime.sh`.
- `scripts/pre_iso_check.sh` reaches systemd validation and fails because
  `ai-os-postinstall-check.service` is not enabled in
  `multi-user.target.wants`.
- Workspace resolution now rejects absolute paths, traversal outside the task
  workspace, and resolved symlink escapes; the helper is used by local tool
  path resolution, mutation verification, and coding target handling.

## Historical Evidence, Not Current Verification

The prior 2026-08-10 status report recorded Python 3.13.14, a local virtual
environment, `pip check`, and 196 passing tests. Those results are retained as
historical evidence only: this checkout currently has no usable `.venv`, and
pytest cannot be run from the available system Python.

## Phase 0 Blockers

1. **No reproducible Python test environment.** The available Python 3.14.4
   installation has no `ensurepip`; neither `python3.14-venv` nor generic
   `python3-venv` is available from the configured WSL package sources.
2. **Pre-ISO validation fails.** The post-install service enablement symlink is
   missing from the profile's `multi-user.target.wants` directory.
3. **No current full-test evidence.** Unit, integration, local E2E, and
   permission tests remain unverified until a supported environment with the
   declared dependencies is available.
4. **No Arch/VM acceptance lane.** ISO build, boot, installation, persistence,
   real Ollama, GitHub, and pacman workflows are unverified.

## Phase 1 Safety Status

Workspace containment has been started in the current checkout, but Phase 1 is
not complete and must not be accepted until Phase 0 passes. Remaining Phase 1
work includes CodingAgent permission/approval integration, diff-bound coding
approval, shell timeout and command policy enforcement, rollback-limit
documentation, and the required security tests.

## Later-Phase Gaps

- Phase 2: full-file retrieval chunks, no supported-repository limits o
  freshness/invalidation policy, and unresolved FAISS versus declared ChromaDB
  dependency mismatch.
- Phase 3: no real Ollama lifecycle or daemon task acceptance evidence.
- Phase 4: no retained acceptance evidence for the GitHub, bounded code-edit,
  or Arch development-environment workflows.
- Phase 5: no successful ISO build, boot, installation, or reboot evidence.
- Phase 6: release readiness cannot begin before the earlier gates pass.

## Next Work in Delivery Orde

1. Provision a supported Arch/Linux runner or a Python installation with
   `venv`/`ensurepip`, install `requirements.txt` and
   `requirements-dev.txt`, run `pip check`, compilation, and the full pytest
   suite.
2. Repair the missing post-install service enablement symlink, resynchronize
   the overlay, and rerun `scripts/pre_iso_check.sh` to completion.
3. Retain the Phase 0 commands and outputs. Only then mark Phase 0 complete.
4. Continue Phase 1 with coding approval enforcement, shell timeout/policy,
   rollback limits, and full containment security coverage.

## V1 Definition of Done

V1 requires clean-environment evidence for all automated security and workflow
tests, real Ollama setup and task execution, an approved and rollback-capable
bounded FastAPI edit, an approval-controlled GitHub workflow, an approved
pacman workflow in an Arch VM, and a synchronized ISO that builds, boots,
installs, and persists correctly after reboot. The execution sequence remains
[v1_delivery_plan.md](v1_delivery_plan.md).
