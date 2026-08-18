# ISO Build & VM Testing Guide

**Goal:** Build Arch ISO and test in VM to verify V1 functionality  
**Environment:** Arch Linux build machine + VM  
**Time:** 3-6 hours

---

## Prerequisites

### Build Machine Requirements

**System:**
- Arch Linux (physical or VM)
- 8GB+ RAM
- 40GB+ free disk space
- Internet connection
- Sudo access

**Software:**
```bash
# Update system
sudo pacman -Syu

# Install required packages
sudo pacman -S archiso git python python-pip base-devel

# Verify archiso
archiso -h
```

---

## Step 1: Sync Runtime to ISO Overlay (30 minutes)

### Check Sync Script Exists

```bash
cd ~/AI_Native_Custom_Distro  # Or your project path
ls -la scripts/sync_runtime.sh
```

### If Sync Script Doesn't Exist, Create It

```bash
cat > scripts/sync_runtime.sh << 'EOF'
#!/usr/bin/env bash
# Sync runtime to ISO overlay

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ISO_OVERLAY="$PROJECT_ROOT/archlive/airootfs/opt/ai-os"

echo "Syncing runtime from $PROJECT_ROOT to $ISO_OVERLAY"

# Create target directory
mkdir -p "$ISO_OVERLAY"

# Sync Python runtime
rsync -av --delete \
    --exclude='.git' \
    --exclude='.venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='.pytest_cache' \
    --exclude='tests/' \
    --exclude='docs/' \
    --exclude='scripts/' \
    --exclude='website/' \
    --exclude='tools/' \
    --exclude='plugins/' \
    --exclude='archlive/' \
    --exclude='.idea' \
    --exclude='node_modules' \
    "$PROJECT_ROOT/" "$ISO_OVERLAY/"

echo "✅ Sync complete"
echo "Files in overlay:"
ls -la "$ISO_OVERLAY"
EOF

chmod +x scripts/sync_runtime.sh
```

### Run Sync

```bash
bash scripts/sync_runtime.sh

# Verify critical files copied
ls -la archlive/airootfs/opt/ai-os/
ls -la archlive/airootfs/opt/ai-os/ai_core/

# Check these files exist:
test -f archlive/airootfs/opt/ai-os/main.py && echo "✅ main.py"
test -f archlive/airootfs/opt/ai-os/ai-daemon && echo "✅ ai-daemon"
test -f archlive/airootfs/opt/ai-os/ai-os && echo "✅ ai-os"
test -d archlive/airootfs/opt/ai-os/ai_core && echo "✅ ai_core/"
test -f archlive/airootfs/opt/ai-os/requirements.txt && echo "✅ requirements.txt"
test -f archlive/airootfs/opt/ai-os/config.yaml && echo "✅ config.yaml"
test -f archlive/airootfs/opt/ai-os/permissions.json && echo "✅ permissions.json"
```

**Expected:** All files present in `archlive/airootfs/opt/ai-os/`

---

## Step 2: Verify Arch ISO Profile (15 minutes)

### Check Profile Structure

```bash
cd archlive/

# Verify profile structure
ls -la

# Should see:
# - profiledef.sh
# - packages.x86_64
# - airootfs/
# - efiboot/
# - grub/
# - syslinux/

# Check package list
cat packages.x86_64

# Verify Ollama and AI-OS deps are in package list
grep -E "ollama|python|git" packages.x86_64
```

### Check System Services Setup

```bash
# Check if systemd service files exist
ls -la airootfs/etc/systemd/system/

# Should have:
# - ollama.service or link
# - ai-daemon.service (if configured)
```

### If Services Don't Exist, Create Them

**Create AI Daemon Service:**

