# Phase 4: V1 Workflow Acceptance Test Plan

**Phase:** Prove the Three Required V1 Workflows  
**Goal:** Validate GitHub integration, codebase modification, and package management workflows work end-to-end  
**Target Environment:** Manual verification in development environment (Arch Linux VM preferred, WSL acceptable)

---

## Overview

Phase 4 acceptance tests prove that the three core V1 workflows function correctly:

1. **GitHub Integration Workflow:** Create local project → commit → create remote repo → push with approvals and token redaction
2. **Codebase Modification Workflow:** Index repository → request bounded feature → retrieve relevant code → generate validated edits → apply with permissions → verify changes
3. **Package Management Workflow:** Query packages → request installation with approval → execute → verify → test rollback

---

## Prerequisites

### Environment Setup

**Required:**
- Arch Linux VM or WSL2 environment
- Python 3.11+ with project dependencies installed
- Git installed and configured
- GitHub account with personal access token
- Disposable test repositories for cleanup
- Sudo access for package management tests (Arch Linux only)

**GitHub Token Setup:**
```bash
export AI_OS_GITHUB_TOKEN="ghp_your_token_here"
```

**Verification:**
```bash
# Verify git
git --version

# Verify GitHub token
echo $AI_OS_GITHUB_TOKEN | wc -c  # Should be non-zero

# Verify Python environment
python -m pytest --version
```

---

## Workflow A: GitHub Integration

### Objective
Prove that the system can create a local project, commit changes, create a GitHub repository, and push with proper approvals and secret redaction.

---

### Scenario A1: Local Project Creation and Initialization

**Goal:** Create a minimal Python project locally and initialize git repository.

**Steps:**

1. Create test workspace:
   ```bash
   cd /tmp
   mkdir -p ai-os-github-test-$(date +%s)
   cd ai-os-github-test-*
   export TEST_WORKSPACE=$(pwd)
   ```

2. Execute project creation through tool registry:
   ```python
   from pathlib import Path
   from ai_core.tools import build_tool_registry, ToolExecutionContext
   
   registry = build_tool_registry()
   context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
   
   # Create project structure
   registry.execute("create_folder", {"path": "src"}, context)
   registry.execute("create_file", {
       "path": "src/__init__.py",
       "content": ""
   }, context)
   registry.execute("create_file", {
       "path": "src/main.py",
       "content": 'def main():\n    print("Hello from AI-OS")\n\nif __name__ == "__main__":\n    main()\n'
   }, context)
   registry.execute("create_file", {
       "path": "README.md",
       "content": "# AI-OS GitHub Test\n\nTest project for GitHub integration."
   }, context)
   
   # Initialize git
   result = registry.execute("git_init", {}, context)
   print(result.output)
   ```

3. Verify project structure:
   ```bash
   ls -la
   ls -la src/
   git status
   ```

**Expected Result:**
- ✅ Project directory created with src/, README.md, src/main.py, src/__init__.py
- ✅ Git repository initialized with main as default branch
- ✅ Files are untracked in git status

---

### Scenario A2: Commit with Approval Policy

**Goal:** Create a commit and verify approval policy is respected.

**Steps:**

1. Configure permissions to require approval for git_commit:
   ```python
   # Verify permission configuration
   with open("permissions.json", "r") as f:
       import json
       perms = json.load(f)
       print(f"git_commit policy: {perms['tools']['git']['git_commit']['policy']}")
       # Should be "prompt"
   ```

2. Create commit through tool registry:
   ```python
   from ai_core.core.permission_manager import PermissionManager
   
   perm_manager = PermissionManager()
   tool_def = registry.require("git_commit")
   
   # Check permission policy
   policy = perm_manager.check_permission(tool_def.name, tool_def.category)
   print(f"Permission policy for git_commit: {policy}")
   
   # For manual test: simulate approval
   # In production, this would trigger approval UI
   result = registry.execute("git_commit", {
       "message": "Initial commit: Add project structure"
   }, context)
   print(result.output)
   ```

3. Verify commit created:
   ```bash
   git log --oneline
   git show HEAD
   ```

