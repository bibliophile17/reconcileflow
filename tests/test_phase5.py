import sqlite3
import pytest
from src.database.store import Store
from src.reporting.reports import case_rows, to_csv

def case(cid="RF-1", category="missing_deposit", row=2):
    return {"id": cid, "area": "bank", "category": category, "detected_as": "unmatched", "reason": "=cmd",
            "severity": "high", "amount_paise": 100, "date": None,
            "evidence": [{"file": "a.csv", "row": row, "sha256": "x", "raw": {}, "values": {}}]}

@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "r.db")
    s.save_run([case()])
    return s

def test_decisions_persist_and_are_audited(store):
    store.decide("RF-1", "investigate", "Asha", "checking bank", "open")
    store.decide("RF-1", "approve", "Asha", "confirmed", "investigating")
    again = Store(store.path)
    assert again.cases()[0]["status"] == "approved"
    assert [(e["previous"], e["new"]) for e in again.audit_log()] == [("open", "investigating"), ("investigating", "approved")]
    assert again.verify_audit()

@pytest.mark.parametrize("action", ["investigate", "request_clarification", "escalate", "approve", "reject"])
def test_every_action(store, action):
    store.decide("RF-1", action, "Asha", "why", "open")
    with pytest.raises(ValueError):  # repeat
        store.decide("RF-1", action, "Asha", "why", store.cases()[0]["status"])

def test_invalid_requests(store):
    for args in (("RF-1", "approve", " ", "why", "open"), ("RF-1", "approve", "A", " ", "open"),
                 ("RF-1", "delete", "A", "why", "open"), ("RF-9", "approve", "A", "why", "open"),
                 ("RF-1", "approve", "A", "why", "escalated")):
        with pytest.raises(ValueError):
            store.decide(*args)
    assert store.audit_log() == []

def test_audit_is_append_only_and_tamper_evident(store):
    store.decide("RF-1", "reject", "A", "why", "open")
    db = sqlite3.connect(store.path)
    for sql in ("UPDATE audit SET reason='x'", "DELETE FROM audit", "UPDATE cases SET payload='{}'"):
        with pytest.raises(sqlite3.DatabaseError):
            db.execute(sql)
    db.execute("DROP TRIGGER audit_no_UPDATE")
    db.execute("UPDATE audit SET reason='x'")
    db.commit()
    db.close()
    assert not store.verify_audit()

def test_one_record_cannot_be_approved_twice(tmp_path):
    s = Store(tmp_path / "r.db")
    s.save_run([case("A", "amount_date_candidate"), case("B", "amount_date_candidate")])
    s.decide("A", "approve", "A", "why", "open")
    with pytest.raises(ValueError, match="already approved"):
        s.decide("B", "approve", "A", "why", "open")

def test_rerun_keeps_decisions(store):
    store.decide("RF-1", "escalate", "A", "why", "open")
    store.save_run([case()])
    assert store.cases()[0]["status"] == "escalated"

def test_csv_export_is_safe(store):
    text = to_csv(case_rows(store.cases()))
    assert "RF-1" in text and "a.csv row 2" in text and "'=cmd" in text