```bash
mkdir -p archlive/airootfs/etc/systemd/system/

cat > archlive/airootfs/etc/systemd/system/ai-daemon.service << 'EOF'
[Unit]
Description=AI-OS Daemon
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/ai-os
ExecStart=/usr/bin/python /opt/ai-os/ai-daemon
Restart=on-failure
RestartSec=10s
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

# Enable service to start on boot
mkdir -p archlive/airootfs/etc/systemd/system/multi-user.target.wants/
ln -sf /etc/systemd/system/ai-daemon.service \
    archlive/airootfs/etc/systemd/system/multi-user.target.wants/ai-daemon.service
```

**Ensure Ollama Service:**

```bash
# Ollama should auto-install its service, but verify package is in list
grep "ollama" archlive/packages.x86_64 || echo "ollama" >> archlive/packages.x86_64
```

---

## Step 3: Build ISO (1-2 hours)

### Clean Previous Builds

```bash
# Remove old work directory
sudo rm -rf /tmp/archiso-work

# Clear old ISOs (optional)
# sudo rm -rf /tmp/archiso-work/out/*.iso
```

### Run Build

```bash
cd ~/AI_Native_Custom_Distro

# Build ISO with verbose output
sudo mkarchiso -v -w /tmp/archiso-work archlive/

# This will take 30-90 minutes depending on system
# Watch for errors in output
```

**Common Issues:**

1. **Package not found:** Edit `archlive/packages.x86_64` to fix package names
2. **Permission denied:** Ensure using `sudo`
3. **Disk space:** Need 15GB+ free in `/tmp`

### Verify Build Success

```bash
# Check ISO exists
ls -lh /tmp/archiso-work/out/*.iso

# Expected: archlinux-YYYY.MM.DD-x86_64.iso (~2-4GB)

# Record checksum
sha256sum /tmp/archiso-work/out/*.iso | tee iso_checksum.txt

# ISO is at: /tmp/archiso-work/out/archlinux-*.iso
```

---

## Step 4: Create VM for Testing (30 minutes)

### Option A: VirtualBox (GUI)

**Create VM:**
1. Open VirtualBox
2. Click "New"
3. Name: "AI-OS-V1-Test"
4. Type: Linux
5. Version: Arch Linux (64-bit)
6. Memory: 4096 MB (4GB minimum, 8GB recommended)
7. Create virtual hard disk: 20GB VDI (dynamically allocated)

**Configure VM:**
1. Settings → System → Processor: 2 CPUs
2. Settings → Storage → Controller: IDE → Add Optical Drive
3. Choose ISO: `/tmp/archiso-work/out/archlinux-*.iso`
4. Settings → Network → Adapter 1: NAT (for internet access)
5. OK

**Start VM:**
- Click "Start"
- VM should boot from ISO

---

### Option B: VirtualBox (CLI)

```bash
# Set ISO path
ISO_PATH="/tmp/archiso-work/out/$(ls /tmp/archiso-work/out/*.iso | head -1 | xargs basename)"

# Create VM
VBoxManage createvm --name "AI-OS-V1-Test" --ostype "ArchLinux_64" --register

# Configure VM
VBoxManage modifyvm "AI-OS-V1-Test" \
    --memory 4096 \
    --cpus 2 \
    --nic1 nat \
    --graphicscontroller vmsvga \
    --vram 128

# Create storage
VBoxManage createhd --filename ~/VirtualBox\ VMs/AI-OS-V1-Test/disk.vdi --size 20480
VBoxManage storagectl "AI-OS-V1-Test" --name "SATA" --add sata --controller IntelAhci
VBoxManage storageattach "AI-OS-V1-Test" --storagectl "SATA" --port 0 --device 0 --type hdd --medium ~/VirtualBox\ VMs/AI-OS-V1-Test/disk.vdi

# Attach ISO
VBoxManage storagectl "AI-OS-V1-Test" --name "IDE" --add ide
VBoxManage storageattach "AI-OS-V1-Test" --storagectl "IDE" --port 0 --device 0 --type dvddrive --medium "$ISO_PATH"

# Start VM
VBoxManage startvm "AI-OS-V1-Test"
```

