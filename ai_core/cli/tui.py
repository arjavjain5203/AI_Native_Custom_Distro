"""Reusable terminal selectors for interactive CLI choices."""

from __future__ import annotations

import sys
from typing import Callable


SelectorOption = tuple[str, str]


def render_tui_selector(
    title: str,
    message: str,
    options: list[SelectorOption],
    default_value: str | None = None,
) -> str:
    """Render an interactive selector with a safe text-input fallback."""
    normalized_options = _validate_options(options)
    fallback_value = default_value or normalized_options[0][0]
    if fallback_value not in {value for value, _ in normalized_options}:
        fallback_value = normalized_options[0][0]

    if _is_interactive_terminal():
        try:
            from prompt_toolkit.shortcuts import radiolist_dialog

            selected = radiolist_dialog(
                title=title,
                text=message,
                values=normalized_options,
                default=fallback_value,
            ).run()
            if selected in {value for value, _ in normalized_options}:
                return str(selected)
        except Exception:
            pass

    return _render_text_selector(title, message, normalized_options, fallback_value, input)


def _is_interactive_terminal() -> bool:
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except (AttributeError, OSError):
        return False


def _validate_options(options: list[SelectorOption]) -> list[SelectorOption]:
    if not options:
        raise ValueError("selector options must not be empty")
    normalized: list[SelectorOption] = []
    seen_values: set[str] = set()
    for value, label in options:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("selector option values must be non-empty strings")
        if not isinstance(label, str) or not label.strip():
            raise ValueError("selector option labels must be non-empty strings")
        if value in seen_values:
            raise ValueError(f"duplicate selector option value: {value}")
        seen_values.add(value)
        normalized.append((value, label))
    return normalized


def _render_text_selector(
    title: str,
    message: str,
    options: list[SelectorOption],
    default_value: str,
    input_reader: Callable[[str], str],
) -> str:
    print(f"\n{title}\n{message}")
    for index, (_, label) in enumerate(options, start=1):
        print(f"{index}. {label}")

    default_index = next(index for index, (value, _) in enumerate(options, start=1) if value == default_value)
    prompt = f"Select an option [1-{len(options)}, default {default_index}]: "
    while True:
        try:
            response = input_reader(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return default_value
        if not response:
            return default_value
        if response.isdigit() and 1 <= int(response) <= len(options):
            return options[int(response) - 1][0]
        for value, _ in options:
            if response.lower() == value.lower():
                return value
        print("Please select a listed option.")
