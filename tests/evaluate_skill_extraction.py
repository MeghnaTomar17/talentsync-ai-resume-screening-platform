"""
Skill Extraction Evaluation

Runs the deterministic skill extraction pipeline (no LLM) on the labelled
cases in tests/data/skill_labels.json and reports precision, recall and F1.

Cases are split by resume:
- dev:        used to design extraction rules
- validation: used to check rule changes
- test:       held out; evaluated once per release, never used for tuning

Labels are drafted, not ground truth, until each case has "reviewed": true.

Usage (from the repository root):
    python tests/evaluate_skill_extraction.py                    # all splits, summary
    python tests/evaluate_skill_extraction.py --split validation # one split
    python tests/evaluate_skill_extraction.py --details          # per-resume misses / false positives
    python tests/evaluate_skill_extraction.py --markdown         # tables for docs
    python tests/evaluate_skill_extraction.py --json             # machine-readable
"""

import argparse
import csv
import json
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from preprocessing.skill_categorizer import categorize_skill
from preprocessing.skill_extraction_pipeline import extract_skills

LABELS_PATH = ROOT / "tests" / "data" / "skill_labels.json"
CORPUS_PATH = ROOT / "datasets" / "resumes.csv"
SPLITS = ("dev", "validation", "test")

# Skills whose names contain symbols that text cleaning used to destroy
SYMBOL_SKILLS = {"C++", "C#", ".NET", "ASP.NET", "Node.js", "CI/CD", "F#", "Next.js", "Vue.js", "Express.js"}
# Skills whose surface forms are ordinary words, letters or company names
AMBIGUOUS_SKILLS = {
    "C", "R", "Go", "Swift", "Spring Framework", "Spring Boot", "Oracle Database", "Shell Scripting",
    "Windows", "Microsoft Excel", "Apache HTTP Server", "Apache Spark", "Flask",
    "Hugging Face Transformers", "Machine Learning", "REST API", "NestJS", "Presentation Skills",
}


def load_labels():
    with open(LABELS_PATH, encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def _corpus():
    csv.field_size_limit(10_000_000)
    with open(CORPUS_PATH, newline="", encoding="utf-8") as handle:
        return {int(row["ID"]): row["Resume_str"] for row in csv.DictReader(handle)}


def case_text(case):
    """Return the text the extractor sees for a labelled case."""
    if case["source"] == "synthetic":
        return case["text"]
    if case["source"] == "corpus":
        return _corpus()[int(case["corpus_id"])]
    if case["source"] == "pdf":
        from pdf_parser.pdf_reader import extract_text_from_pdf
        return extract_text_from_pdf(str(ROOT / case["pdf"]), enable_ocr=False)["text"]
    raise ValueError(f"Unknown case source: {case['source']}")


def score_case(expected, acceptable, extracted):
    extracted = set(extracted)
    true_positives = extracted & expected
    false_positives = extracted - expected - acceptable
    missed = expected - extracted
    tp, fp, fn = len(true_positives), len(false_positives), len(missed)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positives": sorted(true_positives),
        "false_positives": sorted(false_positives),
        "missed": sorted(missed),
    }


def evaluate(split=None):
    """Score every labelled case (optionally one split)."""
    results = []
    for case in load_labels()["cases"]:
        if split and case["split"] != split:
            continue
        extracted = extract_skills(case_text(case), enable_llm=False)["extracted_skills"]
        results.append({
            "case": case["id"],
            "split": case["split"],
            "source": case["source"],
            "reviewed": case.get("reviewed", False),
            "out_of_vocabulary": case.get("out_of_vocabulary", []),
            **score_case(set(case["expected"]), set(case["acceptable"]), extracted),
        })
    return results


def _prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return round(precision * 100, 1), round(recall * 100, 1), round(f1 * 100, 1)


