"""Settlement, fee, refund and chargeback checks. Integer paise; no UI, no ground truth.

Line types: payment (+), refund (-), chargeback (-), reversal (+, returns a chargeback).
Every finding that is not "confirmed" is an exception.
"""
import re
from collections import defaultdict
from dataclasses import dataclass
from src.reconciliation.engine import day, match_settlements

SIGN = {"payment": 1, "refund": -1, "chargeback": -1, "reversal": 1}
REF_FIELDS = ("settlement_id", "bank_ref", "order_id", "txn_id", "refund_ref", "adjustment_ref")

@dataclass(frozen=True)
class Finding:
    area: str            # payment, line, batch, bank, refund, chargeback
    category: str
    status: str          # confirmed, suggested, needs_review, mismatch, unmatched, duplicate
    reason: str
    records: tuple = ()
    difference_paise: int = None

    def sources(self):
        return "; ".join(f"{r.file_name} row {r.row_number}" for r in self.records)

    def references(self):
        found = {f"{k}={r.values[k]}" for r in self.records for k in REF_FIELDS if r.values.get(k)}
        return ", ".join(sorted(found))

def _line_key(line):
    ref = line.values.get("adjustment_ref") or (
        line.values.get("txn_id") if line.values["line_type"].lower() == "payment" else None)
    return (line.values["line_type"].lower(), ref) if ref else None

def check_lines(lines, fee_schedule):
    """Return findings and the lines that may be counted (each event once)."""
    findings, counted, seen = [], [], {}
    for line in lines:
        v = line.values
        kind, gross, fee, tax = v["line_type"].lower(), v["amount_paise"], v["fee_paise"], v["tax_paise"]
        if kind not in SIGN or gross * SIGN[kind] <= 0:
            findings.append(Finding("line", "invalid_line", "needs_review",
                                    "unknown line type or wrong sign", (line,)))
        key = _line_key(line)
        if key and key in seen:
            findings.append(Finding("line", "duplicate_settlement_line", "duplicate",
                                    "same event already reported; counted once", (seen[key], line), v["net_paise"]))
            continue
        seen[key] = line
        counted.append(line)
        gap = v["net_paise"] - (gross - fee - tax)
        if gap:
            findings.append(Finding("line", "fee_arithmetic", "mismatch",
                                    "net is not gross - fee - tax", (line,), gap))
        if fee_schedule and kind == "payment":
            fee_bps, tax_bps = fee_schedule
            agreed_fee = gross * fee_bps // 10000
            fee_gap = fee - agreed_fee
            tax_gap = tax - agreed_fee * tax_bps // 10000  # includes tax on any excess fee
            if abs(fee_gap) > 1 or abs(tax_gap) > 1:  # 1 paisa rounding allowance
                findings.append(Finding("line", "fee_rate_differs", "mismatch",
                                        "fee or tax differs from the agreed rate", (line,), fee_gap + tax_gap))
    return findings, counted

def check_payments(payments, lines):
    categories = {"confirmed": "payment_settled", "suggested": "payment_link_unproven",
                  "needs_review": "payment_link_ambiguous", "mismatch": "payment_amount_differs",
                  "duplicate": "duplicate_payment"}
    findings = []
    for r in match_settlements(payments, lines):
        category = categories.get(r.status) or (
            "settlement_without_payment" if r.rule == "line_without_payment" else "payment_not_settled")
        findings.append(Finding("payment", category, r.status, r.reason, r.left + r.right, r.amount_diff_paise))
    return findings

def check_batches(settlements, counted, payments, max_delay_days):
    findings, by_batch, heads = [], defaultdict(list), defaultdict(list)
    for line in counted:
        by_batch[line.values["settlement_id"]].append(line)
    for head in settlements:
        heads[head.values["settlement_id"]].append(head)
    captured = {p.values["txn_id"]: day(p.values["occurred_at"]) for p in payments if p.values.get("txn_id")}
    by_order = {p.values["order_id"]: day(p.values["occurred_at"]) for p in payments if p.values.get("order_id")}
    valid = []
    for sid, group in heads.items():
        if len(group) > 1:
            findings.append(Finding("batch", "duplicate_batch", "needs_review",
                                    "settlement ID appears more than once", tuple(group)))
            continue
        head = group[0]
        lines = by_batch.pop(sid, [])
        valid.append(head)
        expected = sum(l.values["amount_paise"] - l.values["fee_paise"] - l.values["tax_paise"] for l in lines)
        gap = head.values["net_paise"] - expected
        findings.append(Finding("batch", "batch_total_differs" if gap else "batch_total_agrees",
                                "mismatch" if gap else "confirmed",
                                f"expected net {expected} paise from {len(lines)} lines", (head, *lines), gap))
        dates = [captured.get(l.values.get("txn_id")) or by_order.get(l.values.get("order_id"))
                 for l in lines if l.values["line_type"].lower() == "payment"]
        dates = [d for d in dates if d]
        if dates and (day(head.values["occurred_at"]) - max(dates)).days > max_delay_days:
            findings.append(Finding("batch", "delayed_settlement", "needs_review",
                                    f"settled more than {max_delay_days} days after last capture", (head,)))
    for sid, lines in by_batch.items():
        if sid not in heads:
            findings.append(Finding("batch", "lines_without_batch", "unmatched",
                                    "no settlement header", tuple(lines)))
    return findings, valid

