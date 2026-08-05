"""Permission policy enforcement for tool execution.

Loads ``permissions.json`` and provides a single ``check_permission``
method that the step runner consults before executing any tool.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Literal

logger = logging.getLogger(__name__)

PermissionPolicy = Literal["allow", "prompt", "deny"]

_DEFAULT_POLICY: PermissionPolicy = "prompt"
_VALID_POLICIES: frozenset[str] = frozenset({"allow", "prompt", "deny"})


class PermissionManager:
    """Load and query tool-execution permission policies.

    Resolution order for ``check_permission(tool_name, category)``:

    1. ``tools.<category>.<tool_name>.policy``
    2. ``categories.<category>.policy``
    3. ``default_policy`` from the JSON root
    4. Hard-coded safe default (``"prompt"``)
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path is not None else self._default_path()
        self._data: dict[str, Any] = {}
        self._default: PermissionPolicy = _DEFAULT_POLICY
        self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def check_permission(self, tool_name: str, category: str) -> PermissionPolicy:
        """Return the effective policy for *tool_name* in *category*."""
        # 1. Per-tool override
        tool_entry = (
            self._data
            .get("tools", {})
            .get(category, {})
            .get(tool_name, {})
        )
        policy = self._validated_policy(tool_entry.get("policy") if isinstance(tool_entry, dict) else None)
        if policy is not None:
            return policy

        # 2. Category default
        cat_entry = self._data.get("categories", {}).get(category, {})
        policy = self._validated_policy(cat_entry.get("policy") if isinstance(cat_entry, dict) else None)
        if policy is not None:
            return policy

        # 3. File-level default / hard-coded safe default
        return self._default

    def reload(self) -> None:
        """Re-read the permission file from disk."""
        self._load()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _default_path() -> Path:
        """Return the project-root ``permissions.json``."""
        return Path(__file__).resolve().parents[2] / "permissions.json"

    def _load(self) -> None:
        try:
            raw = self._path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("permissions file root must be a JSON object")
            self._data = data
            file_default = self._validated_policy(data.get("default_policy"))
            self._default = file_default if file_default is not None else _DEFAULT_POLICY
        except FileNotFoundError:
            logger.warning("Permission file not found at %s — using safe defaults", self._path)
            self._data = {}
            self._default = _DEFAULT_POLICY
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Malformed permission file at %s (%s) — using safe defaults", self._path, exc)
            self._data = {}
            self._default = _DEFAULT_POLICY

    @staticmethod
    def _validated_policy(value: Any) -> PermissionPolicy | None:
        if isinstance(value, str) and value in _VALID_POLICIES:
            return value  # type: ignore[return-value]
        return None
