# Phase 3: Model Lifecycle Acceptance Test Plan

**Phase:** Prove Model Lifecycle and Local Task Execution  
**Goal:** Validate real Ollama integration rather than only fake-client tests  
**Target Environment:** Linux (Arch VM or WSL)

---

## Overview

Phase 3 acceptance tests verify that the AI-OS can:
1. Detect hardware and recommend appropriate model profiles
2. Connect to a real Ollama instance
3. Download models through the production download path
4. Manage model lifecycle (load, unload, keep-alive)
5. Route tasks to correct models based on role
6. Handle model failures with recovery guidance
7. Execute real tasks through the complete pipeline

---

## Prerequisites

### Environment Setup

**Required:**
- Linux environment (Arch VM, Ubuntu VM, or WSL2)
- Ollama installed and running (`systemctl status ollama` or manual start)
- At least 8GB RAM for testing (16GB+ recommended for larger models)
- 10GB+ free disk space for model downloads
- Python 3.11+ with project dependencies installed

**Ollama Installation:**
```bash
# On Arch Linux:
sudo pacman -S ollama
sudo systemctl start ollama
sudo systemctl status ollama

# On Ubuntu/Debian:
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama

# Verify Ollama is accessible:
curl http://localhost:11434/api/tags
```

**Project Setup:**
```bash
cd /path/to/AI_Native_Custom_Distro
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

---

## Test Scenarios

### Scenario 1: Hardware Detection and Profile Recommendation

**Objective:** Verify hardware detection produces correct RAM/CPU values and recommends appropriate model profile.

**Steps:**
1. Run hardware detection:
   ```bash
   python -c "from ai_core.core.hardware import detect_hardware_info; print(detect_hardware_info())"
   ```

2. Verify output contains:
   - `ram_gb`: Positive float matching system RAM
   - `cpu_cores`: Positive integer matching system CPUs

3. Test profile recommendation:
   ```bash
   python -c "from ai_core.core.model_profiles import recommended_profile_for_ram; from ai_core.core.hardware import detect_hardware_info; hw = detect_hardware_info(); print(recommended_profile_for_ram(hw['ram_gb']).to_dict())"
   ```

4. Verify recommended profile matches RAM tier:
   - ≤8GB: `low_end_recommended`
   - ≤16GB: `mid_range_recommended`
   - ≤32GB: `high_end_recommended`
   - >32GB: `very_high_end_recommended`

**Expected Result:** ✅ Hardware detected correctly, profile recommended based on RAM tier

---

### Scenario 2: Ollama Connectivity

**Objective:** Verify OllamaClient can connect to running Ollama instance.

**Steps:**
1. Ensure Ollama is running (`curl http://localhost:11434/api/tags`)

2. Test OllamaClient connectivity:
   ```python
   from ai_core.models.ollama import OllamaClient
   
   client = OllamaClient()
   
   # Test listing installed models
   installed = client.list_installed_models()
   print(f"Installed models: {installed}")
   
   # Test listing running models
   running = client.list_running_models()
   print(f"Running models: {running}")
   ```

3. Verify no `OllamaError` raised
4. Verify methods return set (may be empty if no models installed)

**Expected Result:** ✅ Client connects successfully, returns model lists

**Failure Modes:**
- `could not reach ollama`: Ollama not running or wrong URL
- `ollama returned HTTP 404`: Endpoint not found (version mismatch?)

---

### Scenario 3: Model Download via Pull API

**Objective:** Verify model can be downloaded through Ollama pull API with progress tracking.

**Test Model:** `gemma:2b` (smallest supported model, ~1.6GB)

**Steps:**
1. Remove test model if present:
   ```bash
   ollama rm gemma:2b
   ```

2. Download via OllamaClient with progress tracking:
   ```python
   from ai_core.models.ollama import OllamaClient
   
   client = OllamaClient()
   
   print("Starting download...")
   for progress in client.pull_model_progress("gemma:2b"):
       status = progress.get("status")
       completed = progress.get("completed", 0)
       total = progress.get("total", 0)
       
       if total > 0:
           percent = (completed / total) * 100
           print(f"{status}: {percent:.1f}%")
       else:
           print(f"{status}")
   
   print("Download complete!")
   
   # Verify model is now installed
   installed = client.list_installed_models()
   assert "gemma:2b" in installed
   ```

