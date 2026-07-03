"""String utilities for workspace slugs."""

import re
import uuid


def slugify(value: str) -> str:
    """Convert a workspace name to a URL-safe slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:100] if slug else "workspace"


def unique_slug(base_slug: str) -> str:
    """Append a short suffix to avoid slug collisions."""
    suffix = uuid.uuid4().hex[:6]
    trimmed = base_slug[:93].rstrip("-")
    return f"{trimmed}-{suffix}"
