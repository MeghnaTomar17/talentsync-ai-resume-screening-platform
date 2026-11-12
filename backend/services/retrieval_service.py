"""
Retrieval Service

Semantic job retrieval (FAISS + Sentence Transformers) with an explicit
TF-IDF fallback. The active method is reported with every result so the
API never implies semantic retrieval ran when it did not.

FAISS and torch are native libraries. On some machines importing them
together crashes the Python process (see docs/BASELINE_AUDIT.md §7), which a
try/except cannot catch. Therefore FAISS is imported lazily and, before the
first use, a child process imports it; if that child crashes, this process
uses TF-IDF instead of crashing.
"""

import csv
import re
import subprocess
import sys
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Add parent directory to path for imports
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(ROOT))

from backend.core.config import settings
from backend.core.logger import logger

_PROBE_CODE = (
    "import faiss, numpy as np\n"
    "from sentence_transformers import SentenceTransformer\n"
    "index = faiss.IndexFlatIP(4)\n"
    "index.add(np.ones((1, 4), dtype='float32'))\n"
    "print('ok')\n"
)


def _embedding_model_state() -> str:
    """'loaded' or 'not_loaded' without importing torch just to find out."""
    module = sys.modules.get("matching.semantic_matcher")
    return "loaded" if module is not None and getattr(module, "_model", None) is not None else "not_loaded"


def _bounded(score: float) -> float:
    """Clamp a 0-100 similarity score (cosine can be slightly negative)."""
    if score != score:  # NaN
        return 0.0
    return round(max(0.0, min(100.0, float(score))), 2)