---

### Option C: QEMU (CLI, no GUI needed)

```bash
ISO_PATH="/tmp/archiso-work/out/$(ls /tmp/archiso-work/out/*.iso | head -1 | xargs basename)"

# Create disk image
qemu-img create -f qcow2 /tmp/ai-os-test.qcow2 20G

# Boot from ISO
qemu-system-x86_64 \
    -enable-kvm \
    -m 4096 \
    -smp 2 \
    -cdrom "$ISO_PATH" \
    -boot d \
    -drive file=/tmp/ai-os-test.qcow2,format=qcow2 \
    -net nic -net user \
    -display gtk
```

---

## Step 5: Test in VM (2-3 hours)

### Phase 1: Boot and Basic Verification (15 minutes)

**In VM:**

1. **Wait for boot** - Should see Arch Linux boot menu
2. **Select "Boot Arch Linux"** - Wait for live environment to load
3. **Login** - Usually auto-login as root or default user

**Verify basic system:**
```bash
# Check you're in Arch
cat /etc/os-release | grep "Arch Linux"

# Check network
ping -c 3 archlinux.org

# Check disk space
df -h
```

---

### Phase 2: Verify AI-OS Installation (15 minutes)

```bash
# Check AI-OS files present
ls -la /opt/ai-os/
ls -la /opt/ai-os/ai_core/

# Check Python installed
python --version

# Check Ollama installed
which ollama
ollama --version

# Check if services are installed
systemctl list-unit-files | grep -E "ollama|ai-daemon"
```

**Expected:**
- ✅ `/opt/ai-os/` directory exists with files
- ✅ Python 3.11+ installed
- ✅ Ollama installed
- ✅ Services registered

---

### Phase 3: Start Services (20 minutes)

```bash
# Start Ollama
sudo systemctl start ollama
sudo systemctl status ollama

# Verify Ollama responding
curl http://localhost:11434/api/tags

# If Ollama works, start AI daemon
cd /opt/ai-os

# Install Python dependencies first
pip install -r requirements.txt

# Start daemon manually (for testing)
python ai-daemon &

# Wait a few seconds
sleep 5

# Check daemon is running
ps aux | grep ai-daemon

# Test health endpoint (if implemented)
curl http://localhost:8000/health || echo "Daemon running but no health endpoint"
```

**Expected:**
- ✅ Ollama service starts successfully
- ✅ Ollama API responds on localhost:11434
- ✅ AI daemon starts (may have errors if models not downloaded yet)

---

### Phase 4: Test CLI (30 minutes)

```bash
# Make CLI executable
chmod +x /opt/ai-os/ai-os

# Test CLI help
/opt/ai-os/ai-os --help

# Test health check (if implemented)
/opt/ai-os/ai-os health

# Test simple command
/opt/ai-os/ai-os version || echo "Version command not implemented"
```

**Expected:**
- ✅ CLI is executable
- ✅ Help text displays
- ✅ Basic commands work

---

### Phase 5: Test Model Download (30-60 minutes)

**This will download a real model (~1.6GB), skip if low bandwidth:**

```bash
# Download smallest model for testing
ollama pull gemma:2b

# This will take 10-30 minutes depending on connection
# Watch for progress

# Verify model installed
ollama list

# Test generation
ollama run gemma:2b "Say hello in one sentence"
```

**Expected:**
- ✅ Model downloads successfully
- ✅ Model appears in list
- ✅ Generation produces text

---

### Phase 6: Test Simple Task (15 minutes)

```bash
cd /opt/ai-os

# Create test workspace
mkdir -p /tmp/ai-test
cd /tmp/ai-test

# Try a simple task via Python
python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})

# Create a simple file
result = registry.execute("create_file", {
    "path": "test.txt",
    "content": "Hello from AI-OS VM!"
}, context)

print(f"✅ {result.output}")
EOF

# Verify file created
cat /tmp/ai-test/test.txt
```

