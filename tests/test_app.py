"""Browser-free check of the five Streamlit views. Never write to the real log."""

from pathlib import Path
from streamlit.testing.v1 import AppTest
from src import report_generator


def test_user_journey(monkeypatch, tmp_path):
    save = report_generator.log_rows
    monkeypatch.setattr(
        report_generator, "log_rows", lambda rows: save(rows, tmp_path / "history.csv")
    )
    root = Path(__file__).resolve().parents[1]
    a = AppTest.from_file(str(root / "app.py"), default_timeout=45).run()
    assert not a.exception and len(a.session_state.batch) == 12
    a.button[1].click().run()
    assert not a.exception and a.session_state.nav == "Review"
    next(t for t in a.text_input if t.label == "Reviewer").input("QA")
    a.selectbox[1].select("Corrected")
    a.text_area[0].input("Reviewed the linked label.")
    a.button[-1].click().run()
    assert a.session_state.batch[1]["decision"] == "Corrected"
    for view in ["Analytics", "Reports", "Input"]:
        a.get("button_group")[0].set_value(view).run()
        assert not a.exception and a.session_state.nav == view
    a.checkbox[-1].check().run()
    a.button[-1].click().run()
    assert not a.exception and a.session_state.nav == "Results"
    assert (tmp_path / "history.csv").exists()
