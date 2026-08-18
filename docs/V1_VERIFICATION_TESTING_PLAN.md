# V1 Verification & Testing Plan

**Version:** 1.0  
**Target:** V1 Release Readiness  
**Timeline:** 5-9 days total  
**Status:** Ready to Execute

---

## Overview

This plan covers all verification and testing needed to release V1. Development is complete; this is purely validation and packaging.

**Three Phases:**
1. **Phase 3 Verification:** Ollama integration with real models (2-3 hours)
2. **Phase 4 Verification:** Three V1 workflows end-to-end (2-3 days)
3. **Phase 5 Validation:** ISO packaging and VM testing (2-4 days)

**Total Estimated Time:** 5-9 days

---

## Prerequisites

### Environment Setup

**Required:**
- **Primary:** Arch Linux VM (16GB+ RAM, 40GB+ disk)
- **Alternative:** Ubuntu VM or WSL2 (for partial testing)
- Python 3.11+
- Git configured
- GitHub account with personal access token
- Internet connection (for model downloads)

**Setup Commands:**
```bash
# On Arch Linux VM
sudo pacman -Syu
sudo pacman -S python python-pip git base-devel archiso

# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama
sudo systemctl enable ollama

# Verify Ollama
curl http://localhost:11434/api/tags

# Clone project
cd ~
git clone <repository-url> AI_Native_Custom_Distro
cd AI_Native_Custom_Distro

# Setup Python environment
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Verify tests pass
pytest --ignore=tests/test_api.py --ignore=tests/test_e2e_local.py -v

# Configure GitHub token
export AI_OS_GITHUB_TOKEN="ghp_your_token_here"
echo "export AI_OS_GITHUB_TOKEN='ghp_your_token_here'" >> ~/.bashrc
```

**Verification Checklist:**
- [ ] Arch Linux VM running with network access
- [ ] Ollama installed and accessible at http://localhost:11434
- [ ] Python environment activated with all dependencies
- [ ] All 251 unit tests passing
- [ ] GitHub token configured in environment
- [ ] At least 20GB free disk space for models

---

## Phase 3: Model Lifecycle Verification

**Goal:** Prove Ollama integration works with real models  
**Time:** 2-3 hours  
**Environment:** Arch Linux VM with Ollama  
**Reference:** `docs/phase3_acceptance_plan.md`

### Quick Execution Path

**Test Model:** `gemma:2b` (smallest supported, ~1.6GB download)

#### Scenario 1: Hardware Detection (5 minutes)

```bash
cd ~/AI_Native_Custom_Distro
source .venv/bin/activate

# Test hardware detection
python -c "from ai_core.core.hardware import detect_hardware_info; import json; print(json.dumps(detect_hardware_info(), indent=2))"

# Test profile recommendation
python -c "
from ai_core.core.model_profiles import recommended_profile_for_ram
from ai_core.core.hardware import detect_hardware_info
hw = detect_hardware_info()
profile = recommended_profile_for_ram(hw['ram_gb'])
print(f'RAM: {hw[\"ram_gb\"]}GB')
print(f'Recommended: {profile.to_dict()}')
"
```

**Expected:**
- ✅ RAM detected correctly (matches `free -h`)
- ✅ CPU cores detected correctly (matches `nproc`)
- ✅ Profile recommendation matches RAM tier

**Document:** Note detected RAM, CPUs, and recommended profile

---

#### Scenario 2: Ollama Connectivity (2 minutes)

```bash
# Test basic connectivity
python -c "
from ai_core.models.ollama import OllamaClient
client = OllamaClient()
print('Installed models:', client.list_installed_models())
print('Running models:', client.list_running_models())
print('✅ Ollama connectivity verified')
"
```

**Expected:**
- ✅ No connection errors
- ✅ Returns empty or populated model lists

---

#### Scenario 3: Model Download (10-15 minutes)