**Expected:**
- ✅ Tool registry works
- ✅ File created successfully
- ✅ Content matches

---

### Phase 7: Test Git Operations (15 minutes)

```bash
cd /tmp/ai-test

python << 'EOF'
from pathlib import Path
from ai_core.tools import build_tool_registry, ToolExecutionContext

registry = build_tool_registry()
context = ToolExecutionContext(cwd=str(Path.cwd()), metadata={})

# Initialize git
result = registry.execute("git_init", {}, context)
print(f"✅ {result.output}")

# Create a file
registry.execute("create_file", {
    "path": "README.md",
    "content": "# AI-OS Test\n\nTesting in VM."
}, context)

# Commit
result = registry.execute("git_commit", {
    "message": "Initial commit from VM"
}, context)
print(f"✅ Commit: {result.output}")
EOF

# Verify git repo
git log --oneline
git status
```

**Expected:**
- ✅ Git repository created
- ✅ Commit successful
- ✅ Git history shows commit

---

### Phase 8: Test Permissions (10 minutes)

```bash
cd /opt/ai-os

python << 'EOF'
from ai_core.core.permission_manager import PermissionManager
import json

perm_manager = PermissionManager()

# Check key permissions
checks = [
    ("create_file", "filesystem"),
    ("git_commit", "git"),
    ("push_changes", "git"),
    ("pacman_install", "system"),
]

print("Permission Checks:")
for tool, category in checks:
    policy = perm_manager.check_permission(tool, category)
    print(f"  {tool}: {policy}")

# Verify critical policies
assert perm_manager.check_permission("pacman_install", "system") == "deny", "pacman_install should be denied"
assert perm_manager.check_permission("create_file", "filesystem") == "allow", "create_file should be allowed"

print("\n✅ Permission policies verified")
EOF
```

**Expected:**
- ✅ Permission manager loads
- ✅ Policies match configuration
- ✅ System tools denied by default

---

### Phase 9: Test Persistence (30 minutes)

```bash
# Create marker file
echo "Test persistence" > /opt/ai-os/persistence-test.txt

# Note current state
systemctl is-enabled ollama
systemctl is-enabled ai-daemon || echo "ai-daemon not enabled"

# REBOOT VM
sudo reboot

# After reboot, login again and check:
cat /opt/ai-os/persistence-test.txt

# Check services restarted
systemctl status ollama
ps aux | grep ai-daemon

# Verify Ollama still has models
ollama list
```

**Expected:**
- ✅ Files persist after reboot
- ✅ Ollama service auto-starts
- ✅ Downloaded models still present

---

## Step 6: Document Results (30 minutes)

### Create Results Document

```bash
cat > /tmp/vm-test-results.md << 'EOF'
# ISO/VM Testing Results

**Date:** [DATE]
**ISO:** archlinux-[DATE]-x86_64.iso
**Checksum:** [SHA256]
**VM:** VirtualBox/QEMU, 4GB RAM, 2 CPUs

## Build Results
- ✅/❌ Runtime synced to overlay
- ✅/❌ ISO built successfully
- ✅/❌ ISO boots in VM

## VM Test Results

| Phase | Test | Status | Notes |
|-------|------|--------|-------|
| 1 | Boot from ISO | ✅/❌ | Boot time: X seconds |
| 2 | AI-OS files present | ✅/❌ | /opt/ai-os/ exists |
| 2 | Python installed | ✅/❌ | Version: X |
| 2 | Ollama installed | ✅/❌ | Version: X |
| 3 | Ollama starts | ✅/❌ | localhost:11434 OK |
| 3 | Daemon starts | ✅/❌ | Process running |
| 4 | CLI works | ✅/❌ | Help displays |
| 5 | Model download | ✅/❌ | gemma:2b downloaded |
| 5 | Model generation | ✅/❌ | Text generated |
| 6 | Simple task | ✅/❌ | File created |
| 7 | Git operations | ✅/❌ | Commit successful |
| 8 | Permissions | ✅/❌ | Policies enforced |
| 9 | Persistence | ✅/❌ | Survives reboot |

## Issues Encountered

[List any issues and how they were resolved]

## Blockers for V1

[List any blocking issues that prevent release]

## Sign-off

- ✅/❌ ISO is production-ready for V1 release
- ✅/❌ All critical functionality verified
- ✅/❌ No blocking issues

**Tested by:** [YOUR NAME]
**Signature:** [DATE]
EOF

# Edit this file with actual results
nano /tmp/vm-test-results.md

# Copy back to host
# (use shared folder or scp)
```

