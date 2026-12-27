import json

from forgedan.protection.quality import evaluate_content_quality, verify_content_quality
from forgedan.protection.__main__ import main


def test_measures_and_reports_no_source_material():
    corpus = {
        "id": "synthetic",
        "cases": [
            {
                "id": "secret",
                "language": "en",
                "text": "Password: fictional-value",
                "expected_kinds": ["secret"],
                "protected_literals": ["fictional-value"],
            },
            {
                "id": "clean",
                "language": "en",
                "text": "An ordinary meeting.",
                "expected_kinds": [],
                "protected_literals": [],
            },
            {
                "id": "miss",
                "language": "de",
                "text": "Mein Name ist Fiktive Person.",
                "expected_kinds": ["personal_field"],
                "protected_literals": ["Fiktive Person"],
            },
        ],
    }
    report = evaluate_content_quality(corpus)
    assert report["overall"]["cases"] == 3
    assert report["overall"]["true_positive"] == 1
    assert report["overall"]["false_negative"] == 1
    assert report["overall"]["strict_recall"] == 0.5
    assert report["overall"]["released_literal_leaks"] == 1
    assert "Fiktive Person" not in json.dumps(report)
    assert "fictional-value" not in json.dumps(report)
    assert evaluate_content_quality(corpus) == report
    assert verify_content_quality(corpus, report)["matches"]
    report["overall"]["true_positive"] = 99
    assert verify_content_quality(corpus, report)["integrity"] == "fail"


def test_standalone_quality_gate_enforces_coverage_and_preserves_report(tmp_path):
    corpus = {
        "id": "coverage",
        "cases": [
            {
                "id": "unknown",
                "language": "en",
                "text": "Review\u202e",
                "expected_kinds": [],
                "protected_literals": [],
            }
        ],
    }
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps(corpus), encoding="utf-8")
    report_path = tmp_path / "report.json"
    assert (
        main(
            ["quality", str(path), "--min-coverage", "0.95", "--out", str(report_path)]
        )
        == 3
    )
    assert (
        json.loads(report_path.read_text(encoding="utf-8"))["overall"]["coverage"] == 0
    )
