# ATS score weights (4 : 3 : 3). Kept as named constants so the score
# breakdown shown to users always uses the same numbers as the formula.
import math

SEMANTIC_WEIGHT = 0.4
SKILL_OVERLAP_WEIGHT = 0.3
QUALITY_WEIGHT = 0.3

# Identifies the formula and weights. Stored with every analysis; bump it
# whenever the formula, weights or a component definition changes.
SCORING_VERSION = "ats-1.0"

assert math.isclose(SEMANTIC_WEIGHT + SKILL_OVERLAP_WEIGHT + QUALITY_WEIGHT, 1.0)


def bounded_component(value):
    """
    A score component on the 0-100 scale.

    Missing (None), NaN or infinite inputs count as 0 so the final score is
    always a finite number; values are clamped to 0-100.
    """
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return max(0.0, min(100.0, value))


def calculate_skill_overlap(
    resume_skills,
    job_skills
):

    if len(job_skills) == 0:
        return 0

    matched_skills = set(
        resume_skills
    ).intersection(
        set(job_skills)
    )

    overlap_score = (
        len(matched_skills)
        /
        len(job_skills)
    ) * 100

    return round(
        overlap_score,
        2
    )


def calculate_resume_quality(
    resume_text
):

    score = 0

    word_count = len(
        resume_text.split()
    )

    if 300 <= word_count <= 1200:
        score += 40

    technical_keywords = [
        "project",
        "experience",
        "skill",
        "education",
        "developer"
    ]

    for keyword in technical_keywords:

        if keyword in resume_text:
            score += 10

    return min(score, 100)


def calculate_final_ats_score(
    semantic_score,
    skill_overlap_score,
    quality_score
):

    semantic_score = bounded_component(semantic_score)
    skill_overlap_score = bounded_component(skill_overlap_score)
    quality_score = bounded_component(quality_score)

    final_score = (
        semantic_score * SEMANTIC_WEIGHT
        +
        skill_overlap_score * SKILL_OVERLAP_WEIGHT
        +
        quality_score * QUALITY_WEIGHT
    )

    return round(final_score, 2)