"""
Rule-based Skill Extractor

Finds skills from the controlled vocabulary (preprocessing/skill_normalizer.py)
in resume or job-description text and records evidence for every match.

How a skill can be matched (the "method" of a mention):

- alias           unambiguous alias, matched case-insensitively as a whole token
                  ("Python", "node.js", "scikit learn")
- list_only       ambiguous alias accepted only as an item of a list, exact case
                  ("Languages: C, C++, R", "Web servers: Apache, Nginx")
- case_sensitive  ambiguous alias accepted only in its exact technology spelling
                  ("REST APIs", "ML")
- context         ambiguous alias accepted only with technical context
                  (see CONTEXT_ALIASES in skill_normalizer.py and _has_context())

Overlapping matches are resolved longest-first, so "React Native" does not
also produce "React" and "Apache Spark" does not also produce "Apache".

The extractor must receive the ORIGINAL extracted text. Cleaned text
(lower-cased, symbols removed) destroys skills such as C++, C#, .NET and
Node.js and removes the case information the ambiguity rules rely on.
"""

import re
from typing import Dict, List, Optional, Tuple

from preprocessing.skill_categorizer import categorize_skill
from preprocessing.skill_normalizer import (
    AMBIGUOUS_ALIASES,
    CANONICAL_SKILLS,
    CASE_SENSITIVE_ALIASES,
    CONTEXT_ALIASES,
    CONTEXT_ALLOWED_FOLLOWERS,
    LIST_ONLY_ALIASES,
    SKILL_ALIASES,
)

EXTRACTOR_VERSION = "2.0.0"

# Characters that make a token continue (so "c" does not match inside "c++")
_TOKEN_CHARS = "A-Za-z0-9+#"

# Prepositions that introduce a tool: "in Go", "using Excel", "with Flask"
_TOOL_PREPOSITION = re.compile(r"(?:\b(?:in|using|with|via|on|into)\s+)$", re.IGNORECASE)

# How far (characters, same line) another technical skill may be to give context
_CONTEXT_WINDOW = 50

# Categories that do not count as technical context
_NON_TECHNICAL_CATEGORIES = {"Soft Skills", "Uncategorized"}

