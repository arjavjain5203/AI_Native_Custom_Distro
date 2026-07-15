# Current Project Status

**Assessment date:** 2026-07-15  
**Repository:** `AI_Native_Custom_Distro`  
**Assessment basis:** repository files, committed history, current worktree, tests, ISO profile, build scripts, and documentation.

## Executive Summary

This project is an early prototype of a local-first AI developer environment, not yet a coherent V1 product or a production-ready operating system. The repository contains a substantial Python runtime with a FastAPI daemon, CLI, planner/executor/coding/analysis agents, model lifecycle code, SQLite persistence, retrieval, tools, approvals, rollback, MCP support, plugins, and an Arch ISO profile. Those components are real code and many have focused unit tests.

The important qualification is integration maturity. The committed runtime is much more complete than the original “documentation and Arch packaging only” description in the root guidelines, but the documented roadmap overstates completion. The end-to-end system depends on external Ollama availability, model installation, correct configuration, GitHub credentials, and an ISO/runtime synchronization step. Several documented guarantees are absent or implemented differently. The project has no demonstrated end-to-end application run in this checkout, and the current worktree cannot import the runtime because two uncommitted files contain syntax errors.

The most defensible maturity classification is **Early prototype**, with some subsystem-level proof-of-concept and MVP-like behavior. The shortest path to a coherent demonstrable V1 is to restore a clean baseline, then make one supported workflow—local filesystem task plus approval-controlled Git/GitHub flow—work end to end with real Ollama lifecycle behavior, reliable tests, and a fresh synchronized ISO.

## 1. Intended Vision

### Ultimate vision

The long-term product is an AI-native developer operating environment rather than a chatbot or editor plugin. Linux remains the trusted execution substrate; a local AI daemon becomes the orchestration layer for natural-language developer tasks, repository understanding, model selection, tool execution, system inspection, and workflow history. The local-first design is intended to preserve code and credentials, reduce recurring cost, support low-connectivity work, and integrate more tightly with the OS than a browser assistant.

Primary sources: `docs/vision.md`, `docs/overview.md`, `docs/architecture.md`.

### Problem being solved

The project targets fragmented developer workflows: creating project structure, installing tooling, configuring environments, initializing Git, creating a remote repository, pushing code, inspecting a repository, and making bounded modifications. The intended interaction is one natural-language request entering a terminal, being classified and planned, shown to the user where risky, and executed through typed tools.

### Intended final capability

The final platform is intended to:

- run as a local Python daemon managed by `systemd`;
- accept natural-language work through a terminal and future clients;
- classify intent and choose a task-specific model and agent;
- produce bounded, reviewable plans;
- execute filesystem, Git, package, shell, system, GitHub, Docker, and MCP operations through a tool boundary;
- retrieve relevant repository context before code edits;
- persist task history, preferences, project/task embeddings, and active session state;
- require approval for sensitive operations and support rollback of file changes;
- ship as a reproducible Arch-based developer environment with Ollama models downloaded after installation.

## 2. Documented V1 and Future Scope

### V1 scope

`docs/v1_scope.md` and `docs/overview.md` define V1 as:

- Arch Linux via `archiso`, with `i3` as the default desktop;
- a local `systemd` AI daemon and FastAPI API;
- terminal-first interaction;
- Ollama-based local model execution;
- Planner, Executor, Coding, and basic Analysis agents;
- filesystem, Git, GitHub, and `pacman` tooling;
- small/medium repository indexing and retrieval;
- bounded Python/FastAPI code modifications;
- hardware detection, model recommendations, user overrides, and post-install model downloads.

The required demonstrations are project creation plus GitHub integration, bounded modification of a supported repository, and development-environment setup/verification.

### Explicitly deferred or limited

The documentation says these should not block V1:

- large monorepos and broad multi-language reasoning;
- voice-first interaction;
- dashboard-first GUI work;
- models bundled inside the ISO;
- guaranteed Docker workflows;
- large distributed agent systems;
- richer editor, cloud, database, CI/CD, and system-optimization integrations.

`docs/future_scope.md` places voice, dashboards, larger codebases, stronger retrieval, a broader plugin ecosystem, richer agent coordination, and system intelligence after V1.

### Documentation conflicts and stale assumptions

