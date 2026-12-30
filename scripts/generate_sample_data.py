"""Seeded synthetic data. Ground truth goes to a separate folder."""
import csv
import json
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from src.money import format_paise as money

IST = timezone(timedelta(hours=5, minutes=30))
PLANTED = {"missing_payment": 20, "duplicate_payment": 20, "wrong_amount": 20,
           "split_payment": 30, "partial_refund": 150, "full_refund": 40,
           "duplicate_refund": 10, "missing_txn_id": 25, "date_boundary": 20,
           "currency_mismatch": 10, "multi_partial_refund": 30, "chargeback": 15,
           "chargeback_reversed": 10, "fee_overcharge": 10, "fee_arithmetic": 5}

def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)

def generate(out, seed=42, n=2000, batches=150):
    out, rng = Path(out), random.Random(seed)
    picks = iter(rng.sample(range(n), sum(PLANTED.values())))
    label = {next(picks): name for name, c in PLANTED.items() for _ in range(c)}
    orders, payments, refunds, truth, links = [], [], [], [], []
    lines = [[] for _ in range(batches)]  # (type, order, txn, gross, fee, tax)
    start = datetime(2026, 9, 1, tzinfo=IST)
    for i in range(n):
        case = label.get(i, "clean")
        oid, amount = f"ORD{i:05d}", rng.randrange(20000, 500000, 100)
        b = i * batches // n
        when = start + timedelta(days=b // 3, seconds=rng.randrange(36000, 72000))
        if case == "date_boundary":
            when = when.replace(hour=0, minute=10)
        orders.append([oid, f"CUST{rng.randrange(600):04d}", when.isoformat(), money(amount),
                       "USD" if case == "currency_mismatch" else "INR"])
        truth.append([oid, case])
        if case == "missing_payment":
            continue
        paid = amount - 5000 if case == "wrong_amount" else amount
        parts = [paid // 2, paid - paid // 2] if case == "split_payment" else [paid]
        for k, part in enumerate(parts):
            txn = f"TXN{i:05d}{k}"
            shown = "" if case == "missing_txn_id" else txn
            utc = (when + timedelta(minutes=2 + k)).astimezone(timezone.utc)
            row = [shown, oid, utc.strftime("%Y-%m-%dT%H:%M:%SZ"), money(part), "INR", "captured"]
            payments.append(row)
            links.append([oid, len(payments) + 1])  # CSV row number
            if case == "duplicate_payment":
                payments.append(row)  # the extra copy is not a valid link
            fee = part * (3 if case == "fee_overcharge" else 2) // 100
            tax = fee * 18 // 100
            net = part - fee - tax - (100 if case == "fee_arithmetic" else 0)
            lines[b].append(("payment", oid, shown, part, fee, tax, net, ""))
        if case in ("partial_refund", "full_refund", "duplicate_refund"):
            value = amount if case == "full_refund" else amount // 4
            row = [f"RF{i:05d}", f"TXN{i:05d}0", oid,
                   (when + timedelta(days=1)).strftime("%d-%m-%Y"), money(value)]
            refunds.extend([row] * (2 if case == "duplicate_refund" else 1))
            later = min(b + 1, batches - 1)
            lines[later].append(("refund", oid, f"TXN{i:05d}0", -value, 0, 0, -value, f"RF{i:05d}"))
        if case == "multi_partial_refund":
            for k, (ref, value) in enumerate((("A", amount // 4), ("B", amount // 5)), start=1):
                refunds.append([f"RF{i:05d}{ref}", f"TXN{i:05d}0", oid,
                                (when + timedelta(days=k)).strftime("%d-%m-%Y"), money(value)])
                lines[min(b + k, batches - 1)].append(
                    ("refund", oid, f"TXN{i:05d}0", -value, 0, 0, -value, f"RF{i:05d}{ref}"))
        if case in ("chargeback", "chargeback_reversed"):
            events = [("chargeback", -amount, 1), ("reversal", amount, 2)]
            for kind, value, later_by in events[:1 if case == "chargeback" else 2]:
                lines[min(b + later_by, batches - 1)].append(
                    (kind, oid, f"TXN{i:05d}0", value, 0, 0, value, f"CB{i:05d}"))

    special = rng.sample(range(batches), 11)
    delayed, short, missing = special[:5], special[5:8], special[8:]
    settlement, summary, bank = [], [], []
    for b, batch in enumerate(lines):
        sid, utr = f"SET{b:04d}", f"UTR{seed:03d}{b:06d}"
        net = sum(line[6] for line in batch)
        date = start + timedelta(days=b // 3 + (11 if b in delayed else 2))
        for kind, oid, txn, g, f, t, line_net, ref in batch:
            settlement.append([sid, kind, oid, txn, money(g), money(f), money(t), money(line_net), ref])
        summary.append([sid, utr, date.strftime("%Y-%m-%d"), money(net)])
        case = "delayed_settlement" if b in delayed else "clean"
        if b in missing:
            case = "missing_bank_deposit"
        else:
            credit = net - 5000 if b in short else net
            case = "bank_shortfall" if b in short else case
            bank.append([date.strftime("%d/%m/%Y"), f"NEFT {utr} GATEWAY", money(credit)])
        truth.append([sid, case])
    for k in range(3):
        bank.append(["15/09/2026", f"NEFT UNKNOWN{k}", money(100000 + k)])
        truth.append([f"UNKNOWN{k}", "unexpected_deposit"])

    src = out / "sources"
    write(src / "orders.csv", ["order_no", "buyer_ref", "placed_at", "order_total", "ccy"], orders)
    write(src / "gateway.csv", ["txn_ref", "merchant_reference", "captured_utc", "amt", "currency", "status"], payments)
    write(src / "refunds.csv", ["refund_reference", "original_txn", "order_ref", "refund_date", "refund_amt"], refunds)
    write(src / "settlement_lines.csv", ["settlement_id", "line_type", "order_id", "payment_reference", "gross", "fee", "tax_on_fee", "net", "adjustment_ref"], settlement)
    write(src / "settlements.csv", ["settlement_id", "utr", "settled_on", "net_amount"], summary)
    write(src / "bank.csv", ["value_date", "narration", "credit"], bank)
    write(out / "ground_truth" / "scenarios.csv", ["entity_id", "scenario"], truth)
    write(out / "ground_truth" / "order_payment_links.csv", ["order_id", "gateway_row"], links)
    report = {"seed": seed, "orders": len(orders), "payments": len(payments),
              "refund_rows": len(refunds), "batches": batches, "bank_rows": len(bank),
              "scenarios": dict(sorted(Counter(s for _, s in truth).items()))}
    (out / "generation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report

if __name__ == "__main__":
    print(json.dumps(generate("data/generated"), indent=2))
