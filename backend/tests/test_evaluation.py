import json
from pathlib import Path


def test_evaluation_catalog_has_twenty_five_balanced_cases():
    root = Path(__file__).parents[2]
    catalog = json.loads((root / "evaluation" / "questions.json").read_text())
    questions = catalog["questions"]
    assert len(questions) == 25
    counts = {}
    for question in questions:
        category = question["category"]
        counts[category] = counts.get(category, 0) + 1
        assert question["question"]
    assert counts == {
        "current_events": 5,
        "niche_technical": 5,
        "official_documentation": 4,
        "conflicting_sources": 4,
        "no_reliable_answer": 4,
        "failed_retrieval": 3,
    }
    for question in questions:
        if question.get("fixture"):
            assert (root / "evaluation" / question["fixture"]).exists()
