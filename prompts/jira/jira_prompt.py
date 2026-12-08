

import os
from pathlib import Path

from dotenv import load_dotenv

from config.settings import settings

load_dotenv()
if not settings.jira_url:
    raise ValueError("JIRA_URL is missing. Add JIRA_URL=https://your-domain.atlassian.net to .env")
JIRA_URL = settings.jira_url.rstrip("/")  # a trailing slash would produce "//" in links
JIRA_CLOUD_ID = settings.jira_cloud_id
JIRA_MCP_URL = settings.jira_mcp_url
JIRA_EMAIL = settings.jira_email
JIRA_PROJECT_KEY = os.getenv("JIRA_PROJECT_KEY", "").strip()
JIRA_ACCOUNT_ID = settings.jira_account_id

SKILLS_DIR = Path(__file__).parent / "skills"
CORE_FILE = "core"

_PLACEHOLDERS = {
    "{JIRA_URL}": JIRA_URL,
    "{JIRA_CLOUD_ID}": str(JIRA_CLOUD_ID),
    "{JIRA_MCP_URL}": str(JIRA_MCP_URL),
    "{JIRA_EMAIL}": str(JIRA_EMAIL),
    "{JIRA_PROJECT_KEY}": JIRA_PROJECT_KEY or "none",
    "{JIRA_ACCOUNT_ID}": JIRA_ACCOUNT_ID or "none",
}


def _render(text: str) -> str:
    """Fill the known {PLACEHOLDERS}. Plain replace, so JSON/JQL braces in the text are safe."""
    for key, value in _PLACEHOLDERS.items():
        text = text.replace(key, value)
    return text


def _split_front_matter(raw: str) -> tuple[str, str]:
    """Return (description, body) for a skill file."""
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n")
    if not raw.startswith("---\n"): return "", raw.strip()

    head, _, body = raw[4:].partition("\n---\n")
    description = next(
        (line.split(":", 1)[1].strip() for line in head.splitlines() if line.startswith("description:")),
        "",
    )
    return description, body.strip()


def _load_skills() -> tuple[dict[str, str], dict[str, str]]:
    if not SKILLS_DIR.is_dir():
        raise FileNotFoundError(f"Jira skills folder not found: {SKILLS_DIR}")

    bodies, descriptions = {}, {}
    for path in sorted(SKILLS_DIR.glob("*.md")):
        if path.stem == CORE_FILE: continue
        description, body = _split_front_matter(path.read_text(encoding="utf-8"))
        bodies[path.stem] = _render(body)
        descriptions[path.stem] = description

    return bodies, descriptions


SKILLS, SKILL_DESCRIPTIONS = _load_skills()
SKILL_NAMES = tuple(SKILLS)


def skill_index() -> str:
    return "\n".join(f"- {name}: {SKILL_DESCRIPTIONS[name]}" for name in SKILL_NAMES)


def render_skill(name: str) -> str:
    """Text returned by load_skill. The header lets the pre-loader see what is already loaded."""
    return f"[skill: {name}]\n{SKILLS[name]}"


JIRA_SYSTEM_PROMPT = _render(
    (SKILLS_DIR / f"{CORE_FILE}.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip()
).replace("{SKILL_INDEX}", skill_index())