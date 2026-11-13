"""
Job-description parser (deterministic rules, no LLM).

Turns a pasted job description into SUGGESTED structured requirements that
the recruiter reviews and corrects before saving. Nothing here is treated
as final: required and preferred skills are kept separate, experience is
only reported when a number of years is stated, and education only when a
degree is explicitly mentioned.

Skills come from the same extractor used for resumes (via the `extract`
callable), so job and resume skills share one vocabulary.
"""

import re
from typing import Any, Callable, Dict, List, Optional, Tuple

JD_PARSER_VERSION = "jd-parser-1.0"

_HEADING_MAX_WORDS = 7

_PREFERRED_HEADINGS = re.compile(
    r"\b(preferred|nice[\s-]to[\s-]have|good[\s-]to[\s-]have|bonus|desirable|desired|plus points?|optional)\b", re.I)
_REQUIRED_HEADINGS = re.compile(
    r"\b(requirements?|required|must[\s-]have|qualifications?|what you('ll)? need|what we('re)? looking for|"
    r"skills|technical skills|key skills|who you are|essential)\b", re.I)
_RESPONSIBILITY_HEADINGS = re.compile(
    r"\b(responsibilities|what you('ll)? do|duties|your role|the role|day[\s-]to[\s-]day|key tasks)\b", re.I)
# A single line that marks its own skills as preferred, e.g. "Kafka is a plus"
_PREFERRED_LINE = re.compile(
    r"\b(preferred|nice[\s-]to[\s-]have|good[\s-]to[\s-]have|is a plus|are a plus|a plus|bonus|desirable|ideally)\b", re.I)

_RANGE_YEARS = re.compile(r"\b(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
_MIN_YEARS = re.compile(r"\b(?:at least|minimum(?: of)?|min\.?)?\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
_EDUCATION = re.compile(
    r"\b(bachelor'?s?|master'?s?|b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|mca|bca|ph\.?\s?d|doctorate|degree)\b", re.I)
_WORK_MODES = (("remote", re.compile(r"\b(fully remote|remote[\s-]first|remote)\b", re.I)),
               ("hybrid", re.compile(r"\bhybrid\b", re.I)),
               ("onsite", re.compile(r"\b(on[\s-]?site|in[\s-]office|work from office)\b", re.I)))
_LOCATION_LINE = re.compile(r"^\s*(?:location|based in|office)\s*[:\-]\s*(.{2,120})$", re.I)
_LEVELS = (("intern", r"\bintern(ship)?\b"), ("principal", r"\bprincipal\b"), ("lead", r"\b(lead|staff)\b"),
           ("senior", r"\b(senior|sr\.?)\b"), ("junior", r"\b(junior|jr\.?|entry[\s-]level|graduate|fresher)\b"),
           ("mid", r"\b(mid[\s-]level|intermediate)\b"))
_BULLET = re.compile(r"^\s*(?:[-*•▪◦·]|\d+[.)])\s+")


def _is_heading(line: str) -> bool:
    stripped = line.strip().rstrip(":").strip()
    if not stripped or _BULLET.match(line):
        return False
    return len(stripped.split()) <= _HEADING_MAX_WORDS and (line.strip().endswith(":") or stripped.isupper()
                                                            or stripped.istitle() or len(stripped.split()) <= 4)


def _section_kind(heading: str) -> Optional[str]:
    if _PREFERRED_HEADINGS.search(heading):
        return "preferred"
    if _RESPONSIBILITY_HEADINGS.search(heading):
        return "responsibilities"
    if _REQUIRED_HEADINGS.search(heading):
        return "required"
    return None


def split_sections(text: str) -> List[Tuple[Optional[str], str]]:
    """(kind, line) pairs; kind is the section the line belongs to (None = unclassified)."""
    kind: Optional[str] = None
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _is_heading(raw):
            detected = _section_kind(line)
            if detected:
                kind = detected
                # "Nice to have: Kafka, Redis" — a heading with content on the same line
                rest = line.split(":", 1)[1].strip() if ":" in line else ""
                if rest:
                    out.append((kind, rest))
                continue
            if line.endswith(":"):
                kind = None  # a different, unrecognised section starts
                continue
        out.append((kind, line))
    return out


def _experience(text: str) -> Dict[str, Any]:
    """Years of experience only when a number is stated next to the word experience."""
    for line in text.splitlines():
        if not re.search(r"experience|exp\.", line, re.I):
            continue
        match = _RANGE_YEARS.search(line)
        if match:
            low, high = sorted((int(match.group(1)), int(match.group(2))))
            return {"min_years": low, "max_years": high, "evidence": line.strip()[:200]}
        match = _MIN_YEARS.search(line)
        if match:
            return {"min_years": int(match.group(1)), "max_years": None, "evidence": line.strip()[:200]}
    return {"min_years": None, "max_years": None, "evidence": None}


def parse_job_description(description: str, title: Optional[str],
                          extract: Callable[[str], List[str]]) -> Dict[str, Any]:
    """
    Suggested structure for a job description.

    `extract(text)` must return canonical skill names for a piece of text.
    """
    description = description or ""
    lines = split_sections(description)
    has_sections = any(kind in ("required", "preferred") for kind, _ in lines)

    required, preferred, responsibilities = [], [], []
    for kind, line in lines:
        skills = extract(line)
        if kind == "responsibilities":
            if _BULLET.match(line) or len(line.split()) >= 4:
                responsibilities.append(_BULLET.sub("", line).strip()[:300])
            target = preferred if _PREFERRED_LINE.search(line) else required
        elif kind == "preferred" or _PREFERRED_LINE.search(line):
            target = preferred
        else:
            target = required
        for skill in skills:
            if skill not in target:
                target.append(skill)
    preferred = [s for s in preferred if s not in required]

    education = [_BULLET.sub("", line).strip()[:200] for line in description.splitlines() if _EDUCATION.search(line)][:5]
    work_mode = next((mode for mode, pattern in _WORK_MODES if pattern.search(description)), None)
    location = next((m.group(1).strip() for m in (_LOCATION_LINE.match(l) for l in description.splitlines()) if m), None)
    level_source = f"{title or ''}\n{description[:300]}"
    role_level = next((level for level, pattern in _LEVELS if re.search(pattern, level_source, re.I)), None)

    notes = []
    if not has_sections:
        notes.append("No 'requirements' or 'preferred' headings were found, so every detected skill is suggested as "
                     "required. Move skills to preferred where appropriate.")
    experience = _experience(description)
    if experience["min_years"] is None:
        notes.append("No years of experience were stated; none is suggested.")
    return {
        "title": (title or "").strip() or None,
        "required_skills": required,
        "preferred_skills": preferred,
        "responsibilities": responsibilities[:15],
        "min_experience_years": experience["min_years"],
        "max_experience_years": experience["max_years"],
        "experience_evidence": experience["evidence"],
        "education": education,
        "work_mode": work_mode,
        "location": location,
        "role_level": role_level,
        "method": "rules",
        "parser_version": JD_PARSER_VERSION,
        "notes": notes,
    }