**Expected Result:**
- ✅ Permission policy is "prompt" for git_commit
- ✅ Commit created with specified message
- ✅ All files staged and committed
- ✅ Git log shows commit

---

### Scenario A3: Create GitHub Repository with Approval

**Goal:** Create a remote GitHub repository with approval required.

**Steps:**

1. Verify GitHub token is configured:
   ```python
   import os
   token = os.environ.get("AI_OS_GITHUB_TOKEN", "")
   print(f"Token configured: {bool(token)}")
   print(f"Token length: {len(token)} chars")
   ```

2. Create repository through tool registry:
   ```python
   # Check permission policy
   tool_def = registry.require("create_repository")
   policy = perm_manager.check_permission(tool_def.name, tool_def.category)
   print(f"Permission policy for create_repository: {policy}")
   
   # Create repository (requires approval in production)
   import time
   repo_name = f"ai-os-test-{int(time.time())}"
   
   result = registry.execute("create_repository", {
       "name": repo_name,
       "private": True
   }, context)
   print(f"Repository created: {result.output}")
   ```

3. Verify repository exists on GitHub:
   ```python
   from ai_core.tools.github_tools import _github_request
   
   repos = _github_request("GET", "/user/repos")
   repo_names = [r["name"] for r in repos]
   print(f"Repository exists: {repo_name in repo_names}")
   ```

**Expected Result:**
- ✅ Permission policy is "prompt" for create_repository
- ✅ GitHub repository created successfully
- ✅ Repository is private
- ✅ Repository visible in user's GitHub account

**Cleanup Note:** Save repo_name for cleanup after test completion.

---

### Scenario A4: Push Changes with Token Redaction

**Goal:** Push local commits to GitHub remote and verify token is redacted from logs.

**Steps:**

1. Push changes through tool registry:
   ```python
   # Check permission policy
   tool_def = registry.require("push_changes")
   policy = perm_manager.check_permission(tool_def.name, tool_def.category)
   print(f"Permission policy for push_changes: {policy}")
   
   # Push to GitHub (requires approval in production)
   result = registry.execute("push_changes", {
       "repo_name": repo_name,
       "branch": "main"
   }, context)
   print(f"Push result: {result.output}")
   ```

2. Verify token redaction in output:
   ```python
   token = os.environ.get("AI_OS_GITHUB_TOKEN", "")
   
   # Check that token is NOT in result output
   assert token not in str(result.output), "Token leaked in output!"
   assert token not in str(result), "Token leaked in result!"
   
   # Verify "***" redaction present if URL was shown
   print(f"Token redacted: {'***' in str(result.output)}")
   ```

3. Verify remote repository contents:
   ```bash
   # Clone the repository to verify contents
   cd /tmp
   git clone https://github.com/$(gh api user -q .login)/$repo_name verify-repo
   cd verify-repo
   ls -la
   cat README.md
   cat src/main.py
   ```

**Expected Result:**
- ✅ Permission policy is "prompt" for push_changes
- ✅ Changes pushed successfully to GitHub
- ✅ Token NOT present in any output or logs
- ✅ Token redacted with "***" in displayed URLs
- ✅ Remote repository contains all committed files
- ✅ Commit history matches local repository

---

### Scenario A5: End-to-End GitHub Workflow

**Goal:** Complete workflow from project creation to GitHub push.

**Steps:**

1. Create new test project:
   ```bash
   cd /tmp
   mkdir ai-os-e2e-test-$(date +%s)
   cd ai-os-e2e-test-*
   ```

2. Execute complete workflow:
   ```python
   from pathlib import Path
   from ai_core.tools import build_tool_registry, ToolExecutionContext
   import time
   
   registry = build_tool_registry()
   context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
   
   # 1. Create project files
   registry.execute("create_file", {
       "path": "app.py",
       "content": 'print("Hello, GitHub!")\n'
   }, context)
   
   # 2. Initialize git
   registry.execute("git_init", {}, context)
   
   # 3. Commit
   registry.execute("git_commit", {
       "message": "feat: Initial application"
   }, context)
   
   # 4. Create GitHub repository
   repo_name = f"ai-os-e2e-{int(time.time())}"
   registry.execute("create_repository", {
       "name": repo_name,
       "private": False
   }, context)
   
   # 5. Push changes
   result = registry.execute("push_changes", {
       "repo_name": repo_name,
       "branch": "main"
   }, context)
   
   print(f"Workflow complete: {result.output}")
   print(f"Repository: https://github.com/$(gh api user -q .login)/{repo_name}")
   ```

