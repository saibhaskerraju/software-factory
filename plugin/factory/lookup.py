"""Library documentation lookups: which agents may make them, and what they may send.

A lookup leaves the machine: Context7 answers it. So a call may carry only a
short question about a library, never code, spec text or a credential.
"""

from factory import slop

# Claude Code's name for the tools of the "context7" server in plugin/.mcp.json.
TOOL_PREFIX = "mcp__plugin_factory_context7__"
READERS = ("planner", "test-writer", "builder")
MAX_CHARS = 200


def is_lookup(tool: str) -> bool:
    """True for a tool of the documentation server."""
    return tool.startswith(TOOL_PREFIX)


def short_name(tool: str) -> str:
    """A lookup tool's own name, for the activity log; other tools keep theirs."""
    return tool.removeprefix(TOOL_PREFIX)


def question(tool_input: dict) -> str:
    """Everything a lookup would send, on one line."""
    return " ".join(" ".join(_texts(tool_input)).split())


def reason_to_deny(tool_input: dict) -> str | None:
    """Why this lookup must not be sent, or None when it may."""
    for text in _texts(tool_input):
        if any(pattern.search(text) for pattern in slop.CREDENTIALS.values()):
            return "a documentation lookup must not carry a credential"
        if len(text) > MAX_CHARS or "\n" in text.strip():
            return (
                f"a documentation lookup goes to an outside service: ask one question about the "
                f"library, on one line of at most {MAX_CHARS} characters, without code or spec text"
            )
    return None


def _texts(tool_input: dict) -> list[str]:
    return [str(value) for value in tool_input.values()]
