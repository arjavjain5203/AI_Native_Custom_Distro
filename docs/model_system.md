# Model System

## Purpose

This document describes how the platform uses local models, how models are selected for different tasks, and how lifecycle management works during runtime.

## Model Runtimes

The platform supports two model runtimes:

### Ollama (Primary)

Ollama is the primary local model runtime. It provides:

- install models on demand
- run models locally without building a custom inference stack
- switch between multiple model roles
- keep the system local-first and hardware-aware

The Ollama client (`ai_core/models/ollama.py`) is a minimal HTTP wrapper around the Ollama REST API with support for both streaming and non-streaming responses.

### AirLLM (Alternative)

AirLLM (`ai_core/models/airllm_client.py`) is an alternative runtime for memory-constrained hardware. The Model Manager automatically selects the appropriate runtime based on available system resources.

### Runtime Selection

The `AI_OS_MODEL_RUNTIME` setting controls runtime selection:

- `auto` — automatically selects based on hardware (default)
- `ollama` — force Ollama runtime
- `airllm` — force AirLLM runtime

## Model Roles

The platform uses role-based model assignment. Each role maps to a specific model optimized for that task type.

| Role | Default Model | Purpose |
|------|--------------|---------|
| `intent` | `phi3:mini` | Task classification |
| `planning` | `gemma:2b` | Step generation and plan creation |
| `coding` | `qwen2.5-coder:1.5b` | Code generation and modification |
| `analysis` | `gemma:2b` | Diagnostics and error explanation |
| `orchestrator` | `phi3:mini` | Input classification and agent selection |

Roles can be reassigned at runtime through the `POST /models/roles` API endpoint or through configuration.

## Model Routing

The model routing pipeline (`ai_core/models/router.py`) works as follows:

1. The **Orchestrator** classifies user input into a task type and selects an agent
2. The **Model Router** resolves the classification to a concrete `ModelSelection`
3. The **Model Manager** provides the runtime and model name for the selected role

The Orchestrator requires the configured model for classification. If Ollama or
the selected model is unavailable, the error is returned to the caller and no
keyword-based classification is attempted.

## Orchestrator

The Orchestrator (`ai_core/models/orchestrator.py`) is the decision engine for task routing. It:

- classifies input into task types: `planning`, `coding`, `analysis`, `system`
- selects the appropriate agent: `planning`, `coding`, `analysis`
- determines execution mode: `conversation` vs `execution`
- provides a confidence score for its classification
- falls back to keyword matching when model inference fails

## Model Manager

The Model Manager (`ai_core/models/manager.py`) is the central model lifecycle controller:

- **Hardware Detection** — detects RAM and CPU cores to inform model selection
- **Runtime Switching** — switches between Ollama and AirLLM based on resources
- **Role Assignment** — manages which model handles each task type
- **Model Inventory** — tracks installed and configured models
- **Low Memory Handling** — uses `LOW_MEMORY_THRESHOLD_GB` (default 12 GB) to select smaller models on constrained hardware
- **Model Profiles** — hardware-aware recommendations via `model_profiles.py`

## Configuration

Model configuration is managed through:

- **Environment variables** — `AI_OS_INTENT_MODEL`, `AI_OS_PLANNING_MODEL`, `AI_OS_CODING_MODEL`, `AI_OS_ANALYSIS_MODEL`, `AI_OS_ORCHESTRATOR_MODEL`
- **config.yaml** — centralized YAML configuration under the `models:` section
- **API** — runtime model assignment through `POST /models/roles`
- **Model profiles** — hardware-aware defaults in `ai_core/core/model_profiles.py`

## Installation-Time Recommendation Flow

Models are not bundled in the ISO. During setup or first boot:

1. **Hardware Detection**: RAM, CPU cores, and disk space are inspected automatically.
2. **Model Recommendations**: Hardware profiles (`model_profiles.py`) determine the hardware-recommended model bundle.
3. **Interactive TUI Selection**: The setup flow invokes the standard `render_tui_selector` component (`ai_core/cli/tui.py`), presenting an interactive menu to the user:
   - **Recommended Bundle (Default)**: Suggested bundle tuned for system RAM.
   - **Alternative Bundles**: Pre-configured profile bundles (e.g. low-end, mid-range, high-end).
   - **Custom Model Selection**: Per-role selection (`intent`, `planning`, `coding`, `analysis`) from the complete list of supported Ollama models.
4. **Configuration & Download**: Selected role assignments are written to system/user model configuration, and background downloading begins through Ollama.

## Failure Modes

Common model-related failures include:

- Model not installed
- Insufficient system resources
- Ollama not running
- User-selected model unsuitable for the task
- Network unavailable for model download

The daemon surfaces these conditions clearly and provides corrective actions:

- **Background Download Retry Policy**: Transient network failures during model downloads trigger automatic exponential backoff retries (0s, 30s, 120s).
- **Failure State (`ModelState.FAILED`)**: If all background retries fail while offline, the model transitions to `ModelState.FAILED` to avoid CPU/network thrashing.
- **Interactive TUI Recovery Prompt**: When a user executes an `ai-os` CLI command while a required model is in `FAILED` state, an interactive TUI prompt presents a selector asking whether to restart/retry model downloading. This selector uses a standard, reusable `prompt_toolkit` terminal selector component designed as the default pattern for all interactive CLI choices across `ai-os`. If accepted (`[Yes]`), the download is re-queued in the background (`POST /models/downloads`) and the task is retried. If declined (`[No]`), the original model failure is returned; no deterministic planner or classifier fallback is enabled.

## Boundaries

The platform does not attempt to:

- train models
- benchmark every available model family
- support fully automatic model replacement without user awareness
- maintain many simultaneously loaded large models

The focus is stable local execution with configurable model roles.

## CLI Model Download Progress

Use `ai-os --model-progress` to display the current download percentage and
lifecycle state for each configured model role. Add `--json` for scripting:

```bash
ai-os --model-progress
ai-os --model-progress --json
```

The command reads the daemon's existing `/models` lifecycle data. Installed
models report `100%`; models without reported download progress report `0%`.
