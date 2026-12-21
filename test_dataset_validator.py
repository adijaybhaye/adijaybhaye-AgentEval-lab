from engine.dataset_validator import find_duplicates


def test_duplicate_questions_are_detected():
    sample_data = [
        {
            "id": "Q001",
            "question": "What is Python?"
        },
        {
            "id": "Q002",
            "question": "What is Python?"
        },
        {
            "id": "Q003",
            "question": "What is Java?"
        }
    ]

    result = find_duplicates(sample_data)

    assert result["total_questions"] == 3
    assert result["duplicate_count"] == 1
    assert result["duplicates"][0]["duplicate_id"] == "Q002"


def test_no_duplicates():
    sample_data = [
        {"id": "Q001", "question": "What is Python?"},
        {"id": "Q002", "question": "What is Java?"}
    ]

    result = find_duplicates(sample_data)

    assert result["duplicate_count"] == 0