3. Verify on GitHub web interface:
   - Navigate to repository URL
   - Verify files present
   - Verify commit message
   - Verify branch is "main"

**Expected Result:**
- ✅ All steps execute successfully
- ✅ Approvals required for commit, create_repository, push_changes
- ✅ Repository visible on GitHub
- ✅ Files and commit history correct
- ✅ No tokens leaked in any output

**Cleanup:**
```python
# Delete test repositories
repos_to_delete = [repo_name]  # Add all test repo names
for repo in repos_to_delete:
    try:
        from ai_core.tools.github_tools import _github_request
        _github_request("DELETE", f"/repos/$(gh api user -q .login)/{repo}")
        print(f"Deleted: {repo}")
    except Exception as e:
        print(f"Failed to delete {repo}: {e}")
```

---

## Workflow B: Codebase Modification

### Objective
Prove that the system can index a repository, retrieve relevant code, generate bounded edits, validate them, and apply changes with proper permissions.

---

### Scenario B1: Repository Indexing with Validation

**Goal:** Index a valid Python/FastAPI repository and verify bounded chunks.

**Steps:**

1. Use Phase 2 FastAPI fixture:
   ```python
   from pathlib import Path
   from ai_core.memory.vector_store import VectorStore
   
   fixture_path = Path("tests/fixtures/fastapi_project")
   vector_store = VectorStore()
   
   # Validate repository first
   validation_result = vector_store.validate_repository(fixture_path)
   print(f"Validation: {validation_result}")
   assert validation_result.is_valid, f"Validation failed: {validation_result.reason}"
   
   # Index repository
   indexed_count = vector_store.index_repository(fixture_path)
   print(f"Indexed {indexed_count} chunks")
   
   # Verify bounded chunks
   assert indexed_count > 0, "No chunks indexed"
   print(f"Repository indexed successfully")
   ```

2. Verify chunk metadata:
   ```python
   # Query indexed chunks
   import sqlite3
   db_path = vector_store.db_path
   conn = sqlite3.connect(db_path)
   cursor = conn.cursor()
   
   cursor.execute("""
       SELECT file_path, chunk_id, start_line, end_line 
       FROM indexed_chunks 
       WHERE repository_path = ?
       LIMIT 5
   """, (str(fixture_path),))
   
   chunks = cursor.fetchall()
   for file_path, chunk_id, start_line, end_line in chunks:
       print(f"{file_path} [{chunk_id}]: lines {start_line}-{end_line}")
       assert start_line > 0, "Invalid start_line"
       assert end_line >= start_line, "Invalid line range"
   
   conn.close()
   ```

**Expected Result:**
- ✅ Repository passes validation (Python/FastAPI detected)
- ✅ Multiple chunks indexed (>10 chunks expected)
- ✅ Each chunk has valid metadata (file_path, chunk_id, start_line, end_line)
- ✅ Chunk IDs follow pattern: L1-50, L51-100, etc.

---

### Scenario B2: Semantic Code Retrieval

**Goal:** Retrieve relevant code chunks based on semantic query.

**Steps:**

1. Search for user-related code:
   ```python
   from ai_core.memory.vector_store import VectorStore
   from pathlib import Path
   
   fixture_path = Path("tests/fixtures/fastapi_project")
   vector_store = VectorStore()
   vector_store.index_repository(fixture_path)
   
   # Search for user endpoint code
   results = vector_store.search(
       fixture_path,
       query="get user by ID endpoint",
       limit=3
   )
   
   print(f"Found {len(results)} relevant chunks:")
   for result in results:
       print(f"  - {result['file_path']} [{result.get('chunk_id', 'unknown')}]")
       print(f"    Lines: {result.get('start_line', '?')}-{result.get('end_line', '?')}")
       print(f"    Preview: {result['content'][:100]}...")
   ```