1. `docs/roadmap.md` marks Phases 1–8 complete, including GitHub workflow, memory, retrieval, and coding workflow. The code contains those subsystems, but the repository does not prove the claimed reliable end-to-end behavior. Phase 9 and Phase 10 are still marked in progress, which conflicts with the document’s later statement that the “complete daemon, API, agent system, tool engine, model layer, and memory layer” exist.
2. `docs/tool_system.md` and `docs/security.md` describe permission policies loaded from `permissions.json`. The runtime’s approval decisions are encoded in `ToolDefinition.requires_approval` and planner metadata; no runtime loader or permission manager using `permissions.json` was found in the committed Python path.
3. The documentation describes FAISS and `sentence-transformers` as the retrieval stack. The implementation uses a deterministic hash-based `EmbeddingProvider`, SQLite-stored vectors, and optional FAISS acceleration. `sentence-transformers` is listed as a dependency but is not the active embedding implementation.
4. The formal model documentation names `intent` and `orchestrator` as separate roles in places. The implementation canonicalizes `intent` to the `orchestrator` role and exposes it publicly as `intent` in several responses.
5. The documentation says plugins load from configuration and register tools at startup. GitHub and Docker plugin classes exist, but the main registry registers core GitHub functions and Docker-related command tools; it does not discover or instantiate the plugin classes from `config.yaml`.
6. `docs/multi_agent_architecture_report.md` contains stale references to an older daemon dispatch shape and absolute `file:///home/...` links. The current implementation routes through `ExecutionEngine` and `StepRunner`.
7. `docs/setup_guide.md` refers to `.env.example`, but no tracked `.env.example` appears in the repository. The setup script attempts to copy it.
8. The root `AGENTS.md` originally described a documentation/archiso-only repository, while the current committed tree contains a full Python runtime and tests. The current worktree version of `AGENTS.md` is itself uncommitted.

## 3. Actual Repository Inventory

### Runtime and entry points

- `main.py` checks Ollama reachability and starts Uvicorn with `ai_core.daemon.app:app`.
- `ai-daemon` delegates to `ai_core.daemon.main`.
- `ai-os` delegates to `ai_core.cli.main`.
- `ai_core/daemon/app.py` constructs the runtime and exposes the HTTP API.
- `ai_core/cli/main.py` is an HTTP client with one-shot, interactive, health, history, model, runtime, approval, and rollback commands.

### Major Python subsystems

- `ai_core/core/`: execution state/types, execution engine, step runner, approvals, rollback, sessions, file verification, hardware, configuration, and model profiles.
- `ai_core/agents/`: planner, executor, coding, and analysis agents.
- `ai_core/models/`: Ollama and AirLLM clients, model manager, router, orchestrator, and download manager.
- `ai_core/memory/`: SQLite task history, deterministic embeddings, SQLite vector store with optional FAISS, and in-memory working memory.
- `ai_core/tools/`: filesystem, Git, GitHub, shell, system, MCP, registry, and registration code.
- `ai_core/mcp/`: MCP client and dynamic registry integration.
- `plugins/`: standalone GitHub and Docker plugin wrappers.
- `interfaces/`: terminal re-export and explicitly unimplemented voice interface.

### Packaging and integration

- `archlive/` contains the ArchISO profile, package list, bootloader assets, systemd units, installer scripts, runtime overlays, and first-boot model/storage flow.
- `scripts/sync_runtime.sh` copies the source `ai_core`, launchers, and requirements into the ISO overlay.
- `scripts/pre_iso_check.sh` validates synchronization, service relationships, installer assets, and marker strings.
- `scripts/run_vm_test.sh` and `scripts/run_vm_e2e_test.sh` exercise ISO installation/runtime behavior through VirtualBox or QEMU, but their presence is not proof that they have passed in this checkout.
- `Dockerfile` packages the Python daemon for a container, but this is a secondary deployment path and requires an external Ollama service.
- `website/` is a static React/Vite marketing site added in the latest overall commit; it is not connected to the daemon API.
- `tools/virtualbox-mcp/` is a Node MCP server/example integration, not part of the Python runtime startup path.

Generated or irrelevant directories excluded from this assessment include `.git/`, `archlive/work/`, `archiso-work/`, `website/node_modules/`, caches, virtual environments, and build outputs.

## 4. Actual End-to-End Runtime Flow

### User starts the system

Standalone startup is `main.py` or `ai-daemon`; the daemon is started by Uvicorn. In the Arch environment, `ai-os.service` runs `/usr/local/bin/ai-daemon` with `WorkingDirectory=/opt/ai-os` and a state database under `/var/lib/ai-os/task_history.db`. The first-boot installer and post-install service are separate units guarded by state marker files.

The system does not provide one universally confirmed startup path. Standalone startup is directly present. ISO startup is represented by service files and installer scripts and must be validated by an actual image/VM run.

### Request entry and planning

