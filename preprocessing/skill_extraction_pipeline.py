"""
Skill Extraction Pipeline

Deterministic skill extraction with evidence:

1. Rule-based extraction from the controlled vocabulary
   (preprocessing/regex_skill_extractor.py) - always used
2. Optional Gemini extraction - OFF by default; its suggestions are only
   kept when they map to the controlled vocabulary (no uncontrolled model
   output). Sends text to a third party, so callers must only enable it
   after explicit user consent.
3. Normalization to canonical names and categorization

Input must be the original extracted text, not cleaned text.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).resolve().parent.parent))

from preprocessing.regex_skill_extractor import EXTRACTOR_VERSION, extract_skill_details
from preprocessing.skill_categorizer import categorize_skill, categorize_skills
from preprocessing.skill_normalizer import VOCABULARY_VERSION, is_known_skill, normalize_skill


class SkillExtractionPipeline:
    """Rule-based skill extraction with optional, vocabulary-filtered LLM suggestions."""

    def __init__(self, enable_llm: bool = False):
        """
        Args:
            enable_llm: Also ask Gemini for skills (default False). Only enable
                        after the user has given explicit consent.
        """
        self.enable_llm = enable_llm

    def extract(self, text: str) -> Dict[str, Any]:
        """
        Extract skills from text.

        Returns a dictionary with:
        - extracted_skills: canonical skill names (order of first mention)
        - skill_details: per-skill evidence (see extract_skill_details)
        - categorized_skills: skills grouped by category
        - confidence_score: average rule weight (0-100), a heuristic
          indicator, not a calibrated probability
        - extraction_method: "regex", "regex+llm" or "none"
        - skill_count, extractor_version, vocabulary_version
        """
        details = extract_skill_details(text or "")
        methods = ["regex"] if details else []

        if self.enable_llm and text:
            # Imported only when needed so the deterministic pipeline does not
            # require the Gemini SDK or an API key.
            from preprocessing.llm_skill_extractor import extract_skills_with_llm

            known = {d["skill"] for d in details}
            added = False
            for raw_skill, _ in extract_skills_with_llm(text):
                canonical, _ = normalize_skill(raw_skill)
                if is_known_skill(canonical) and canonical not in known:
                    details.append({
                        "skill": canonical,
                        "category": categorize_skill(canonical),
                        "method": "llm",
                        "section": None,
                        "evidence": None,
                        "evidence_type": "llm_suggestion",
                        "mentions": 0,
                        "aliases": [raw_skill],
                    })
                    known.add(canonical)
                    added = True
            if added:
                methods.append("llm")

        weights = {"alias": 0.9, "case_sensitive": 0.85, "list_only": 0.8, "context": 0.75, "llm": 0.6}
        skills = [d["skill"] for d in details]
        confidence = sum(weights[d["method"]] for d in details) / len(details) if details else 0.0

        return {
            "extracted_skills": skills,
            "skill_details": details,
            "categorized_skills": categorize_skills(skills),
            "confidence_score": round(confidence * 100, 2),
            "extraction_method": "+".join(methods) if methods else "none",
            "skill_count": len(skills),
            "extractor_version": EXTRACTOR_VERSION,
            "vocabulary_version": VOCABULARY_VERSION,
        }

    def extract_simple(self, text: str) -> List[str]:
        """Return just the list of canonical skill names."""
        return self.extract(text)["extracted_skills"]


# ---------------------------------------------------
# CONVENIENCE FUNCTIONS
# ---------------------------------------------------

def extract_skills(text: str, enable_llm: bool = False) -> Dict[str, Any]:
    """
    Main entry point for skill extraction.

    enable_llm defaults to False: resume text must never reach a third-party
    model unless the caller has the user's explicit consent.
    """
    return SkillExtractionPipeline(enable_llm=enable_llm).extract(text)


def extract_skills_simple(text: str) -> List[str]:
    """Deterministic extraction returning just a list of canonical skill names."""
    return SkillExtractionPipeline(enable_llm=False).extract_simple(text)
