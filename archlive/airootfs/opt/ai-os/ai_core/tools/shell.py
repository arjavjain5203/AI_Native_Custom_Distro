"""Shell execution tool."""

from collections.abc import Sequence
from pathlib import Path
import subprocess
import yaml


class ToolExecutionError(RuntimeError):
    """Raised when a shell-backed tool fails."""

    def __init__(self, command: Sequence[str], returncode: int, stdout: str, stderr: str) -> None:
        self.command = list(command)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        super().__init__(self._build_message())

    def _build_message(self) -> str:
        command = " ".join(self.command)
        stderr = self.stderr.strip()
        if stderr:
            return f"command failed ({self.returncode}): {command}: {stderr}"
        return f"command failed ({self.returncode}): {command}"


class ShellTimeoutError(ToolExecutionError):
    """Raised when a shell command exceeds the timeout."""

    def __init__(self, command: Sequence[str], timeout_seconds: int) -> None:
        self.command = list(command)
        self.timeout_seconds = timeout_seconds
        self.returncode = -1
        self.stdout = ""
        self.stderr = f"command exceeded timeout of {timeout_seconds} seconds"
        RuntimeError.__init__(self, self._build_timeout_message())

    def _build_timeout_message(self) -> str:
        command = " ".join(self.command)
        return f"command timeout ({self.timeout_seconds}s): {command}"


class ShellPolicyViolation(ToolExecutionError):
    """Raised when a shell command violates security policy."""

    def __init__(self, command: Sequence[str], reason: str) -> None:
        self.command = list(command)
        self.reason = reason
        self.returncode = -1
        self.stdout = ""
        self.stderr = f"command rejected: {reason}"
        RuntimeError.__init__(self, self._build_policy_message())

    def _build_policy_message(self) -> str:
        command = " ".join(self.command)
        return f"command policy violation: {command}: {self.reason}"


# Default timeout if config is not available
DEFAULT_SHELL_TIMEOUT_SECONDS = 30

# Cache for loaded config
_config_cache: dict | None = None


def _load_config() -> dict:
    """Load configuration from config.yaml."""
    global _config_cache
    if _config_cache is not None:
        return _config_cache

    config_path = Path(__file__).parent.parent.parent / "config.yaml"
    if config_path.exists():
        try:
            with open(config_path, encoding="utf-8") as f:
                _config_cache = yaml.safe_load(f) or {}
                return _config_cache
        except Exception:
            # If config loading fails, use defaults
            pass

    _config_cache = {}
    return _config_cache


def _get_shell_timeout() -> int:
    """Get shell timeout from config or return default."""
    config = _load_config()
    return config.get("tools", {}).get("shell_timeout_seconds", DEFAULT_SHELL_TIMEOUT_SECONDS)


def _validate_command_policy(command: Sequence[str]) -> None:
    """
    Validate command against basic V1 security policy.
    
    Raises:
        ShellPolicyViolation: If command violates policy
    """
    if not command:
        raise ShellPolicyViolation(command, "empty command")

    command_str = " ".join(command)
    cmd_lower = command_str.lower()

    # Block dangerous patterns for V1
    dangerous_patterns = [
        ("rm -rf /", "attempt to delete root filesystem"),
        ("rm -rf /*", "attempt to delete root filesystem"),
        ("mkfs", "attempt to format filesystem"),
        ("dd if=/dev/zero", "attempt to wipe disk"),
        (":(){ :|:& };:", "fork bomb detected"),
        ("curl", "network access not allowed in V1"),
        ("wget", "network access not allowed in V1"),
    ]

    for pattern, reason in dangerous_patterns:
        if pattern in cmd_lower:
            raise ShellPolicyViolation(command, reason)

    # Block attempts to modify critical system paths (basic check)
    critical_paths = [
        "/etc/passwd",
        "/etc/shadow",
        "/boot",
        "/etc/sudoers",
        "/etc/fstab",
    ]

    for path in critical_paths:
        if path in command_str:
            raise ShellPolicyViolation(command, f"attempt to access critical system path: {path}")


def run_shell_command(command: Sequence[str], cwd: str | None = None) -> str:
    """
    Run a command safely with timeout and policy enforcement.
    
    Args:
        command: Command and arguments as a sequence
        cwd: Working directory for the command
        
    Returns:
        Combined stdout/stderr text
        
    Raises:
        ShellTimeoutError: If command exceeds timeout
        ShellPolicyViolation: If command violates security policy
        ToolExecutionError: If command fails
    """
    # Validate command against policy
    _validate_command_policy(command)

    # Get timeout from config
    timeout = _get_shell_timeout()

    try:
        completed = subprocess.run(
            list(command),
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise ShellTimeoutError(command, timeout)

    if completed.returncode != 0:
        raise ToolExecutionError(command, completed.returncode, completed.stdout, completed.stderr)

    output = completed.stdout.strip()
    if output:
        return output

    return completed.stderr.strip()
