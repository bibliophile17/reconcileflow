from pathlib import Path
from scripts.generate_sample_data import generate
from scripts.run_matching import load_imports
from src.evaluation.matching_metrics import evaluate_links
from src.normalization.normalize import Record
from src.reconciliation.engine import match_orders, match_settlements, reconcile, summarise

def rec(kind, row, amount, order_id=None, txn_id=None, when="2026-09-01", **extra):
    values = {"order_id": order_id, "txn_id": txn_id, "amount_paise": amount,
              "occurred_at": when, **extra}
    return Record(kind, f"{kind}.csv", "x", row, {"original": str(amount)}, values, ())

def order(row, amount, oid, **kw):
    return rec("orders", row, amount, oid, **kw)

def pay(row, amount, oid=None, txn=None, **kw):
    return rec("payments", row, amount, oid, txn, **kw)

def line(row, amount, oid=None, txn=None):
    return rec("settlement_lines", row, amount, oid, txn, line_type="payment")

def statuses(results):
    return [r.status for r in results]

def test_exact_match_keeps_source_trace():
    r, = match_orders([order(2, 100, "A")], [pay(7, 100, "A", "T1")])
    assert (r.status, r.amount_diff_paise) == ("confirmed", 0)
    assert (r.right[0].file_name, r.right[0].row_number, r.right[0].raw) == ("payments.csv", 7, {"original": "100"})
    assert statuses(match_settlements([pay(2, 100, "A", "T1")], [line(2, 100, "A", "T1")])) == ["confirmed"]

def test_wrong_amount():
    r, = match_orders([order(2, 100, "A")], [pay(2, 90, "A", "T1")])
    assert (r.status, r.amount_diff_paise) == ("mismatch", -10)
    assert statuses(match_settlements([pay(2, 100, "A", "T1")], [line(2, 99, "A", "T1")])) == ["mismatch"]

def test_duplicate_payment_counts_once():
    results = match_orders([order(2, 100, "A")], [pay(2, 100, "A", "T1"), pay(3, 100, "A", "T1")])
    assert sorted(statuses(results)) == ["confirmed", "duplicate"]

def test_double_charge_and_split():
    assert statuses(match_orders([order(2, 100, "A")], [pay(2, 100, "A", "T1"), pay(3, 100, "A", "T2")])) == ["needs_review"]
    r, = match_orders([order(2, 100, "A")], [pay(2, 40, "A", "T1"), pay(3, 60, "A", "T2")])
    assert (r.status, r.rule, len(r.right)) == ("confirmed", "order_id_split", 2)

def test_reused_transaction_is_never_confirmed():
    results = match_orders([order(2, 100, "A"), order(3, 100, "B")],
                           [pay(2, 100, "A", "T1"), pay(3, 100, "B", "T1")])
    assert "confirmed" not in statuses(results)

def test_same_amount_alone_is_never_confirmed():
    r, = match_orders([order(2, 100, "A")], [pay(2, 100, txn="T9")])
    assert (r.status, r.rule) == ("suggested", "amount_date_candidate")
    results = match_orders([order(2, 100, "A")], [pay(2, 100, "OTHER", "T9")])
    assert statuses(results) == ["unmatched", "unmatched"]

def test_ambiguous_candidates_abstain():
    two_payments = match_orders([order(2, 100, "A")], [pay(2, 100), pay(3, 100)])
    two_orders = match_orders([order(2, 100, "A"), order(3, 100, "B")], [pay(2, 100)])
    assert statuses(two_payments) == statuses(two_orders) == ["needs_review"] * 2

def test_missing_references():
    r, = match_settlements([pay(2, 100, "A")], [line(2, 100, "A")])
    assert r.status == "suggested"
    outside = match_orders([order(2, 100, "A")], [pay(2, 100, when="2026-09-09")])
    assert sorted(r.rule for r in outside) == ["missing_payment", "missing_reference"]

def test_generated_data(tmp_path):
    generate(tmp_path)
    imports = load_imports(tmp_path)
    results = reconcile(imports)
    summary = summarise(results)
    groups = {pair: {s: v["groups"] for s, v in d.items()} for pair, d in summary.items()}
    assert groups["order_payment"] == {"confirmed": 1950, "unmatched": 20, "duplicate": 20,
                                       "mismatch": 20, "needs_review": 10}
    assert groups["payment_settlement"] == {"confirmed": 1985, "suggested": 25, "duplicate": 20}
    for pair, sources in (("order_payment", ("orders", "payments")),
                          ("payment_settlement", ("payments", "settlement_lines"))):
        seen = [(x.source_type, x.row_number) for r in results if r.pair == pair for x in r.left + r.right]
        assert len(seen) == len(set(seen)) == sum(len(imports[s]["accepted"])
                   - (sum(x.values["line_type"] != "payment" for x in imports[s]["accepted"])
                      if s == "settlement_lines" else 0) for s in sources)
    scores = evaluate_links(results, tmp_path / "ground_truth/order_payment_links.csv")
    assert scores["false_matches"] == 0 and scores["precision"] == 1.0

def test_engine_never_reads_ground_truth():
    for f in Path("src/reconciliation").glob("*.py"):
        text = f.read_text(encoding="utf-8").lower()
        assert "ground_truth" not in text and "evaluation" not in text and "open(" not in text

def test_conflicting_orders_keep_their_payment():
    r, = match_orders([order(2, 100, "A"), order(3, 200, "A")], [pay(2, 100, "A", "T1")])
    assert (r.status, len(r.left), len(r.right)) == ("needs_review", 2, 1)

def test_failed_attempt_does_not_block_retry():
    results = match_orders([order(2, 100, "A")], [pay(2, 100, "A", "T1", status="failed"),
                                                  pay(3, 100, "A", "T2", status="captured")])
    assert sorted(statuses(results)) == ["confirmed", "needs_review"]

def test_settlement_line_is_used_once():
    payments = [pay(2, 100, "A", when="2026-09-01"), pay(3, 100, "A", when="2026-09-02")]
    r, = match_settlements(payments, [line(2, 100, "A")])
    assert (r.status, len(r.left), len(r.right)) == ("needs_review", 2, 1)