2. Verify retrieval quality:
   ```python
   # Check that main.py with user endpoints is retrieved
   file_paths = [r['file_path'] for r in results]
   assert any('main.py' in path for path in file_paths), "User endpoints not retrieved"
   
   # Check bounded chunks (not full files)
   for result in results:
       assert 'start_line' in result, "Missing start_line metadata"
       assert 'end_line' in result, "Missing end_line metadata"
       chunk_size = result['end_line'] - result['start_line'] + 1
       print(f"Chunk size: {chunk_size} lines")
       assert chunk_size <= 60, f"Chunk too large: {chunk_size} lines"
   ```

**Expected Result:**
- ✅ Retrieval returns relevant code chunks
- ✅ User-related endpoints found in main.py
- ✅ Chunks are bounded (not full files)
- ✅ Metadata includes line ranges

---

### Scenario B3: Bounded Code Modification with Validation

**Goal:** Generate and apply a bounded code edit with syntax and import validation.

**Steps:**

1. Set up coding agent with mocked model:
   ```python
   from ai_core.agents.coding import CodingAgent
   from ai_core.models.manager import ModelManager
   from ai_core.memory.vector_store import VectorStore
   from ai_core.tools import build_tool_registry
   from pathlib import Path
   import shutil
   import tempfile
   
   # Create temporary copy of fixture
   fixture_path = Path("tests/fixtures/fastapi_project")
   temp_dir = Path(tempfile.mkdtemp())
   temp_repo = temp_dir / "test_repo"
   shutil.copytree(fixture_path, temp_repo)
   
   # Mock model to return valid edit action
   class FakeModelManager(ModelManager):
       def run_model(self, model_name, prompt, task_type=None):
           return '''{
               "actions": [
                   {
                       "action": "create_file",
                       "file": "src/health.py",
                       "content": "def health_check():\\n    return {\\"status\\": \\"healthy\\"}"
                   }
               ]
           }'''
   
   coding_agent = CodingAgent(
       model_manager=FakeModelManager(),
       vector_store=VectorStore(),
       tool_registry=build_tool_registry()
   )
   ```

2. Execute bounded code modification:
   ```python
   result = coding_agent.execute_step(
       instruction="Add a health check function",
       cwd=str(temp_repo),
       step_args={}
   )
   
   print(f"Success: {result.success}")
   print(f"Changed files: {result.changed_files}")
   print(f"Validation: {result.validation}")
   ```

3. Verify bounded modification:
   ```python
   # Verify syntax validation passed
   assert result.validation['syntax_ok'], "Syntax validation failed"
   
   # Verify only declared file changed
   assert len(result.changed_files) == 1, f"Expected 1 file, got {len(result.changed_files)}"
   assert 'src/health.py' in result.changed_files[0], "Wrong file modified"
   
   # Verify file was created
   created_file = temp_repo / "src/health.py"
   assert created_file.exists(), "File not created"
   
   # Verify content
   content = created_file.read_text()
   assert "health_check" in content, "Function not in file"
   assert "healthy" in content, "Expected content missing"
   
   # Verify no other files modified
   original_files = set(f.name for f in fixture_path.rglob("*.py"))
   new_files = set(f.name for f in temp_repo.rglob("*.py"))
   unexpected = new_files - original_files - {"health.py"}
   assert not unexpected, f"Unexpected modifications: {unexpected}"
   ```

**Expected Result:**
- ✅ Coding agent executes successfully
- ✅ Syntax validation passes
- ✅ Only declared file (src/health.py) created
- ✅ File content matches specification
- ✅ No unintended file modifications

**Cleanup:**
```python
shutil.rmtree(temp_dir)
```

---

### Scenario B4: Permission Checks During Coding

**Goal:** Verify coding agent respects permission policies.

**Steps:**

