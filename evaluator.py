import json
import re
from pathlib import Path

from engine.database import save_result

# Load Golden Dataset
DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "golden_dataset.json"
)


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def clean_text(text):
    text = text.lower()
    words = re.findall(r"\b[a-z0-9]+\b", text)
    return set(words)


def evaluate_answer(question_id, actual_answer):
    dataset = load_dataset()

    question = next(
        (item for item in dataset if item["id"] == question_id),
        None
    )

    if question is None:
        return {"error": "Question ID not found"}

    expected_words = clean_text(question["expected_answer"])
    actual_words = clean_text(actual_answer)

    matched_words = expected_words.intersection(actual_words)

    if not expected_words:
        score_percentage = 0
    else:
        score_percentage = (
            len(matched_words) / len(expected_words)
        ) * 100

    marks = question["marks"]
    earned_marks = round((score_percentage / 100) * marks, 2)

    result = {
        "question_id": question_id,
        "category": question["category"],
        "score_percentage": round(score_percentage, 2),
        "earned_marks": earned_marks,
        "total_marks": marks,
        "matched_words": sorted(matched_words)
    }

    # Save evaluation result to SQL Server
    try:
        save_result({
            "question": question.get(
                "question",
                f"Question ID: {question_id}"
            ),
            "answer": actual_answer,
            "score_percentage": round(score_percentage, 2),
            "status": "Evaluated"
        })

        print("Evaluation saved to SQL Server!")

    except Exception as error:
        print("SQL Storage Error:", error)

    return result