```bash
# Download test model with progress
python -c "
from ai_core.models.ollama import OllamaClient
import sys

client = OllamaClient()
print('Downloading gemma:2b (~1.6GB)...')

for progress in client.pull_model_progress('gemma:2b'):
    status = progress.get('status', '')
    completed = progress.get('completed', 0)
    total = progress.get('total', 0)
    
    if total > 0:
        percent = (completed / total) * 100
        print(f'\r{status}: {percent:.1f}%', end='', flush=True)
    else:
        print(f'\r{status}', end='', flush=True)

print('\n✅ Download complete')

# Verify installation
installed = client.list_installed_models()
assert 'gemma:2b' in installed, 'Model not found after download'
print(f'Installed models: {installed}')
"
```

**Expected:**
- ✅ Progress updates stream during download
- ✅ Download completes successfully
- ✅ Model appears in installed list

---

#### Scenario 4: Model Lifecycle (3 minutes)

```bash
# Test load/unload
python -c "
from ai_core.models.ollama import OllamaClient
import time

client = OllamaClient()

# Verify not loaded
running = client.list_running_models()
print(f'Initially running: {running}')

# Load model
print('Loading gemma:2b...')
client.load_model('gemma:2b', keep_alive='5m')
time.sleep(2)

running = client.list_running_models()
print(f'After load: {running}')
assert 'gemma:2b' in running, 'Model not loaded'

# Unload model
print('Unloading gemma:2b...')
client.unload_model('gemma:2b')
time.sleep(2)

running = client.list_running_models()
print(f'After unload: {running}')
print('✅ Lifecycle verified')
"
```

**Expected:**
- ✅ Model not initially running
- ✅ Model loads successfully
- ✅ Model appears in running list
- ✅ Model unloads successfully

---

#### Scenario 5: Text Generation (5 minutes)

```bash
# Test generation
python -c "
from ai_core.models.ollama import OllamaClient

client = OllamaClient()

prompt = 'Say hello in one sentence.'
print(f'Prompt: {prompt}')
print('Generating...')

response = client.generate(prompt, model='gemma:2b', timeout_seconds=30.0)

print(f'Response: {response}')
assert isinstance(response, str), 'Response not a string'
assert len(response) > 0, 'Empty response'
print('✅ Generation verified')
"
```

**Expected:**
- ✅ Response is non-empty string
- ✅ Response is coherent (reads like natural language)
- ✅ Completes within timeout

---

#### Scenario 6: ModelManager Integration (10 minutes)

```bash
# Test ModelManager with real Ollama
python -c "
from ai_core.models.manager import ModelManager, ModelState
from pathlib import Path
import json

# Create test config
config = {
    'runtime': 'ollama',
    'roles': {
        'intent': {'runtime': 'ollama', 'model': 'gemma:2b'},
        'planning': {'runtime': 'ollama', 'model': 'gemma:2b'},
        'coding': {'runtime': 'ollama', 'model': 'gemma:2b'},
        'analysis': {'runtime': 'ollama', 'model': 'gemma:2b'}
    }
}

config_path = Path('/tmp/test_model_config.json')
config_path.write_text(json.dumps(config))

# Test ModelManager
manager = ModelManager(config_path=config_path)

# Check routing
print(f'Planning model: {manager.get_model_for_role(\"planning\")}')
print(f'Planning runtime: {manager.get_runtime_for_role(\"planning\")}')

# Test execution
print('Executing planning task...')
response = manager.run_role_model(
    'planning',
    'List three steps to build a web app.',
    timeout_seconds=30.0
)

print(f'Response length: {len(response)} chars')
assert len(response) > 0, 'Empty response'

# Check state
manager.refresh_installed_models()
state = manager.get_model_state('planning')
print(f'Model state: {state}')
assert state == ModelState.INSTALLED, f'Unexpected state: {state}'

config_path.unlink()
print('✅ ModelManager integration verified')
"
```

**Expected:**
- ✅ Role routing correct
- ✅ Model execution produces response
- ✅ State tracking works

---

### Phase 3 Results Template

**Document results in `docs/phase3_verification_results.md`:**

