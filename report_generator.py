import json
from pathlib import Path
from datetime import datetime

REPORT_DIR = Path(__file__).resolve().parent.parent / "reports"
REPORT_PATH = REPORT_DIR / "evaluation_report.json"


def load_results():
    if not REPORT_PATH.exists():
        return []

    try:
        with open(REPORT_PATH, "r", encoding="utf-8") as file:
            report = json.load(file)
            return report.get("results", [])
    except (json.JSONDecodeError, OSError):
        return []


def generate_report(results):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    total_questions = len(results)

    if total_questions:
        scores = [
            float(item.get("score_percentage", 0))
            for item in results
        ]

        average_score = round(sum(scores) / total_questions, 2)
        passed = sum(1 for score in scores if score >= 60)
        failed = total_questions - passed
    else:
        average_score = 0
        passed = 0
        failed = 0

    category_scores = {}

    for item in results:
        category = item.get("category", "Custom")

        category_scores.setdefault(category, []).append(
            float(item.get("score_percentage", 0))
        )

    category_performance = {
        category: round(sum(scores) / len(scores), 2)
        for category, scores in category_scores.items()
    }

    report = {
        "generated_at": datetime.now().isoformat(),
        "total_questions": total_questions,
        "average_score": average_score,
        "passed": passed,
        "failed": failed,
        "category_performance": category_performance,
        "results": results
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    with open(REPORT_PATH, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return report


def save_evaluation(result):
    results = load_results()

    result["evaluated_at"] = datetime.now().isoformat()

    results.append(result)

    return generate_report(results)


def clear_report():
    return generate_report([])