3. Verify progress updates streamed during download
4. Verify final status is "success"
5. Verify model appears in installed list

**Expected Result:** ✅ Model downloads successfully with progress tracking

**Cleanup:**
```bash
ollama rm gemma:2b
```

---

### Scenario 4: Model Load and Unload Lifecycle

**Objective:** Verify model can be explicitly loaded into memory and unloaded.

**Prerequisites:** `gemma:2b` installed (from Scenario 3)

**Steps:**
1. Verify model not loaded:
   ```python
   from ai_core.models.ollama import OllamaClient
   
   client = OllamaClient()
   running = client.list_running_models()
   print(f"Initially running: {running}")
   assert "gemma:2b" not in running
   ```

2. Load model with keep-alive:
   ```python
   client.load_model("gemma:2b", keep_alive="5m")
   
   # Verify model is now loaded
   running = client.list_running_models()
   print(f"After load: {running}")
   assert "gemma:2b" in running
   ```

3. Unload model explicitly:
   ```python
   client.unload_model("gemma:2b")
   
   # Verify model is no longer loaded
   import time
   time.sleep(1)  # Allow unload to complete
   running = client.list_running_models()
   print(f"After unload: {running}")
   assert "gemma:2b" not in running
   ```

**Expected Result:** ✅ Model loads into memory, unloads on command

---

### Scenario 5: Model Generation

**Objective:** Verify model can generate text responses.

**Prerequisites:** `gemma:2b` installed and loaded

**Steps:**
1. Generate response:
   ```python
   from ai_core.models.ollama import OllamaClient
   
   client = OllamaClient()
   
   prompt = "Say hello in one sentence."
   response = client.generate(prompt, model="gemma:2b", timeout_seconds=30.0)
   
   print(f"Prompt: {prompt}")
   print(f"Response: {response}")
   
   assert isinstance(response, str)
   assert len(response) > 0
   ```

2. Verify response is non-empty string
3. Verify response completes within timeout

**Expected Result:** ✅ Model generates coherent text response

---

### Scenario 6: ModelManager Integration

**Objective:** Verify ModelManager correctly routes to Ollama for configured roles.

**Setup:**
```python
from ai_core.models.manager import ModelManager
import json
from pathlib import Path

# Create test config
config = {
    "runtime": "ollama",
    "roles": {
        "intent": {"runtime": "ollama", "model": "gemma:2b"},
        "planning": {"runtime": "ollama", "model": "gemma:2b"},
        "coding": {"runtime": "ollama", "model": "gemma:2b"},
        "analysis": {"runtime": "ollama", "model": "gemma:2b"}
    }
}

config_path = Path("test_model_config.json")
config_path.write_text(json.dumps(config), encoding="utf-8")

manager = ModelManager(config_path=config_path)
```

**Steps:**
1. Verify role routing:
   ```python
   assert manager.get_model_for_role("planning") == "gemma:2b"
   assert manager.get_runtime_for_role("planning") == "ollama"
   ```

2. Test model execution:
   ```python
   response = manager.run_role_model(
       "planning",
       "List three steps to build a web app.",
       timeout_seconds=30.0
   )
   
   print(f"Response: {response}")
   assert isinstance(response, str)
   assert len(response) > 0
   ```

3. Verify model state tracking:
   ```python
   from ai_core.models.manager import ModelState
   
   manager.refresh_installed_models()
   state = manager.get_model_state("planning")
   print(f"Model state: {state}")
   assert state == ModelState.INSTALLED
   ```

**Expected Result:** ✅ ModelManager routes correctly, tracks state

**Cleanup:**
```python
config_path.unlink()
```

---

### Scenario 7: Download Manager Background Queue

**Objective:** Verify DownloadManager queues and downloads models in priority order.

**Prerequisites:** Clean Ollama (no models installed)

