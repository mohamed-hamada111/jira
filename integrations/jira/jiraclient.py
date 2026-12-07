"""Async Jira MCP client with centralized execution logging."""

import time
from contextlib import asynccontextmanager

from langchain.mcp import MCPAdapter
from langgraph.errors import GraphBubbleUp

from integrations.jira.jiraauth import get_jira_client
from Scripts.logging import (
    log_error,
    log_header,
    log_info,
    log_success,
    log_warning,
)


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
        log_header("JIRA MCP CONNECTION")
        start_time = time.perf_counter()

        try:
            log_info("Establishing Jira MCP connection...")

            async with self.client as client:
                log_success("MCP client connected")

                async with MCPAdapter(client) as adapter:
                    log_info("Discovering available Jira tools...")

                    self.tools = await adapter.list_tools()
                    self.connected = True

                    log_success(
                        f"JiraClient connected successfully | "
                        f"{len(self.tools)} tools discovered"
                    )

                    try:
                        yield self

                    finally:
                        log_warning("Closing JiraClient connection...")
                        self._reset()

                        log_success(
                            f"JiraClient disconnected | "
                            f"Session duration: {time.perf_counter() - start_time:.2f}s"
                        )

        except GraphBubbleUp:
            # interrupt() raised by the agent while connected: the paused run resumes later.
            raise

        except Exception as error:
            self._reset()
            log_error(f"JiraClient connection failed: {error}")
            raise

    def get_tools(self):
        """Return discovered Jira tools."""
        if not self.connected:
            log_error("JiraClient is not connected")
            raise RuntimeError(
                "JiraClient is not connected. Use 'async with jira.connect()'."
            )

        log_info(f"Returning {len(self.tools)} discovered Jira tools")
        return self.tools