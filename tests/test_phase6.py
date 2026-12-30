from pathlib import Path
from streamlit.testing.v1 import AppTest
from scripts.demo import main
from src.database.store import Store
from src.evaluation.synthetic import evaluate_synthetic
from src.reporting.reports import html_report

def test_evaluation_against_ground_truth():
    approaches, detection = evaluate_synthetic()
    rows = {(r["dataset"], r["approach"]): r for r in approaches}
    safe = rows["as generated", "ordered rules with abstention"]
    assert (safe["confirmed"], safe["false_matches"], safe["recall"]) == (1980, 0, 0.9851)
    degraded = "20% of order IDs removed"
    careful, eager = rows[degraded, "ordered rules with abstention"], rows[degraded, "rules + auto-accept candidates"]
    assert eager["confirmed"] >= careful["confirmed"] and careful["abstention_rate"] > 0
    assert all(r["recall"] == 1 and r["precision"] == 1 for r in detection)

def test_end_to_end_files(tmp_path):
    metrics = main(tmp_path)
    assert metrics["Unexplained bank differences, absolute (INR)"] == "86269.87"
    assert "gateway.csv row" in (tmp_path / "exceptions.csv").read_text(encoding="utf-8")
    assert "Executive summary" in (tmp_path / "report.html").read_text(encoding="utf-8")

def test_html_is_escaped():
    assert "<script>" not in html_report({"x": "<script>"}, [], [])

def test_app_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("RECONCILEFLOW_DB", str(tmp_path / "app.db"))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=120).run()
    app.button[0].click().run()
    assert not app.exception
    app.sidebar.radio[0].set_value("Exceptions").run()
    next(s for s in app.selectbox if s.label == "Action").set_value("escalate")
    app.text_input[0].input("Asha")
    app.text_area[0].input("needs bank statement")
    next(b for b in app.button if b.label == "Record decision").click().run()
    assert not app.exception
    assert [e["new"] for e in Store(tmp_path / "app.db").audit_log()] == ["escalated"]
    for page in ("Overview", "Data intake", "Reconciliation", "Audit trail", "Evaluation", "Reports"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page

def test_changed_finding_gets_a_new_exception_id():
    from src.review.cases import _case
    first = _case("line", "fee_rate_differs", "mismatch", "fee differs", (), 100)
    assert first["id"] != _case("line", "fee_rate_differs", "mismatch", "fee differs", (), 200)["id"]