def summarize(results, subset=None):
    """Micro and macro metrics; `subset` restricts counting to a set of skills."""
    def keep(skills):
        return [s for s in skills if subset is None or s in subset]

    tp = sum(len(keep(r["true_positives"])) for r in results)
    fp = sum(len(keep(r["false_positives"])) for r in results)
    fn = sum(len(keep(r["missed"])) for r in results)
    micro_p, micro_r, micro_f1 = _prf(tp, fp, fn)
    summary = {
        "resumes": len(results),
        "reviewed_resumes": sum(1 for r in results if r["reviewed"]),
        "true_positives": tp,
        "false_positives": fp,
        "missed": fn,
        "micro_precision": micro_p,
        "micro_recall": micro_r,
        "micro_f1": micro_f1,
    }
    if subset is None and results:
        n = len(results)
        summary["macro_precision"] = round(sum(r["precision"] for r in results) / n * 100, 1)
        summary["macro_recall"] = round(sum(r["recall"] for r in results) / n * 100, 1)
        summary["macro_f1"] = round(sum(r["f1"] for r in results) / n * 100, 1)
    return summary


def per_category(results):
    counts = {}
    for r in results:
        for key, skills in (("tp", r["true_positives"]), ("fp", r["false_positives"]), ("fn", r["missed"])):
            for skill in skills:
                category = categorize_skill(skill)
                counts.setdefault(category, {"tp": 0, "fp": 0, "fn": 0})[key] += 1
    table = {}
    for category, c in sorted(counts.items()):
        p, rcl, f1 = _prf(c["tp"], c["fp"], c["fn"])
        table[category] = {**c, "precision": p, "recall": rcl, "f1": f1}
    return table


def report(split=None):
    results = evaluate(split)
    splits = [split] if split else list(SPLITS)
    by_split = {s: [r for r in results if r["split"] == s] for s in splits}
    return {
        "results": results,
        "overall": {s: summarize(rows) for s, rows in by_split.items()},
        "symbol_skills": {s: summarize(rows, SYMBOL_SKILLS) for s, rows in by_split.items()},
        "ambiguous_skills": {s: summarize(rows, AMBIGUOUS_SKILLS) for s, rows in by_split.items()},
        "per_category": {s: per_category(rows) for s, rows in by_split.items()},
        "out_of_vocabulary": sorted({skill for r in results for skill in r["out_of_vocabulary"]}),
    }


def print_markdown(data):
    print("| Split | Resumes | Reviewed | TP | FP | FN | Micro P % | Micro R % | Micro F1 % | Macro P % | Macro R % | Macro F1 % |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s, m in data["overall"].items():
        print(f"| {s} | {m['resumes']} | {m['reviewed_resumes']} | {m['true_positives']} | {m['false_positives']} | "
              f"{m['missed']} | {m['micro_precision']} | {m['micro_recall']} | {m['micro_f1']} | "
              f"{m.get('macro_precision', '-')} | {m.get('macro_recall', '-')} | {m.get('macro_f1', '-')} |")
    for title, key in (("Symbol skills", "symbol_skills"), ("Ambiguous skills", "ambiguous_skills")):
        print(f"\n{title}\n\n| Split | TP | FP | FN | P % | R % |\n|---|---|---|---|---|---|")
        for s, m in data[key].items():
            print(f"| {s} | {m['true_positives']} | {m['false_positives']} | {m['missed']} | "
                  f"{m['micro_precision']} | {m['micro_recall']} |")
    print("\nPer-resume errors\n\n| Split | Case | Missed | False positives |\n|---|---|---|---|")
    for r in data["results"]:
        if r["missed"] or r["false_positives"]:
            print(f"| {r['split']} | {r['case']} | {', '.join(r['missed']) or '-'} | {', '.join(r['false_positives']) or '-'} |")


def print_plain(data, details):
    if details:
        for r in data["results"]:
            print(f"\n=== [{r['split']}] {r['case']}  P={r['precision']:.2f} R={r['recall']:.2f}")
            print(f"missed:          {r['missed']}")
            print(f"false positives: {r['false_positives']}")
        print()
    for s, m in data["overall"].items():
        print(f"{s:10s} {m}")
    print("symbol    ", data["symbol_skills"])
    print("ambiguous ", data["ambiguous_skills"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=SPLITS)
    parser.add_argument("--details", action="store_true")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    data = report(args.split)
    if args.json:
        print(json.dumps(data, indent=2))
    elif args.markdown:
        print_markdown(data)
    else:
        print_plain(data, args.details)