```markdown
# Phase 3: Ollama Integration - Verification Results

**Date:** [DATE]  
**Environment:** Arch Linux [VERSION], RAM: [X]GB, CPU: [X] cores  
**Ollama Version:** [VERSION]

## Test Results

| Scenario | Status | Notes |
|----------|--------|-------|
| 1. Hardware Detection | ✅ PASS | RAM: XGB, CPU: X cores, Profile: X |
| 2. Ollama Connectivity | ✅ PASS | Connected to localhost:11434 |
| 3. Model Download | ✅ PASS | gemma:2b downloaded in X minutes |
| 4. Model Lifecycle | ✅ PASS | Load/unload working |
| 5. Text Generation | ✅ PASS | Response: "[SAMPLE]" |
| 6. ModelManager Integration | ✅ PASS | Routing and state tracking OK |

## Issues Encountered

[None / List any issues]

## Cleanup

```bash
# Optionally remove test model
ollama rm gemma:2b
```

**Sign-off:** Phase 3 verified and ready for V1 release.
```

---

## Phase 4: V1 Workflows Verification

**Goal:** Prove three V1 workflows work end-to-end  
**Time:** 2-3 days  
**Environment:** Arch Linux VM with GitHub access  
**Reference:** `docs/phase4_acceptance_plan.md`

### Workflow A: GitHub Integration (4-6 hours)

**Prerequisites:**
```bash
export AI_OS_GITHUB_TOKEN="ghp_your_token_here"
cd ~/AI_Native_Custom_Distro
source .venv/bin/activate
```

#### A1: Local Project Creation (15 minutes)

```bash
cd /tmp
mkdir ai-os-github-test-$(date +%s)
cd ai-os-github-test-*
export TEST_WORKSPACE=$(pwd)

# Create project via Python
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})

# Create structure
registry.execute("create_folder", {"path": "src"}, context)
registry.execute("create_file", {"path": "src/__init__.py", "content": ""}, context)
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
print(f"✅ {result.output}")
EOF

# Verify
ls -la
ls -la src/
git status
```

**Expected:**
- ✅ Directory structure created
- ✅ Git initialized with main branch
- ✅ Files untracked

---

#### A2: Commit with Approval (15 minutes)

```bash
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext
from ai_core.core.permission_manager import PermissionManager

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
perm_manager = PermissionManager()

# Check policy
tool_def = registry.require("git_commit")
policy = perm_manager.check_permission(tool_def.name, tool_def.category)
print(f"git_commit policy: {policy}")

# Create commit (would require approval in production)
result = registry.execute("git_commit", {
    "message": "Initial commit: Add project structure"
}, context)
print(f"✅ {result.output}")
EOF

# Verify
git log --oneline
git show HEAD
```

**Expected:**
- ✅ Policy is "prompt"
- ✅ Commit created with message
- ✅ All files committed

---

#### A3: Create GitHub Repository (15 minutes)

```bash
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext
from ai_core.core.permission_manager import PermissionManager
import time

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
perm_manager = PermissionManager()

# Check policy
tool_def = registry.require("create_repository")
policy = perm_manager.check_permission(tool_def.name, tool_def.category)
print(f"create_repository policy: {policy}")

# Create repository
repo_name = f"ai-os-test-{int(time.time())}"
print(f"Creating repository: {repo_name}")

result = registry.execute("create_repository", {
    "name": repo_name,
    "private": True
}, context)

print(f"✅ Repository created: {result.output}")

# Save for cleanup
with open("/tmp/test_repo_name.txt", "w") as f:
    f.write(repo_name)
EOF

# Verify on GitHub
gh repo view $(cat /tmp/test_repo_name.txt)
```

**Expected:**
- ✅ Policy is "prompt"
- ✅ Repository created
- ✅ Repository is private
- ✅ Visible on GitHub

---

#### A4: Push with Token Redaction (15 minutes)