1. CLI submits `POST /task` with the current working directory.
2. FastAPI validates the request and delegates to `ExecutionEngine.run_task`.
3. The engine builds routing context from the current session and related task summaries.
4. It guards the orchestrator model lifecycle, then asks `ModelRouter`/`Orchestrator` to classify mode, task type, agent, and confidence.
5. Conversation requests use an orchestrator response path; execution requests invoke `PlannerAgent.plan_task`.
6. The planner attempts model-generated JSON and validates every step. If model planning fails, it uses deterministic patterns for common folder, file, read, Git, GitHub, package, Docker, coding, and analysis commands.

This flow is **implemented and connected in the committed source**, but runtime success is model/configuration dependent. The current worktree cannot import it because `ai_core/models/orchestrator.py` has an uncommitted `)/` syntax error.

### Model selection and lifecycle

`ModelManager` supports `auto`, `ollama`, and `airllm`, hardware inspection, per-role configuration, installed/loaded/downloading/failed state, model pinning, runtime selection, and role execution. `ModelRouter` maps classified task types to roles and providers. `ModelDownloadManager` is started by the FastAPI lifespan and can retry role/all downloads.

The engine intentionally blocks or falls back when models are not ready: the orchestrator is a gate; planning can temporarily use the orchestrator for simple tasks; coding and analysis can be blocked or assigned a fallback role. This lifecycle behavior is real code, but not equivalent to proving that an actual Ollama installation/download/eviction cycle works in production.

### Agent participation

- `PlannerAgent` creates validated `PlanStep` objects.
- `ExecutorAgent` contains direct handler methods, but the main execution path uses `StepRunner` plus `ToolRegistry` for executor steps.
- `CodingAgent` indexes the repository, retrieves chunks, asks the coding model for JSON edit actions, validates Python syntax/imports, applies edits through the registry, and optionally runs tests when requested.
- `AnalysisAgent` sends diagnostic context to a model and returns structured analysis.

The agent boundaries are therefore substantially implemented. The coding agent is bounded and retrieval-grounded, but it supports a narrow action vocabulary (`create_file`, `edit_file`, `create_folder`) rather than general repository modifications.

### Tools and execution

`StepRunner` resolves executor tools, validates schemas, derives approval from registry metadata, snapshots file targets, executes through `ToolRegistry`, verifies filesystem mutations, retries failures, records logs/scratchpads, and invokes analysis on failures. The registry contains filesystem, Git, GitHub, pacman, Docker command, shell, and optional MCP tools.

This is the strongest connected part of the runtime. The important limitation is that the configured `permissions.json` policy file is not the authority in this path; registry `requires_approval` values and plan flags are.

### Approvals and rollback

Approval requests are held in an in-memory `ApprovalStore`, surfaced by `POST /task`, resolved by `POST /approvals/{approval_id}`, and resumed by the engine. Tokens are generated and validated by the store. The approval store is not persistent across daemon restarts.

`RollbackManager` snapshots file contents and metadata before supported changes, records snapshots in task history, lists candidates, and exposes rollback endpoints. This is meaningful file rollback support, not a universal transaction system: external GitHub, package, shell, and Docker side effects cannot be reversed automatically.

### Memory

Task history is persisted in SQLite. Working memory is process-local and cleared when tasks finish. The vector store writes indexed chunks and task-summary embeddings to SQLite, uses deterministic hash embeddings, and optionally builds an in-memory FAISS search index. The execution engine indexes completed task summaries and uses related summaries for routing context.

The documented user/project memory model is only partly present: structured task history, task summaries, and active working memory exist; the broader preference/project metadata lifecycle described in the documents is not fully demonstrated from the runtime path.

### Daemon and ISO connection

The Arch profile includes the runtime under `/opt/ai-os`, launchers under `/usr/local/bin`, Ollama, Python/FastAPI packages, systemd units, installer scripts, model configuration under `/etc/ai-os/models.json`, and persistent Ollama storage preparation. `sync_runtime.sh` is intended to keep the overlay synchronized.

The source and ISO runtime are currently divergent: the ISO copy has the valid committed orchestrator file while the source has the uncommitted syntax error. This makes the ISO payload potentially importable even though the source checkout is not. It also proves the overlay is a copy, not a live package link; synchronization must be rerun after source changes.

## 5. Feature Implementation Matrix