1. Configure coding agent with permission manager:
   ```python
   from ai_core.agents.coding import CodingAgent
   from ai_core.core.permission_manager import PermissionManager
   from ai_core.tools import build_tool_registry
   from pathlib import Path
   import tempfile
   
   temp_repo = Path(tempfile.mkdtemp()) / "perm_test"
   temp_repo.mkdir(parents=True)
   (temp_repo / "test.py").write_text("# test")
   
   perm_manager = PermissionManager()
   coding_agent = CodingAgent(
       model_manager=FakeModelManager(),
       tool_registry=build_tool_registry(),
       permission_manager=perm_manager
   )
   ```

2. Test with "deny" policy:
   ```python
   # Temporarily set update_file to "deny"
   import json
   perm_file = Path("permissions.json")
   original_perms = json.loads(perm_file.read_text())
   
   modified_perms = original_perms.copy()
   modified_perms['tools']['filesystem']['update_file']['policy'] = 'deny'
   perm_file.write_text(json.dumps(modified_perms, indent=2))
   
   # Reload permission manager
   perm_manager = PermissionManager()
   coding_agent.permission_manager = perm_manager
   
   # Attempt edit (should fail)
   result = coding_agent.execute_step(
       instruction="Update test.py",
       cwd=str(temp_repo),
       step_args={}
   )
   
   assert not result.success, "Should have failed with deny policy"
   assert "denied" in str(result.error).lower(), "Error should mention 'denied'"
   
   # Restore original permissions
   perm_file.write_text(json.dumps(original_perms, indent=2))
   ```

**Expected Result:**
- ✅ Coding action blocked by "deny" policy
- ✅ Error message indicates permission denial
- ✅ No files modified when denied

**Cleanup:**
```python
shutil.rmtree(temp_repo.parent)
```

---

### Scenario B5: End-to-End Codebase Workflow

**Goal:** Complete workflow from indexing to validated bounded modification.

**Steps:**

1. Execute complete coding workflow:
   ```python
   from ai_core.agents.coding import CodingAgent
   from ai_core.memory.vector_store import VectorStore
   from ai_core.tools import build_tool_registry
   from pathlib import Path
   import shutil
   import tempfile
   
   # Setup
   fixture_path = Path("tests/fixtures/fastapi_project")
   temp_dir = Path(tempfile.mkdtemp())
   test_repo = temp_dir / "workflow_test"
   shutil.copytree(fixture_path, test_repo)
   
   vector_store = VectorStore()
   coding_agent = CodingAgent(
       model_manager=FakeModelManager(),
       vector_store=vector_store,
       tool_registry=build_tool_registry()
   )
   
   # 1. Validate repository
   validation = vector_store.validate_repository(test_repo)
   assert validation.is_valid
   
   # 2. Index repository
   indexed = vector_store.index_repository(test_repo)
   assert indexed > 0
   
   # 3. Search for relevant code
   results = vector_store.search(test_repo, "user endpoints", limit=3)
   assert len(results) > 0
   
   # 4. Execute coding step
   result = coding_agent.execute_step(
       instruction="Add error handling to user endpoints",
       cwd=str(test_repo),
       step_args={}
   )
   
   # 5. Verify results
   assert result.success
   assert len(result.retrieved_files) > 0
   assert result.validation['syntax_ok']
   assert len(result.diffs) > 0
   
   print("Complete workflow executed successfully")
   print(f"Retrieved: {result.retrieved_files}")
   print(f"Modified: {result.changed_files}")
   print(f"Diffs generated: {len(result.diffs)}")
   ```

**Expected Result:**
- ✅ Repository validated as Python/FastAPI
- ✅ Repository indexed with bounded chunks
- ✅ Relevant code retrieved via semantic search
- ✅ Code edits generated and validated
- ✅ Syntax and import validation passed
- ✅ Only intended files modified
- ✅ Diffs generated for review

**Cleanup:**
```python
shutil.rmtree(temp_dir)
```

---

## Workflow C: Package Management

### Objective
Prove that package management operations respect permissions, require approval, support rollback, and handle failures gracefully.

---

### Scenario C1: Package Query (No Approval Required)

**Goal:** Query package information without requiring approval.

