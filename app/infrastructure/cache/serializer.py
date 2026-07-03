"""JSON serialization for Redis string values."""

import json
from typing import Any


def serialize(value: Any) -> str:
    """Convert Python objects to a JSON string for Redis storage."""
    return json.dumps(value, default=str)


def deserialize(raw: str) -> Any:
    """Parse a JSON string from Redis back into Python objects."""
    return json.loads(raw)
