# Security

## Purpose

This document describes the safety and security model, especially around command execution, permissions, and credential handling.

## Security Principles

The platform is powerful because it can modify files, install packages, and interact with external developer systems. The security model is based on five rules:

- plans are shown before execution
- sensitive steps require explicit approval
- models never execute arbitrary shell directly
- tools enforce validation and permission boundaries
- secrets are stored separately from general memory

## Workspace Containment (Phase 0 Security)

**Version 1 enforces strict workspace boundaries to prevent model-generated output from escaping the task workspace.**

### Path Validation

All filesystem, Git, and tool operations validate paths using the workspace boundary validator (`ai_core/core/workspace_boundary.py`):

- **Relative paths** are resolved within the workspace
- **Absolute paths** outside the workspace are rejected
- **Parent directory traversal** (`../`) attempts are blocked
- **Symlink escapes** that point outside the workspace are detected and blocked
- **Unix-style paths on Windows** (e.g., `/etc/passwd`) are treated as violations

### Protected Operations

The following operations enforce workspace containment:

- **Filesystem tools**: `create_file`, `write_file`, `update_file`, `read_file`, `create_folder`, `list_files`
- **Git operations**: `clone_repo` (destination), `git_init`, `git_commit`, `create_branch`, `push_changes`
- **GitHub operations**: `create_repository`, repository path validation
- **Shell commands**: `cwd` parameter validation
- **CodingAgent edits**: all file modification targets

### Security Test Coverage

Workspace containment is verified by 37+ automated tests covering:

- Path traversal attempts (`../../etc/passwd`)
- Absolute paths (`/tmp/malicious`)
- Symlink escape detection
- Boundary validation for all tool categories

**Rejection behavior**: When a path violates workspace boundaries, the operation fails immediately with a clear error message indicating the violation.

## CodingAgent Permission Enforcement

**CodingAgent now enforces the same permission policies as executor tools.**

### Permission Checks

Before executing any file modification action, CodingAgent:

1. Retrieves the tool definition from the registry
2. Checks the permission policy via `PermissionManager`
3. Applies the policy:
   - **`allow`**: Proceeds with the action
   - **`deny`**: Rejects the action with a policy violation error
   - **`prompt`**: Blocks the action (interactive approval not yet supported for coding agents)

### StepRunner Integration

The `StepRunner` automatically injects its `PermissionManager` into the `CodingAgent` if not already set, ensuring consistent policy enforcement across all agent types.

### Test Coverage

CodingAgent permission enforcement is verified by 4 automated tests:
- Deny policy enforcement
- Prompt policy blocking
- Allow policy acceptance
- Behavior without permission manager

## Shell Command Security

**Shell commands enforce timeout and policy validation to prevent dangerous operations.**

### Timeout Enforcement

- **Configuration**: `tools.shell_timeout_seconds` in `config.yaml` (default: 30 seconds)
- **Behavior**: Commands exceeding the timeout are terminated with `ShellTimeoutError`
- **Scope**: Applies to all shell tool executions

### Command Policy (V1)

The shell tool (`ai_core/tools/shell.py`) validates commands against a security policy before execution:

#### Blocked Patterns

| Pattern | Reason |
|---------|--------|
| `rm -rf /`, `rm -rf /*` | Attempt to delete root filesystem |
| `mkfs` | Attempt to format filesystem |
| `dd if=/dev/zero` | Attempt to wipe disk |
| `:(){ :\|:& };:` | Fork bomb detected |
| `curl`, `wget` | Network access not allowed in V1 |

#### Blocked System Paths

Access to critical system paths is rejected:
- `/etc/passwd`
- `/etc/shadow`
- `/boot`
- `/etc/sudoers`
- `/etc/fstab`

#### Empty Command Rejection

Empty command arrays are rejected with a policy violation error.

### Test Coverage

Shell security is verified by 5 automated tests:
- Dangerous pattern rejection
- Critical path blocking
- Safe command acceptance
- Empty command rejection
- Registry integration

## Permission Model

Permissions are defined in `permissions.json` and enforced at runtime by the
`PermissionManager` (`ai_core/core/permission_manager.py`).

### Per-Tool Policies

Each tool has a policy that controls execution:

| Policy | Behavior |
|--------|----------|
| `allow` | Execute without confirmation (safe, read-only operations) |
| `prompt` | Show the operation and require user approval |
| `deny` | Block execution entirely |

### Resolution Order

