import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    jira_url = os.getenv("JIRA_URL")
    jira_email = os.getenv("JIRA_EMAIL")
    jira_token = os.getenv("JIRA_TK")
    jira_cloud_id = os.getenv("JIRA_CLOUD_ID")
    jira_mcp_url = os.getenv("JIRA_MCP_URL")


settings = Settings()
