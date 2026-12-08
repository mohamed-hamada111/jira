import os

from dotenv import load_dotenv

load_dotenv()


class Settings:
    jira_url = os.getenv("JIRA_URL")
    jira_email = os.getenv("JIRA_EMAIL")
    jira_token = os.getenv("JIRA_TK")
    jira_cloud_id = os.getenv("JIRA_CLOUD_ID")

    jira_mcp_url = os.getenv("JIRA_MCP_URL")
    jira_mcp_token=os.getenv('JIRA_MCP_TOKEN')
    jira_api_tk=os.getenv('JIRA_API_TK')
    jira_cloud_id = os.getenv("JIRA_CLOUD_ID")
    jira_account_id = os.getenv("JIRA_ACCOUNT_ID")

    # LLM provider credentials (only the selected provider's credentials are required).
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
    AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
    AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT")

settings = Settings()
