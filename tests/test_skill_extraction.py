"""Regression tests for the deterministic skill extraction pipeline."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from preprocessing.regex_skill_extractor import EXTRACTOR_VERSION, detect_sections
from preprocessing.skill_extraction_pipeline import extract_skills
from preprocessing.skill_normalizer import VOCABULARY_VERSION
from preprocessing.text_cleaner import advanced_clean_text
from tests.evaluate_skill_extraction import LABELS_PATH, evaluate, load_labels, summarize

ROOT = Path(__file__).resolve().parent.parent


def skills_of(text):
    return set(extract_skills(text, enable_llm=False)["extracted_skills"])


def details_of(text):
    return {d["skill"]: d for d in extract_skills(text)["skill_details"]}


# ------------------------------------------------------------------
# Symbols inside skill names
# ------------------------------------------------------------------

def test_symbol_skills_are_preserved():
    skills = skills_of("Skills: C++, C#, .NET 6, Node.js, ASP.NET, CI/CD, F#")
    assert {"C++", "C#", ".NET", "Node.js", "ASP.NET", "CI/CD", "F#"} <= skills


def test_js_alias_does_not_match_inside_node_js():
    assert "JavaScript" not in skills_of("Built services with Node.js and Express.js")


def test_c_is_not_extracted_from_c_plus_plus_or_c_sharp():
    assert "C" not in skills_of("Worked with C++ and C# daily.")


def test_cleaned_text_loses_symbol_skills():
    # Documents why extraction must receive the original text
    text = "Skills: C++, C#, .NET, Node.js"
    assert {"C++", "C#", ".NET"} <= skills_of(text)
    assert not {"C++", "C#", ".NET"} & skills_of(advanced_clean_text(text))


# ------------------------------------------------------------------
# Skills outside the Skills section
# ------------------------------------------------------------------

def test_skills_in_experience_sentences_are_found():
    text = "- Built a REST API using FastAPI and PostgreSQL deployed on AWS."
    assert {"REST API", "FastAPI", "PostgreSQL", "AWS"} <= skills_of(text)


def test_skills_inside_project_descriptions_are_found():
    text = "PROJECTS\nSmart Attendance - faces with OpenCV, records in SQLite and a small Flask dashboard written in Python."
    assert {"OpenCV", "SQLite", "Flask", "Python"} <= skills_of(text)


def test_hyphenated_and_line_broken_multi_word_skills():
    text = "Strong problem-solving and time-\nmanagement skills"
    assert {"Problem Solving", "Time Management"} <= skills_of(text)


# ------------------------------------------------------------------
# False positives
# ------------------------------------------------------------------

def test_names_places_verbs_and_headings_are_not_skills():
    text = "Rahul Mehta\nPune, Maharashtra\nSKILLS\nDeveloped and Implemented Python tools"
    assert skills_of(text) == {"Python"}


@pytest.mark.parametrize("text, not_expected", [
    ("Priya R\nChennai", "R"),
    ("Ready to go the extra mile", "Go"),
    ("Developer, Go Digital Solutions", "Go"),
    ("Analyst, Spring Valley Foods", "Spring Framework"),
    ("Analyst, Spring Valley Foods", "Spring Boot"),
    ("Account Manager, Swift Logistics", "Swift"),
    ("Enjoys rest days", "REST API"),
    ("Excellent communication", "Microsoft Excel"),
    # Fixed in Phase 1 (each was reproduced in docs/BASELINE_AUDIT.md §8.2)
    ("Built ETL jobs with Apache Spark and Airflow.", "Apache HTTP Server"),
    ("Sales executive at Shell India Markets.", "Shell Scripting"),
    ("Maintained power transformers at a substation.", "Hugging Face Transformers"),
    ("Prepared reagents in a conical flask in the chemistry lab.", "Flask"),
    ("Delivered a presentation to the board.", "Presentation Skills"),
    ("Installed windows and doors for construction clients.", "Windows"),
    ("Administered 5 ml doses to patients.", "Machine Learning"),
    ("Worked at Nest Realty as an agent.", "NestJS"),
    ("Accountant at Oracle Towers Realty.", "Oracle Database"),
    ("Helped spark interest in the program.", "Apache Spark"),
    ("Excel at customer service. Strong communication.", "Microsoft Excel"),
    ("Built apps with React Native.", "React"),
    ("Stair rails and deck railings.", "Ruby on Rails"),
])
def test_ambiguous_words_are_not_extracted_in_prose(text, not_expected):
    assert not_expected not in skills_of(text)


@pytest.mark.parametrize("text, expected", [
    ("Languages: C, C++, R", {"C", "C++", "R"}),
    ("C/C++ programming", {"C", "C++"}),
    ("Languages: Python, Go, Swift", {"Python", "Go", "Swift"}),
    ("Designed REST APIs", {"REST API"}),
    ("Reports in MS Excel and Excel", {"Microsoft Excel"}),
    # Fixed in Phase 1
    ("Wrote services in Go and Python.", {"Go", "Python"}),
    ("Frameworks: Spring, Hibernate", {"Spring Framework"}),
    ("Web servers: Apache, Nginx", {"Apache HTTP Server", "Nginx"}),
    ("Administered Oracle 19c databases", {"Oracle Database"}),
    ("Managed Windows Server 2019 and Active Directory", {"Windows", "Active Directory"}),
    ("Built forecasts in Excel and dashboards in Power BI", {"Microsoft Excel", "Power BI"}),
    ("Trained ML models with scikit-learn", {"Machine Learning", "scikit-learn"}),
    ("Skills: public speaking, negotiation", {"Presentation Skills", "Negotiation"}),
    ("Automated backups with shell scripts on Linux", {"Shell Scripting", "Linux"}),
    ("Built ETL jobs with Apache Spark", {"Apache Spark"}),
])
def test_ambiguous_words_are_extracted_in_technology_form(text, expected):
    assert expected <= skills_of(text)


def test_spring_is_not_inflated_to_spring_boot():
    skills = skills_of("Frameworks: Spring, Hibernate")
    assert "Spring Boot" not in skills
    assert {"Spring Framework", "Spring Boot"} <= skills_of("Migrated a Spring MVC app to Spring Boot")


def test_no_duplicate_skills_with_different_casing():
    skills = extract_skills("JavaScript, javascript, JS", enable_llm=False)["extracted_skills"]
    assert skills == ["JavaScript"]


# ------------------------------------------------------------------
# Evidence, sections and versions
# ------------------------------------------------------------------

RESUME = """Asha Verma
SUMMARY
Backend developer.

