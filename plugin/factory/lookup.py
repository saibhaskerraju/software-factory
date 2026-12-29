"""Library documentation lookups: which agents may make them, and what they may send.

A lookup leaves the machine: Context7, Microsoft Learn or shadcn's registry answers it. So a
call may carry only a short question about a library, never code, spec text or a credential.
Components come from shadcn's own registry alone: anyone can publish another one.
"""

from factory import slop

# The servers in plugin/.mcp.json, and how Claude Code names a plugin server's tools.
SERVERS = ("context7", "microsoft-learn", "shadcn")
TOOL_PREFIXES = tuple(f"mcp__plugin_factory_{server}__" for server in SERVERS)
READERS = ("planner", "test-writer", "builder")
SHADCN = "mcp__plugin_factory_shadcn__"
SHADCN_READERS = ("planner", "builder")
SHADCN_REGISTRY = "@shadcn"
SHADCN_TOOLS = (
    "list_items_in_registries",
    "view_items_in_registries",
    "get_item_examples_from_registries",
)
MAX_CHARS = 200


def is_lookup(tool: str) -> bool:
    """True for a tool of a documentation server."""
    return tool.startswith(TOOL_PREFIXES)


def readers(tool: str) -> tuple[str, ...]:
    """The agents whose lookups with this tool run without asking a person."""
    return SHADCN_READERS if tool.startswith(SHADCN) else READERS


def short_name(tool: str) -> str:
    """A lookup tool's own name, for the activity log; other tools keep theirs."""
    for prefix in TOOL_PREFIXES:
        tool = tool.removeprefix(prefix)
    return tool


def question(tool_input: dict) -> str:
    """Everything a lookup would send, on one line."""
    return " ".join(" ".join(_texts(tool_input)).split())


def reason_to_deny(tool: str, tool_input: dict) -> str | None:
    """Why this lookup must not be sent, or None when it may."""
    if tool.startswith(SHADCN):
        return _shadcn_reason(short_name(tool), tool_input) or _text_reason(tool_input)
    return _text_reason(tool_input)


def _shadcn_reason(name: str, tool_input: dict) -> str | None:
    """Why a component lookup is not one of the three allowed, on shadcn's own registry."""
    if name not in SHADCN_TOOLS:
        return f"for shadcn components, use only: {', '.join(SHADCN_TOOLS)}"
    if name == "view_items_in_registries":
        items = tool_input.get("items") or []
        if items and all(str(item).startswith(f"{SHADCN_REGISTRY}/") for item in items):
            return None
        return f'name every component as "{SHADCN_REGISTRY}/<name>"; no other registry is allowed'
    if tool_input.get("registries") == [SHADCN_REGISTRY]:
        return None
    return f'pass registries: ["{SHADCN_REGISTRY}"]; no other registry is allowed'


def _text_reason(tool_input: dict) -> str | None:
    """Why the text of a lookup must stay on this machine, or None."""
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