---

## Common Issues & Solutions

### Issue: ISO Build Fails - Package Not Found

**Solution:**
```bash
# Check package name
pacman -Ss [package-name]

# Update packages.x86_64 with correct name
nano archlive/packages.x86_64

# Rebuild
sudo mkarchiso -v -w /tmp/archiso-work archlive/
```

---

### Issue: Ollama Service Won't Start

**Solution:**
```bash
# Check service status
systemctl status ollama

# Check logs
journalctl -u ollama -n 50

# Try manual start
ollama serve

# Check port conflict
netstat -tulpn | grep 11434
```

---

### Issue: AI Daemon Crashes

**Solution:**
```bash
# Check Python dependencies
cd /opt/ai-os
pip install -r requirements.txt

# Check for import errors
python -c "import ai_core; print('OK')"

# Run daemon with verbose output
python ai-daemon --verbose
```

---

### Issue: Git Commands Fail

**Solution:**
```bash
# Configure git
git config --global user.name "AI-OS"
git config --global user.email "test@ai-os.local"

# Retry operation
```

---

## Quick Checklist

**Before building ISO:**
- [ ] Runtime synced to `archlive/airootfs/opt/ai-os/`
- [ ] `packages.x86_64` includes ollama, python, git
- [ ] Services configured in `airootfs/etc/systemd/system/`
- [ ] 40GB+ free disk space in `/tmp`

**After building ISO:**
- [ ] ISO file exists in `/tmp/archiso-work/out/`
- [ ] Checksum recorded
- [ ] ISO size is reasonable (2-4GB)

**In VM testing:**
- [ ] ISO boots successfully
- [ ] Network connectivity works
- [ ] Ollama service starts
- [ ] AI daemon starts
- [ ] CLI is functional
- [ ] Permissions enforced
- [ ] Changes persist after reboot

---

## Success Criteria for V1 Release

**Must have all of these:**
- ✅ ISO builds without errors
- ✅ VM boots from ISO
- ✅ Ollama service starts and responds
- ✅ AI daemon starts (even if models not downloaded)
- ✅ CLI is executable and shows help
- ✅ Basic tool execution works (create_file, git_init)
- ✅ Permission policies are enforced
- ✅ System persists across reboot

**Nice to have (not blockers):**
- Model download working (requires internet)
- Full model generation (requires downloaded model)
- GitHub integration (requires token)
- Package management (requires sudo approval)

---

## Timeline Estimate

| Task | Time |
|------|------|
| Sync runtime | 30 min |
| Build ISO | 1-2 hours |
| Create VM | 30 min |
| Boot & basic tests | 1 hour |
| Service testing | 1 hour |
| Functional testing | 2 hours |
| Document results | 30 min |
| **Total** | **5-7 hours** |

**Plan for a full day of testing to be safe.**

---

## Next Steps After VM Testing

1. ✅ If all tests pass → Proceed to V1 release
2. ❌ If critical issues → Fix and rebuild ISO
3. 📋 Document all results in project docs
4. 🏷️ Tag release: `v1.0.0`
5. 📦 Distribute ISO with checksums

---

**Ready to build and test! 🚀**
