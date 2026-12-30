from collections import Counter
from pathlib import Path
from scripts.generate_sample_data import generate
from scripts.run_matching import load_imports
from src.evaluation.settlement_metrics import evaluate_findings
from src.normalization.normalize import Record
from src.settlement.reconcile import reconcile_settlements

def rec(kind, row, **values):
    return Record(kind, f"{kind}.csv", "x", row, {}, values, ())

def payment(row=2, amount=10000, txn="T1"):
    return rec("payments", row, txn_id=txn, order_id="O" + txn, amount_paise=amount, occurred_at="2026-09-01")

def line(row=2, gross=10000, fee=200, tax=36, kind="payment", txn="T1", ref=None, sid="S1"):
    return rec("settlement_lines", row, settlement_id=sid, line_type=kind, txn_id=txn, order_id="O" + txn,
               amount_paise=gross, fee_paise=fee, tax_paise=tax, net_paise=gross - fee - tax, adjustment_ref=ref)

def batch(net=9764, utr="U1", row=2, sid="S1"):
    return rec("settlements", row, settlement_id=sid, bank_ref=utr, net_paise=net, occurred_at="2026-09-03")

def credit(amount=9764, utr="U1", row=2):
    return rec("bank", row, amount_paise=amount, narration=f"NEFT {utr} GATEWAY", occurred_at="2026-09-03")

def refund(row, amount, ref="R1", txn="T1"):
    return rec("refunds", row, refund_ref=ref, txn_id=txn, order_id="O" + txn,
               amount_paise=amount, occurred_at="2026-09-02")

def deduction(row, amount, ref="R1", kind="refund"):
    return line(row, -amount, 0, 0, kind, ref=ref)

def run(lines=None, settlements=None, bank=None, refunds=(), payments=None, schedule=(200, 1800)):
    data = {"payments": payments or [payment()], "settlement_lines": lines or [line()],
            "settlements": settlements or [batch()], "bank": [credit()] if bank is None else bank,
            "refunds": list(refunds)}
    return reconcile_settlements({k: {"accepted": v} for k, v in data.items()}, schedule)

def found(findings, category):
    return [f for f in findings if f.category == category]

def test_clean_batch_has_no_exceptions():
    assert {f.status for f in run()} == {"confirmed"}

def test_aggregation_with_refund():
    result = run([line(2), line(3, 5000, 100, 18, txn="T2"), deduction(4, 1000)], [batch(13646)],
                 [credit(13646)], [refund(2, 1000)], [payment(), payment(3, 5000, "T2")])
    assert {f.status for f in result} == {"confirmed"}

def test_fee_rate_needs_a_schedule():
    wrong = dict(lines=[line(fee=300, tax=54)], settlements=[batch(9646)], bank=[credit(9646)])
    assert found(run(**wrong), "fee_rate_differs")[0].difference_paise == 118
    assert not found(run(**wrong, schedule=None), "fee_rate_differs")

def test_shortfall_missing_and_unexpected():
    short, = found(run(bank=[credit(9000)]), "deposit_shortfall")
    assert short.difference_paise == -764
    assert "bank.csv row 2" in short.sources() and "bank_ref=U1" in short.references()
    other = run(bank=[credit(500, "ZZ")])
    assert found(other, "missing_deposit") and found(other, "unexpected_deposit")

def test_unclear_deposits_are_not_confirmed():
    for result in (run(bank=[credit(), credit(row=3)]), run(bank=[credit(utr="NONE")])):
        assert not found(result, "deposit_agrees")

def test_refunds_cannot_exceed_payment():
    result = run([line(), deduction(3, 6000), deduction(4, 5000, "R2")],
                 refunds=[refund(2, 6000), refund(3, 5000, "R2")])
    assert [f.difference_paise for f in found(result, "refunds_exceed_payment")] == [1000, 1000]

def test_duplicate_refund_counted_once():
    result = run([line(), deduction(3, 6000)], [batch(3764)], [credit(3764)],
                 [refund(2, 6000), refund(3, 6000)])
    assert found(result, "duplicate_refund")
    assert len(found(result, "partial_refund")) == 1
    assert not found(result, "refunds_exceed_payment")

def test_refund_deducted_twice_is_not_double_counted():
    result = run([line(), deduction(3, 1000), deduction(4, 1000)], [batch(7764)], [credit(7764)],
                 [refund(2, 1000)])
    assert found(result, "refund_deducted_twice")
    assert found(result, "batch_total_differs")[0].difference_paise == -1000

def test_chargeback_and_reversal():
    back = deduction(3, 10000, "CB1", "chargeback")
    returned = line(4, 10000, 0, 0, "reversal", ref="CB1")
    assert found(run([line(), back, returned]), "chargeback_reversed")
    assert found(run([line(), back]), "open_chargeback")
    both = run([line(), deduction(3, 10000), back], refunds=[refund(2, 10000)])
    assert found(both, "refunded_and_charged_back")[0].difference_paise == 10000

def test_conflicting_refund_rows():
    result = run([line(), deduction(3, 1000)], refunds=[refund(2, 1000), refund(3, 2000)])
    assert found(result, "conflicting_refund") and not found(result, "deduction_without_refund")

def test_generated_data(tmp_path):
    generate(tmp_path)
    findings = reconcile_settlements(load_imports(tmp_path), (200, 1800))
    for scores in evaluate_findings(findings, tmp_path / "ground_truth/scenarios.csv").values():
        assert scores["detected"] == scores["planted"] > 0 and scores["false_alarms"] == 0
    counts = Counter(f.category for f in findings)
    assert (counts["chargeback_reversed"], counts["multiple_partial_refund"]) == (10, 60)

def test_settlement_never_reads_ground_truth():
    text = Path("src/settlement/reconcile.py").read_text(encoding="utf-8").lower()
    assert "ground_truth" not in text and "evaluation" not in text and "open(" not in text
