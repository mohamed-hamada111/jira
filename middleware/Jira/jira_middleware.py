"""Middleware for the Jira agent.

Classes, in the order the agent runs them (see Agents/jira/jira_agent.py):

    DiscoverParseMiddleware    shrinks raw `discover` results before the model sees them
    ArgFixMiddleware           repairs tool-call arguments in code (cloudId, sprint)
    DeleteApprovalMiddleware   asks the user before any delete
    ToolOutputCapMiddleware    truncates oversized tool results
"""

import json
import re
from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState
from langchain_core.messages import ToolMessage
from langgraph.types import interrupt

from config.settings import settings
from utils.text import content_to_text


# helpers

def tool_msg(call: dict, content: str) -> ToolMessage:
    """Build the ToolMessage that answers `call` (used when a gate answers instead of the tool)."""
    return ToolMessage(content=content, tool_call_id=call["id"], name=call.get("name"))


class _GateMiddleware(AgentMiddleware):
    """Base for middleware that can answer a tool call itself instead of running the tool.

    Subclasses implement `_gate(request)`: return a ToolMessage to short-circuit the call,
    or None to let it run. The sync and async wrappers are defined once, here.
    """

    def _gate(self, request) -> ToolMessage | None:
        raise NotImplementedError

    def wrap_tool_call(self, request, handler):
        blocked = self._gate(request)
        return blocked if blocked is not None else handler(request)

    async def awrap_tool_call(self, request, handler):
        blocked = self._gate(request)
        return blocked if blocked is not None else await handler(request)


# 1. discover results

class DiscoverParseMiddleware(AgentMiddleware):
    """Replaces raw `discover` results with a compact version (~14k chars -> ~2k).

    The raw result is a JSON object followed by a plain-text "also matched ..." tail, so it is
    NOT valid JSON as a whole. We decode only the leading JSON object (raw_decode) and read the
    tail separately.
    """

    MAX_DISCOVER_TOOLS = 2        # operations shown in full
    MAX_DESC_CHARS = 220          # operation description
    MAX_INPUT_DESC_CHARS = 120    # description of a required input
    MAX_OTHER_NAMES = 10          # names of other matches (no inputs)
    SKIP_INPUTS = {"cloudId"}     # always passed top-level, explained once in the header

    _MORE_RE = re.compile(r"^\s{2}(\w+)\s+[\u2014-]", re.M)   # "  name â€” summary" lines in the tail

    @staticmethod
    def _short(text: Any, limit: int) -> str:
        """First sentence of `text`, whitespace-collapsed, cut to `limit` chars."""
        text = " ".join(str(text or "").split())
        first = re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]
        return first if len(first) <= limit else first[: limit - 1].rstrip() + "\u2026"

    def _parse(self, content: Any) -> str:
        """Compact one raw discover result; return it unchanged if it can't be parsed."""
        text = content_to_text(content, sep="").lstrip()

        try: data, end = json.JSONDecoder().raw_decode(text)
        except json.JSONDecodeError: return text
        tail = text[end:]

        if isinstance(data, dict):   ops = data.get("results") or data.get("data", {}).get("results") or []
        elif isinstance(data, list): ops = data
        else: return text

        ops = [o for o in ops if isinstance(o, dict) and o.get("name")]
        if not ops: return "No operations found."

        shown = ops[: self.MAX_DISCOVER_TOOLS]
        lines = [
            f"Found {len(ops)} operations (showing {len(shown)}). "
            f"Call as <gateway>(name=<operation>, cloudId=<top-level>, inputs={{...}}):"
        ]

        for i, op in enumerate(shown, 1):
            lines.append(f"{i}. {op['name']}  [gateway: {op.get('executeTool', 'executeRead')}]")
            lines.append(f"   {self._short(op.get('description'), self.MAX_DESC_CHARS)}")

            optional = []
            for inp in op.get("inputs", []):
                if inp.get("name") in self.SKIP_INPUTS: continue

                if inp.get("required"):   # required inputs get their own line
                    enum = f" Allowed: {inp['enum']}" if "enum" in inp else ""
                    desc = self._short(inp.get("description"), self.MAX_INPUT_DESC_CHARS)
                    lines.append(f"   - {inp.get('name')} ({inp.get('type')}, required): {desc}{enum}")
                else:                     # optional inputs are squeezed onto one line
                    allowed = "{" + "|".join(map(str, inp["enum"])) + "}" if "enum" in inp else ""
                    optional.append(f"{inp.get('name')}({inp.get('type')}){allowed}")

            if optional: lines.append("   Optional: " + ", ".join(optional))
            lines.append("")

        # Other matches from the text tail: names only.
        shown_names = {o["name"] for o in shown}
        others = [n for n in self._MORE_RE.findall(tail) if n not in shown_names]
        if others:
            lines.append(
                "Also matched (names only; re-run discover with a narrower query for inputs): "
                + ", ".join(others[: self.MAX_OTHER_NAMES])
            )

        return "\n".join(lines).rstrip()

    def before_model(self, state: AgentState, runtime) -> dict | None:
        """Compact every discover result that hasn't been compacted yet."""
        pending = [
            m for m in state["messages"]
            if isinstance(m, ToolMessage) and m.name == "discover" and not m.additional_kwargs.get("parsed")
        ]
        if not pending: return None

        return {"messages": [
            m.model_copy(update={
                "content": self._parse(m.content),
                "additional_kwargs": {**m.additional_kwargs, "parsed": True},  # mark: never parse twice
            })
            for m in pending
        ]}


