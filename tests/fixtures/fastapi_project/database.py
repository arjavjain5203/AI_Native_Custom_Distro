"""Database configuration and connection management."""

from typing import Any


class Database:
    """Simple in-memory database for testing."""

    def __init__(self) -> None:
        """Initialize empty database."""
        self._data: dict[str, dict[int, Any]] = {}
        self._counters: dict[str, int] = {}

    def get_collection(self, name: str) -> dict[int, Any]:
        """Get or create a collection."""
        if name not in self._data:
            self._data[name] = {}
            self._counters[name] = 1
        return self._data[name]

    def next_id(self, collection: str) -> int:
        """Get next ID for a collection."""
        if collection not in self._counters:
            self._counters[collection] = 1
        current = self._counters[collection]
        self._counters[collection] += 1
        return current

    def clear(self) -> None:
        """Clear all data."""
        self._data.clear()
        self._counters.clear()


# Global database instance
db = Database()
