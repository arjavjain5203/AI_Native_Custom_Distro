"""Interactive hardware-aware model setup for the ai-os CLI."""

from __future__ import annotations

import os
import sys
from typing import Any

from ai_core.cli.tui import render_tui_selector
from ai_core.core.hardware import detect_hardware_info
from ai_core.core.model_profiles import (
    MODEL_STORAGE_KIB,
    ROLE_ORDER,
    available_profiles_for_ram,
    recommended_profile_for_ram,
)


CUSTOM_MODEL_ORDER = (
    "phi3:mini",
    "gemma:2b",
    "mistral:7b",
    "qwen2.5-coder:1.5b",
    "qwen2.5-coder:7b",
    "qwen2.5-coder:14b",
    "qwen2.5-coder:32b",
    "codellama:7b",
    "codellama:13b",
    "codellama:34b",
    "mixtral:8x7b",
    "deepseek-v2:16b",
)


def setup_models(
    base_url: str,
    *,
    hardware_provider=detect_hardware_info,
    selector=render_tui_selector,
    configure_models=None,
) -> dict[str, Any]:
    """Select, persist, and queue a hardware-appropriate model bundle."""
    if configure_models is None:
        raise ValueError("configure_models callback is required")
    hardware = hardware_provider()
    ram_gb = float(hardware["ram_gb"])
    cpu_cores = int(hardware["cpu_cores"])
    recommended = recommended_profile_for_ram(ram_gb)
    profiles = available_profiles_for_ram(ram_gb)
    alternative = profiles[1]

    if not _interactive_enabled():
        choice = "recommended"
    else:
        choice = selector(
            title="AI Model Setup & Installation",
            message=(
                f"Detected Hardware: {ram_gb:g} GB RAM, {cpu_cores} CPU Cores.\n"
                "Select a model bundle to install:"
            ),
            options=[
                ("recommended", f"[★ Recommended] {recommended.label} — ({_models_summary(recommended.models)})"),
                ("preset_alt", f"[Preset] {alternative.label} — ({_models_summary(alternative.models)})"),
                ("custom", "[Custom] Choose custom model per role from complete model list"),
                ("skip", "[Skip] Defer model downloads for now"),
            ],
            default_value="recommended",
        )

    if choice == "skip":
        return {"skipped": True, "ram_gb": ram_gb, "cpu_cores": cpu_cores}

    if choice == "custom":
        assignments = _select_custom_models(recommended.models, selector)
        profile_key = "custom"
        profile_label = "Custom model bundle"
    else:
        selected = recommended if choice == "recommended" else alternative
        assignments = dict(selected.models)
        profile_key = selected.key
        profile_label = selected.label

    assignments = {role: _canonical_model_name(model_name) for role, model_name in assignments.items()}
    response = configure_models(assignments, base_url)
    response.update(
        {
            "profile": profile_key,
            "profile_label": profile_label,
            "assignments": assignments,
            "ram_gb": ram_gb,
            "cpu_cores": cpu_cores,
        }
    )
    return response


def _select_custom_models(recommended_models: dict[str, str], selector) -> dict[str, str]:
    options = [
        (model_name, f"{model_name} — ({_storage_summary(model_name)})")
        for model_name in CUSTOM_MODEL_ORDER
    ]
    assignments: dict[str, str] = {}
    for role in ROLE_ORDER:
        recommended_model = _canonical_model_name(recommended_models[role])
        assignments[role] = selector(
            title=f"Select {role.title()} Model",
            message=f"Choose the Ollama model for the {role} role:",
            options=options,
            default_value=recommended_model,
        )
    return assignments


def _interactive_enabled() -> bool:
    if os.environ.get("INTERACTIVE", "").strip() == "0":
        return False
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except (AttributeError, OSError):
        return False


def _canonical_model_name(model_name: str) -> str:
    return "phi3:mini" if model_name == "phi3" else model_name


def _models_summary(models: dict[str, str]) -> str:
    return ", ".join(f"{role}: {_canonical_model_name(model)}" for role, model in models.items())


def _storage_summary(model_name: str) -> str:
    gib = MODEL_STORAGE_KIB[model_name] / (1024 * 1024)
    return f"{gib:.1f} GiB"
