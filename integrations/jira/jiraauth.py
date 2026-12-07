from pathlib import Path

from fastmcp import Client
from fastmcp.client.auth import OAuth
from key_value.aio.stores.disk import DiskStore

from config.settings import settings
from Scripts.logging import *


log_info(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
TOKEN_DIR = PROJECT_ROOT / ".jira_oauth"


def get_jira_client() -> Client:
    TOKEN_DIR.mkdir(parents=True, exist_ok=True)
    log_success("Jira Authorization Successful")
    return Client(
        settings.jira_mcp_url,
        auth=OAuth(
            mcp_url=settings.jira_mcp_url,
            client_name="Jira Agent",
            token_storage=DiskStore(directory=str(TOKEN_DIR)),
        ),

    )