**Steps:**

1. Query installed package:
   ```python
   from ai_core.tools import build_tool_registry, ToolExecutionContext
   from ai_core.core.permission_manager import PermissionManager
   from pathlib import Path
   
   registry = build_tool_registry()
   perm_manager = PermissionManager()
   context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
   
   # Check permission policy
   tool_def = registry.require("pacman_query")
   policy = perm_manager.check_permission(tool_def.name, tool_def.category)
   print(f"Permission policy for pacman_query: {policy}")
   assert policy == "allow", "pacman_query should be 'allow'"
   
   # Query a known package (python)
   result = registry.execute("pacman_query", {"package": "python"}, context)
   print(f"Query result: {result.output}")
   ```

2. Query non-existent package:
   ```python
   try:
       result = registry.execute("pacman_query", {
           "package": "this-package-does-not-exist-12345"
       }, context)
       print("Should have raised error")
   except Exception as e:
       print(f"Expected error: {e}")
       assert "not found" in str(e).lower() or "error" in str(e).lower()
   ```

**Expected Result:**
- ✅ Permission policy is "allow" for pacman_query
- ✅ Existing package query succeeds
- ✅ Non-existent package query fails with clear error

---

### Scenario C2: Package Installation Blocked by Default

**Goal:** Verify package installation requires elevated approval and is denied by default.

**Steps:**

1. Check default permission policy:
   ```python
   tool_def = registry.require("pacman_install")
   policy = perm_manager.check_permission(tool_def.name, tool_def.category)
   print(f"Permission policy for pacman_install: {policy}")
   
   # Verify it's "deny" by default
   assert policy == "deny", "pacman_install should be 'deny' by default"
   ```

2. Verify execution is blocked:
   ```python
   from ai_core.core.permission_manager import PermissionDenied
   
   try:
       # This should be blocked before even attempting execution
       # In real scenario, StepRunner would check permissions first
       policy_check = perm_manager.check_permission("pacman_install", "system")
       if policy_check == "deny":
           raise PermissionDenied("pacman_install is denied by policy")
       
       # Would not reach here
       result = registry.execute("pacman_install", {"package": "cowsay"}, context)
   except (PermissionDenied, Exception) as e:
       print(f"Blocked as expected: {e}")
       assert "deny" in str(e).lower() or "denied" in str(e).lower()
   ```

**Expected Result:**
- ✅ Default policy is "deny" for pacman_install
- ✅ Installation attempt blocked before execution
- ✅ Clear error message indicating denial

---

### Scenario C3: Package Installation with Approval (Manual Simulation)

**Goal:** Simulate approved package installation and verify rollback snapshot.

**Note:** This test requires manual approval simulation or temporary policy override for testing.

**Steps:**

1. Temporarily override policy for testing:
   ```python
   import json
   from pathlib import Path
   
   # Backup original permissions
   perm_file = Path("permissions.json")
   original_perms = json.loads(perm_file.read_text())
   
   # Temporarily set to "allow" for test
   test_perms = original_perms.copy()
   test_perms['tools']['system']['pacman_install']['policy'] = 'allow'
   perm_file.write_text(json.dumps(test_perms, indent=2))
   
   # Reload permission manager
   perm_manager = PermissionManager()
   ```

2. Create rollback snapshot before installation:
   ```python
   from ai_core.core.rollback import RollbackManager
   from ai_core.core.types import PlanStep
   from ai_core.memory.store import TaskHistoryStore
   
   history_store = TaskHistoryStore()
   rollback_mgr = RollbackManager(history_store)
   
   # Create task for tracking
   task_id = "test-pkg-install-001"
   step = PlanStep(
       description="Install test package",
       role="executor",
       tool_name="pacman_install",
       args={"package": "cowsay"}
   )
   
   # Capture snapshot
   snapshot = rollback_mgr.maybe_create_snapshot(task_id, 0, step, str(Path.cwd()))
   print(f"Snapshot created: {snapshot}")
   assert snapshot is not None, "Snapshot should be created for system tools"
   ```