| Feature / Requirement | Documentation Source | Intended Behavior | Actual Implementation | Status | Evidence | Missing Work | Priority |
|---|---|---|---|---|---|---|---|
| Local FastAPI daemon | `docs/system_design.md`, `docs/api_design.md` | Local API owns task lifecycle and runtime controls | FastAPI app factory and module app expose health, task, history, runtime, model, approval, rollback, and download endpoints | Mostly Implemented | `ai_core/daemon/app.py:126-320` | Run and verify a clean dependency-backed daemon | P1 |
| CLI terminal | `docs/v1_scope.md`, `docs/architecture.md` | Submit natural-language tasks, display plans, resolve approvals, inspect history | HTTP CLI supports one-shot and REPL operation plus health/models/runtime/history/rollback | Mostly Implemented | `ai_core/cli/main.py:45-430` | Demonstrate against live daemon and model lifecycle | P1 |
| Planner agent | `docs/agent_system.md` | LLM JSON planning with validated fallback | Model planning, parsing, validation, and rule-based common-command fallback exist | Mostly Implemented | `ai_core/agents/planner.py:53-340` | Expand supported workflows and test real model outputs | P1 |
| Executor agent | `docs/agent_system.md` | Execute approved steps through tool engine | Direct handlers exist; main path dispatches executor steps via StepRunner/registry | Mostly Implemented | `ai_core/agents/executor.py`, `ai_core/core/step_runner.py:218-290` | Remove/clarify duplicate direct execution surface and verify all tools | P2 |
| Coding agent | `docs/codebase_understanding.md`, `docs/agent_system.md` | Retrieve repository context and apply bounded safe edits | Retrieval, JSON action parsing, validation, tool-mediated writes, rollback hooks, optional tests | Partially Implemented | `ai_core/agents/coding.py:53-645` | Add repository indexing policy, stronger validation, real end-to-end coding demo | P1 |
| Analysis agent | `docs/agent_system.md` | Diagnose setup failures and system issues | Prompt-based model analysis with structured result; failure path calls it | Partially Implemented | `ai_core/agents/analysis.py:10-67`, `ai_core/core/step_runner.py:294-345` | Add deterministic diagnostics and package/system context collection | P1 |
| Orchestrator/classifier | `docs/model_system.md` | Classify mode/task/agent with model and fallback | LLM classifier, validation, context/session use, regex fallback | Mostly Implemented | `ai_core/models/orchestrator.py`, `ai_core/models/router.py` | Restore current syntax error; verify real model response behavior | P0 |
| Ollama integration | `docs/model_system.md` | Local generation, inventory, load/unload, lifecycle | HTTP client, model inventory, lifecycle cache, pinning, generation, downloader integration | Partially Implemented | `ai_core/models/ollama.py`, `ai_core/models/manager.py:310-505`, `ai_core/models/download_manager.py` | Validate against real Ollama and configured model names | P1 |
| AirLLM integration | `docs/model_system.md` | Alternative low-memory runtime | Client and manager routing path exist | Scaffolded / Placeholder Only | `ai_core/models/airllm_client.py`, `ai_core/models/manager.py:500-616`; VM script says not verified | Prove installation, model configuration, generation, and fallback behavior | P2 |
| Model routing | `docs/model_system.md` | Select provider/model by task and hardware | Router and manager map task types and roles; auto runtime selection exists | Mostly Implemented | `ai_core/models/router.py`, `ai_core/models/manager.py:226-241`, `:590-616` | Resolve naming/config drift and live hardware/model verification | P1 |
| Model recommendation/first boot | `docs/model_system.md`, `docs/os_integration.md` | Recommend and download models after hardware detection | Profiles, installer, background download services, model status endpoints | Partially Implemented | `ai_core/core/model_profiles.py`, `archlive/airootfs/usr/local/bin/ai-os-installer` | Complete and verify interactive first-boot experience | P1 |
| Task history | `docs/memory_system.md` | Persist tasks, plans, results, preferences | SQLite task history and execution logs/scratchpads exist | Mostly Implemented | `ai_core/memory/store.py`, engine recording at `ai_core/core/execution_engine.py:196-214` | Verify restart behavior, retention, and secret redaction | P1 |
| Working memory/session | `docs/memory_system.md` | Maintain active task/session context and clear it after completion | Session context is process-local; working memory is in-memory and finalized after tasks | Partially Implemented | `ai_core/core/session.py`, `ai_core/memory/working_memory.py`, engine `:743-860` | Decide persistence semantics and test restart/approval interruption | P2 |
| Repository indexing | `docs/codebase_understanding.md` | Scan, chunk, embed, store metadata and retrieve code | Full-file supported-extension indexing to SQLite vectors; optional FAISS search | Implemented Differently From Documentation | `ai_core/memory/vector_store.py:21-96`, `:225-239` | Add chunking, framework metadata, timestamps, invalidation, and large-repo bounds | P1 |
| Embeddings | `docs/setup_guide.md`, `docs/codebase_understanding.md` | Semantic embeddings, documented around sentence-transformers/FAISS | Deterministic 256-dimensional hash embeddings; optional FAISS acceleration | Implemented Differently From Documentation | `ai_core/memory/embeddings.py`, `requirements.txt` | Choose and document prototype versus neural retrieval contract | P2 |
| Filesystem tools | `docs/tool_system.md` | Validated file operations with path safety and rollback | Registry-backed create/read/write/update/list operations and mutation verification | Mostly Implemented | `ai_core/tools/filesystem.py`, `ai_core/tools/register_tools.py:34-106` | Integrate configured policy and test traversal/symlink boundaries | P0 |
| Git tools | `docs/tool_system.md` | Structured Git workflow | Init, commit, clone, branch, push, and GitHub-backed push paths exist | Partially Implemented | `ai_core/tools/git_tools.py`, `ai_core/tools/register_tools.py:109-170` | Add/verify status/diff/log registration and complete real remote workflow | P1 |
| GitHub integration | `docs/v1_scope.md`, `docs/plugin_system.md` | Create repositories and push code with PAT | REST functions and standalone plugin exist; registry calls core functions | Partially Implemented | `ai_core/tools/github_tools.py`, `plugins/github_plugin.py`, registry `:171-208` | Real token-authenticated demo, error/redaction checks, plugin registration | P1 |
| Shell/system/package tools | `docs/tool_system.md` | Safe subprocess, system inspection, pacman integration | Shell, pacman, Docker command wrappers exist; approval metadata is registry-based | Partially Implemented | `ai_core/tools/system_tools.py`, `ai_core/tools/shell.py`, registry `:220-289` | Enforce command/path policy, verify non-Arch behavior, add system-info path | P1 |
| Permissions configuration | `docs/security.md`, `permissions.json` | Load allow/prompt/deny per-tool/category policies | JSON file exists but no committed runtime loader/permission manager was found | Documented but Not Implemented | `permissions.json`; registry `ToolDefinition.requires_approval` | Implement one authoritative policy path before claiming security guarantees | P0 |
| Approval flow | `docs/security.md`, `docs/api_design.md` | Pause risky work and resume after token-validated user decision | In-memory approval store, CLI prompt, API resolution, engine resume | Mostly Implemented | `ai_core/core/approvals.py`, `ai_core/daemon/app.py:313-320`, `ai_core/cli/main.py:235-270` | Persist/expire state across restart and test replay/concurrency | P1 |
| Rollback | `docs/security.md`, `docs/api_design.md` | Snapshot file changes and revert task steps | File snapshot/restore and API candidates/rollback exist | Partially Implemented | `ai_core/core/rollback.py`, `ai_core/core/step_runner.py:78-91`, API `:288-304` | Test all mutation types and clearly limit external side effects | P1 |
| MCP integration | `docs/tool_system.md` | Discover external MCP tools and register them | MCP client and optional registry registration exist; no default client wiring unless supplied | Implemented but Not Integrated | `ai_core/mcp/client.py`, `ai_core/tools/mcp_tools.py`, `register_tools.py:295-298` | Configure/start an MCP client and demonstrate a real server | P2 |
| Plugin loading | `docs/plugin_system.md` | Enable plugins from config and register tools | GitHub/Docker classes exist, but no config-driven plugin loader found | Documented but Not Implemented | `plugins/*.py`, `config.yaml:46-51` | Add explicit loader, lifecycle, collisions, permissions, and tests | P2 |
| Docker plugin | `docs/future_scope.md`, `docs/roadmap.md` | Optional Docker lifecycle integration | Standalone subprocess wrapper and tests; not fully connected to daemon plugin loading | Implemented but Not Integrated | `plugins/docker_plugin.py`, `tests/test_plugins.py` | Integrate only after core V1 security path is stable | P3 |
| Voice interface | `docs/future_scope.md`, `docs/roadmap.md` | Future local STT/TTS/wake-word workflow | Class exposes methods that raise `NotImplementedError` | Scaffolded / Placeholder Only | `interfaces/voice.py:14-38` | Postpone | P3 |
| Arch ISO baseline | `docs/v1_scope.md`, `docs/os_integration.md` | Bootable Arch developer environment with i3 and runtime | Profile, packages, bootloaders, services, overlays, installer/storage scripts exist | Partially Implemented | `archlive/profiledef.sh`, `archlive/packages.x86_64`, `archlive/airootfs/` | Fresh build and VM/real hardware verification | P1 |
| ISO synchronization | `docs/installation.md` | Source runtime copied into image consistently | Sync script and pre-check exist; current source/ISO orchestrator copies diverge | Partially Implemented | `scripts/sync_runtime.sh`, `scripts/pre_iso_check.sh`; `diff -qr` result | Restore clean source, sync, run pre-check before any image claim | P0 |
| Website/dashboard | `docs/future_scope.md`, roadmap stretch | Future dashboard/communication surface | Static React marketing website, no daemon API integration | Implemented but Not Integrated | `website/src/App.tsx`, commit `bd710c0` | Keep separate from V1 runtime until API is stable | P3 |
| Automated testing | `docs/installation.md`, roadmap | Reliable test and VM validation | 25 Python test files and ISO/VM scripts exist; pytest executable unavailable here | Partially Implemented | `tests/`, `pytest.ini`, `scripts/run_vm_test.sh` | Run in a clean environment; add true integration/contract tests | P0 |

