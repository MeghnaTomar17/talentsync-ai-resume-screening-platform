"""
Roadmap Service — optional Career Roadmap (Google Gemini, consent required).

Only skills, skill gaps, the target role and the user's own optional
inputs (experience level, learning goals) are sent — never the resume
text. The model answers in a fixed JSON structure; links are removed (the
model cannot verify that a course exists, is current or is free), effort
is always labelled as an estimate, and the plan never changes any score.
"""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from backend.core.config import settings
from backend.services import gemini_client

ROADMAP_PROMPT_VERSION = "roadmap-2.0"
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.I)


class RoadmapStep(BaseModel):
    order: int = Field(ge=1, le=20)
    skill: str = Field(max_length=120)
    why_it_matters: str = Field(max_length=800)
    learning_sequence: List[str] = Field(default_factory=list, max_length=8)
    practice_activity: str = Field(max_length=800)
    estimated_effort: Optional[str] = Field(default=None, max_length=120)
    completion_criteria: List[str] = Field(default_factory=list, max_length=6)


class RoadmapOutput(BaseModel):
    goal: str = Field(max_length=500)
    summary: str = Field(max_length=1500)
    steps: List[RoadmapStep] = Field(min_length=1, max_length=10)
    notes: List[str] = Field(default_factory=list, max_length=8)


def _strip_links(value: Any) -> Any:
    if isinstance(value, str):
        return _URL.sub("", value).replace("()", "").strip()
    if isinstance(value, list):
        return [_strip_links(v) for v in value]
    if isinstance(value, dict):
        return {k: _strip_links(v) for k, v in value.items()}
    return value


def build_prompt(target: str, skills: List[str], missing: List[str], level: Optional[str], goals: Optional[str]) -> str:
    return f"""You are a practical career mentor. Create a realistic learning roadmap towards the target role.

Rules:
- Focus on the skill gaps listed below, in a sensible order (foundations first). Use at most 6 steps.
- For every step give: why it matters for the role, a short learning sequence (topics in order), one concrete
  practice project or exercise, and observable completion criteria.
- "estimated_effort" is optional; if given it must be a rough estimate such as "about 2-3 weeks part-time".
- Do NOT include links, URLs, course names presented as current, prices, or claims that something is free.
  Describe the kind of resource instead (e.g. "the official documentation", "a beginner tutorial").
- Do not repeat skills the person already has unless a deeper level is needed for the role; say so if you do.
- Do not infer anything about the person beyond the inputs below.

Return ONLY a JSON object:
{{"goal": str, "summary": str,
  "steps": [{{"order": int, "skill": str, "why_it_matters": str, "learning_sequence": [str],
              "practice_activity": str, "estimated_effort": str|null, "completion_criteria": [str]}}],
  "notes": [str]}}

TARGET ROLE: {target}
CURRENT SKILLS: {", ".join(skills) or "none detected"}
SKILL GAPS FOR THE TARGET JOB: {", ".join(missing) or "none detected"}
SELF-REPORTED EXPERIENCE LEVEL: {level or "not given"}
LEARNING GOALS (from the user): {goals or "not given"}
"""


def to_markdown(output: RoadmapOutput) -> str:
    lines = [f"# Goal: {output.goal}", output.summary, ""]
    for step in sorted(output.steps, key=lambda s: s.order):
        lines.append(f"# Step {step.order}: {step.skill}")
        lines.append(step.why_it_matters)
        lines += [f"- Learn: {item}" for item in step.learning_sequence]
        lines.append(f"- Practice: {step.practice_activity}")
        if step.estimated_effort:
            lines.append(f"- Estimated effort (rough estimate): {step.estimated_effort}")
        lines += [f"- Done when: {c}" for c in step.completion_criteria]
        lines.append("")
    return "\n".join(lines).strip()


class RoadmapService:
    """Service for career roadmap generation using Gemini."""

    def generate_roadmap(self, resume_skills: List[str], missing_skills: List[str],
                         target_role: Optional[str] = None, experience_level: Optional[str] = None,
                         learning_goals: Optional[str] = None) -> Dict[str, Any]:
        target = (target_role or "").strip() or "Career growth in the current field"
        prompt = build_prompt(target, resume_skills, missing_skills, experience_level, (learning_goals or "").strip()[:500])
        output = gemini_client.generate_json(prompt, RoadmapOutput, purpose="career_roadmap")
        output = RoadmapOutput.model_validate(_strip_links(output.model_dump()))
        steps = sorted(output.steps, key=lambda s: s.order)
        known = {s.lower() for s in resume_skills}
        return {
            "target_role": target,
            "roadmap": to_markdown(output),
            "recommendations": [f"{s.skill}: {s.practice_activity}" for s in steps][:8],
            "structured": {
                "goal": output.goal,
                "summary": output.summary,
                "steps": [{**s.model_dump(), "already_in_resume": s.skill.lower() in known} for s in steps],
                "notes": output.notes,
            },
            "model": settings.gemini_model,
            "prompt_version": ROADMAP_PROMPT_VERSION,
            "generated_at": datetime.now(timezone.utc),
        }
