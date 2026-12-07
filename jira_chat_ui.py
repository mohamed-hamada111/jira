
import asyncio
import inspect
import json
import re
import shutil

import gradio as gr
from langgraph.types import Command

from Agents.jira.jira_agent import build_jira_agent
from integrations.jira.jiraauth import TOKEN_DIR
from utils.text import content_to_text

shutil.rmtree(TOKEN_DIR, ignore_errors=True)  # force a fresh Jira login each launch

AVAILABLE_MODELS = [
    "gpt-4o",
    "gpt-4o-mini",
    "claude-3-5-sonnet-latest",
    "claude-3-5-haiku-latest",
    "llama-3.3-70b-versatile",
    "mixtral-8x7b-32768",
    "openrouter/free",
    "cohere/north-mini-code:free",
    "google/gemini-2.5-flash",
    "anthropic/claude-3.5-sonnet",
    "z-ai/glm-5.3-flash",
    "qwen/qwen3.7-flash",
]

SUPPORTS_MODEL_CHOICE = "model_name" in inspect.signature(build_jira_agent).parameters

# session id -> [(interrupt id, kind)] waiting for the user's answer ("delete_approval" or "choice").
PENDING: dict[str, list[tuple]] = {}

# Only these exact replies approve a delete. Anything else rejects.
APPROVE_WORDS = {"yes", "y", "approve", "approved", "confirm", "yes delete", "yes, delete"}


def to_text(value) -> str:
    """Gradio messages may be str, dict ({"text": ...}) or a list of parts."""
    if isinstance(value, dict) and "text" in value:
        value = value["text"]
    return value if isinstance(value, str) else content_to_text(value, sep="")


def extract_final_answer(result) -> str:
    """Last AI message without tool calls."""
    for msg in reversed(result.get("messages", [])):
        if getattr(msg, "type", None) != "ai" or getattr(msg, "tool_calls", None):
            continue
        content = to_text(getattr(msg, "content", "")).strip()
        if content:
            return content
    return "The agent didn't return a final answer."


def format_approval(actions: list[dict]) -> str:
    lines = ["### ⚠️ Approval required", "The agent wants to **delete data in Jira**:", ""]
    for a in actions:
        lines.append(f"**`{a.get('name', 'delete')}`**")
        lines.append(f"```json\n{json.dumps(a.get('args') or {}, indent=2, default=str)}\n```")
    if not actions:
        lines.append("_(The pending action could not be displayed.)_")
    lines += ["", "Reply **yes** to approve. Any other reply cancels the delete."]
    return "\n".join(lines)


def format_choice(value: dict) -> str:
    lines = [f"### {value.get('question', 'Please choose an option.')}", ""]
    context = value.get("context") or {}
    if context:
        lines += [", ".join(f"{k}: `{v}`" for k, v in context.items()), ""]
    lines += [f"- {option}" for option in value.get("options", [])]
    lines += ["", "Reply with your choice. Any other reply cancels."]
    return "\n".join(lines)


def describe_interrupts(interrupts) -> tuple[list[tuple], str]:
    pending, blocks = [], []
    for intr in interrupts:
        value = getattr(intr, "value", intr)
        value = value if isinstance(value, dict) else {}
        kind = value.get("type", "delete_approval")
        pending.append((getattr(intr, "id", None), kind))
        blocks.append(
            format_choice(value) if kind == "choice"
            else format_approval(value.get("action_requests", []) or [])
        )
    return pending, "\n\n".join(blocks)


def is_approval(text: str) -> bool:
    return re.sub(r"[.!\s]+$", "", text.strip().lower()) in APPROVE_WORDS


def build_resume(pending: list[tuple], text: str):
    answers = [
        {"approved": is_approval(text)} if kind == "delete_approval" else {"choice": text}
        for _, kind in pending
    ]
    ids = [i for i, _ in pending]
    return dict(zip(ids, answers)) if ids and all(ids) else answers[0]


async def respond(message, history, model_choice=None, request: gr.Request = None):
    """Run the Jira agent; pause for delete approvals and questions."""
    sid = request.session_hash
    cfg = {"configurable": {"thread_id": f"jira-{sid}"}}  # one thread per browser session
    text = to_text(message).strip()
    if not text:
        return "Please type a message."

    kwargs = {"model_name": model_choice} if SUPPORTS_MODEL_CHOICE and model_choice else {}

    try:
        # Agent is rebuilt per message (fresh MCP session); the checkpointer is module-level,
        # so thread state and paused calls persist.
        async with build_jira_agent(**kwargs) as agent:
            if sid in PENDING:
                result = await agent.ainvoke(
                    Command(resume=build_resume(PENDING.pop(sid), text)), config=cfg
                )
            else:
                result = await agent.ainvoke(
                    {"messages": [{"role": "user", "content": text}]}, config=cfg
                )

            interrupts = result.get("__interrupt__")
            if interrupts:
                PENDING[sid], shown = describe_interrupts(interrupts)
                return shown

        return extract_final_answer(result)

    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(f"Jira agent error: {type(error).__name__}: {error}")
        return f"❌ **{type(error).__name__}**: {error}"


additional_inputs = []
if SUPPORTS_MODEL_CHOICE:
    additional_inputs.append(
        gr.Dropdown(
            choices=AVAILABLE_MODELS,
            value="cohere/north-mini-code:free",
            label="Model",
            info="LLM powering the agent for this request",
        )
    )

demo = gr.ChatInterface(
    fn=respond,
    title="🎫 Jira Assistant",
    description=(
        "Find, create, comment on, or update Jira issues in plain English. "
        "Deletes always ask for your approval first."
    ),
    additional_inputs=additional_inputs or None,
    examples=[
        ["Show me the 5 most recent issues"],
        ["Get details of Q1-4"],
        ["Show me the comments on Q1-4"],
        ["Create a bug in Q1: login button unresponsive on mobile"],
    ],
    fill_height=True,
    autofocus=True,
)

if __name__ == "__main__":
    demo.launch()