## 6. Maturity and Completion Estimates

### Classification

**Early prototype.** The project is beyond a concept or documentation-only stage because the committed tree contains executable runtime code, API/CLI paths, tool implementations, model clients, persistence, tests, and ISO services. It is below a partially functional MVP because the primary user workflows are not evidenced as reliable end-to-end, the current checkout is syntactically broken, permissions configuration is disconnected, plugin loading is absent, model/runtime behavior depends on unverified external services, and ISO success is represented mainly by scripts/markers rather than a recorded successful run.

### Estimates

These are approximate engineering-completion ranges, not test pass percentages. They weight integration and demonstrated behavior more heavily than file count. “Ultimate vision” includes future features; “V1” excludes explicitly deferred scope.

| Area | Estimate | Reasoning |
|---|---:|---|
| Ultimate project vision | 25–35% | Core architecture and many foundational modules exist; future OS intelligence, broad integrations, voice, dashboards, larger-repo support, and ecosystem maturity do not. |
| V1 scope | 45–60% | Most named components exist, but the required demonstrations, permissions contract, model lifecycle, coding reliability, and ISO proof remain incomplete. |
| AI runtime | 55–70% | FastAPI construction, lifecycle, API models, and engine are substantial; current checkout import failure and external-runtime dependency prevent a higher estimate. |
| Agent system | 50–65% | Four agents and explicit coordination exist; planner coverage and real model-driven workflows are narrow/unverified. |
| Model system | 45–60% | Ollama/AirLLM abstractions, routing, profiles, download state, and APIs exist; real provider lifecycle and AirLLM path are not verified. |
| Memory system | 55–70% | SQLite history, task embeddings, vector search, sessions, and working memory exist; documented metadata/preferences/chunking semantics are incomplete. |
| Tool and execution system | 60–75% | Registry, schemas, path resolution, mutation verification, retry, snapshots, and many tools are connected; tool coverage and external side effects remain. |
| Security and permissions | 30–45% | Approval tokens, validation, rollback, and secret conventions exist; the declared permission configuration is disconnected and shell/system boundaries need stronger enforcement. |
| Plugin system | 20–35% | Two wrappers and MCP primitives exist, but config-driven discovery, registration, lifecycle, and integration are absent or optional. |
| User interfaces | 45–60% | CLI is real and fairly complete; voice is a placeholder and website is disconnected. |
| Arch ISO integration | 40–55% | Profile, packages, services, installer, storage, sync, and VM scripts exist; no repository evidence proves a current successful full build/install run. |
| Testing and reliability | 35–50% | Broad unit-test inventory exists, but tests are not executable in the current shell, many rely on mocks, and integration/real-service coverage is limited. |