# Section headings (normalised name -> heading spellings)
SECTION_HEADINGS = {
    "summary": ["summary", "professional summary", "executive summary", "profile", "objective", "career objective", "about me"],
    "skills": ["skills", "technical skills", "key skills", "core skills", "skills summary", "summary of skills",
               "core qualifications", "core competencies", "competencies", "highlights", "technologies", "tools"],
    "experience": ["experience", "work experience", "professional experience", "employment history",
                   "work history", "employment", "relevant experience", "internships"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "education": ["education", "education and training", "academic background", "qualifications"],
    "certifications": ["certifications", "certificates", "licenses", "licenses and certifications", "courses"],
}


# ------------------------------------------------------------------
# Patterns
# ------------------------------------------------------------------

def _alias_pattern(alias: str) -> str:
    """
    Whole-token pattern for an alias (used with re.IGNORECASE).

    A plain \\b boundary never matches "C++", "C#" or ".NET"; the lookarounds
    treat letters, digits, '+', '#' (and a leading '.') as part of a token.
    Spaces in multi-word aliases also match hyphens and line breaks
    ("problem-solving", "time-\\nmanagement").
    """
    escaped = re.escape(alias).replace(r"\ ", r"[\s\-]+")
    return rf"(?<![{_TOKEN_CHARS}.])" + escaped + rf"(?![{_TOKEN_CHARS}])"


def _exact_pattern(surface: str) -> str:
    """Case-sensitive whole-token pattern for an exact surface form."""
    return rf"(?<![{_TOKEN_CHARS}.])" + re.escape(surface) + rf"(?![{_TOKEN_CHARS}])"


def _list_only_pattern(surface: str) -> str:
    """
    Pattern for an alias that is only accepted inside a list, e.g.
    "Languages: C, C++, R" or "C/C++". Matched case-sensitively.
    The surface itself is captured as group 1 so its span can be recorded.
    """
    before = r"(?:^|[,:;|/(•])[ \t]*"
    after = r"[ \t]*(?=[,;|/).]|$)"
    return before + "(" + re.escape(surface) + ")" + after


_UNAMBIGUOUS = {
    alias: canonical
    for alias, canonical in {**SKILL_ALIASES, **CANONICAL_SKILLS}.items()
    if alias not in AMBIGUOUS_ALIASES
}
_UNAMBIGUOUS_PATTERNS = [
    (re.compile(_alias_pattern(alias), re.IGNORECASE), canonical)
    for alias, canonical in _UNAMBIGUOUS.items()
]
_LIST_ONLY_PATTERNS = [
    (re.compile(_list_only_pattern(surface), re.MULTILINE), SKILL_ALIASES[alias])
    for alias, surface in LIST_ONLY_ALIASES.items()
]
_CASE_SENSITIVE_PATTERNS = [
    (re.compile(_exact_pattern(surface)), SKILL_ALIASES[alias])
    for alias, surface in CASE_SENSITIVE_ALIASES.items()
]
_CONTEXT_PATTERNS = [
    (alias, re.compile(_exact_pattern(surface)), SKILL_ALIASES[alias])
    for alias, surface in CONTEXT_ALIASES.items()
]


def _heading_pattern() -> re.Pattern:
    names = sorted({h for hs in SECTION_HEADINGS.values() for h in hs}, key=len, reverse=True)
    alternatives = "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in names)
    # A heading starts a line and is either alone on the line or followed by ':'
    return re.compile(rf"(?im)^[ \t•*\-]*({alternatives})[ \t]*(?::|$)")


_HEADING_RE = _heading_pattern()
_HEADING_LOOKUP = {h: section for section, hs in SECTION_HEADINGS.items() for h in hs}


# ------------------------------------------------------------------
# Sections and evidence
# ------------------------------------------------------------------

def detect_sections(text: str) -> List[Tuple[int, str]]:
    """
    Return (start offset, section name) for each detected heading.

    Only headings at the start of a line are detected. Resumes whose text
    was flattened into one line (common in the dataset) get no sections;
    their mentions report section None.
    """
    sections = []
    for match in _HEADING_RE.finditer(text):
        heading = re.sub(r"\s+", " ", match.group(1).lower())
        sections.append((match.start(), _HEADING_LOOKUP.get(heading, heading)))
    return sections


def _section_at(sections: List[Tuple[int, str]], position: int) -> Optional[str]:
    current = None
    for start, name in sections:
        if start > position:
            break
        current = name
    return current


def _snippet(text: str, start: int, end: int, radius: int = 60) -> str:
    """Short evidence snippet around a match (whitespace collapsed)."""
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    snippet = re.sub(r"\s+", " ", text[left:right]).strip()
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(text) else ""
    return f"{prefix}{snippet}{suffix}"


# ------------------------------------------------------------------
# Context rules for ambiguous aliases
# ------------------------------------------------------------------

def _in_list(text: str, start: int, end: int) -> bool:
    """True when the token is an item of a comma/semicolon/slash list."""
    line_start = text.rfind("\n", 0, start) + 1
    before = text[line_start:start].rstrip(" \t")
    after_line_end = text.find("\n", end)
    after = text[end: after_line_end if after_line_end != -1 else len(text)].lstrip(" \t")
    starts_item = before == "" or before[-1] in ",:;|/(•"
    ends_item = after == "" or after[0] in ",;|/)."
    return starts_item and ends_item


def _follower(text: str, end: int) -> str:
    match = re.match(r"[ \t]+([A-Za-z0-9][A-Za-z0-9.+#\-]*)", text[end:end + 40])
    return match.group(1) if match else ""


def _has_context(alias: str, text: str, start: int, end: int, technical_spans: List[Tuple[int, int]]) -> bool:
    """
    Decide whether an ambiguous, context-only alias is used as a technology.

    Rejected when followed by a capitalised word that is neither an allowed
    follower nor a known skill ("Oracle Towers Realty", "Go Digital",
    "Shell India"). Accepted when it is a list item, is followed by a version
    or allowed follower ("Oracle 19c", "Windows Server"), follows a tool
    preposition ("in Go", "using Excel"), or has another technical skill
    within _CONTEXT_WINDOW characters on the same line.
    """
    follower = _follower(text, end)
    allowed = CONTEXT_ALLOWED_FOLLOWERS.get(alias, set())
    if follower:
        if follower[0].isdigit() or follower in allowed:
            return True
        if follower[0].isupper() and follower.lower() not in _UNAMBIGUOUS and follower.lower() not in SKILL_ALIASES:
            return False

    if _in_list(text, start, end):
        return True
    if _TOOL_PREPOSITION.search(text[max(0, start - 12):start]):
        return True

    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end == -1 else line_end
    low = max(line_start, start - _CONTEXT_WINDOW)
    high = min(line_end, end + _CONTEXT_WINDOW)
    return any(s < high and e > low and not (s == start and e == end) for s, e in technical_spans)


# ------------------------------------------------------------------
# Extraction
# ------------------------------------------------------------------

def find_skill_mentions(text: str) -> List[Dict]:
    """
    Find every accepted skill mention in the text.

    Returns a list of dicts: skill, alias (matched text), method, start, end.
    Overlapping matches are resolved longest-first.
    """
    if not text:
        return []

    candidates = []
    for pattern, canonical in _UNAMBIGUOUS_PATTERNS:
        for match in pattern.finditer(text):
            candidates.append((match.start(), match.end(), canonical, "alias"))
    for pattern, canonical in _LIST_ONLY_PATTERNS:
        for match in pattern.finditer(text):
            candidates.append((match.start(1), match.end(1), canonical, "list_only"))
    for pattern, canonical in _CASE_SENSITIVE_PATTERNS:
        for match in pattern.finditer(text):
            candidates.append((match.start(), match.end(), canonical, "case_sensitive"))

    technical_spans = [
        (s, e) for s, e, skill, _ in candidates
        if categorize_skill(skill) not in _NON_TECHNICAL_CATEGORIES
    ]
    for alias, pattern, canonical in _CONTEXT_PATTERNS:
        for match in pattern.finditer(text):
            if _has_context(alias, text, match.start(), match.end(), technical_spans):
                candidates.append((match.start(), match.end(), canonical, "context"))

    # Longest match wins; a shorter match inside a kept span is dropped
    candidates.sort(key=lambda c: (-(c[1] - c[0]), c[0]))
    kept = []
    for start, end, skill, method in candidates:
        if any(start >= ks and end <= ke and skill != kskill for ks, ke, kskill, _ in kept):
            continue
        if any(start == ks and end == ke and skill == kskill for ks, ke, kskill, _ in kept):
            continue
        kept.append((start, end, skill, method))

    kept.sort(key=lambda c: c[0])
    return [
        {"skill": skill, "alias": text[start:end], "method": method, "start": start, "end": end}
        for start, end, skill, method in kept
    ]


_METHOD_CONFIDENCE = {"alias": 0.9, "case_sensitive": 0.85, "list_only": 0.8, "context": 0.75}


def extract_skill_details(text: str) -> List[Dict]:
    """
    One entry per canonical skill, with evidence from its best mention.

    Each entry: skill, category, method, section, evidence, evidence_type
    ("skills_list" when listed or under a skills heading, otherwise "prose"),
    mentions (count) and aliases (distinct matched spellings).

    evidence_type says WHERE the skill was mentioned. It is not a measure of
    proficiency: a keyword mention does not show how well someone knows a skill.
    """
    mentions = find_skill_mentions(text)
    if not mentions:
        return []
    sections = detect_sections(text)

    grouped: Dict[str, List[Dict]] = {}
    for mention in mentions:
        mention["section"] = _section_at(sections, mention["start"])
        mention["listed"] = mention["section"] == "skills" or _in_list(text, mention["start"], mention["end"])
        grouped.setdefault(mention["skill"], []).append(mention)

    details = []
    for skill, group in grouped.items():
        best = sorted(group, key=lambda m: (not m["listed"], m["start"]))[0]
        details.append({
            "skill": skill,
            "category": categorize_skill(skill),
            "method": best["method"],
            "section": best["section"],
            "evidence": _snippet(text, best["start"], best["end"]),
            "evidence_type": "skills_list" if best["listed"] else "prose",
            "mentions": len(group),
            "aliases": sorted({m["alias"] for m in group}),
        })
    details.sort(key=lambda d: min(m["start"] for m in grouped[d["skill"]]))
    return details


def extract_skills_with_regex(text: str) -> List[str]:
    """
    Extract canonical skill names from text (order of first mention).

    Kept for backward compatibility; see extract_skill_details() for evidence.
    """
    return [detail["skill"] for detail in extract_skill_details(text)]


def extract_skills_with_confidence(text: str) -> List[Tuple[str, float]]:
    """
    Extract skills with a heuristic confidence value per match method.

    The values (0.75-0.9) are fixed rule weights, not calibrated probabilities.
    """
    return [
        (detail["skill"], _METHOD_CONFIDENCE[detail["method"]])
        for detail in extract_skill_details(text)
    ]
