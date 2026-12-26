"""Measure comparison separately from extraction. This is a synthetic regression suite."""

from config.settings import ROOT, read
from src.validation_engine import run


def ratio(n, d):
    return f"{n / d:.1%} ({n}/{d})" if d else "N/A"


def extraction_coverage(captured, expected):
    if not 0 <= captured <= expected:
        raise ValueError("Captured facts must be between zero and the expected count.")
    return ratio(captured, expected)


def evaluate(limit=100):
    labeled = read(ROOT / "data/evaluation/test_claims.csv")[:limit]
    results = run(labeled)
    pairs = [(r, t["expected"]) for r, t in zip(results, labeled)]
    wrong = [r for r, e in pairs if e == "Contradicted"]
    correct = [r for r, e in pairs if e == "Verified"]
    matched = [r for r in results if r["status"] == "Verified"]
    scores = {
        "Error detection": ratio(sum(r["status"] == "Contradicted" for r in wrong), len(wrong)),
        "False flags": ratio(sum(r["needs_review"] for r in correct), len(correct)),
        "Evidence coverage": ratio(
            sum(bool(r["source"] and r["locator"]) for r in matched), len(matched)
        ),
        "Review workload": ratio(sum(r["needs_review"] for r in results), len(results)),
        "Status agreement": ratio(sum(r["status"] == e for r, e in pairs), len(pairs)),
    }
    return scores, [
        dict(id=r["id"], claim=r["claim"], expected=e, actual=r["status"]) for r, e in pairs
    ]


if __name__ == "__main__":
    print(evaluate()[0])