def check_bank(heads, bank, max_delay_days):
    findings, claimed = [], set()
    def tokens(row):
        ref = row.values.get("bank_ref")
        return {ref} if ref else set(re.findall(r"[A-Za-z0-9]+", row.values["narration"]))
    index = defaultdict(list)
    for row in bank:
        for token in tokens(row):
            index[token].append(row)
    utr_uses = defaultdict(int)
    for head in heads:
        utr_uses[head.values["bank_ref"]] += 1
    missing = []
    for head in heads:
        rows = index.get(head.values["bank_ref"], [])
        net = head.values["net_paise"]
        claimed |= {r.row_number for r in rows}
        if not rows:
            missing.append(head)
            continue
        if len(rows) > 1 or utr_uses[head.values["bank_ref"]] > 1:
            findings.append(Finding("bank", "ambiguous_deposit", "needs_review",
                                    "bank reference is not unique", (head, *rows)))
            continue
        gap = rows[0].values["amount_paise"] - net
        category = "deposit_agrees" if not gap else "deposit_shortfall" if gap < 0 else "deposit_excess"
        findings.append(Finding("bank", category, "mismatch" if gap else "confirmed",
                                "matched by bank reference", (head, rows[0]), gap))
        lag = (day(rows[0].values["occurred_at"]) - day(head.values["occurred_at"])).days
        if lag > max_delay_days:
            findings.append(Finding("bank", "delayed_deposit", "needs_review",
                                    "bank date is late", (head, rows[0])))
    for head in missing:
        near = [r for r in bank if r.row_number not in claimed
                and r.values["amount_paise"] == head.values["net_paise"]
                and 0 <= (day(r.values["occurred_at"]) - day(head.values["occurred_at"])).days <= max_delay_days]
        if near:
            findings.append(Finding("bank", "possible_deposit", "needs_review",
                                    "amount and date fit but no bank reference", (head, *near)))
            claimed |= {r.row_number for r in near}
        else:
            findings.append(Finding("bank", "missing_deposit", "unmatched",
                                    "no bank credit found", (head,), -head.values["net_paise"]))
    findings += [Finding("bank", "unexpected_deposit", "unmatched", "no settlement explains this credit",
                         (r,), r.values["amount_paise"]) for r in bank if r.row_number not in claimed]
    return findings

def check_refunds(refunds, payments, lines):
    findings, unique, conflicts = [], [], []
    by_ref = defaultdict(list)
    for refund in refunds:
        by_ref[refund.values["refund_ref"]].append(refund)
    for group in by_ref.values():
        if any(g.values != group[0].values for g in group):
            conflicts.append(group)
            continue
        unique.append(group[0])
        findings += [Finding("refund", "duplicate_refund", "duplicate", "same refund row again; counted once",
                             (group[0], extra), extra.values["amount_paise"]) for extra in group[1:]]
    findings += [Finding("refund", "conflicting_refund", "needs_review",
                         "one refund reference with different details", tuple(g)) for g in conflicts]

    by_txn = defaultdict(list)
    for group in conflicts:  # their deductions are covered by the conflict finding
        deductions_to_skip = group[0].values["refund_ref"]
        lines = [l for l in lines if l.values.get("adjustment_ref") != deductions_to_skip
                 or l.values["line_type"].lower() != "refund"]
    for p in payments:
        if p.values.get("txn_id") and (p.values.get("status", "captured") or "").lower() == "captured":
            by_txn[p.values["txn_id"]].append(p)
    paid = {t: g[0] for t, g in by_txn.items() if all(p.values == g[0].values for p in g)}
    returned = defaultdict(list)   # txn -> unique refunds
    deductions = defaultdict(list)
    for line in lines:
        if line.values["line_type"].lower() == "refund":
            deductions[line.values.get("adjustment_ref")].append(line)
    for refund in unique:
        txn = refund.values.get("txn_id")
        if txn in paid and refund.values.get("order_id") in (None, paid[txn].values.get("order_id")):
            returned[txn].append(refund)
            continue
        category = "refund_without_payment" if txn and txn not in by_txn else "refund_link_unproven"
        findings.append(Finding("refund", category, "needs_review",
                                "original payment cannot be proved by transaction ID", (refund,)))
        deductions.pop(refund.values["refund_ref"], None)

    for txn, group in returned.items():
        payment = paid[txn]
        limit = payment.values["amount_paise"]
        total = sum(r.values["amount_paise"] for r in group)
        looks = defaultdict(int)
        for r in group:
            looks[(r.values["amount_paise"], r.values["occurred_at"])] += 1
        for r in group:
            amount = r.values["amount_paise"]
            found = deductions.pop(r.values["refund_ref"], [])
            kind = "multiple_partial" if len(group) > 1 else "full" if amount == limit else "partial"
            diff = None
            if total > limit:
                category, status, diff = "refunds_exceed_payment", "needs_review", total - limit
            elif looks[(amount, r.values["occurred_at"])] > 1:
                category, status = "possible_duplicate_refund", "needs_review"
            elif not found:
                category, status, diff = "refund_not_deducted", "unmatched", amount
            elif len(found) > 1:
                category, status = "refund_deducted_twice", "duplicate"
            elif found[0].values.get("txn_id") != txn:
                category, status = "refund_link_unproven", "needs_review"
            elif -found[0].values["amount_paise"] != amount:
                category, status, diff = "refund_amount_differs", "mismatch", -found[0].values["amount_paise"] - amount
            else:
                category, status = f"{kind}_refund", "confirmed"
            findings.append(Finding("refund", category, status, "refund against its payment",
                                    (r, payment, *found), diff))
    findings += [Finding("refund", "deduction_without_refund", "unmatched",
                         "settlement deducts a refund that is not in the refund file", tuple(found))
                 for found in deductions.values()]
    return findings, paid, returned