TECHNICAL SKILLS
Python, Docker, PostgreSQL

EXPERIENCE
- Built REST APIs in Python and deployed them with Docker on AWS.
"""


def test_every_skill_has_evidence_from_the_text():
    details = details_of(RESUME)
    for detail in details.values():
        snippet = detail["evidence"].strip("…")
        assert snippet in " ".join(RESUME.split())
        assert detail["evidence_type"] in {"skills_list", "prose"}
        assert detail["mentions"] >= 1


def test_sections_are_detected_and_listed_mentions_preferred():
    details = details_of(RESUME)
    assert details["Python"]["section"] == "skills"
    assert details["Python"]["evidence_type"] == "skills_list"
    assert details["Python"]["mentions"] == 2
    assert details["AWS"]["section"] == "experience"
    assert details["AWS"]["evidence_type"] == "prose"


def test_section_headings_must_start_a_line():
    assert [name for _, name in detect_sections(RESUME)] == ["summary", "skills", "experience"]
    assert detect_sections("I have strong skills in Python") == []


def test_versions_are_reported():
    result = extract_skills("Python")
    assert result["extractor_version"] == EXTRACTOR_VERSION
    assert result["vocabulary_version"] == VOCABULARY_VERSION


def test_confidence_is_bounded():
    result = extract_skills(RESUME)
    assert 0 <= result["confidence_score"] <= 100


# ------------------------------------------------------------------
# Pipeline behaviour
# ------------------------------------------------------------------

def test_empty_text_returns_no_skills():
    result = extract_skills("", enable_llm=False)
    assert result["extracted_skills"] == []
    assert result["skill_details"] == []
    assert result["skill_count"] == 0
    assert result["extraction_method"] == "none"


def test_llm_is_off_by_default():
    import inspect
    from preprocessing import skill_extraction_pipeline as pipeline
    assert inspect.signature(pipeline.extract_skills).parameters["enable_llm"].default is False
    assert inspect.signature(pipeline.SkillExtractionPipeline).parameters["enable_llm"].default is False


def test_pipeline_does_not_import_gemini_when_llm_disabled():
    code = (
        "import sys; sys.path.insert(0, '.');"
        "from preprocessing.skill_extraction_pipeline import extract_skills;"
        "extract_skills('Python');"
        "print('preprocessing.llm_skill_extractor' in sys.modules)"
    )
    output = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert output == "False"


def test_llm_suggestions_outside_the_vocabulary_are_dropped(monkeypatch):
    import types
    fake = types.ModuleType("preprocessing.llm_skill_extractor")
    fake.extract_skills_with_llm = lambda text: [("Kubernetes", 0.95), ("Pune", 0.95), ("Synergy", 0.9)]
    monkeypatch.setitem(sys.modules, "preprocessing.llm_skill_extractor", fake)

    result = extract_skills("Python developer", enable_llm=True)
    assert result["extracted_skills"] == ["Python", "Kubernetes"]
    assert result["extraction_method"] == "regex+llm"
    assert result["skill_details"][1]["method"] == "llm"


def test_cleaning_is_stable_when_repeated():
    # backend/main.py cleans request.resume_text for retrieval; clients that
    # still send already-cleaned text must get the same result.
    text = LABELS_PATH.read_text(encoding="utf-8")
    once = advanced_clean_text(text)
    twice = advanced_clean_text(once)
    from preprocessing.text_cleaner import cleaning_mode, lemmatizer
    if cleaning_mode() == "fallback":
        assert twice == once
        return
    # With the NLTK corpora, WordNet has a few lemma chains ("css" -> "cs" -> "c")
    # and a lemma can become a stop word; cleaning runs once in the pipeline, so
    # re-cleaning may change only a handful of tokens.
    import difflib
    matcher = difflib.SequenceMatcher(a=once.split(), b=twice.split(), autojunk=False)
    assert matcher.ratio() >= 0.99
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "replace":
            assert [lemmatizer.lemmatize(t) for t in once.split()[i1:i2]][:j2 - j1] == twice.split()[j1:j2]


# ------------------------------------------------------------------
# Labelled evaluation set
# ------------------------------------------------------------------

def test_labelled_cases_are_well_formed():
    data = load_labels()
    ids = [case["id"] for case in data["cases"]]
    assert len(ids) == len(set(ids))
    for case in data["cases"]:
        assert case["split"] in {"dev", "validation", "test"}
        assert not set(case["expected"]) & set(case["acceptable"])
        assert "reviewed" in case
    # Splits are by resume: the same corpus resume never appears twice
    corpus_ids = [case["corpus_id"] for case in data["cases"] if case["source"] == "corpus"]
    assert len(corpus_ids) == len(set(corpus_ids))


def test_real_resume_is_not_used_in_evaluation():
    data = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    assert not any(case.get("pdf") == "temp_resume.pdf" for case in data["cases"])


@pytest.mark.parametrize("split, minimum", [("dev", 95.0), ("validation", 95.0), ("test", 90.0)])
def test_labelled_set_precision_and_recall(split, minimum):
    # Regression guard. The test split is held out: it may be measured, but
    # rules must never be tuned against its individual errors.
    summary = summarize(evaluate(split))
    assert summary["micro_precision"] >= minimum
    assert summary["micro_recall"] >= minimum