When the `StepRunner` prepares an executor tool, it consults the
`PermissionManager` to determine the effective policy:

1. **Per-tool entry**: `tools.<category>.<tool_name>.policy`
2. **Category default**: `categories.<category>.policy`
3. **File default**: `default_policy` from the JSON root
4. **Hard-coded safe default**: `"prompt"`

If the permission file is missing or malformed, the system logs a warning and
falls back to `"prompt"` for all tools to prevent silent over-permissiveness.

### Category Defaults

Tools are grouped into categories with default policies:

| Category | Default | Examples |
|----------|---------|----------|
| `filesystem` | `prompt` | `create_folder`, `read_file`, `write_file` |
| `git` | `prompt` | `git_init`, `git_commit`, `push_changes` |
| `shell` | `prompt` | `run_shell_command` |
| `github` | `prompt` | `create_repository`, `push_file_contents` |
| `system` | `deny` | `pacman_install`, `pacman_remove` |

### Approval Flow

When a plan step requires approval:

1. The execution engine creates an approval token
2. The terminal displays the pending operation
3. The user decides to `approve` or `deny`
4. The approval decision is resolved through `POST /approvals/{id}`
5. Execution continues or stops based on the decision

The `ApprovalStore` (`ai_core/core/approvals.py`) manages pending approvals with token validation.

## Safe Command Execution

The daemon does not accept raw shell text from the model. Instead:

- the model selects a tool from the allowed set
- the tool registry validates the tool name and arguments
- the tool uses structured subprocess calls where possible
- the daemon records command results and errors
- file changes are snapshotted by the rollback manager

When a step requires elevated privileges, the system makes that visible before execution.

## Rollback Support

The rollback manager (`ai_core/core/rollback.py`) provides safety through:

- snapshotting file contents before modification
- tracking which task and step modified each file
- supporting undo of any completed task step
- exposing rollback candidates through the API (`GET /rollback`, `POST /rollback`)

### Rollback Capabilities by Operation Type

The system provides different levels of rollback support depending on the operation type:

#### ✅ Full Rollback Support

**File Operations** (`create_file`, `write_file`, `update_file`, `create_folder`)
- **Snapshot**: Full file content before modification
- **Restore**: Exact previous content or deletion if newly created
- **Limitations**: None
- **Reliability**: 100%

**Git Local Operations** (`git_commit`, `create_branch`)
- **Snapshot**: Previous HEAD SHA, branch name, created branch name
- **Restore**: `git reset --hard` to previous HEAD, delete created branches
- **Limitations**: Only local repository state; pushed commits cannot be undone remotely
- **Reliability**: 100% for local state

**CodingAgent Edits**
- **Snapshot**: Full repository tree snapshot or Git state (if Git repo)
- **Restore**: Restore all modified files or reset Git state
- **Limitations**: Only files within workspace; external dependencies not tracked
- **Reliability**: 100% for tracked files

**Package Operations** (`pacman_install`, `pacman_remove`)
- **Snapshot**: Package name and operation type
- **Restore**: Reverse operation (install → remove, remove → install)
- **Limitations**: 
  - Dependencies installed with package not automatically removed
  - Package version may differ if removed then reinstalled
  - System state changes (config files, services) not fully reversible
- **Reliability**: 70% (core package reversible, side effects may persist)

#### ⚠️ Partial Rollback Support

**Git Clone** (`clone_repo`)
- **Snapshot**: Destination path and existence state
- **Restore**: Delete cloned directory if it was created
- **Limitations**: Cannot restore if directory was modified after clone
- **Reliability**: 90%

#### ❌ No Rollback Support

**GitHub Remote Operations** (`create_repository`, `push_changes`, `push_file_contents`, `create_branch_reference`)
- **Reason**: Remote state on GitHub servers cannot be automatically undone
- **Mitigation**: Requires approval before execution
- **Manual Recovery**: User must manually delete repositories or revert commits on GitHub

**Shell Commands** (`run_shell_command`)
- **Reason**: Arbitrary shell commands have unpredictable side effects
- **Mitigation**: Command policy blocks dangerous patterns; approval required
- **Manual Recovery**: User must manually undo command effects

**Docker Operations** (`docker_run_command`)
- **Reason**: Container state, network changes, and volume mounts are not tracked
- **Mitigation**: Approval required; Docker operations limited in V1
- **Manual Recovery**: User must manually stop containers or clean up resources

