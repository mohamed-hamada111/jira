"""Skill loading for the Jira agent: the load_skill tool.

The model decides which skills to load by calling load_skill(name).
"""

from typing import Literal

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from prompts.jira.jira_prompt import SKILL_DESCRIPTIONS, SKILL_NAMES, render_skill


class _LoadSkillInput(BaseModel):
    name: Literal[SKILL_NAMES] = Field(description="Skill to load.")  


def _load_skill(name: str) -> str:
    return render_skill(name)  # `name` is already validated against SKILL_NAMES by the Literal


load_skill = StructuredTool.from_function(
    func=_load_skill,
    name="load_skill",
    description="Load the instructions for one Jira task type. Available: "
    + "; ".join(f"{n} ({SKILL_DESCRIPTIONS[n].rstrip('.')})" for n in SKILL_NAMES),
    args_schema=_LoadSkillInput,
)