"""Compare confirmed order-payment links with ground truth, after matching."""
import csv

def evaluate_links(results, truth_csv):
    with open(truth_csv, newline="", encoding="utf-8") as f:
        truth = {(r["order_id"], int(r["gateway_row"])) for r in csv.DictReader(f)}
    predicted = {(o.values["order_id"], p.row_number)
                 for r in results if r.pair == "order_payment" and r.status == "confirmed"
                 for o in r.left for p in r.right}
    hits = len(truth & predicted)
    return {"true_links": len(truth), "confirmed_links": len(predicted),
            "false_matches": len(predicted - truth),
            "precision": round(hits / len(predicted), 4) if predicted else None,
            "recall": round(hits / len(truth), 4) if truth else None}
