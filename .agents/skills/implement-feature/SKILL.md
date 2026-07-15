---
name: implement-feature
description: >
  Implement features in the AI Native Custom Distro project while preserving
  existing architecture, security boundaries, execution flows, model routing,
  memory systems, approvals, rollback behavior, and documentation consistency.
  Use this skill whenever adding, modifying, completing, or integrating a feature.
---

# Implement Feature

## Purpose

Implement features safely and consistently in the AI Native Custom Distro
codebase.

This project contains multiple interconnected subsystems including:

- AI agents
- planning and execution
- local model management
- model routing and orchestration
- persistent and working memory
- MCP integration
- system tools
- daemon processes
- CLI interfaces
- approvals and permissions
- rollback mechanisms
- hardware-aware behavior
- plugins

Never treat a feature as an isolated code change without first identifying its
impact on these systems.

## Phase 1: Understand the Request

Before modifying code:

1. Restate the requested feature in precise technical terms.
2. Identify expected inputs.
3. Identify expected outputs.
4. Identify user-visible behavior.
5. Identify failure cases.
6. Identify security implications.
7. Identify whether the request conflicts with documented project scope.

If requirements are ambiguous in a way that could significantly affect the
architecture, identify the ambiguity before implementation.

Do not invent major product requirements silently.

## Phase 2: Read Relevant Documentation

Inspect relevant files from `docs/` before designing the implementation.

Prioritize these documents when relevant:

- `docs/architecture.md`
- `docs/system_design.md`
- `docs/agent_system.md`
- `docs/model_system.md`
- `docs/memory_system.md`
- `docs/security.md`
- `docs/tool_system.md`
- `docs/plugin_system.md`
- `docs/api_design.md`
- `docs/os_integration.md`
- `docs/v1_scope.md`
- `docs/future_scope.md`
- `docs/roadmap.md`
- `docs/codebase_understanding.md`

Do not read every document mechanically for every small change. Read all
documents relevant to the requested feature and its dependencies.

If documentation conflicts with actual implementation, explicitly identify the
conflict. Do not silently assume either one is correct.

## Phase 3: Investigate Existing Implementation

Before writing new code:

1. Search the entire repository for related functionality.
2. Identify existing:
   - classes
   - functions
   - interfaces
   - models
   - configuration
   - tests
   - APIs
   - tools
   - plugins
3. Trace the relevant execution path.
4. Determine whether the feature already exists partially.
5. Identify reusable abstractions.
6. Check whether implementing the feature would duplicate existing logic.

Never create a new abstraction before checking whether an appropriate one
already exists.

Do not assume a feature is functional merely because files, classes, functions,
or TODOs exist.

## Phase 4: Identify Affected Subsystems

Determine whether the feature affects any of:

- `ai_core/agents/`
- `ai_core/core/`
- `ai_core/daemon/`
- `ai_core/mcp/`
- `ai_core/memory/`
- `ai_core/models/`
- `ai_core/tools/`
- `interfaces/`
- `plugins/`
- `tests/`
- configuration
- permissions
- documentation

For every affected subsystem, explain why it is affected.

Pay special attention to cross-module dependencies.

## Phase 5: Protect Architectural Boundaries

Before implementation, verify that the proposed design does not:

- bypass the execution engine
- bypass approval mechanisms
- bypass permissions
- bypass rollback handling
- directly couple agents to model providers unnecessarily
- duplicate model routing logic
- duplicate memory storage logic
- mix UI or CLI concerns with core business logic
- introduce circular dependencies
- hardcode provider-specific behavior into generic interfaces
- allow arbitrary system execution without appropriate validation
- expose secrets or credentials
- introduce hidden global state unnecessarily

Prefer existing interfaces and abstractions where they are appropriate.

Do not force reuse when an existing abstraction is fundamentally unsuitable.
Explain why before introducing a replacement.

## Phase 6: Create an Implementation Plan

For non-trivial changes, produce a concise plan before editing.

Include:

1. Existing behavior.
2. Desired behavior.
3. Files to modify.
4. Files to create, if any.
5. Existing abstractions to reuse.
6. Data-flow changes.
7. Security implications.
8. Testing strategy.
9. Documentation changes.

Do not begin a large cross-module implementation with an unverified design.

## Phase 7: Implement the Smallest Complete Solution

Implement the smallest complete version that satisfies the requirement.

Avoid:

- speculative abstractions
- unrelated refactoring
- unnecessary dependencies
- placeholder implementations presented as complete
- fake integrations
- hardcoded production behavior
- silent exception swallowing
- duplicated business logic
- massive files that combine unrelated responsibilities

Follow existing naming, typing, architecture, and error-handling conventions.

## Phase 8: Security Review

Because this project can interact with the operating system, tools, files,
models, plugins, and execution mechanisms, check every relevant change for:

- arbitrary command execution
- path traversal
- privilege escalation
- unsafe file access
- command injection
- prompt injection crossing into tool execution
- secrets exposure
- insecure defaults
- missing authorization
- approval bypasses
- rollback failures
- unsafe plugin behavior
- untrusted model output reaching privileged execution

Never trust model-generated output as safe executable input by default.

## Phase 9: Add and Run Tests

Add or update tests for:

- expected behavior
- failure behavior
- edge cases
- invalid inputs
- security boundaries where relevant
- integration with affected subsystems

Run the narrowest relevant tests first.

Then run broader tests when practical.

Do not claim success only because code imports or compiles.

If tests cannot run, explain:

- what was attempted
- why it failed
- whether the failure is caused by the new changes
- what remains unverified

Never hide failing tests.

## Phase 10: Verify End-to-End Integration

After implementation, verify that:

1. The feature is reachable from its intended entry point.
2. Inputs reach the correct subsystem.
3. Outputs propagate correctly.
4. Errors are handled.
5. Configuration is respected.
6. Security boundaries remain intact.
7. Existing behavior is not unintentionally broken.

A class or function existing in isolation does not mean a feature is implemented.

## Phase 11: Documentation Consistency

Check whether the implementation changes the truth of any document in `docs/`.

Update documentation only when necessary to keep it accurate.

Do not rewrite unrelated documentation.

If documentation describes future behavior that is still not implemented, do
not falsely mark it as complete.

## Required Final Report

After implementation, report:

### Summary
What was implemented.

### Investigation
What existing code and documentation were examined.

### Changes
Every important file changed and why.

### Architecture
How the implementation fits into the existing system.

### Tests
Tests added, modified, and executed.

### Verification
What was actually verified.

### Risks and Limitations
Anything incomplete, uncertain, or requiring future work.

### Documentation
Documentation updated, or why no update was necessary.

## Core Rules

- Investigate before editing.
- Prefer evidence over assumptions.
- Do not duplicate existing functionality.
- Do not silently change architecture.
- Do not present placeholders as completed features.
- Do not hide failures.
- Do not claim tests passed unless they were actually executed successfully.
- Do not claim end-to-end functionality unless the complete execution path was verified.
- Keep changes focused on the requested task.