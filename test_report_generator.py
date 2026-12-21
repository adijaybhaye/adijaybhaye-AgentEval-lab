from engine.report_generator import generate_report


def test_report_generation():
    results = [
        {
            "question_id": "Q001",
            "category": "Python",
            "score_percentage": 80
        },
        {
            "question_id": "Q002",
            "category": "AI",
            "score_percentage": 40
        }
    ]

    report = generate_report(results)

    assert report["total_questions"] == 2
    assert report["average_score"] == 60
    assert report["passed"] == 1
    assert report["failed"] == 1


def test_empty_report():
    report = generate_report([])

    assert report["total_questions"] == 0
    assert report["average_score"] == 0
    assert report["passed"] == 0
    assert report["failed"] == 0