class RetrievalService:
    """Job retrieval and resume/job semantic scoring."""

    def __init__(self, index_dir: str = settings.faiss_index_dir,
                 backend: Optional[str] = None, probe: Optional[bool] = None):
        self.index_dir = Path(index_dir)
        self.backend = (backend or settings.retrieval_backend).lower()
        self.probe_enabled = settings.faiss_startup_probe if probe is None else probe
        self._lock = Lock()
        self._faiss_state = "not_checked"   # not_checked | available | unavailable | disabled
        self._index_state = "not_loaded"    # not_loaded | valid | invalid | missing
        self._reason: Optional[str] = None
        if self.backend not in {"faiss", "tfidf"}:
            raise ValueError("RETRIEVAL_BACKEND must be 'faiss' or 'tfidf'")
        if self.backend == "tfidf":
            self._faiss_state = "disabled"
            self._reason = "RETRIEVAL_BACKEND=tfidf"

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def _faiss_usable(self) -> bool:
        """Run the child-process probe once; cache the result."""
        if self._faiss_state in {"available", "unavailable", "disabled"}:
            return self._faiss_state == "available"
        with self._lock:
            if self._faiss_state != "not_checked":
                return self._faiss_state == "available"
            if not self.probe_enabled:
                self._faiss_state = "available"
                return True
            try:
                result = subprocess.run(
                    [sys.executable, "-c", _PROBE_CODE],
                    cwd=str(ROOT), capture_output=True, text=True, timeout=180,
                )
                ok = result.returncode == 0 and result.stdout.strip().endswith("ok")
                reason = None if ok else f"FAISS probe failed (exit code {result.returncode})"
            except Exception as exc:  # timeout, missing interpreter
                ok, reason = False, f"FAISS probe failed ({type(exc).__name__})"
            self._faiss_state = "available" if ok else "unavailable"
            self._reason = reason
            if ok:
                logger.info("faiss_probe ok")
            else:
                logger.error("faiss_probe failed reason=%s; using TF-IDF retrieval", reason)
            return ok

    def ensure_index(self) -> bool:
        """Load and validate the FAISS index (cached by faiss_retriever)."""
        if not self._faiss_usable():
            return False
        if self._index_state == "valid":
            return True
        try:
            from retrieval.faiss_retriever import _INDEX_CACHE, load_faiss_index
            key = str(self.index_dir.resolve())
            if key not in _INDEX_CACHE:
                _INDEX_CACHE[key] = load_faiss_index(self.index_dir)
            self._index_state = "valid"
            return True
        except FileNotFoundError as exc:
            self._index_state, self._reason = "missing", str(exc)
        except Exception as exc:
            self._index_state, self._reason = "invalid", f"{type(exc).__name__}: {exc}"
        logger.error("faiss_index_unavailable state=%s reason=%s", self._index_state, self._reason)
        return False

    def status(self, check: bool = False) -> Dict[str, Any]:
        """Readiness details. With check=True the probe and index validation run now."""
        if check and self.backend == "faiss":
            self.ensure_index()
        active = "faiss" if self._faiss_state == "available" and self._index_state == "valid" else (
            "unknown" if self._faiss_state == "not_checked" or (
                self._faiss_state == "available" and self._index_state == "not_loaded") else "tfidf"
        )
        return {
            "configured_backend": self.backend,
            "faiss": self._faiss_state,
            "index": self._index_state,
            "active_mode": active,
            "embedding_model": _embedding_model_state(),
            "jobs_dataset": "present" if settings.jobs_path.exists() else "missing",
            "reason": self._reason,
        }

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def retrieve_jobs(self, resume_text: str, k: int = 5) -> List[Dict[str, Any]]:
        """
        Top-k sample jobs for a (cleaned) resume text.

        Each job carries "retrieval_method": "faiss" or "tfidf".
        Empty text returns no jobs instead of arbitrary ones.
        """
        if not resume_text or not resume_text.strip():
            return []

        jobs, method = [], "tfidf"
        if self.backend == "faiss" and self.ensure_index():
            try:
                from retrieval.faiss_retriever import retrieve_top_jobs
                jobs = retrieve_top_jobs(resume_text, k=k, index_dir=self.index_dir)
                method = "faiss"
            except Exception as exc:
                logger.warning("faiss_retrieval_failed error=%s", type(exc).__name__)
                jobs = []
        if method == "tfidf":
            jobs = self._retrieve_jobs_with_tfidf(resume_text, k=k)
        logger.info("job_retrieval_completed method=%s requested=%s returned=%s", method, k, len(jobs))

        return [
            {
                "job_title": job["job_title"],
                "job_description": job["job_description"],
                "cleaned_description": job["cleaned_description"],
                "semantic_score": _bounded(job["similarity_score"] * 100),
                "index": job["index"],
                "retrieval_method": method,
            }
            for job in jobs
        ]

    def score_job_description_with_method(self, resume_text: str, job_description: str) -> Tuple[float, str]:
        """
        Semantic similarity (0-100) between a resume and a job description,
        plus the method used: "embedding" or "tfidf".
        """
        if not resume_text.strip() or not job_description.strip():
            return 0.0, "none"
        method = "tfidf"
        if self.backend == "faiss" and self._faiss_usable():
            try:
                from matching.semantic_matcher import calculate_semantic_similarity
                score = float(calculate_semantic_similarity(resume_text, job_description))
                method = "embedding"
            except Exception as exc:
                logger.warning("semantic_scoring_failed error=%s", type(exc).__name__)
        if method == "tfidf":
            vectors = TfidfVectorizer(stop_words="english").fit_transform([
                self._clean_for_tfidf(resume_text),
                self._clean_for_tfidf(job_description),
            ])
            score = float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0]) * 100
        score = _bounded(score)
        logger.info("job_description_scored method=%s score=%s", method, score)
        return score, method

    def score_job_description(self, resume_text: str, job_description: str) -> float:
        """Backward-compatible wrapper returning only the score."""
        return self.score_job_description_with_method(resume_text, job_description)[0]

    def get_best_match(self, resume_text: str) -> Optional[Dict[str, Any]]:
        jobs = self.retrieve_jobs(resume_text, k=1)
        return jobs[0] if jobs else None

    def _retrieve_jobs_with_tfidf(self, resume_text: str, k: int = 5) -> List[Dict[str, Any]]:
        """Keyword fallback over datasets/jobs.csv with the same return shape as FAISS."""
        jobs_path = settings.jobs_path
        if not jobs_path.exists():
            logger.error("jobs_dataset_missing path=%s", jobs_path)
            return []

        rows = []
        with open(jobs_path, newline="", encoding="utf-8") as jobs_file:
            for idx, row in enumerate(csv.DictReader(jobs_file)):
                description = row.get("Job Description", "")
                rows.append({
                    "index": idx,
                    "job_title": row.get("Job Title", "Unknown Role"),
                    "job_description": description,
                    "cleaned_description": self._clean_for_tfidf(description),
                })
        if not rows:
            return []

        corpus = [self._clean_for_tfidf(resume_text)] + [row["cleaned_description"] for row in rows]
        vectors = TfidfVectorizer(stop_words="english").fit_transform(corpus)
        scores = cosine_similarity(vectors[0:1], vectors[1:]).flatten()
        # Stable, deterministic order: score desc, then dataset row
        top_indices = sorted(range(len(rows)), key=lambda i: (-scores[i], i))[:k]

        results = []
        for idx in top_indices:
            job = rows[idx].copy()
            job["similarity_score"] = float(scores[idx])
            results.append(job)
        return results

    def _clean_for_tfidf(self, text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9+#.\s]", " ", str(text))).strip().lower()
