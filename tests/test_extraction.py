from unittest.mock import patch, Mock
import json
import pytest
from src.claim_extractor import extract, uncovered, wording_note
from config import settings


def test_manual():
    result = extract("NCT03748641 is a Phase 2 trial.\nAn opinion")
    assert len(result) == 2 and result[0]["value"] == "Phase 2"
    assert result[0]["complete"] == "N"
    assert uncovered("A. B.", [{"claim": "A."}]) == "B."


def test_ai_quote_integrity():
    with patch("src.claim_extractor.model_call", return_value={"rows": extract("wrong text")}):
        with pytest.raises(ValueError):
            extract("original text", True)


def test_mock_model_responds(monkeypatch):
    monkeypatch.setattr(settings, "KEY", "test-only")
    response = Mock()
    row = extract("Draft")[0]
    row.pop("id")

    def payload(value):
        return {
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": json.dumps(value)}]}],
        }

    response.json.side_effect = [
        payload({"rows": [row]}),
        payload({"note": "Check terms."}),
        {"status": "incomplete"},
    ]
    with patch("requests.post", return_value=response):
        assert extract("Draft", True)[0]["claim"] == "Draft"
        assert wording_note(dict(row, reference="XX", excerpt="")) == "Check terms."
        with pytest.raises(ValueError):
            extract("Draft", True)


def test_no_key(monkeypatch):
    monkeypatch.setattr(settings, "KEY", "")
    with pytest.raises(ValueError):
        extract("No network", True)