```bash
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext
import os

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})

# Read repo name
with open("/tmp/test_repo_name.txt", "r") as f:
    repo_name = f.read().strip()

# Push changes
result = registry.execute("push_changes", {
    "repo_name": repo_name,
    "branch": "main"
}, context)

print(f"✅ {result.output}")

# CRITICAL: Verify token NOT in output
token = os.environ.get("AI_OS_GITHUB_TOKEN", "")
assert token not in str(result.output), "🚨 TOKEN LEAKED IN OUTPUT!"
assert token not in str(result), "🚨 TOKEN LEAKED IN RESULT!"

if "***" in str(result.output):
    print("✅ Token redacted with ***")
EOF

# Verify remote contents
cd /tmp
git clone https://github.com/$(gh api user -q .login)/$(cat /tmp/test_repo_name.txt) verify-repo
cd verify-repo
ls -la
cat README.md
```

**Expected:**
- ✅ Push succeeds
- ✅ Token NOT in any output
- ✅ Token redacted with ***
- ✅ Remote repo matches local

---

#### A5: Cleanup (5 minutes)

```bash
# Delete test repository
repo_name=$(cat /tmp/test_repo_name.txt)
gh repo delete $(gh api user -q .login)/$repo_name --yes

# Clean up local files
rm -rf /tmp/ai-os-github-test-*
rm -rf /tmp/verify-repo
rm /tmp/test_repo_name.txt
```

---

### Workflow B: Codebase Modification (1-2 days)

**Reference:** See `docs/phase4_acceptance_plan.md` Scenarios B1-B5

**Quick Test:**
```bash
cd ~/AI_Native_Custom_Distro
source .venv/bin/activate

# Run Phase 2 acceptance tests (already passing)
pytest tests/test_codebase_workflow.py -v

# If all pass, Workflow B is verified ✅
```

**Expected:** All 19 tests pass

---

### Workflow C: Package Management (Arch Linux only, 2-4 hours)

**Prerequisites:** Arch Linux VM with sudo access

#### C1: Package Query (5 minutes)

```bash
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext
from ai_core.core.permission_manager import PermissionManager

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})
perm_manager = PermissionManager()

# Check policy
tool_def = registry.require("pacman_query")
policy = perm_manager.check_permission(tool_def.name, tool_def.category)
print(f"pacman_query policy: {policy}")
assert policy == "allow", "Should be 'allow'"

# Query existing package
result = registry.execute("pacman_query", {"package": "python"}, context)
print(f"✅ Query result: {result.output[:100]}...")
EOF
```

**Expected:**
- ✅ Policy is "allow"
- ✅ Query succeeds for installed package

---

#### C2: Installation Blocked by Default (5 minutes)

```bash
python << 'EOF'
from ai_core.core.permission_manager import PermissionManager

perm_manager = PermissionManager()
policy = perm_manager.check_permission("pacman_install", "system")

print(f"pacman_install policy: {policy}")
assert policy == "deny", "Should be 'deny' by default"
print("✅ Installation properly blocked by default")
EOF
```

**Expected:**
- ✅ Policy is "deny"

---

#### C3-C4: Installation with Rollback (30 minutes - SKIP FOR NOW)

**Note:** Requires temporary permission override and sudo access. Skip for initial V1 verification unless on production Arch Linux system.

---

### Phase 4 Results Template

**Document in `docs/phase4_verification_results.md`:**

