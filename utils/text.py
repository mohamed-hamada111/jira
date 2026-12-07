"""Text helpers shared across the project."""

from typing import Any


def content_to_text(content: Any, sep: str = "\n") -> str:
    """Flatten message content to a plain string.

    Content is either a string or a list of blocks, e.g. MCP tool results:
    [{"type": "text", "text": "Project created."}, {"type": "text", "text": "Key: PAY"}].
    String blocks and dict blocks with non-empty "text" are kept and joined with `sep`;
    other blocks are dropped. Anything else is passed through str().
    """
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return sep.join(
            block if isinstance(block, str) else block["text"]
            for block in content
            if isinstance(block, str) or (isinstance(block, dict) and isinstance(block.get("text"), str) and block["text"])
        )

    return str(content)
