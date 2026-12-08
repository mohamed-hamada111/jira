
"""Async Jira MCP client with centralized execution logging."""

import logging
import time
from contextlib import asynccontextmanager

from langchain.mcp import MCPAdapter
from langgraph.errors import GraphBubbleUp

from integrations.jira.jiraauth import get_jira_client

logger = logging.getLogger(__name__)


class JiraClient:
    """Async Jira MCP client with centralized execution logging."""

    def __init__(self, client=None):
        self.client = client or get_jira_client()
        self.tools = []
        self.connected = False

    def _reset(self):
        self.connected = False
        self.tools = []

    @asynccontextmanager
    async def connect(self):
        """Connect to the Jira MCP server and discover its tools."""

        logger.info("========== JIRA MCP CONNECTION ==========")
        start_time = time.perf_counter()

        try:
            logger.info("Establishing Jira MCP connection...")

            async with self.client as client:
                logger.info("MCP client connected")

                async with MCPAdapter(client) as adapter:
                    logger.info("Discovering available Jira tools...")

                    self.tools = await adapter.list_tools()
                    self.connected = True

                    logger.info(
                        "JiraClient connected successfully | "
                        "%s tools discovered",
                        len(self.tools),
                    )

                    try:
                        yield self

                    finally:
                        logger.info("Closing JiraClient connection...")
                        self._reset()

                        duration = time.perf_counter() - start_time
                        logger.info(
                            "JiraClient disconnected | "
                            "Session duration: %.2fs",
                            duration,
                        )

        except GraphBubbleUp:
            # Preserve LangGraph interrupts.
            self._reset()
            raise

        except Exception:
            self._reset()
            logger.exception("JiraClient connection failed")
            raise

    def get_tools(self):
        """Return discovered Jira tools."""

        if not self.connected:
            logger.error("JiraClient is not connected")
            raise RuntimeError(
                "JiraClient is not connected. "
                "Use 'async with jira.connect()'."
            )

        logger.info("Returning %s discovered Jira tools", len(self.tools))
        return self.tools