**Steps:**
1. Create test config with multiple models:
   ```python
   from ai_core.models.manager import ModelManager
   from ai_core.models.download_manager import ModelDownloadManager
   from pathlib import Path
   import json
   import time
   
   config = {
       "runtime": "ollama",
       "roles": {
           "intent": {"runtime": "ollama", "model": "gemma:2b"},
           "planning": {"runtime": "ollama", "model": "phi3:mini"},
           "coding": {"runtime": "ollama", "model": "qwen2.5-coder:1.5b"},
           "analysis": {"runtime": "ollama", "model": "gemma:2b"}
       }
   }
   
   config_path = Path("test_downloads.json")
   config_path.write_text(json.dumps(config), encoding="utf-8")
   
   # Create activation marker
   marker = Path("/tmp/test-installer-complete")
   marker.touch()
   ```

2. Start download manager:
   ```python
   manager = ModelManager(config_path=config_path)
   downloader = ModelDownloadManager(
       model_manager=manager,
       activation_marker=marker
   )
   
   downloader.start()
   
   # Queue bundle
   queued = downloader.ensure_configured_bundle_queued()
   print(f"Queued roles: {queued}")
   ```

3. Monitor download progress:
   ```python
   for role in ["orchestrator", "planning", "coding", "analysis"]:
       for _ in range(60):  # Wait up to 60 seconds
           state = manager.get_model_state(role)
           if state == ModelState.INSTALLED:
               print(f"{role}: INSTALLED")
               break
           elif state == ModelState.DOWNLOADING:
               progress = manager.get_model_progress(role)
               print(f"{role}: {progress}")
           elif state == ModelState.FAILED:
               error = manager.get_model_error(role)
               print(f"{role}: FAILED - {error}")
               break
           time.sleep(1)
   ```

4. Verify download order follows priority (orchestrator → planning → coding → analysis)

**Expected Result:** ✅ Models download in priority order, states tracked correctly

**Cleanup:**
```python
downloader.stop()
config_path.unlink()
marker.unlink()
# Clean up downloaded models
import subprocess
subprocess.run(["ollama", "rm", "gemma:2b"])
subprocess.run(["ollama", "rm", "phi3:mini"])
subprocess.run(["ollama", "rm", "qwen2.5-coder:1.5b"])
```

---

### Scenario 8: End-to-End Task Execution

**Objective:** Execute a real simple task through CLI → daemon → model → tools → history.

**Prerequisites:**
- Daemon running with Ollama integration
- At least one model installed (e.g., `gemma:2b` for all roles)
- Test workspace available

**Steps:**
1. Start daemon (if not running):
   ```bash
   cd /path/to/AI_Native_Custom_Distro
   source .venv/bin/activate
   python -m ai_core.daemon.main &
   DAEMON_PID=$!
   ```

2. Execute simple task via CLI:
   ```bash
   # Create test workspace
   mkdir -p /tmp/ai-os-test
   cd /tmp/ai-os-test
   
   # Execute task
   ai-os task "create a file called hello.txt with the text 'Hello from AI-OS'"
   ```

3. Verify task execution:
   - Task ID returned
   - Plan generated by planning model
   - Approval requested (if configured)
   - Tool executed (create_file or write_file)
   - File created with correct content
   - Task history recorded

4. Check task history:
   ```bash
   ai-os history --limit 1
   ```

5. Verify file created:
   ```bash
   cat /tmp/ai-os-test/hello.txt
   ```

**Expected Result:** ✅ Task completes successfully, file created, history recorded

**Cleanup:**
```bash
kill $DAEMON_PID
rm -rf /tmp/ai-os-test
```

---

### Scenario 9: Model Failure Handling

**Objective:** Verify system provides clear guidance when models fail or are unavailable.

**Steps:**
1. Stop Ollama:
   ```bash
   sudo systemctl stop ollama
   ```

2. Attempt task execution:
   ```bash
   ai-os task "create a test file"
   ```

3. Verify error message indicates:
   - Model/runtime unavailable
   - Clear recovery steps (start Ollama, download models)
   - No stack traces exposed to user

4. Start Ollama and retry:
   ```bash
   sudo systemctl start ollama
   ai-os task "create a test file"
   ```

**Expected Result:** ✅ Clear error message, successful retry after recovery

---

### Scenario 10: Model State During Download

**Objective:** Verify system blocks unsafe work during model downloads with understandable guidance.

