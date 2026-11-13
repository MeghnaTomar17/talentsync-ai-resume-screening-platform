"""
Analysis Service

The single implementation of resume analysis and candidate ranking.
Every route that scores a resume (stateless /analyze_resume, persisted
candidate analyses, /rank_candidates) goes through this module, so all of
them use the same skill extraction, job-skill extraction, ATS formula and
explanation.
"""

from typing import Any, Dict, List, Optional

from backend.core.config import settings
from backend.core.exceptions import InvalidInputError
from backend.core.logger import logger
from matching.ats_scorer import SCORING_VERSION
from preprocessing.text_cleaner import advanced_clean_text

SAMPLE_JOB_DATA_NOTE = (
    "Job recommendations come from a static sample dataset (datasets/jobs.csv, 2,277 technology job "
    "descriptions in 15 role titles). They are not live vacancies."
)


def require_text(value: Optional[str], field_name: str) -> str:
    """Reject empty or whitespace-only text input."""
    if not value or not value.strip():
        raise InvalidInputError(f"{field_name} must not be empty", code="empty_text")
    return value


def reject_llm_extraction(enable_llm: bool) -> None:
    """
    Gemini skill extraction sends resume text to a third party. It stays
    disabled until an explicit, recorded user consent exists for it.
    """
    if enable_llm:
        raise InvalidInputError(
            "LLM skill extraction is not available: it would send resume text to Gemini "
            "and requires explicit consent. Use the deterministic extractor (enable_llm=false).",
            code="llm_extraction_not_allowed",
        )


TIE_BREAK = "ats_score desc, skill_overlap_score desc, semantic_score desc, candidate_id asc"


def ranking_key(ats_score: float, skill_overlap_score: float, semantic_score: float, candidate_id: str):
    """The one documented ordering for every ranking (see TIE_BREAK)."""
    return (-ats_score, -skill_overlap_score, -semantic_score, candidate_id)