## 7. Development History and Last Direction

### Confirmed history

The history is unusually granular: many commits add one file at a time. The evolution is clear:

1. Formal architecture/scope/security/tool/model documentation was added in October 2025.
2. Configuration, setup, permissions, plugins, MCP, and test scaffolding followed.
3. The Python runtime was assembled from December 2025: model clients/manager/router/orchestrator, memory, daemon, core execution, tools, agents, and CLI.
4. ArchISO overlays and systemd/installer/storage assets were added from January through May 2026.
5. ISO synchronization, pre-check, VM, and E2E scripts were added in October 2025 but relate to the later packaging effort.
6. The latest overall commit, `bd710c0` on 2026-06-11, adds a React/Vite marketing website.

### Strong evidence-based inference

The last substantive runtime direction was toward **ISO first-boot/runtime integration and model lifecycle verification**. Evidence includes the dedicated installer, post-install health sweep, persistent Ollama storage service, model profile selection, background downloads, serial markers, runtime/model API checks, and VM scripts. The roadmap also explicitly leaves Phase 10 in progress.

The latest activity in repository history, however, moved to the website. That suggests a likely shift toward project presentation or public-facing communication after the runtime/ISO foundation, not proof that the runtime milestone was finished.

### Abandoned or superseded approaches

- `docs/Ai_Distro.txt` is a long historical brainstorming and learning roadmap. Its early “LLM generates a command” design was superseded by the current structured tool registry and plan/approve/execute architecture.
- The older architecture report describes direct daemon dispatch functions that no longer match the current `ExecutionEngine`/`StepRunner` design.
- The source runtime and ISO overlay are intentionally duplicated and synchronized by script; this is a packaging mechanism, not a separate architecture, but it creates drift risk.

