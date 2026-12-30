"""Metrics computed after reconciliation. Ground truth is read only in this package."""
import csv
from dataclasses import replace
from datetime import datetime
from statistics import median
from src.evaluation.matching_metrics import evaluate_links
from src.evaluation.settlement_metrics import evaluate_findings
from src.money import format_paise
from src.reconciliation.engine import CONFIRMED, SUGGESTED, Result, day, match_orders
from src.review.workflow import FINAL

def _link(order, payment):
    return Result("order_payment", CONFIRMED, "baseline", "", (order,), (payment,))

def _baselines(orders, payments):
    by_id, by_amount = {}, {}
    for o in orders:
        by_id[o.values["order_id"]] = o
        by_amount.setdefault(o.values["amount_paise"], []).append(o)
    reference = [_link(by_id[p.values["order_id"]], p) for p in payments if p.values.get("order_id") in by_id]
    amount = []
    for p in payments:
        near = [o for o in by_amount.get(p.values["amount_paise"], [])
                if 0 <= (day(p.values["occurred_at"]) - day(o.values["occurred_at"])).days <= 1]
        if near:
            amount.append(_link(near[0], p))
    return reference, amount

def compare_approaches(orders, payments, truth_csv, rejected_order_ids=()):
    """Run each approach on the data as generated, then with every 5th order ID removed."""
    degraded = [replace(p, values={**p.values, "order_id": None}) if i % 5 == 0 else p
                for i, p in enumerate(payments)]
    rows = []
    for dataset, pays in (("as generated", payments), ("20% of order IDs removed", degraded)):
        engine = match_orders(orders, pays, rejected_order_ids)
        reference, amount = _baselines(orders, pays)
        aggressive = engine + [replace(r, status=CONFIRMED) for r in engine if r.status in (SUGGESTED, "needs_review")
                               and r.rule == "amount_date_candidate"]
        for name, result in (("order ID only", reference), ("amount and date only", amount),
                             ("ordered rules with abstention", engine), ("rules + auto-accept candidates", aggressive)):
            score = evaluate_links(result, truth_csv)
            held = {p.row_number for r in result if r.status in (SUGGESTED, "needs_review") for p in r.right}
            made = score["confirmed_links"]
            rows.append({"dataset": dataset, "approach": name, "confirmed": made,
                         "false_matches": score["false_matches"], "precision": score["precision"],
                         "recall": score["recall"],
                         "false_match_rate": round(score["false_matches"] / made, 4) if made else None,
                         "abstention_rate": round(len(held) / len(pays), 4)})
    return rows

def exception_detection(results, findings, truth_csv):
    report = evaluate_findings(findings, truth_csv)
    with open(truth_csv, newline="", encoding="utf-8") as f:
        truth = list(csv.DictReader(f))
    for scenario, rule in (("missing_payment", "missing_payment"), ("wrong_amount", "order_id_amount_differs"),
                           ("duplicate_payment", "duplicate_payment")):
        expected = {r["entity_id"] for r in truth if r["scenario"] == scenario}
        found = {x.values.get("order_id") for r in results if r.pair == "order_payment" and r.rule == rule
                 for x in r.left + r.right}
        report[scenario] = {"planted": len(expected), "detected": len(expected & found),
                            "false_alarms": len(found - expected)}
    rows = []
    for name, v in report.items():
        flagged = v["detected"] + v["false_alarms"]
        rows.append({"scenario": name, **v, "precision": round(v["detected"] / flagged, 4) if flagged else None,
                     "recall": round(v["detected"] / v["planted"], 4) if v["planted"] else None})
    return rows

def financial_metrics(results, findings, cases):
    orders = [r for r in results if r.pair == "order_payment"]
    value = lambda keep, side: sum(x.values["amount_paise"] for r in orders if keep(r) for x in getattr(r, side))
    bank = sum(abs(f.difference_paise or 0) for f in findings if f.area == "bank" and f.status != "confirmed")
    return {"Confirmed matched order value (INR)": format_paise(value(lambda r: r.status == CONFIRMED, "left")),
            "Orders without a payment (INR)": format_paise(value(lambda r: r.rule == "missing_payment", "left")),
            "Unexplained bank differences, absolute (INR)": format_paise(bank),
            "Outstanding exceptions": sum(c["status"] not in FINAL for c in cases),
            "Outstanding high severity": sum(c["status"] not in FINAL and c["severity"] == "high" for c in cases)}

def workload(cases, audit):
    ids = {c["id"] for c in cases}
    events = {}
    for e in audit:
        if e["case_id"] in ids:
            events.setdefault(e["case_id"], []).append(e)
    spans = [(datetime.fromisoformat(v[-1]["at"]) - datetime.fromisoformat(v[0]["at"])).total_seconds()
             for v in events.values() if len(v) > 1 and v[-1]["new"] in FINAL]
    return {"Exceptions": len(cases), "Exceptions reviewed": len(events),
            "Decisions recorded": sum(map(len, events.values())),
            "Unresolved": sum(c["status"] not in FINAL for c in cases),
            "Median elapsed seconds, first action to final (not effort)": median(spans) if spans else "not measurable yet"}