# 2. argument fixes

class ArgFixMiddleware(AgentMiddleware):
    """Fixes tool-call arguments in code instead of spending prompt tokens and retries on them.

    1. cloudId: always a TOP-LEVEL argument (the model often forgets it, and the first call
       then fails with "Failed to fetch cloud ID").
    2. Sprint on create: the model sends additional_fields.Sprint = {"name": ...}, which Jira
       rejects (customfield_10020 "[object Object]"). createJiraIssue takes `assignToSprint`
       (a sprint name or "active") directly, so the value is moved there.
    3. Newlines: the model sometimes double-escapes line breaks, so text fields reach Jira with a
       literal backslash-n instead of a real newline. Those are turned into real newlines.
    """

    CLOUD_ID_TOOLS = {
        "executeRead", "executeWrite", "executeDestructive",
        "createJiraIssue", "editJiraIssue", "getJiraIssue",
        "searchJiraIssuesUsingJql", "transitionJiraIssue", "addOrEditJiraIssueComment",
    }
    SPRINT_KEYS = ("Sprint", "sprint")
    TEXT_FIELDS = ("description", "body", "comment", "commentBody")

    @staticmethod
    def _tool_params(request) -> set[str] | None:
        """Parameter names of the tool being called, or None if the request doesn't expose them."""
        tool = getattr(request, "tool", None)
        try: return set((tool.args or {}).keys()) if tool is not None else None
        except Exception: return None

    @staticmethod
    def _sprint_name(value: Any) -> str | None:
        """Sprint name from "Sprint 1", {"name": "Sprint 1"} or [{"name": "Sprint 1"}]."""
        if isinstance(value, list): value = value[0] if value else None
        if isinstance(value, dict): value = value.get("name")
        return (str(value).strip() if value is not None else "") or None

    def _fix(self, request):
        """Return the request with fixed arguments (or the same request if nothing needed fixing)."""
        call = request.tool_call
        name = call.get("name")
        args = dict(call.get("args") or {})
        params = self._tool_params(request)
        changed = False

        # 1. cloudId (only for tools that take it)
        accepts_cloud = ("cloudId" in params) if params is not None else name in self.CLOUD_ID_TOOLS
        if accepts_cloud and not args.get("cloudId"):
            inner = args.get("inputs")
            inner_id = inner.get("cloudId") if isinstance(inner, dict) else None
            args["cloudId"] = inner_id or settings.jira_cloud_id
            changed = True

        # 2. additional_fields.Sprint -> assignToSprint (create only)
        if name == "createJiraIssue" and (params is None or "assignToSprint" in params):
            extra = args.get("additional_fields")
            if isinstance(extra, dict):
                extra = dict(extra)
                for key in self.SPRINT_KEYS:
                    if key in extra:
                        sprint = self._sprint_name(extra.pop(key))
                        if sprint and not args.get("assignToSprint"): args["assignToSprint"] = sprint
                        changed = True
                if extra: args["additional_fields"] = extra
                else:     args.pop("additional_fields", None)

        # 3. literal "\\n" -> real newline (only when the text has no real newline at all)
        for key in self.TEXT_FIELDS:
            value = args.get(key)
            if isinstance(value, str) and "\n" not in value and "\\n" in value:
                args[key] = value.replace("\\n", "\n")
                changed = True

        if not changed: return request

        try: return request.override(tool_call={**call, "args": args})
        except AttributeError:
            call["args"] = args   # older langchain: mutate in place
            return request

    def wrap_tool_call(self, request, handler):
        return handler(self._fix(request))

    async def awrap_tool_call(self, request, handler):
        return await handler(self._fix(request))


