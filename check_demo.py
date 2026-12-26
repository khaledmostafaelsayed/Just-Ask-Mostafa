"""Offline readiness check. Print only case names and counts, never chat content."""
import json

from evaluator import run_evaluations


def build_report() -> dict:
    languages = {}
    for language in ("ar", "en"):
        rows = run_evaluations(use_openai=False, language=language)
        failed = [row["test"] for row in rows if not row["passed"]]
        languages[language] = {
            "total": len(rows),
            "passed": len(rows) - len(failed),
            "failed_cases": failed,
        }
    passed = all(item["total"] > 0 and not item["failed_cases"] for item in languages.values())
    return {"mode": "offline", "passed": passed, "languages": languages}


if __name__ == "__main__":
    report = build_report()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