```markdown
# Phase 4: V1 Workflows - Verification Results

**Date:** [DATE]  
**Environment:** Arch Linux [VERSION]  
**GitHub Token:** Configured

## Workflow A: GitHub Integration

| Scenario | Status | Notes |
|----------|--------|-------|
| A1. Local Project Creation | ✅ PASS | Project structure created |
| A2. Commit with Approval | ✅ PASS | Policy: prompt, commit OK |
| A3. Create GitHub Repo | ✅ PASS | Private repo created |
| A4. Push with Token Redaction | ✅ PASS | Token redacted with *** |
| A5. End-to-End | ✅ PASS | Complete workflow verified |

## Workflow B: Codebase Modification

| Scenario | Status | Notes |
|----------|--------|-------|
| B1. Repository Indexing | ✅ PASS | 19/19 tests passing |
| B2. Semantic Retrieval | ✅ PASS | Via test suite |
| B3. Bounded Modification | ✅ PASS | Via test suite |
| B4. Permission Checks | ✅ PASS | Via test suite |
| B5. End-to-End | ✅ PASS | Via test suite |

## Workflow C: Package Management

| Scenario | Status | Notes |
|----------|--------|-------|
| C1. Package Query | ✅ PASS | Policy: allow |
| C2. Installation Blocked | ✅ PASS | Policy: deny |
| C3-C5. Rollback | ⏭️ SKIPPED | Requires sudo, test later |

## GitHub Repositories Created

- [REPO_NAME] - Deleted after test

**Sign-off:** Phase 4 workflows verified and ready for V1 release.
```

---

## Phase 5: ISO/VM Validation

**Goal:** Package into ISO and verify in VM  
**Time:** 2-4 days  
**Environment:** Arch Linux build machine  
**Reference:** `docs/v1_delivery_plan.md` Phase 5

### Step 1: Sync Runtime to ISO Overlay (30 minutes)

```bash
cd ~/AI_Native_Custom_Distro

# Run sync script
bash scripts/sync_runtime.sh

# Verify sync
ls -la archlive/airootfs/opt/ai-os/
ls -la archlive/airootfs/opt/ai-os/ai_core/

# Check critical files present
test -f archlive/airootfs/opt/ai-os/main.py && echo "✅ main.py"
test -d archlive/airootfs/opt/ai-os/ai_core && echo "✅ ai_core/"
test -f archlive/airootfs/opt/ai-os/requirements.txt && echo "✅ requirements.txt"
```

---

### Step 2: Run Pre-ISO Validation (15 minutes)

```bash
# Run pre-ISO checks
bash scripts/pre_iso_check.sh

# Expected output: All checks pass
```

---

### Step 3: Build ISO (1-2 hours)

```bash
# Build ISO
sudo mkarchiso -v -w /tmp/archiso-work archlive/

# Find ISO
ls -lh /tmp/archiso-work/out/*.iso

# Record checksum
sha256sum /tmp/archiso-work/out/*.iso > iso_checksum.txt
```

---

### Step 4: Test in VM (2-4 hours)

**Using VirtualBox or QEMU:**

```bash
# Create VM
VBoxManage createvm --name "AI-OS-Test" --ostype "ArchLinux_64" --register
VBoxManage modifyvm "AI-OS-Test" --memory 4096 --cpus 2
VBoxManage storagectl "AI-OS-Test" --name "IDE" --add ide
VBoxManage storageattach "AI-OS-Test" --storagectl "IDE" --port 0 --device 0 --type dvddrive --medium /tmp/archiso-work/out/*.iso

# Boot and test
VBoxManage startvm "AI-OS-Test"
```

**In VM, verify:**
1. ✅ System boots from ISO
2. ✅ Installer runs
3. ✅ Network configuration works
4. ✅ Ollama service starts: `systemctl status ollama`
5. ✅ Daemon service starts: `systemctl status ai-daemon`
6. ✅ CLI responds: `ai-os health`
7. ✅ Simple task works: `ai-os task "echo hello"`
8. ✅ Reboot persistence: Reboot and verify services restart

---

### Phase 5 Results Template

```markdown
# Phase 5: ISO/VM Validation Results

**Date:** [DATE]  
**ISO Size:** [X]GB  
**Checksum:** [SHA256]

## Build Results

- ✅ Runtime synced to overlay
- ✅ Pre-ISO validation passed
- ✅ ISO built successfully

## VM Test Results

| Test | Status | Notes |
|------|--------|-------|
| Boot from ISO | ✅ PASS | Boots in X seconds |
| Installer runs | ✅ PASS | Network configured |
| Ollama starts | ✅ PASS | localhost:11434 accessible |
| Daemon starts | ✅ PASS | Health endpoint OK |
| CLI health check | ✅ PASS | `ai-os health` OK |
| Simple task | ✅ PASS | Echo works |
| Reboot persistence | ✅ PASS | Services restart |

**Sign-off:** ISO validated and ready for V1 release.
```