**Network Operations** (blocked in V1)
- **Reason**: External API calls cannot be undone
- **Mitigation**: `curl` and `wget` blocked by command policy in V1

### Rollback API Usage

**List rollback candidates:**
```bash
GET /rollback
```

Returns tasks with available rollback snapshots.

**Execute rollback:**
```bash
POST /rollback
{
  "task_id": "task-abc123",
  "step_index": 2
}
```

Restores state to before the specified step (and all subsequent steps).

### Rollback Best Practices

1. **Before irreversible operations**: Review operations marked with ❌ (no rollback)
2. **Test rollback**: After completing a task, verify rollback works as expected
3. **GitHub operations**: Treat as permanent; use test repositories for experimentation
4. **Package operations**: Note that dependencies may not be fully rolled back
5. **Shell commands**: Avoid operations with file system side effects outside workspace

### Rollback Limitations Summary

| Operation Type | Rollback Support | Reliability | Notes |
|----------------|------------------|-------------|-------|
| File operations | ✅ Full | 100% | Complete content restoration |
| Git local | ✅ Full | 100% | Local state only |
| CodingAgent | ✅ Full | 100% | Workspace files only |
| Package ops | ⚠️ Partial | 70% | Dependencies not tracked |
| Git clone | ⚠️ Partial | 90% | Directory must be unmodified |
| GitHub remote | ❌ None | 0% | Requires manual cleanup |
| Shell commands | ❌ None | 0% | Unpredictable side effects |
| Docker ops | ❌ None | 0% | Container state not tracked |
| Network ops | ❌ Blocked | N/A | Not allowed in V1 |

## Token and Credential Handling

### GitHub Tokens

GitHub integration uses a personal access token. The token:

- is read from environment variables (`GITHUB_TOKEN` or `AI_OS_GITHUB_TOKEN`)
- is stored in `.env` which is listed in `.gitignore`
- is never stored in SQLite memory tables
- is never logged in task history
- is never included in plan step arguments

### General Credential Rules

- never commit `.env` or secrets to version control
- use environment variables for all sensitive configuration
- keep generated artifacts (databases, logs) out of source control
- the `.gitignore` file excludes `.env`, `*.db`, and `*.log` files

## Logging and Redaction

Logs are necessary for debugging, but they must avoid leaking sensitive data. The daemon should redact:

- tokens
- secrets
- private credential values

Logs preserve enough structure to explain what happened during a failed step.

## Threat Model

The platform is a local developer system, not a multi-user server. The main security concerns are:

- unsafe command execution
- accidental destructive actions
- leaking credentials into logs or databases
- over-trusting model output

The tool engine, permission model, approval flow, and rollback manager are designed to address exactly those risks.


## Security Boundaries and Limitations

### Enforced Boundaries (V1)

✅ **Workspace containment**: All file operations are confined to the task workspace  
✅ **Permission policies**: Tools respect deny/prompt/allow policies  
✅ **Shell timeout**: Commands are terminated after configured timeout  
✅ **Command policy**: Dangerous shell patterns are blocked  
✅ **Path validation**: Traversal and absolute path escapes are prevented

### Known Limitations (V1)

⚠️ **Rollback boundaries**: 
- File-level rollback is supported
- Remote GitHub operations cannot be fully undone
- Shell command side effects may not be reversible
- Package installations have limited rollback support

⚠️ **CodingAgent approval flow**:
- Interactive approval for coding actions is not yet implemented
- Actions requiring `prompt` policy will be blocked
- Future versions will present diffs before execution

⚠️ **Shell policy scope**:
- V1 policy is basic pattern matching
- Future versions may implement more sophisticated command analysis
- Symlink handling varies by filesystem

⚠️ **Network isolation**:
- V1 blocks `curl` and `wget` but does not enforce network-level isolation
- Git and GitHub operations require network access
- Future versions may implement stricter network controls

⚠️ **Repository size limits**:
- V1 supports small to medium Python/FastAPI repositories
- Large monorepos are not guaranteed to work
- Indexing and retrieval have memory constraints

### Security Testing

Phase 0 security implementation includes:
- **198 total tests** passing (1 skipped on Windows)
- **37 security-specific tests** covering all P0 blockers
- Cross-platform validation (Windows/Linux)
- Continuous integration ready

### Reporting Security Issues

Security concerns should be documented as P0 blockers before advancing to Phase 1. The current implementation closes all Phase 0 security gates defined in `docs/v1_delivery_plan.md`.