def check_chargebacks(counted, paid, refunds_by_txn):
    findings, events = [], defaultdict(lambda: {"chargeback": [], "reversal": []})
    for line in counted:
        kind = line.values["line_type"].lower()
        if kind in ("chargeback", "reversal"):
            events[line.values.get("txn_id")][kind].append(line)
    for txn, group in events.items():
        backs, open_reversals = group["chargeback"], list(group["reversal"])
        payment, still_out = paid.get(txn), []
        for back in backs:
            match = [r for r in open_reversals if r.values["amount_paise"] == -back.values["amount_paise"]
                     and r.values.get("adjustment_ref") == back.values.get("adjustment_ref")]
            if match and back.values.get("adjustment_ref") and payment:
                open_reversals.remove(match[0])
                findings.append(Finding("chargeback", "chargeback_reversed", "confirmed",
                                        "chargeback returned in full", (payment, back, match[0]), 0))
            else:
                still_out.append(back)
        for back in still_out:
            findings.append(Finding("chargeback", "open_chargeback" if payment else "chargeback_without_payment",
                                    "needs_review", "money taken back and not returned",
                                    (back, payment) if payment else (back,), back.values["amount_paise"]))
        findings += [Finding("chargeback", "reversal_without_chargeback", "needs_review",
                             "no chargeback for this reversal", (r,)) for r in open_reversals]
        if payment and still_out:
            out = -sum(b.values["amount_paise"] for b in still_out)
            out += sum(r.values["amount_paise"] for r in refunds_by_txn.get(txn, []))
            if out > payment.values["amount_paise"]:
                findings.append(Finding("chargeback", "refunded_and_charged_back", "needs_review",
                                        "returned more than was captured", (payment, *still_out),
                                        out - payment.values["amount_paise"]))
    return findings

def reconcile_settlements(imports, fee_schedule=None, max_delay_days=3):
    """fee_schedule: (fee_bps, tax_bps) as integers, or None to skip the rate check."""
    rows = {name: imports[name]["accepted"] for name in
            ("payments", "settlement_lines", "settlements", "bank", "refunds")}
    findings, counted = check_lines(rows["settlement_lines"], fee_schedule)
    findings += check_payments(rows["payments"], rows["settlement_lines"])
    batch, heads = check_batches(rows["settlements"], counted, rows["payments"], max_delay_days)
    refund, paid, returned = check_refunds(rows["refunds"], rows["payments"], rows["settlement_lines"])
    findings += batch + check_bank(heads, rows["bank"], max_delay_days) + refund
    findings += check_chargebacks(counted, paid, returned)
    rejected = [Finding("line", "rejected_source_row", "needs_review",
                        f"{r.file_name} row {r.row_number} rejected: {'; '.join(r.reasons)}")
                for name in rows for r in imports[name].get("rejected", [])]
    return findings + rejected

def summarise_findings(findings):
    """Counts and net differences per category. Absolute value stops +/- cancelling out."""
    summary = {}
    for f in findings:
        row = summary.setdefault((f.area, f.category, f.status), [0, 0])
        row[0] += 1
        row[1] += abs(f.difference_paise or 0)
    return [{"area": a, "category": c, "status": s, "count": n, "absolute_difference_paise": d}
            for (a, c, s), (n, d) in sorted(summary.items())]