class AnalysisService:
    """Resume-vs-job scoring shared by every analysis and ranking route."""

    def __init__(self, skill_service, retrieval_service, ats_service):
        self.skills = skill_service
        self.retrieval = retrieval_service
        self.ats = ats_service

    # ------------------------------------------------------------------
    # Core scoring
    # ------------------------------------------------------------------

    def score_against_job(self, cleaned_resume_text: str, resume_skill_result: Dict[str, Any],
                          job_description: str, semantic_score: float,
                          job_skills: Optional[List[str]] = None) -> Dict[str, Any]:
        """Score one resume against one job description."""
        resume_skills = resume_skill_result["extracted_skills"]
        if job_skills is None:
            job_skills = self.skills.extract_skills(job_description)["extracted_skills"]

        skill_comparison = self.ats.get_matched_missing_skills(resume_skills, job_skills)
        quality_report = self.ats.analyze_extraction_quality(cleaned_resume_text, resume_skills)
        skill_overlap_score = self.ats.calculate_skill_overlap_score(resume_skills, job_skills)
        ats_score = self.ats.calculate_ats_score(semantic_score, skill_overlap_score, quality_report["ats_score"])
        explanation = self.ats.explain_score(
            semantic_score, skill_overlap_score, quality_report["ats_score"], ats_score,
            skill_comparison, quality_report,
        )
        return {
            "job_skills": job_skills,
            "skill_comparison": skill_comparison,
            "quality_report": quality_report,
            "semantic_score": semantic_score,
            "skill_overlap_score": skill_overlap_score,
            "ats_score": ats_score,
            "score_breakdown": explanation["score_breakdown"],
            "explanation": explanation["explanation"],
        }

    # ------------------------------------------------------------------
    # Job recommendations
    # ------------------------------------------------------------------

    def recommendation_signals(self, resume_skills: List[str], job_description: str,
                               semantic_score: float, retrieval_method: Optional[str]) -> Dict[str, Any]:
        """
        Explainable signals for one recommended (sample) job: which of its
        skills the resume shows, which it lacks, and a plain-language reason.
        Uses the same skill extractor and skill-gap logic as the ATS score.
        """
        job_skills = self.skills.extract_skills(job_description)["extracted_skills"]
        comparison = self.ats.get_matched_missing_skills(resume_skills, job_skills)
        matched, missing = comparison["matched_skills"], comparison["missing_skills"]
        similarity = "semantic similarity" if retrieval_method == "faiss" else "keyword similarity"
        if job_skills:
            reason = (f"Your resume shows {len(matched)} of the {len(job_skills)} skills detected in this job"
                      + (f" ({', '.join(matched[:4])})" if matched else "")
                      + f"; {similarity} {round(semantic_score)}%.")
        else:
            reason = f"No specific skills were detected in this job description; {similarity} {round(semantic_score)}%."
        return {"matched_skills": matched, "missing_skills": missing, "match_explanation": reason}

    # ------------------------------------------------------------------
    # Candidate analysis
    # ------------------------------------------------------------------

    def analyze(self, resume_text: str, job_description: Optional[str] = None,
                job_title: Optional[str] = None) -> Dict[str, Any]:
        """
        Full analysis payload (the AnalyzeResumeData fields).

        Skills are extracted from the ORIGINAL text; retrieval and the quality
        report use the cleaned text.
        """
        require_text(resume_text, "resume_text")
        cleaned_resume_text = advanced_clean_text(resume_text)
        skill_result = self.skills.extract_skills(resume_text)

        jobs = self.retrieval.retrieve_jobs(cleaned_resume_text, k=settings.default_job_match_count)
        retrieval_method = jobs[0].get("retrieval_method") if jobs else None
        top_jobs = [
            {"job_title": j["job_title"], "job_description": j["job_description"],
             "semantic_score": j["semantic_score"], "source": "sample_dataset",
             **self.recommendation_signals(skill_result["extracted_skills"], j["job_description"],
                                           j["semantic_score"], retrieval_method)}
            for j in jobs
        ]

        provided_jd = job_description.strip() if job_description and job_description.strip() else None
        semantic_method = None
        if provided_jd:
            job_source = "provided"
            score, semantic_method = self.retrieval.score_job_description_with_method(
                cleaned_resume_text, advanced_clean_text(provided_jd)
            )
            best_job = {"job_title": job_title or "Provided job description",
                        "job_description": provided_jd, "semantic_score": score, "source": "provided"}
        elif jobs:
            job_source = "dataset"
            semantic_method = "embedding" if retrieval_method == "faiss" else "tfidf"
            best_job = dict(top_jobs[0])
        else:
            best_job = None
            job_source = "none"

        payload = {
            "extracted_skills": skill_result["extracted_skills"],
            "categorized_skills": skill_result["categorized_skills"],
            "skill_confidence": skill_result["confidence_score"],
            "skill_count": skill_result["skill_count"],
            "extraction_method": skill_result["extraction_method"],
            "skill_details": skill_result["skill_details"],
            "extractor_version": skill_result["extractor_version"],
            "vocabulary_version": skill_result["vocabulary_version"],
            "top_jobs": top_jobs,
            "job_source": job_source,
            "retrieval_method": retrieval_method,
            "semantic_method": semantic_method,
            "scoring_version": SCORING_VERSION,
            "job_data_note": SAMPLE_JOB_DATA_NOTE,
            "best_match": None,
            "matched_skills": [],
            "missing_skills": [],
            "partial_matches": [],
            "semantic_score": None,
            "skill_overlap_score": None,
            "ats_score": None,
            "quality_report": None,
            "score_breakdown": None,
            "explanation": [],
        }
        if best_job is None:
            payload["explanation"] = ["No job description was provided and no sample job could be matched."]
            return payload

        result = self.score_against_job(cleaned_resume_text, skill_result,
                                        best_job["job_description"], best_job["semantic_score"])
        best_job.update(skill_overlap_score=result["skill_overlap_score"], ats_score=result["ats_score"])
        payload.update(
            best_match=best_job,
            matched_skills=result["skill_comparison"]["matched_skills"],
            missing_skills=result["skill_comparison"]["missing_skills"],
            partial_matches=result["skill_comparison"]["partial_matches"],
            semantic_score=result["semantic_score"],
            skill_overlap_score=result["skill_overlap_score"],
            ats_score=result["ats_score"],
            quality_report=result["quality_report"],
            score_breakdown=result["score_breakdown"],
            explanation=result["explanation"],
        )
        return payload

    # ------------------------------------------------------------------
    # Recruiter job screening
    # ------------------------------------------------------------------

    def score_for_job(self, resume_text: str, job_text: str, required_skills: List[str],
                      preferred_skills: List[str]) -> Dict[str, Any]:
        """
        Score one resume against a recruiter's job with the same ATS formula
        as every other route. The skill-overlap component uses the
        recruiter-confirmed REQUIRED skills (or, when none are set, the
        skills detected in the job text); preferred skills are reported
        separately and never change the score.
        """
        require_text(resume_text, "resume_text")
        require_text(job_text, "job_description")
        cleaned = advanced_clean_text(resume_text)
        skill_result = self.skills.extract_skills(resume_text)
        job_skills = list(required_skills) or self.skills.extract_skills(job_text)["extracted_skills"]
        semantic_score, method = self.retrieval.score_job_description_with_method(cleaned, advanced_clean_text(job_text))
        result = self.score_against_job(cleaned, skill_result, job_text, semantic_score, job_skills=job_skills)
        preferred = self.ats.get_matched_missing_skills(skill_result["extracted_skills"], list(preferred_skills))
        return {
            "extracted_skills": skill_result["extracted_skills"],
            "skill_details": skill_result["skill_details"],
            "categorized_skills": skill_result["categorized_skills"],
            "job_skills": job_skills,
            "job_skills_source": "required" if required_skills else "detected",
            "matched_skills": result["skill_comparison"]["matched_skills"],
            "missing_skills": result["skill_comparison"]["missing_skills"],
            "partial_matches": result["skill_comparison"]["partial_matches"],
            "preferred_matched": preferred["matched_skills"],
            "preferred_missing": preferred["missing_skills"],
            "semantic_score": result["semantic_score"],
            "semantic_method": method,
            "skill_overlap_score": result["skill_overlap_score"],
            "quality_score": result["quality_report"]["ats_score"],
            "quality_report": result["quality_report"],
            "ats_score": result["ats_score"],
            "score_breakdown": result["score_breakdown"],
            "explanation": result["explanation"],
            "scoring_version": SCORING_VERSION,
            "extractor_version": skill_result["extractor_version"],
            "vocabulary_version": skill_result["vocabulary_version"],
        }

    # ------------------------------------------------------------------
    # Ranking
    # ------------------------------------------------------------------

    def rank(self, job_description: str, candidates: List[Dict[str, str]],
             job_title: Optional[str] = None) -> Dict[str, Any]:
        """
        Rank candidate resume texts against one job description.

        Ties are broken deterministically: higher ATS score, then higher
        skill overlap, then higher semantic score, then candidate_id (A-Z).
        """
        require_text(job_description, "job_description")
        job_skills = self.skills.extract_skills(job_description)["extracted_skills"]
        cleaned_jd = advanced_clean_text(job_description)

        scored = []
        methods = set()
        for candidate in candidates:
            require_text(candidate["resume_text"], f"resume_text for {candidate['candidate_id']}")
            cleaned = advanced_clean_text(candidate["resume_text"])
            skill_result = self.skills.extract_skills(candidate["resume_text"])
            semantic_score, method = self.retrieval.score_job_description_with_method(cleaned, cleaned_jd)
            methods.add(method)
            result = self.score_against_job(cleaned, skill_result, job_description, semantic_score,
                                            job_skills=job_skills)
            scored.append((candidate, skill_result, result))

        scored.sort(key=lambda item: ranking_key(
            item[2]["ats_score"], item[2]["skill_overlap_score"], item[2]["semantic_score"], item[0]["candidate_id"]))
        rankings = [
            {
                "rank": position,
                "candidate_id": candidate["candidate_id"],
                "ats_score": result["ats_score"],
                "semantic_score": result["semantic_score"],
                "skill_overlap_score": result["skill_overlap_score"],
                "quality_score": result["quality_report"]["ats_score"],
                "extracted_skills": skill_result["extracted_skills"],
                "matched_skills": result["skill_comparison"]["matched_skills"],
                "missing_skills": result["skill_comparison"]["missing_skills"],
                "partial_matches": result["skill_comparison"]["partial_matches"],
                "explanation": result["explanation"],
                "score_breakdown": result["score_breakdown"],
            }
            for position, (candidate, skill_result, result) in enumerate(scored, start=1)
        ]
        summary = self.ats.summarize_candidates(rankings)
        logger.info("candidates_ranked count=%s", len(rankings))
        return {
            "job_title": job_title or "Provided job description",
            "job_skills": job_skills,
            "candidates": rankings,
            "summary": summary,
            "semantic_method": "+".join(sorted(methods)) if methods else None,
            "scoring_version": SCORING_VERSION,
            "extractor_version": self.skills.versions()["extractor_version"],
            "vocabulary_version": self.skills.versions()["vocabulary_version"],
            "tie_break": TIE_BREAK,
        }
