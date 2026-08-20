# Current Project Status

**Assessment date:** 2026-08-10
**Release target:** Version 1, defined by [v1_scope.md](v1_scope.md)

## Executive Summary

The project is a substantial V1 prototype with a clean, importable Python
runtime and a synchronized Arch ISO runtime overlay. Its main architecture is
implemented: a FastAPI daemon, terminal CLI, model routing and Ollama support,
Planner/Executor/Coding/Analysis agents, tool registry, approval flow,
permissions policy, rollback, task history, retrieval, and Arch ISO installer
assets.

The project is **not yet release-ready V1**. The remaining work is primarily
about enforcing the intended security boundaries and proving the required V1
workflows against real dependencies. Current end-to-end tests exercise the
daemon path with fake Ollama clients; they do not demonstrate real Ollama,
GitHub, Arch package management, or a booted ISO.

Estimated maturity:

| Measure | Estimate | Meaning |
|---|---:|---|
| V1 implementation present in the repository | ~65% | Major subsystems and packaging assets exist. |
| V1 release readiness | ~35–45% | Required workflows have not yet passed real acceptance tests. |
| Overall long-term vision | ~30–40% | V1 intentionally excludes many future product capabilities. |

These are engineering estimates, not test-pass percentages.

## Status Against the V1 Scope

| V1 area | Status | Evidence | Release gap |
|---|---|---|---|
| Arch Linux `archiso` image and i3 desktop | Mostly implemented | `archlive/` profile, packages, boot configuration, installer and service assets | Build and boot a fresh image in a VM and retain the result. |
| AI daemon as a systemd service | Implemented, unverified in ISO | FastAPI app and `archlive/.../ai-os.service` | Verify boot ordering, daemon health, restart behavior, and persistence in the installed image. |
| Terminal-first interface and local API | Implemented | `ai_core/cli/`, `ai_core/daemon/app.py`, API and CLI tests | Run against the real daemon and installed runtime. |
| Ollama local execution | Implemented, unverified | Ollama client, model manager, downloads, installer model flow | Prove installation, readiness, role routing, failures, and recovery with a real local Ollama service. |
| Planner, Executor, Coding, Analysis agents | Implemented | `ai_core/agents/` and execution engine | Prove model-backed planning, diagnostics, and coding reliability on supported work. |
| Filesystem, Git, GitHub, pacman tools | Implemented | registry and tool modules | Exercise safe real operations; GitHub requires disposable credentials and repositories. |
| Small/medium Python/FastAPI retrieval and bounded edits | Partially implemented | `VectorStore` and `CodingAgent` | Repository files are indexed as full-file chunks; add bounded deterministic chunking and prove a real FastAPI change. |
| SQLite metadata/history and vector retrieval | Mostly implemented | SQLite stores and optional FAISS search path | Align dependencies/configuration with the FAISS V1 commitment and verify index lifecycle. |
| Hardware recommendation, overrides, post-install downloads | Implemented, unverified | model profiles, CLI setup, installer | Exercise user selection and download flow in a VM. |

## What Is Verified in This Assessment

- `python -m compileall -q ai_core` completed successfully.
- A workspace-local `.venv` contains the declared Python and test dependencies;
  `pip check` reports no broken requirements.
- The full Python test suite passes: **196 passed** on Python 3.13.14 and
  pytest 8.4.2. The focused local E2E and permission group also passes:
  **36 passed**.
- The source runtime and the ISO-overlay runtime have matching tracked Python
  source files; only local generated `__pycache__` files differ.
- `PermissionManager` loads `permissions.json` and is passed to the normal
  executor step runner. Its deny policy correctly resolves for
  `pacman_install`.
- The repository contains 27 Python test modules, including local daemon-path
  tests that cover task creation, persistence, approval, mutation verification,
  and rollback using fake Ollama clients.

## What Could Not Be Verified Here

- Bash is unavailable, so the Arch pre-ISO and VM shell scripts cannot run in
  this environment.
- No live Ollama, GitHub, Arch Linux/pacman, ISO build, or VM boot test was run.

The presence of test files and validation scripts is evidence of intended
coverage, not evidence that they currently pass.

## Release-Blocking Findings

### P0 — enforce before V1 acceptance

1. **Workspace containment is not enforced for executor filesystem paths.**
   `ai_core/tools/register_tools.py` resolves an absolute path as supplied and
   resolves relative `..` paths without checking that the result stays below the
   task working directory. A model-generated executor step must not be able to
   write outside its approved workspace.

2. **Coding edits do not use the same permission-policy path as executor
   steps.** `CodingAgent` dispatches filesystem tools through its own registry
   call. It must enforce the policy and approval decision before applying a
   model-generated edit, rather than relying solely on planner metadata.

3. **V1 has no reproducible acceptance environment.** The test dependencies,
   shell validation tooling, and an Arch VM/CI lane must be available before a
   V1 claim can be made. The Python baseline now exists locally; the remaining
   gap is an Arch/Linux runner for the pre-ISO and VM gates.

### P1 — required to prove V1 workflows

1. Add bounded chunking, supported-repository detection, and re-index/invalidate
   behavior to codebase retrieval. Full-file chunks are not a reliable medium
   repository strategy.
2. Decide and document the vector-store contract: V1 specifies FAISS, but it is
   only optional at runtime and not declared in `requirements.txt`; ChromaDB is
   declared but not used by this implementation.
3. Add real Ollama acceptance tests covering model downloads, role assignment,
   unavailable-model behavior, and successful model-backed planning/coding.
4. Prove the required GitHub workflow with a disposable repository/account or
   organization, secret redaction, and clear limits on irreversible remote
   effects.
5. Build, boot, install, and validate the ISO in a VM. Capture serial logs,
   daemon/API/CLI checks, and post-install model state.

### P2 — important hardening, not a reason to expand scope

- Add a timeout and a policy for shell tool execution; `config.yaml` declares a
  timeout but the shell tool does not apply it.
- Clarify rollback boundaries. File rollback exists, but remote GitHub state,
  arbitrary shell effects, and many system changes cannot be safely undone.
- Keep plugins, Docker, MCP integrations, voice, dashboard, large-repository
  support, and broad language support outside the V1 critical path.

## V1 Definition of Done

V1 is ready only when the following evidence exists from a clean, reproducible
environment:

1. All supported automated tests pass, including security-boundary and
   acceptance tests.
2. A real local Ollama installation completes setup and executes a planned task
   through the daemon and CLI.
3. A small supported Python/FastAPI repository is indexed, receives a bounded
   approved modification, passes validation, and can be rolled back.
4. A project is created locally, committed, created on GitHub, and pushed using
   approval-controlled steps and disposable credentials.
5. A developer environment setup task performs an approved `pacman` operation
   and verifies the result in an Arch VM.
6. The synchronized ISO builds and boots in a VM; first boot, daemon health,
   model setup, terminal flow, and persistence checks pass.
7. The roadmap and release documentation are updated with links to the retained
   acceptance artifacts.

The detailed execution sequence is in [v1_delivery_plan.md](v1_delivery_plan.md).