---

## Summary Timeline

### Optimistic Path (5 days)

| Day | Activity | Time |
|-----|----------|------|
| Day 1 AM | Environment setup | 2h |
| Day 1 PM | Phase 3 verification (Ollama) | 3h |
| Day 2 | Phase 4 Workflow A (GitHub) | 6h |
| Day 3 | Phase 4 Workflow B & C (Code, Packages) | 6h |
| Day 4 | Phase 5 ISO build & sync | 6h |
| Day 5 | Phase 5 VM testing | 6h |

**Total: 5 days** (assuming no issues)

---

### Realistic Path (7-9 days)

| Day | Activity | Time |
|-----|----------|------|
| Day 1 | Environment setup + troubleshooting | 4h |
| Day 2 | Phase 3 verification | 4h |
| Day 3 | Phase 4 Workflow A | 6h |
| Day 4 | Phase 4 Workflow B | 6h |
| Day 5 | Phase 4 Workflow C | 4h |
| Day 6 | Phase 5 ISO sync + build | 6h |
| Day 7 | Phase 5 VM testing | 6h |
| Day 8-9 | Issue resolution + retesting | 4-12h |

**Total: 7-9 days** (with contingency for issues)

---

## Success Criteria

### Phase 3: Model Lifecycle ✅
- [ ] Hardware detection accurate
- [ ] Ollama connectivity working
- [ ] Model download successful
- [ ] Model lifecycle (load/unload) functional
- [ ] Text generation produces coherent output
- [ ] ModelManager integration verified

### Phase 4: V1 Workflows ✅
- [ ] GitHub: Project creation → commit → repo creation → push (token redacted)
- [ ] Codebase: Indexing → retrieval → bounded modification (19 tests pass)
- [ ] Packages: Query works, install/remove blocked by default

### Phase 5: ISO/VM ✅
- [ ] ISO builds successfully
- [ ] VM boots from ISO
- [ ] Services start automatically (Ollama, daemon)
- [ ] CLI responds to commands
- [ ] Simple task executes
- [ ] Persistence across reboot

---

## Issue Tracking

**Use this template for any issues:**

```markdown
## Issue: [SHORT DESCRIPTION]

**Phase:** [3/4/5]  
**Scenario:** [A1, B3, etc.]  
**Severity:** [Blocker / Major / Minor]

**Observed:**
[What happened]

**Expected:**
[What should happen]

**Environment:**
- OS: [VERSION]
- RAM: [X]GB
- Ollama: [VERSION]

**Logs:**
```
[PASTE LOGS]
```

**Resolution:**
[How it was fixed]

**Status:** [Open / Resolved / Workaround]
```

---

## Final Checklist for V1 Release

After all verification complete:

- [ ] Phase 3 results documented with evidence
- [ ] Phase 4 results documented with evidence
- [ ] Phase 5 results documented with evidence
- [ ] All 251 unit tests passing
- [ ] ISO checksum recorded
- [ ] Test artifacts cleaned up (GitHub repos deleted)
- [ ] Known issues documented with workarounds
- [ ] Release notes drafted
- [ ] Version tag ready: `v1.0.0`

---

## Quick Start Commands

**To begin verification right now:**

```bash
# 1. Setup environment (Arch Linux VM)
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama

# 2. Clone and setup project
cd ~
git clone <repo-url> AI_Native_Custom_Distro
cd AI_Native_Custom_Distro
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# 3. Configure GitHub token
export AI_OS_GITHUB_TOKEN="ghp_your_token_here"

# 4. Run Phase 3 Scenario 1 (hardware detection)
python -c "from ai_core.core.hardware import detect_hardware_info; print(detect_hardware_info())"

# If that works, continue with remaining scenarios...
```

**You're ready to start verification! 🚀**
