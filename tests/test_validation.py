import io
from openpyxl import load_workbook
import pytest
from config.settings import RAW, read, reference_data
from src.validation_engine import run, adjudicate, enough_sources
from src.report_generator import workbook, log_rows, pending
from src.evaluation import evaluate, extraction_coverage

S = read(RAW / "sample_claims.csv")


def test_practice_set():
    assert [r["status"] for r in run(S)] == [
        "Verified",
        "Contradicted",
        "Verified",
        "Contradicted",
        "Partial",
        "No source",
        "Verified",
        "Partial",
        "Contradicted",
        "Verified",
        "Partial",
        "Verified",
    ]


def test_version_and_qualifiers():
    check = [dict(S[0], scope="Other label"), dict(S[10], complete="Y"), dict(S[6], value="XX")]
    assert [r["status"] for r in run(check)] == ["No source", "Partial", "Partial"]


def test_class_confusion():
    assert run([dict(S[0], value="CYP17 inhibitor")])[0]["status"] == "Contradicted"
    assert run([dict(S[6], value="ARPI")])[0]["status"] == "Partial"


def test_multiple_indications():
    for r in reference_data():
        if r["field"] == "indication":
            assert (
                run([dict(S[10], value=r["value"], complete="Y", claim=r["value"])])[0]["status"]
                == "Verified"
            )


def test_ambiguity():
    ref = reference_data()[0]
    assert run([S[0]], refs=[ref, dict(ref, value="other")])[0]["status"] == "Partial"


def test_tiers_and_independence():
    x = dict(tier="2", source_id="same")
    assert not enough_sources([x, x, dict(x, tier="3")])
    assert enough_sources([x, dict(x, source_id="different")])


def test_duplicate_id():
    with pytest.raises(ValueError):
        run([S[0], S[0]])


def test_decisions_preserve_comparison():
    row = run([S[1]])[0]
    with pytest.raises(ValueError):
        adjudicate(row, "Corrected", "Reviewer", "Source checked")
    new = adjudicate(row, "Corrected", "Reviewer", "Source checked", "CYP17 inhibitor")
    assert new["status"] == row["status"] and not pending(new) and pending(row)
    assert pending(adjudicate(row, "Unresolved", "Reviewer", "Missing context"))


def test_full_export(tmp_path):
    batch = run(S)
    batch[0]["claim"] = "=1+1"
    batch[1] = adjudicate(batch[1], "Corrected", "Me", "Checked", "CYP17 inhibitor")
    wb = load_workbook(io.BytesIO(workbook(batch)))
    assert wb.sheetnames == ["All claims", "Review queue", "Summary"]
    assert wb["All claims"].max_row == 13
    assert wb["Review queue"].max_row == 7
    assert wb["All claims"]["D2"].data_type == "s"
    assert wb["All claims"]["N2"].hyperlink.target.startswith("https:")
    log = tmp_path / "log.csv"
    log_rows(batch, log)
    log_rows([batch[1]], log)
    assert len(read(log)) == 13


def test_labeled_regression():
    metrics, pairs = evaluate()
    assert len(pairs) == 100
    assert [r["id"] for r in pairs if r["actual"] != r["expected"]] == []
    assert extraction_coverage(0, 0) == "N/A"