### What was likely next

The most likely next engineering work, based on dependency order and repository evidence, was to make the ISO/runtime integration demonstrable: clean source imports, synchronize the overlay, run pre-ISO checks, build/boot the image, verify model readiness, exercise CLI/API simple and planning tasks, and then validate coding-task gating or execution. In parallel, the permissions configuration and real GitHub workflow needed to be reconciled before calling V1 complete.

## 8. Problems and Technical Debt

### P0 — blocks core functionality or creates critical risk

- **Current source import failure:** uncommitted `)/` in `ai_core/models/orchestrator.py` and `TaskHistoryStore,/` in `memory/__init__.py` make Python compilation/import fail. These are pre-existing worktree changes and should be isolated from historical claims.
- **Permission policy disconnect:** `permissions.json` is documented as authoritative, but the runtime does not load it in the observed execution path. Approval behavior can therefore diverge from the declared security posture.
- **No executable test command in the current environment:** `pytest` is unavailable. The test suite’s actual state is unknown until run in an environment with dependencies.
- **ISO/source drift:** the ISO copy contains the valid orchestrator file while source contains the broken one. Any image built without a controlled sync can contain behavior different from the source checkout.
- **No proven end-to-end V1 workflow:** unit tests and scripts do not establish that a clean user can create/modify/push a project with real models, approvals, credentials, and persistence.

### P1 — important for V1

- Real Ollama model inventory/download/load/unload behavior remains unverified.
- GitHub workflow has network, token, branch, and remote-state failure modes and no recorded real integration run.
- Coding retrieval indexes complete files rather than robust chunks and lacks documented repository indexing/invalidation behavior.
- `pacman` is denied by the JSON policy but registry metadata marks package tools as approval-required; the intended security policy is inconsistent.
- Rollback is file-oriented and cannot undo remote, package, shell, or Docker side effects.
- Analysis is model-dependent and lacks a strong deterministic diagnostic fallback.
- The actual Arch installer/first-boot flow needs a fresh VM run and explicit artifact/report capture.

### P2 — important but non-blocking

- AirLLM is implemented as an alternate path but not verified in an installation/runtime environment.
- Session and working memory are process-local despite broader continuity language in the docs.
- MCP exists but is optional and not part of the default runtime path.
- Duplicate top-level re-export packages add surface area without being the primary imports.
- Docker plugin classes and registry Docker tools represent two partially overlapping integration approaches.
- Documentation contains stale absolute links, stale architecture references, and claims that are stronger than the implementation evidence.

### P3 — future work

- Voice/STT/TTS/wake-word support.
- Dashboard/editor integrations.
- Broad plugin ecosystem, databases, cloud, CI/CD, and templates.
- Large-repository, multi-language, symbol-aware retrieval.
- Distributed agents and system-performance intelligence.

## 9. Exact Resume Point

### Where I Am

You have built a credible Python prototype and a serious Arch packaging foundation. The core architecture is not imaginary: the daemon, CLI, agent roles, model abstractions, memory, tools, approvals, rollback, MCP primitives, plugins, installer, and VM validation scripts all exist. But the product is not yet a reliably demonstrated V1. The current worktree additionally has two uncommitted syntax errors, so the present checkout is worse than the committed baseline.

### What Works

- The committed FastAPI application structure and endpoint surface.
- CLI-to-daemon HTTP submission and inline approval handling, assuming the daemon and dependencies start.
- Deterministic fallback planning for several simple commands.
- Registry-backed filesystem/Git/GitHub/system/shell tool dispatch with schema validation.
- Approval token creation/resolution in one daemon process.
- File snapshot/restore mechanisms and rollback API surface.
- SQLite task history, task-summary embeddings, vector search, session context, and working memory primitives.
- Model configuration/routing/lifecycle abstractions, with Ollama as the primary path.
- Arch profile, runtime overlay, service definitions, installer scripts, and ISO pre-check/VM automation assets.

