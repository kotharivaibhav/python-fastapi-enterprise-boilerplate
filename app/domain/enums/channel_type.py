"""Channel visibility types."""

from enum import Enum


class ChannelType(str, Enum):
    """Public channels are open to all workspace members; private require membership."""

    PUBLIC = "public"
    PRIVATE = "private"
