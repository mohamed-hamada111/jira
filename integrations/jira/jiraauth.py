
from pathlib import Path
import logging

from fastmcp import Client
from fastmcp.client.auth import OAuth
from key_value.aio.stores.disk import DiskStore

from config.settings import settings

logger = logging.getLogger(__name__)
logger.info("Initializing Jira authentication")

# jiraauth.py is inside integrations/jira/
# parents[2] points to the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

TOKEN_DIR = PROJECT_ROOT / ".jira_oauth"


def get_jira_client() -> Client:
    if not settings.jira_mcp_url:
        raise ValueError(
            "JIRA_MCP_URL is missing. Check your .env configuration."
        )

    TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("Creating Jira MCP client")

    return Client(
        settings.jira_mcp_url,
        auth=OAuth(
            mcp_url=settings.jira_mcp_url,
            client_name="Jira Agent",
            token_storage=DiskStore(directory=str(TOKEN_DIR)),
        ),
    )