**Steps:**
1. Remove all models:
   ```bash
   ollama list | grep -v NAME | awk '{print $1}' | xargs -I {} ollama rm {}
   ```

2. Start daemon with download manager
3. Queue model downloads
4. Attempt task immediately:
   ```bash
   ai-os task "create a file"
   ```

5. Verify response indicates:
   - Models are downloading
   - User can run basic tasks (conversation mode)
   - Planning/coding blocked until download completes

6. Wait for downloads to complete
7. Retry task successfully

**Expected Result:** ✅ User informed of download status, guidance provided

---

## Acceptance Criteria Summary

Phase 3 is complete when:

✅ **Hardware Detection:** RAM and CPU detected accurately from /proc/meminfo and os.cpu_count()  
✅ **Profile Recommendation:** Correct tier selected based on RAM  
✅ **Ollama Connectivity:** OllamaClient connects to real Ollama instance  
✅ **Model Download:** Models download via pull API with progress tracking  
✅ **Model Lifecycle:** Load/unload works correctly  
✅ **Model Generation:** Text generation produces coherent responses  
✅ **ModelManager Integration:** Role routing works with real Ollama  
✅ **Download Queue:** Background downloads follow priority order  
✅ **Task Execution:** Complete CLI → daemon → model → tools pipeline works  
✅ **Failure Handling:** Clear error messages and recovery guidance  

---

## Testing Approach

### Automated Tests (Future)

Create `tests/test_ollama_integration.py` with:
```python
@pytest.mark.integration
@pytest.mark.skipif(not ollama_available(), reason="Ollama not running")
def test_real_ollama_connectivity():
    # Test scenarios 2-6 programmatically
    pass
```

Run with: `pytest -m integration`

### Manual Verification (V1)

For V1 release, Phase 3 acceptance is **manual verification** in a VM or WSL environment:

1. Document test environment (OS, RAM, Ollama version)
2. Execute scenarios 1-10
3. Record results in `docs/phase3_verification_results.md`
4. Capture logs for failures
5. Add evidence (screenshots, command outputs) to release artifacts

### CI/CD Integration (Post-V1)

Set up GitHub Actions workflow:
```yaml
name: Ollama Integration Tests
on: [push, pull_request]
jobs:
  test-ollama:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Install Ollama
        run: curl -fsSL https://ollama.com/install.sh | sh
      - name: Start Ollama
        run: ollama serve &
      - name: Run integration tests
        run: pytest -m integration
```

---

## Known Limitations (V1 Scope)

1. **No Automated Integration Tests:** Phase 3 verification is manual for V1
2. **Linux Only:** Ollama integration tested on Linux (not Windows native)
3. **Single Node:** No distributed model serving
4. **No GPU Testing:** V1 tests CPU-only models
5. **Limited Model Variety:** Tests use smallest models (gemma:2b, phi3:mini)

Post-V1 enhancements will add automated integration tests and broader model coverage.

---

## Troubleshooting

### Ollama Connection Issues

**Symptom:** `could not reach ollama`

**Solutions:**
- Check Ollama running: `systemctl status ollama`
- Verify port: `curl http://localhost:11434/api/tags`
- Check firewall: `sudo ufw status` (if using UFW)
- Try manual start: `ollama serve`

### Download Failures

**Symptom:** Model download fails or times out

**Solutions:**
- Check disk space: `df -h`
- Check network: `ping ollama.com`
- Retry with smaller model: `gemma:2b` instead of larger models
- Increase timeout in download manager

### Out of Memory

**Symptom:** Model loads but generation fails

**Solutions:**
- Use smaller models for available RAM
- Close other applications
- Check model compatibility with `ollama list`

### Permission Errors

**Symptom:** Cannot write config files or logs

**Solutions:**
- Run with appropriate user permissions
- Check directory ownership
- Use user-local paths instead of system paths

---

## Conclusion

Phase 3 acceptance tests validate that AI-OS can integrate with real Ollama for model lifecycle management and task execution. Manual verification in a Linux environment proves the system is production-ready for V1 release.

Next: Phase 4 will prove the three required V1 workflows (GitHub integration, codebase modification, package management).
