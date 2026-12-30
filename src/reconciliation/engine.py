"""Deterministic matching. No UI, no ground truth, integer paise only.

Order to payment: isolate duplicates, then match by order ID (split payments summed),
then propose amount/date candidates. Payment to settlement line: transaction ID first.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from src.normalization.values import IST

CONFIRMED, SUGGESTED, UNMATCHED = "confirmed", "suggested", "unmatched"
DUPLICATE, MISMATCH, REVIEW = "duplicate", "mismatch", "needs_review"
STATUSES = (CONFIRMED, SUGGESTED, UNMATCHED, DUPLICATE, MISMATCH, REVIEW)

@dataclass(frozen=True)
class Result:
    pair: str                        # order_payment or payment_settlement
    status: str
    rule: str
    reason: str
    left: tuple = ()                 # source Records (file, row, raw values)
    right: tuple = ()
    amount_diff_paise: int = None    # right minus left
    date_diff_days: int = None
    score: int = None                # ranks suggestions only, never confirms

def day(value: str) -> date:
    if len(value) == 10:
        return date.fromisoformat(value)
    return datetime.fromisoformat(value).astimezone(IST).date()

def total(records) -> int:
    return sum(r.values["amount_paise"] for r in records)

def result(pair, status, rule, reason, left=(), right=(), score=None):
    left, right = tuple(left), tuple(right)
    diff = days = None
    if left and right:
        diff = total(right) - total(left)
        if "occurred_at" in left[0].values and "occurred_at" in right[0].values:
            days = (day(right[0].values["occurred_at"]) - day(left[0].values["occurred_at"])).days
    return Result(pair, status, rule, reason, left, right, diff, days, score)

def split_duplicates(records, key):
    """Return (usable, identical copies, conflicting groups). Blank keys are not grouped."""
    groups, usable, copies, conflicts = defaultdict(list), [], [], []
    for r in records:
        if r.values.get(key):
            groups[r.values[key]].append(r)
        else:
            usable.append(r)
    for group in groups.values():
        if len(group) == 1:
            usable.append(group[0])
        elif all(g.values == group[0].values for g in group):
            usable.append(group[0])
            copies += [(group[0], extra) for extra in group[1:]]
        else:
            conflicts.append(group)
    return usable, copies, conflicts

def match_orders(orders, payments, rejected_order_ids=(), rejected_payment_order_ids=(), window_days=1):
    pair, results = "order_payment", []
    orders, order_copies, order_conflicts = split_duplicates(orders, "order_id")
    payments, payment_copies, payment_conflicts = split_duplicates(payments, "txn_id")
    for first, extra in order_copies:
        results.append(result(pair, DUPLICATE, "duplicate_order",
                              f"same as row {first.row_number}", left=[extra]))
    for first, extra in payment_copies:
        results.append(result(pair, DUPLICATE, "duplicate_payment",
                              f"same transaction as row {first.row_number}", right=[extra]))
    disputed = set()  # order IDs that must not be confirmed
    for group in order_conflicts:
        disputed.add(group[0].values["order_id"])
    for group in payment_conflicts:
        results.append(result(pair, REVIEW, "conflicting_txn_id",
                              "one transaction ID with different details", right=group))
        disputed |= {p.values.get("order_id") for p in group}

    by_order, loose = defaultdict(list), []
    for p in payments:
        if "status" in p.values and (p.values["status"] or "").lower() != "captured":
            results.append(result(pair, REVIEW, "not_captured", "status is not 'captured'", right=[p]))
        elif p.values.get("order_id"):
            by_order[p.values["order_id"]].append(p)
        else:
            loose.append(p)

    for group in order_conflicts:
        oid = group[0].values["order_id"]
        results.append(result(pair, REVIEW, "conflicting_order_id",
                              "one order ID with different details", group, by_order.pop(oid, [])))

    waiting = []
    for order in orders:
        oid = order.values["order_id"]
        linked = by_order.pop(oid, [])
        blanks = Counter((p.values["amount_paise"], p.values["occurred_at"])
                         for p in linked if not p.values.get("txn_id"))
        amount = order.values["amount_paise"]
        if oid in disputed or oid in rejected_payment_order_ids:
            results.append(result(pair, REVIEW, "disputed_order",
                                  "a related row is conflicting, rejected or not captured", [order], linked))
        elif not linked:
            waiting.append(order)
        elif any(n > 1 for n in blanks.values()):
            results.append(result(pair, REVIEW, "possible_duplicate",
                                  "identical payments without transaction IDs", [order], linked))
        elif len(linked) > 1 and all(p.values["amount_paise"] == amount for p in linked):
            results.append(result(pair, REVIEW, "possible_double_charge",
                                  "several payments each equal the order total", [order], linked))
        elif total(linked) != amount:
            results.append(result(pair, MISMATCH, "order_id_amount_differs",
                                  "payments do not add up to the order total", [order], linked))
        else:
            note = "; transaction ID missing" if blanks else ""
            rule = "order_id_split" if len(linked) > 1 else "order_id_amount"
            results.append(result(pair, CONFIRMED, rule,
                                  "order ID and total agree" + note, [order], linked))

    for oid, linked in by_order.items():
        if oid in rejected_order_ids:
            results.append(result(pair, REVIEW, "order_rejected_at_import",
                                  f"order {oid} was rejected at import", right=linked))
        else:
            results.append(result(pair, UNMATCHED, "unknown_order",
                                  f"no order {oid} in the order file", right=linked))

    def near(order, payment):
        gap = (day(payment.values["occurred_at"]) - day(order.values["occurred_at"])).days
        return order.values["amount_paise"] == payment.values["amount_paise"] and 0 <= gap <= window_days

    candidates = {o.row_number: [p for p in loose if near(o, p)] for o in waiting}
    uses = Counter(p.row_number for found in candidates.values() for p in found)
    offered = set()
    for order in waiting:
        found = candidates[order.row_number]
        if not found:
            results.append(result(pair, UNMATCHED, "missing_payment", "no payment found", [order]))
            continue
        clear = len(found) == 1 and uses[found[0].row_number] == 1
        for p in found:  # one result per candidate, so each can be ranked
            offered.add(p.row_number)
            gap = (day(p.values["occurred_at"]) - day(order.values["occurred_at"])).days
            results.append(result(pair, SUGGESTED if clear else REVIEW, "amount_date_candidate",
                                  "same amount and close date, no order reference"
                                  if clear else "more than one possible match",
                                  [order], [p], score=max(0, 60 - 20 * gap)))
    for p in loose:
        if p.row_number not in offered:
            results.append(result(pair, UNMATCHED, "missing_reference",
                                  "payment has no order ID and no candidate", right=[p]))
    return results

def match_settlements(payments, lines):
    pair, results = "payment_settlement", []
    payments, copies, conflicts = split_duplicates(payments, "txn_id")
    lines = [l for l in lines if l.values["line_type"].lower() == "payment"]
    for first, extra in copies:
        results.append(result(pair, DUPLICATE, "duplicate_payment",
                              f"same transaction as row {first.row_number}", left=[extra]))
    by_txn, by_ref, open_lines = defaultdict(list), defaultdict(list), {}
    for line in lines:
        open_lines[line.row_number] = line
        if line.values.get("txn_id"):
            by_txn[line.values["txn_id"]].append(line)
        else:
            by_ref[(line.values.get("order_id"), line.values["amount_paise"])].append(line)

    def take(found):
        for line in found:
            open_lines.pop(line.row_number, None)
        return found

    for group in conflicts:
        found = take(by_txn.get(group[0].values["txn_id"], []))
        results.append(result(pair, REVIEW, "conflicting_txn_id",
                              "one transaction ID with different details", group, found))
    blank = Counter((p.values.get("order_id"), p.values["amount_paise"])
                    for p in payments if not p.values.get("txn_id"))
    competing = [p for p in payments if not p.values.get("txn_id")
                 and blank[(p.values.get("order_id"), p.values["amount_paise"])] > 1]
    for ref in sorted({(p.values.get("order_id") or "", p.values["amount_paise"]) for p in competing}):
        group = [p for p in competing if (p.values.get("order_id") or "", p.values["amount_paise"]) == ref]
        found = take(by_ref.get((ref[0] or None, ref[1]), []))
        results.append(result(pair, REVIEW, "competing_payments",
                              "several payments without IDs look alike", group, found))
    for p in [p for p in payments if p not in competing]:
        txn, ref = p.values.get("txn_id"), (p.values.get("order_id"), p.values["amount_paise"])
        found = take(by_txn.get(txn, [])) if txn else by_ref.get(ref, [])
        if "status" in p.values and (p.values["status"] or "").lower() != "captured":
            status, rule, why = REVIEW, "not_captured", "status is not 'captured'"
            take(found)
        elif txn and len(found) == 1:
            line = found[0]
            orders = {p.values.get("order_id"), line.values.get("order_id")} - {None}
            if line.values["amount_paise"] != p.values["amount_paise"]:
                status, rule, why = MISMATCH, "txn_id_amount_differs", "same ID, different amount"
            elif len(orders) > 1:
                status, rule, why = REVIEW, "txn_id_order_conflict", "order IDs disagree"
            else:
                status, rule, why = CONFIRMED, "txn_id_amount", "transaction ID and amount agree"
        elif not found:
            status, rule, why = UNMATCHED, "not_in_settlement", "no settlement line found"
        elif not txn and len(found) == 1 and ref[0]:
            status, rule, why = SUGGESTED, "order_id_amount_no_txn", "no transaction ID to prove the link"
            take(found)
        else:
            status, rule, why = REVIEW, "several_lines", "more than one possible settlement line"
            take(found)
        results.append(result(pair, status, rule, why, [p], found,
                              score=50 if status == SUGGESTED else None))
    for line in open_lines.values():
        results.append(result(pair, UNMATCHED, "line_without_payment",
                              "settlement line has no payment", right=[line]))
    return results

def summarise(results):
    """Per pair and status: result groups, source rows and paise on each side."""
    summary = {}
    for r in results:
        row = summary.setdefault(r.pair, {}).setdefault(
            r.status, {"groups": 0, "rows": set(), "left_paise": {}, "right_paise": {}})
        row["groups"] += 1
        for side, records in (("left_paise", r.left), ("right_paise", r.right)):
            for record in records:  # keyed by row so repeated candidates count once
                row["rows"].add((record.source_type, record.row_number))
                row[side][record.row_number] = record.values["amount_paise"]
    return {pair: {s: {"groups": v["groups"], "rows": len(v["rows"]),
                       "left_paise": sum(v["left_paise"].values()),
                       "right_paise": sum(v["right_paise"].values())}
                   for s, v in ((s, statuses[s]) for s in STATUSES if s in statuses)}
            for pair, statuses in summary.items()}

def reconcile(imports, window_days=1):
    """imports: {source_type: {"accepted", "rejected", "mapping"}}."""
    def rejected_ids(name):
        data = imports.get(name, {})
        column = data.get("mapping", {}).get("order_id")
        return {r.raw[column].strip() for r in data.get("rejected", [])
                if isinstance(r.raw, dict) and r.raw.get(column, "").strip()}

    payments = imports["payments"]["accepted"]
    results = match_orders(imports["orders"]["accepted"], payments, rejected_ids("orders"),
                           rejected_ids("payments"), window_days)
    if "settlement_lines" in imports:
        results += match_settlements(payments, imports["settlement_lines"]["accepted"])
    return results
