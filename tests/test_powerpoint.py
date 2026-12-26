from io import BytesIO
from pathlib import Path
from unittest.mock import patch
import pytest
from openpyxl import load_workbook
from pptx import Presentation
from pptx.util import Inches
from streamlit.testing.v1 import AppTest
from src import report_generator, ppt_extractor as px
from src.demo_deck import demo_bytes
from src.ppt_validator import prepare, validate_deck, slide_summary, local_claim
from src.ppt_annotator import annotate
from src.validation_engine import adjudicate
from src.evidence_search import search_pubmed


def test_demo_and_downloads():
    deck = demo_bytes()
    drafts, warnings = prepare(px.blocks(px.as_pptx(deck, "practice.pptx")))
    assert not warnings
    rows = validate_deck(drafts, drafts, False, None)
    summary = slide_summary(rows, drafts)
    assert [s["Checked"] for s in summary] == [4, 3, 3]
    assert [s["Contradicted"] for s in summary] == [3, 1, 1]
    assert summary[1]["No source"] == 1
    rows[0] = adjudicate(rows[0], "Corrected", "Reviewer", "Checked the original action.", "2023")
    output = annotate(deck, rows, drafts)
    before = Presentation(BytesIO(deck))
    after = Presentation(BytesIO(output))
    assert len(after.slides) == 3
    assert after.slides[0].shapes[1].text == before.slides[0].shapes[1].text
    assert "2023" in after.slides[0].notes_slide.notes_text_frame.text
    assert "Reviewer" in after.slides[0].notes_slide.notes_text_frame.text
    assert (
        before.slides[0].notes_slide.notes_text_frame.text
        in after.slides[0].notes_slide.notes_text_frame.text
    )
    assert "highlight" in after.slides[0].shapes[1]._element.xml
    assert after.slides[1].shapes[1].table.cell(1, 3).text == "28%"
    assert "FFB3B3" in after.slides[2].shapes[1].chart._chartSpace.xml
    book = load_workbook(BytesIO(report_generator.workbook(rows, inventory=drafts)))
    assert len(book.sheetnames) == 5
    assert book["All claims"]["A2"].value == 1
    assert book["All claims"]["O2"].hyperlink.target.startswith("https://")
    assert book["Review queue"].max_row == 6
    assert book["Extraction"].max_row == len(drafts) + 1


def test_fallback_and_quoted_ai_rows():
    block = px.blocks(demo_bytes())[1]
    mock = local_claim(block["text"])
    with patch("src.ppt_validator.model_call", return_value={"rows": [dict(mock, block="1")]}):
        draft, warnings = prepare([block], True)
        assert not warnings and draft[0]["method"] == "AI"
    with patch(
        "src.ppt_validator.model_call",
        return_value={"rows": [dict(mock, block="1", claim="invented")]},
    ):
        draft, warnings = prepare([block], True)
        assert warnings and draft[0]["method"] == "Local"
    assert local_claim("NCT03748641 was not a Phase 3 trial.")["complete"] == "N"


def test_guardrails():
    with pytest.raises(ValueError):
        px.as_pptx(b"not a presentation", "missing.pptx")
    with patch("src.ppt_extractor.tool", return_value=None), pytest.raises(ValueError):
        px.as_pptx(b"legacy", "old.ppt")
    draft, _ = prepare(px.blocks(demo_bytes()))
    with pytest.raises(ValueError):
        validate_deck(draft, [], False, None)


def test_group_and_figure():
    from PIL import Image

    doc = Presentation()
    slide = doc.slides.add_slide(doc.slide_layouts[6])
    g = slide.shapes.add_group_shape()
    g.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = "Check this claim."
    image = BytesIO()
    Image.new("RGB", (20, 20), "white").save(image, format="PNG")
    slide.shapes.add_picture(image, 0, Inches(2))
    doc.slides.add_slide(doc.slide_layouts[6])
    f = BytesIO()
    doc.save(f)
    data = f.getvalue()
    assert [b["kind"] for b in px.blocks(data)] == ["Text", "Picture", "Empty"]
    with patch(
        "src.ppt_extractor.model_call", return_value={"text": "NCT03748641 is a Phase 2 trial."}
    ):
        draft, _ = prepare(px.blocks(data, "Vision"))
        assert draft[1]["complete"] == "N"
    rows = validate_deck(draft, draft, False, None)
    assert rows[1]["status"] == "Partial"
    assert len(Presentation(BytesIO(annotate(data, rows, draft))).slides) == 2


def test_online_literature():
    with patch("src.evidence_search.requests.get") as get, patch("src.evidence_search.time.sleep"):
        get.return_value.json.side_effect = [
            {"esearchresult": {"idlist": ["33"]}},
            {"result": {"33": {"title": "Article"}}},
        ]
        hits = search_pubmed("public query")
        assert hits[0]["url"] == "https://pubmed.ncbi.nlm.nih.gov/33/"


@pytest.mark.parametrize("mode", ["demo", "upload"])
def test_deck_journey(monkeypatch, tmp_path, mode):
    save = report_generator.log_rows
    monkeypatch.setattr(
        report_generator, "log_rows", lambda rows: save(rows, tmp_path / "deck.csv")
    )
    a = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45
    ).run()
    a.get("button_group")[0].set_value("PowerPoint").run()
    assert not a.exception
    if mode == "demo":
        a.radio[0].set_value("Try the 3-slide demo").run()
    else:
        a.file_uploader[0].set_value(
            (
                "research.pptx",
                demo_bytes(),
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        ).run()
        assert not a.exception
    next(b for b in a.button if b.label == "Read slides").click().run()
    assert not a.exception
    a.checkbox[-1].check().run()
    next(b for b in a.button if b.label == "Validate slides").click().run()
    assert not a.exception and len(a.session_state.batch) == 10
    a.selectbox[0].select("2").run()
    assert not a.exception
    a.get("button_group")[0].set_value("Reports").run()
    next(b for b in a.button if b.label == "Create annotated PowerPoint").click().run()
    assert not a.exception and a.session_state.annotated.startswith(b"PK")
