from backend.core.config import settings
from backend.services.gemini_client import call_provider


# Returned text starts with this marker when generation failed
ROADMAP_ERROR_PREFIX = "Roadmap generation failed"


def generate_career_roadmap(

    target_job,

    resume_skills,

    missing_skills

):

    try:

        prompt = f"""
You are an experienced career mentor.

Target Role:
{target_job}

Current Skills:
{resume_skills}

Missing Skills:
{missing_skills}

Create a realistic and practical learning roadmap.

Requirements:

1. Create a 30-Day Roadmap.

2. Divide into:
   Week 1
   Week 2
   Week 3
   Week 4

3. Include:
   - Skills to learn
   - Concepts to study
   - Mini projects
   - Resources to explore

4. Prioritize skills based on industry demand.

5. Focus on employability.

6. Suggest one portfolio project at the end.

Output should be structured and actionable.
"""

        return call_provider(prompt, settings.gemini_timeout_seconds)

    except Exception as e:

        return f"{ROADMAP_ERROR_PREFIX}: {type(e).__name__}"
