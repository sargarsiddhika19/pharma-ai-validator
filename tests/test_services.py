from unittest.mock import Mock, patch
import requests
from src.validation_engine import run
from src import fda_service
from config.settings import read, RAW

S = read(RAW / "sample_claims.csv")


def test_approval_filter():
    data = {
        "application_number": "NDA216793",
        "products": [{"brand_name": "AKEEGA"}],
        "submissions": [
            {"submission_type": t, "submission_status": "AP", "submission_status_date": d}
            for t, d in [("SUPPL", "20251212"), ("ORIG", "20230811")]
        ],
    }
    with patch.object(fda_service, "fetch", return_value=[data]):
        out = run([S[2]], live=True)[0]
        assert out["status"] == "Verified" and out["mode"] == "Online"
        assert not fda_service.original_approval("NDA216793", "Other")


def test_live_404_and_timeout():
    c = dict(S[3], scope="Registry latest")
    with patch.object(requests, "get", return_value=Mock(status_code=404)):
        assert run([c], live=True)[0]["status"] == "No source"
    with patch.object(requests, "get", side_effect=requests.Timeout):
        assert run([c], live=True)[0]["status"] == "Partial"


def test_live_multiphase():
    response = Mock(status_code=200)
    response.json.return_value = {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT03748641"},
            "statusModule": {"lastUpdatePostDateStruct": {"date": "2020-01-01"}},
            "designModule": {"phases": ["PHASE2", "PHASE3"]},
        }
    }
    with patch.object(requests, "get", return_value=response):
        r = run([dict(S[3], scope="Registry latest")], live=True)[0]
        assert r["status"] == "Partial" and r["reference"] == "Phase 2 / Phase 3"


def test_label_is_only_a_candidate():
    with patch.object(fda_service, "label_candidates", return_value=[dict(source="Candidate")]):
        assert run([dict(S[0], scope="Label lookup")], live=True)[0]["status"] == "Partial"