3. Execute installation (skip if not on Arch Linux):
   ```python
   import platform
   
   if platform.system() == "Linux" and Path("/etc/arch-release").exists():
       # Only run on actual Arch Linux
       result = registry.execute("pacman_install", {"package": "cowsay"}, context)
       print(f"Install result: {result.output}")
       
       # Verify installation
       verify = registry.execute("pacman_query", {"package": "cowsay"}, context)
       print(f"Package installed: {'cowsay' in verify.output}")
   else:
       print("Skipping actual installation (not on Arch Linux)")
   ```

4. Restore original permissions:
   ```python
   perm_file.write_text(json.dumps(original_perms, indent=2))
   ```

**Expected Result:**
- ✅ Rollback snapshot created before installation
- ✅ Snapshot contains package name and tool name
- ✅ Installation executes successfully (on Arch Linux)
- ✅ Package query confirms installation

---

### Scenario C4: Package Rollback

**Goal:** Roll back a package installation to previous state.

**Prerequisites:** Scenario C3 completed with cowsay installed

**Steps:**

1. Verify package is installed:
   ```python
   if platform.system() == "Linux" and Path("/etc/arch-release").exists():
       result = registry.execute("pacman_query", {"package": "cowsay"}, context)
       print(f"Package currently installed: {'cowsay' in result.output}")
   ```

2. Execute rollback:
   ```python
   from ai_core.core.rollback import RollbackManager
   from ai_core.memory.store import TaskHistoryStore
   
   history_store = TaskHistoryStore()
   rollback_mgr = RollbackManager(history_store)
   
   # Rollback the installation
   task_id = "test-pkg-install-001"
   rollback_result = rollback_mgr.rollback(task_id, 0)
   
   print(f"Rollback result: {rollback_result.message}")
   assert rollback_result.success, "Rollback failed"
   assert rollback_result.reverted_snapshots > 0, "No snapshots reverted"
   ```

3. Verify package is removed:
   ```python
   if platform.system() == "Linux" and Path("/etc/arch-release").exists():
       try:
           result = registry.execute("pacman_query", {"package": "cowsay"}, context)
           print("Package still installed - rollback may have failed")
       except Exception as e:
           print(f"Package removed successfully: {e}")
   ```

**Expected Result:**
- ✅ Rollback executes successfully
- ✅ Package removed after rollback
- ✅ System restored to pre-installation state

---

### Scenario C5: Package Installation Failure Handling

**Goal:** Verify graceful failure handling for invalid package installations.

**Steps:**

1. Attempt to install non-existent package:
   ```python
   # Temporarily allow for test
   test_perms['tools']['system']['pacman_install']['policy'] = 'allow'
   perm_file.write_text(json.dumps(test_perms, indent=2))
   perm_manager = PermissionManager()
   
   try:
       result = registry.execute("pacman_install", {
           "package": "this-does-not-exist-12345-xyz"
       }, context)
       print("Should have raised error")
   except Exception as e:
       print(f"Failed as expected: {e}")
       assert "error" in str(e).lower() or "not found" in str(e).lower()
   finally:
       # Restore permissions
       perm_file.write_text(json.dumps(original_perms, indent=2))
   ```

2. Verify error message is user-friendly:
   ```python
   # Error should not contain raw stack traces or system internals
   error_msg = str(e)
   assert "Traceback" not in error_msg, "Stack trace leaked to user"
   print(f"User-friendly error: {error_msg}")
   ```

**Expected Result:**
- ✅ Installation fails with clear error
- ✅ Error message is user-friendly
- ✅ No stack traces or system internals exposed
- ✅ System remains in consistent state

---

## Acceptance Criteria Summary

### Workflow A: GitHub Integration
✅ Local project creation works  
✅ Git initialization with main branch  
✅ Commit requires approval (policy="prompt")  
✅ GitHub repository creation requires approval  
✅ Push requires approval  
✅ Token redacted in all outputs and logs  
✅ Remote repository matches local state  

