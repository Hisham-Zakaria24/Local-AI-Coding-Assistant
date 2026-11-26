"""Helpers for model output, diffs and conversation size."""
import difflib
import re
from typing import Dict, List, Optional

FENCE = re.compile(r"^[ \t]*(```|~~~)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", re.M | re.S)
NUMBERED = re.compile(r"^ *\d+ \| ?")


def extract_code(answer: str) -> Optional[str]:
    """Return the largest complete fenced code block, or None."""
    blocks = [m.group(2) for m in FENCE.finditer(answer)]
    if not blocks:
        return None
    lines = max(blocks, key=len).splitlines()
    # Small models sometimes copy the line numbers back; remove them.
    if lines and all(NUMBERED.match(x) for x in lines if x.strip()):
        lines = [NUMBERED.sub("", x) for x in lines]
    code = "\n".join(lines)
    return code + "\n" if code.strip() else None


def make_diff(before: str, after: str) -> str:
    return "\n".join(difflib.unified_diff(
        before.splitlines(), after.splitlines(), "original", "suggested", lineterm=""))


def trim_messages(messages: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    """Keep the system prompt, the first request and the newest question,
    dropping the oldest middle messages until the text fits."""
    head, tail = list(messages[:2]), list(messages[2:])
    size = lambda items: sum(len(m["content"]) for m in items)
    while len(tail) > 1 and size(head + tail) > limit:
        tail.pop(0)
    return head + tail
