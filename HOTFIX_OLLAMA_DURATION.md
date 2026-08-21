# Hotfix: Ollama Duration Error

**Issue:** `time: missing unit in duration "-1"`  
**Root Cause:** Ollama API doesn't accept `"-1"` as a duration value  
**Fix:** Change `ORCHESTRATOR_KEEP_ALIVE` from `"-1"` to `0`

---

## What Happened

When running `ai-os status` or any model operation in the VM, you got:

```json
{
  "error": "ollama returned HTTP 400: {\"error\":\"time: missing unit in duration \\\"-1\\\"\"}"
}
```

This happens because:
1. `ORCHESTRATOR_KEEP_ALIVE = "-1"` is used to keep the orchestrator model loaded
2. Ollama's API expects either:
   - A duration string: `"5m"`, `"1h"`, `"30s"`
   - Integer `0` meaning "keep loaded indefinitely"
   - Integer > 0 meaning "unload immediately"
3. String `"-1"` is invalid

---

## Fix Applied

**File:** `ai_core/models/manager.py`

**Before:**
```python
ORCHESTRATOR_KEEP_ALIVE = "-1"
ROLE_LOAD_KEEP_ALIVE = "30s"
ROLE_EXECUTION_KEEP_ALIVE = 0
```

**After:**
```python
ORCHESTRATOR_KEEP_ALIVE = 0  # Keep loaded indefinitely (0 means forever in Ollama)
ROLE_LOAD_KEEP_ALIVE = "30s"
ROLE_EXECUTION_KEEP_ALIVE = 0
```

---

## How to Apply Fix to Existing ISO

### Option 1: Rebuild ISO (Recommended)

```bash
cd ~/AI_Native_Custom_Distro

# Ensure you have the fixed code
git pull  # or manually update ai_core/models/manager.py

# Rebuild ISO with setup.sh
sudo bash setup.sh

# New ISO will have the fix
```

### Option 2: Manual Patch in Running VM

If you're already in the VM and want to test without rebuilding:

```bash
# In the VM
cd /opt/ai-os

# Edit the file
nano ai_core/models/manager.py

# Find line ~50:
# ORCHESTRATOR_KEEP_ALIVE = "-1"

# Change to:
# ORCHESTRATOR_KEEP_ALIVE = 0

# Save and exit (Ctrl+X, Y, Enter)

# Restart daemon
pkill -f ai-daemon
cd /opt/ai-os
python ai-daemon &

# Test
/opt/ai-os/ai-os status
```

---

## Verification

After applying the fix, test with:

```bash
ai-os> status
# Should show "ok" instead of error

ai-os> models
# Should show all models as INSTALLED

ai-os> help
# Should work without errors
```

---

## Why This Works

From Ollama's API documentation:

- `keep_alive` parameter accepts:
  - **Duration strings:** `"5m"`, `"10s"`, `"1h"` (amount of time to keep model loaded)
  - **Integer 0:** Keep model loaded indefinitely
  - **Negative values:** Not supported (will cause 400 error)

Our intent was "keep forever" which is `0`, not `"-1"`.

---

## Impact

**Affects:**
- Model loading operations
- Orchestrator (intent classification) model pinning
- Any operation that tries to keep a model loaded

**Does NOT affect:**
- Model installation/download
- Model listing
- Other system operations

---

## Testing Checklist

After applying fix:

- [ ] `ai-os health` returns `"status": "ok"`
- [ ] `ai-os status` works without duration error
- [ ] `ai-os models` shows all models
- [ ] Can execute simple task: `ai-os "echo test"`
- [ ] No HTTP 400 errors in daemon logs

---

## For Future Releases

This fix will be included in:
- ✅ Source code: `ai_core/models/manager.py` (fixed)
- ✅ Next ISO build via `setup.sh`
- 📋 Will be in V1.0.1 release notes

---

**Status:** ✅ Fixed in source, needs rebuild for ISO
**Priority:** High (blocks all model operations)
**Workaround:** Manual patch in VM or rebuild ISO
