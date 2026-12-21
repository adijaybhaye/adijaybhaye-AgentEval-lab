import json
import re
from pathlib import Path

DATASET_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "golden_dataset.json"
)


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_question(question):
    question = question.lower().strip()
    question = re.sub(r"[^a-z0-9\s]", "", question)
    question = re.sub(r"\s+", " ", question)
    return question


def find_duplicates(dataset=None):
    if dataset is None:
        dataset = load_dataset()

    seen_questions = {}
    duplicates = []

    for item in dataset:
        normalized = normalize_question(item["question"])

        if normalized in seen_questions:
            duplicates.append({
                "duplicate_id": item["id"],
                "original_id": seen_questions[normalized],
                "question": item["question"]
            })
        else:
            seen_questions[normalized] = item["id"]

    return {
        "total_questions": len(dataset),
        "duplicate_count": len(duplicates),
        "duplicates": duplicates
    }