### Workflow B: Codebase Modification
✅ Repository validation enforces V1 criteria  
✅ Indexing creates bounded chunks with metadata  
✅ Semantic search retrieves relevant code  
✅ Coding agent generates valid Python edits  
✅ Syntax and import validation works  
✅ Permission checks enforced during coding  
✅ Only declared files modified  
✅ Diffs generated for review  

### Workflow C: Package Management
✅ Package query allowed without approval  
✅ Package install/remove denied by default  
✅ Rollback snapshots created for system operations  
✅ Rollback restores previous state (inverse operation)  
✅ Failure handling is graceful  
✅ Error messages are user-friendly  

---

## Testing Approach

### Manual Verification (V1)

For V1 release, Phase 4 acceptance is **manual execution** of scenarios:

1. Set up test environment (Arch VM or WSL)
2. Execute scenarios A1-A5, B1-B5, C1-C5
3. Document results in `docs/phase4_verification_results.md`
4. Record pass/fail for each scenario
5. Capture logs and screenshots as evidence
6. Clean up test artifacts (GitHub repos, temp files)

### Automated Tests (Post-V1)

Create `tests/integration/test_v1_workflows.py`:

```python
@pytest.mark.integration
class TestGitHubWorkflow:
    def test_local_project_creation(self): ...
    def test_commit_with_approval(self): ...
    def test_create_github_repo(self): ...
    def test_push_with_token_redaction(self): ...
    def test_end_to_end_github_workflow(self): ...

@pytest.mark.integration
class TestCodebaseModificationWorkflow:
    def test_repository_indexing(self): ...
    def test_semantic_retrieval(self): ...
    def test_bounded_modification(self): ...
    def test_permission_checks(self): ...
    def test_end_to_end_coding_workflow(self): ...

@pytest.mark.integration
class TestPackageManagementWorkflow:
    def test_package_query(self): ...
    def test_installation_blocked_by_default(self): ...
    def test_installation_with_rollback(self): ...
    def test_rollback_restore(self): ...
    def test_failure_handling(self): ...
```

---

## Cleanup Procedures

### GitHub Repositories
```bash
# List test repositories
gh repo list --limit 100 | grep "ai-os-test\|ai-os-e2e"

# Delete test repositories
for repo in $(gh repo list --limit 100 --json name -q '.[].name' | grep "ai-os-test\|ai-os-e2e"); do
    gh repo delete $(gh api user -q .login)/$repo --yes
    echo "Deleted: $repo"
done
```

### Test Workspaces
```bash
# Remove test directories
rm -rf /tmp/ai-os-*test*
rm -rf /tmp/verify-repo
```

### Rollback Snapshots
```python
from ai_core.memory.store import TaskHistoryStore

history_store = TaskHistoryStore()
# Snapshots auto-expire or can be manually cleaned
# No action needed for V1
```

---

## Known Limitations (V1 Scope)

1. **No Interactive Approval UI:** Approval policies checked but interactive UI not implemented (manual override for testing)
2. **Package Management Linux-Only:** pacman operations only work on Arch Linux
3. **GitHub Token Required:** Manual token configuration via environment variable
4. **No Multi-Language Support:** Codebase workflow limited to Python/FastAPI
5. **No Automated Cleanup:** Test artifacts require manual cleanup

Post-V1 enhancements will address these limitations.

---

## Troubleshooting

### GitHub Token Issues
**Symptom:** "GitHub token not configured"
**Solution:** `export AI_OS_GITHUB_TOKEN="ghp_your_token"`

### Permission Denied Errors
**Symptom:** Operations blocked unexpectedly
**Solution:** Check `permissions.json` for correct policies; may need temporary override for testing

### Arch Linux Package Issues
**Symptom:** pacman commands fail
**Solution:** Only run package tests on actual Arch Linux system; skip on other platforms

### Repository Validation Fails
**Symptom:** "Repository is not a Python project"
**Solution:** Ensure repository has `.py` files and valid structure

---

## Conclusion

Phase 4 acceptance tests prove the three core V1 workflows function correctly with proper approvals, permissions, validation, and error handling. Manual verification in a Linux environment demonstrates production-readiness for V1 release.

Next: Execute manual verification and document results before proceeding to Phase 5 (ISO packaging).