### What’s Incomplete

- Real model-backed execution and download lifecycle verification.
- Full coding workflow reliability on an actual supported repository.
- Real GitHub create/commit/push demonstration with credentials.
- Permission configuration integration.
- Plugin discovery and registration from configuration.
- ISO build/install/first-boot proof in the current checkout.
- Test execution and integration coverage.
- Current source importability due to uncommitted syntax errors.

### What Doesn’t Exist Yet

- A working voice interface.
- A connected dashboard or editor interface.
- A broad plugin ecosystem.
- Robust large/multi-language repository understanding.
- Universal rollback for non-file side effects.
- Production-grade multi-user/security isolation.
- Evidence of a published, reproducible, end-to-end V1 release.

### Last Development Direction

The strongest repository evidence points to ISO first boot, persistent Ollama storage, model recommendation/download state, daemon readiness, and VM/E2E verification. The newest commit then adds a static marketing website, likely after or alongside that packaging direction.

### Current Biggest Blocker

The single biggest blocker is the absence of a clean, repeatable, end-to-end acceptance path connecting **real model readiness → daemon → CLI → approved tool execution → persistence/rollback → synchronized ISO**. The immediate symptom is the broken current worktree, but the deeper blocker is integration proof and contract reconciliation.

### Next Exact Task

Restore a clean executable baseline and establish one automated/local acceptance path for:

`ai-os "create folder test_project"` → daemon health/model readiness → plan → approval if required → verified filesystem mutation → task history result.

Concretely, first isolate or resolve the two uncommitted syntax errors without changing unrelated work, run Python compilation/import checks, then run the existing focused tests in an environment where the declared dependencies are already installed. After that, synchronize the ISO overlay and run `scripts/pre_iso_check.sh`. Do not claim the milestone until the simple CLI task succeeds through the real daemon path.

### After That

1. Reconcile `permissions.json` with the actual registry/approval implementation and add tests proving allow/prompt/deny behavior.
2. Validate the real Ollama lifecycle: configured models, background downloads, orchestrator readiness, planning fallback, coding/analysis gating, and role switching.
3. Demonstrate and harden the supported GitHub workflow with a test token strategy, secret redaction, remote failure handling, and rollback boundaries.
4. Validate one small Python/FastAPI repository coding task with indexing, retrieval, safe edits, syntax/import checks, optional tests, and rollback.
5. Build and run the ISO/VM acceptance flow from the synchronized source, recording which first-boot and runtime markers actually pass.

### Do Not Work On Yet

- Voice, wake-word, STT/TTS, or dashboard features.
- Broad Docker/plugin ecosystem work.
- Large-repository and multi-language retrieval.
- Distributed or autonomous multi-agent behavior.
- Website polish beyond basic project communication.
- AirLLM optimization before the Ollama-backed V1 path is reliable.
- New abstractions or refactors before the existing source/ISO duplication and permission contract are made consistent.

## 10. Recommended Shortest Path to Demonstrable V1

The shortest realistic sequence is:

1. Clean and compile the committed runtime; preserve and separately review current worktree changes.
2. Make the permission source of truth explicit and test it.
3. Prove the local simple-task path with no external GitHub side effect.
4. Prove approval/resume and rollback for a file mutation.
5. Prove model lifecycle and deterministic fallback behavior with Ollama available and unavailable.
6. Prove one small Python/FastAPI retrieval-grounded modification.
7. Prove one GitHub create/push workflow with secrets kept outside task data.
8. Synchronize and build the Arch image; run the VM acceptance scripts and retain their reports.
9. Update the roadmap only after these acceptance paths pass.

This sequence follows the project’s own architectural dependency order: execution and safety first, then model/runtime readiness, then coding and external integrations, then packaging proof. Future scope should remain postponed until this narrow path is reliable.

## 11. Evidence and Uncertainty Notes

- The repository contains 25 Python test files by filename inventory, but tests were not run here because `pytest` is not installed in the current shell. Test presence is evidence of intended coverage, not passing behavior.
- `python3 -m compileall` was run against the current source and reported syntax errors in the two modified files named above. This is direct evidence of current checkout breakage.
- No ISO build or VM test was run during this assessment. Service files, scripts, and marker checks establish intended validation behavior, not successful execution.
- The assessment intentionally excludes generated `archlive/work/` and similar directories, even though they exist locally.
- “Mostly Implemented” means the central implementation path exists and is internally connected; it does not mean the feature is production reliable.
- Completion ranges are judgment estimates based on behavior and integration weight, not line counts or number of files.
