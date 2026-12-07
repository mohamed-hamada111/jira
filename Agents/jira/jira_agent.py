"""Jira agent factory with LLM, middleware, and lifecycle logging."""

import time
from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv()

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphBubbleUp

from Agents.jira.jira_skills import load_skill
from integrations.jira.jiraclient import JiraClient
from middleware.Jira.jira_middleware import (
    ArgFixMiddleware,
    DeleteApprovalMiddleware,
    DiscoverParseMiddleware,
    ToolOutputCapMiddleware,
)
from prompts.jira.jira_prompt import JIRA_SYSTEM_PROMPT
from Scripts.logging import (
    log_header,
    log_info,
    log_success,
    log_warning,
    log_agent_start,
    log_agent_finish,
    log_agent_error,
)


MAX_LOOPS = LLM.MAX_LOOPS
CHECKPOINTER = InMemorySaver()

# Only these tools are bound to the model. Every bound tool's schema is sent on EVERY model call
# (~80% of the input tokens before this allowlist), and this agent has no use for the Confluence,
# Loom, Graph or people tools the MCP server also exposes. All other Jira operations remain
# reachable through discover + executeRead / executeWrite / executeDestructive.
JIRA_ALLOWED_TOOLS = {
    "discover",
    "executeRead",
    "executeWrite",
    "executeDestructive",
    "createJiraIssue",
    "editJiraIssue",
    "getJiraIssue",
    "searchJiraIssuesUsingJql",
    "transitionJiraIssue",
    "addOrEditJiraIssueComment",
}


def select_tools(all_tools: list) -> list:
    """Keep only the allowlisted tools; fall back to all tools if the server renamed them."""
    kept = [t for t in all_tools if t.name in JIRA_ALLOWED_TOOLS]
    missing = JIRA_ALLOWED_TOOLS - {t.name for t in kept}

    if not kept:
        log_warning("No allowlisted Jira tools found on the server; using ALL tools (high token cost).")
        return all_tools

    if missing:
        log_warning(f"Allowlisted tools not found on the server: {sorted(missing)}")

    return kept


@asynccontextmanager
async def build_jira_agent():
    """
    Build and yield the Jira agent.

    Manages:
        - LLM initialization
        - Jira MCP connection
        - Tool discovery
        - Middleware registration
        - Agent creation
        - Agent lifecycle logging
    """

    agent_name = "Jira Agent"
    start_time = time.perf_counter()

    log_header("JIRA AGENT INITIALIZATION")
    log_agent_start(agent_name)

    try:
        llm = LLM().get_llm()
        log_success("LLM initialized")

        log_info("Initializing Jira MCP client...")
        jira = JiraClient()

        async with jira.connect():
            all_tools = jira.get_tools()
            tools = select_tools(all_tools) + [load_skill]
            log_success(f"Jira tools registered: {len(tools)} ({len(all_tools)} discovered, incl. load_skill)")

            log_info("Configuring agent middleware...")

            # wrap_tool_call order: first = outermost. ArgFix runs first so the approval
            # gate sees the fixed args; ToolOutputCap is innermost so it only trims real results.
            middleware = [
                DiscoverParseMiddleware(),
                ArgFixMiddleware(),
                DeleteApprovalMiddleware(),
                ToolOutputCapMiddleware(),
                ModelCallLimitMiddleware(
                    run_limit=MAX_LOOPS,
                    exit_behavior="end",
                ),
            ]

            for item in middleware:
                log_info(f"Middleware registered: {item.__class__.__name__}")

            log_success(f"{len(middleware)} middleware components configured")
            log_info("Creating Jira agent...")

            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=JIRA_SYSTEM_PROMPT,
                middleware=middleware,
                checkpointer=CHECKPOINTER,
            )
            log_success("Jira agent created successfully")

            log_success("Jira agent is ready")
            log_info("Waiting for agent execution...")
            yield agent

    except GraphBubbleUp:
        # interrupt() inside a tool (delete approval): control flow, not a failure.
        raise

    except Exception as error:
        log_agent_error(agent_name, error)
        raise

    else:
        log_agent_finish(
            agent_name=agent_name,
            duration=time.perf_counter() - start_time,
        )

    finally: log_info("Jira agent lifecycle ended")