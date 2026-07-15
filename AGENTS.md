# Repository Guidelines

## Project Overview

This repository contains an AI-native custom operating system and developer
environment built around an Arch Linux custom ISO and a Python-based AI runtime.

The project combines:

- a custom Arch Linux `archiso` image
- an AI agent system
- local and external model orchestration
- model routing and lifecycle management
- persistent and working memory
- controlled tool and system execution
- approval and permission mechanisms
- rollback support
- daemon processes
- CLI interfaces
- MCP integration
- plugin support
- OS-level integration

The project architecture and intended behavior are documented under `docs/`.

Documentation describes intended behavior.
Code describes currently implemented behavior.

When documentation and implementation conflict, do not silently assume either
is correct. Identify the discrepancy and evaluate it in the context of the
requested task.

---

## Project Structure & Module Organization

### `ai_core/`

Primary Python runtime for the AI system.

Important subsystems include:

- `ai_core/agents/`
  - planning
  - analysis
  - coding
  - controlled execution

- `ai_core/core/`
  - execution engine
  - step execution
  - approvals
  - rollback
  - session management
  - configuration
  - hardware detection
  - shared types

- `ai_core/daemon/`
  - long-running AI runtime services

- `ai_core/mcp/`
  - Model Context Protocol integration

- `ai_core/memory/`
  - working memory
  - persistent storage
  - embeddings
  - vector storage

- `ai_core/models/`
  - model lifecycle management
  - local model integration
  - model routing
  - orchestration
  - model downloads
  - hardware-aware model profiles

- `ai_core/tools/`
  - filesystem tools
  - shell tools
  - system tools
  - tool registration and discovery

### `archlive/`

Arch `archiso` profile for building the custom installer image.

Important files include:

- `archlive/profiledef.sh`
- `archlive/packages.x86_64`
- bootloader configuration under `grub/`, `syslinux/`, and `efiboot/`
- root filesystem overlays under `airootfs/`

Treat `archlive/work/` as generated build output.

Do not hand-edit generated build files unless explicitly debugging a local ISO
build.

### `docs/`

Architecture, implementation, security, scope, and subsystem documentation.

Important documents include:

- `architecture.md`
- `system_design.md`
- `agent_system.md`
- `model_system.md`
- `memory_system.md`
- `security.md`
- `tool_system.md`
- `plugin_system.md`
- `api_design.md`
- `os_integration.md`
- `v1_scope.md`
- `future_scope.md`
- `roadmap.md`
- `codebase_understanding.md`

Read the relevant documentation before making significant or cross-module
changes.

Do not mechanically read every document for trivial changes. Read all documents
relevant to the requested feature and its dependencies.

### `interfaces/`

User-facing or integration interfaces, including terminal and voice interfaces.

### `plugins/`

Plugin implementations and extension points.

Existing examples include Docker and GitHub integrations.

### `tests/`

Automated tests.

Python test files should follow the `test_*.py` naming convention.

### `scripts/`

Build, VM, synchronization, ISO validation, and end-to-end testing scripts.

### Entry Points

Important top-level entry points and configuration include:

- `main.py`
- `ai-daemon`
- `ai-os`
- `config.yaml`
- `permissions.json`
- `pytest.ini`
- `requirements.txt`
- `requirements-dev.txt`
- `Dockerfile`
- `setup.sh`

---

## Before Making Significant Changes

Before implementing a significant feature or cross-module change:

1. Read the relevant documentation under `docs/`.
2. Search the repository for existing related functionality.
3. Inspect actual implementations rather than relying only on filenames.
4. Trace the relevant execution path.
5. Identify all affected subsystems.
6. Check existing tests.
7. Check for architectural duplication or conflicts.
8. Identify security implications.
9. Create a concise implementation plan before editing.

Do not create a new abstraction before checking whether an appropriate one
already exists.

Do not assume functionality is complete merely because a file, class, function,
interface, TODO, or placeholder exists.

---

## Architectural Boundaries

Preserve existing subsystem responsibilities.

In particular:

- agents should not directly bypass controlled execution mechanisms
- model providers should not be tightly coupled to unrelated agent logic
- model selection should use the existing routing and orchestration architecture
  where appropriate
- memory access should use existing memory abstractions where appropriate
- privileged system operations must respect approval and permission boundaries
- tool execution must validate untrusted inputs
- CLI and interface concerns should remain separate from core business logic
- avoid circular dependencies between subsystems
- avoid duplicating functionality across agents, models, memory, tools, and core
  execution components

Do not force an existing abstraction when it is fundamentally unsuitable.
Explain the architectural reason before introducing a replacement.

---

## AI and Model Safety

Model-generated output must never be assumed safe for privileged execution.

Changes involving agents, tools, shell commands, filesystem access, plugins,
permissions, or OS-level operations must consider:

- command injection
- arbitrary command execution
- path traversal
- privilege escalation
- unsafe file access
- approval bypasses
- permission bypasses
- prompt injection crossing into tool execution
- secret exposure
- insecure defaults
- unsafe plugin behavior
- rollback failures

Never pass untrusted model-generated output directly into privileged execution
without appropriate validation and control mechanisms.

---

## Coding Style & Naming Conventions

### Python

Use:

- 4-space indentation
- `snake_case` for modules, functions, methods, and variables
- `PascalCase` for classes
- type hints for public interfaces where practical
- explicit, descriptive names

Prefer filenames such as:

- `model_router.py`
- `execution_engine.py`
- `github_plugin.py`

Avoid:

- unnecessary global state
- silent exception swallowing
- placeholder implementations presented as complete
- hardcoded production behavior
- duplicated business logic
- speculative abstractions without a concrete use case

Follow existing project conventions before introducing new ones.

### Shell and Arch Configuration

When editing the Arch profile:

- keep package lists one entry per line
- use lowercase, descriptive shell-oriented filenames
- keep comments minimal and practical
- prefer reproducible configuration over local-machine assumptions
- do not introduce machine-specific absolute paths into committed configuration

---

## Build, Test, and Development Commands

### Python Tests

Run the complete test suite with:

```bash
pytest