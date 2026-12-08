"""Jira agent factory with LLM, middleware, and lifecycle logging."""

import logging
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
from llm_factory.Shared_llm import LLMFactory

logger = logging.getLogger(__name__)

MAX_LOOPS = LLMFactory.MAX_LOOPS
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
        logger.warning("No allowlisted Jira tools found on the server; using ALL tools (high token cost).")
        return all_tools

    if missing:
        logger.warning(f"Allowlisted tools not found on the server: {sorted(missing)}")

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

    logger.info("JIRA AGENT INITIALIZATION")
    logger.info("Starting %s", agent_name)

    try:
        llm = LLMFactory().get_llm()
        logger.info("LLM initialized")

        logger.info("Initializing Jira MCP client...")
        jira = JiraClient()

        async with jira.connect():
            all_tools = jira.get_tools()
            tools = select_tools(all_tools) + [load_skill]
            logger.info(f"Jira tools registered: {len(tools)} ({len(all_tools)} discovered, incl. load_skill)")

            logger.info("Configuring agent middleware...")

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
                logger.info(f"Middleware registered: {item.__class__.__name__}")

            logger.info(f"{len(middleware)} middleware components configured")
            logger.info("Creating Jira agent...")

            agent = create_agent(
                model=llm,
                tools=tools,
                system_prompt=JIRA_SYSTEM_PROMPT,
                middleware=middleware,
                checkpointer=CHECKPOINTER,
            )
            logger.info("Jira agent created successfully")

            logger.info("Jira agent is ready")
            logger.info("Waiting for agent execution...")
            yield agent

    except GraphBubbleUp:
        # interrupt() inside a tool (delete approval): control flow, not a failure.
        raise

    except Exception:
        logger.exception("%s failed", agent_name)
        raise

    else:
        logger.info("%s finished in %.2fs", agent_name, time.perf_counter() - start_time)

    finally:
        logger.info("Jira agent lifecycle ended")