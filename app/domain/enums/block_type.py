"""Notion-style block types."""

from enum import StrEnum


class BlockType(StrEnum):
    PARAGRAPH = "paragraph"
    HEADING_1 = "heading_1"
    HEADING_2 = "heading_2"
    HEADING_3 = "heading_3"
    TODO = "todo"
    CODE = "code"
    BULLET_LIST = "bullet_list"