# 3. delete approval

class DeleteApprovalMiddleware(_GateMiddleware):
    """Pauses for human approval, but only when the operation is a delete."""

    GATEWAY = "executeDestructive"
    DELETE_WORDS = ("delete", "remove", "destroy", "purge")
    STRICT_APPROVAL = False   # True: ask for every destructive call that isn't a known-safe action
    SAFE_ACTIONS = {"create", "update", "start", "close", "complete", "get", "read", "list", "search"}

    def _gate(self, request) -> ToolMessage | None:
        call = request.tool_call
        if call.get("name") != self.GATEWAY: return None   # only gateway calls

        args = call.get("args") or {}
        op = str(args.get("name", "")).lower()
        inputs = args.get("inputs")
        inputs = inputs if isinstance(inputs, dict) else {}
        action = str(inputs.get("action") or inputs.get("operation") or "").lower()

        is_delete = any(word in op or word in action for word in self.DELETE_WORDS)
        is_unsafe = self.STRICT_APPROVAL and action not in self.SAFE_ACTIONS
        if not (is_delete or is_unsafe): return None

        decision = interrupt({
            "type": "delete_approval",
            "action_requests": [{
                "name": args.get("name", call.get("name")),
                "args": inputs,
                "description": f"{op} {action}".strip(),
            }],
        })
        if isinstance(decision, dict) and decision.get("approved") is True: return None

        return tool_msg(call, "REJECTED by the user. Nothing was deleted. Do not retry.")


# 4. output cap

class ToolOutputCapMiddleware(AgentMiddleware):
    """Truncates oversized tool results so one big response can't bloat every later model call.

    Skipped: `discover` (DiscoverParseMiddleware needs the full JSON to compact it) and error
    results (their repairHint is usually at the end).
    """

    MAX_CHARS = 4000
    SKIP_TOOLS = {"discover"}
    NOTE = "\n...[truncated {cut} chars; narrow the request (fewer fields, smaller limit, tighter JQL) to see more]"

    def _cap(self, request, result):
        if not isinstance(result, ToolMessage): return result
        if request.tool_call.get("name") in self.SKIP_TOOLS: return result
        if getattr(result, "status", None) == "error": return result

        text = content_to_text(result.content, sep="")
        if len(text) <= self.MAX_CHARS: return result

        cut = len(text) - self.MAX_CHARS
        # The model sees the truncated text; the orchestrator reads the full JSON from raw_content.
        return result.model_copy(update={
            "content": text[: self.MAX_CHARS] + self.NOTE.format(cut=cut),
            "additional_kwargs": {**result.additional_kwargs, "raw_content": text},
        })

    def wrap_tool_call(self, request, handler):
        return self._cap(request, handler(request))

    async def awrap_tool_call(self, request, handler):
        return self._cap(request, await handler(request))