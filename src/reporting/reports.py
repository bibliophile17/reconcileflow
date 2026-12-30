"""CSV and HTML exports with source traceability."""
import csv
import html
import io
from src.money import format_paise

def _safe(value):  # stop spreadsheet formula injection
    return "'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@")) else value

def to_csv(rows):
    if not rows:
        return ""
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: _safe(v) for k, v in row.items()} for row in rows)
    return out.getvalue()

def case_rows(cases):
    refs = ("order_id", "txn_id", "settlement_id", "bank_ref", "refund_ref", "adjustment_ref")
    return [{"exception_id": c["id"], "status": c["status"], "severity": c["severity"],
             "category": c["category"], "amount_inr": format_paise(c["amount_paise"]),
             "amount_paise": c["amount_paise"], "date": c["date"] or "", "reason": c["reason"],
             "references": "; ".join(sorted({f"{k}={e['values'][k]}" for e in c["evidence"]
                                             for k in refs if e["values"].get(k)})),
             "source_rows": "; ".join(f"{e['file']} row {e['row']}" for e in c["evidence"])}
            for c in cases]

def _table(rows):
    if not rows:
        return "<p>None.</p>"
    head = "".join(f"<th>{html.escape(str(k))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r.values()) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>"

def html_report(metrics, by_category, cases):
    style = ("body{font:14px system-ui;margin:32px;color:#222}table{border-collapse:collapse;width:100%}"
             "td,th{border:1px solid #ccc;padding:4px 8px;text-align:left;vertical-align:top}th{background:#f2f0eb}")
    open_cases = [c for c in cases if c["severity"] == "high" and c["status"] not in ("approved", "rejected")]
    open_cases.sort(key=lambda c: -c["amount_paise"])
    return (f"<!doctype html><meta charset='utf-8'><title>ReconcileFlow report</title><style>{style}</style>"
            "<h1>ReconcileFlow reconciliation report</h1><p>Portfolio demonstration, not certified accounting. "
            "Reviewer names are typed, not authenticated.</p><h2>Executive summary</h2>"
            + _table([{"measure": k, "value": v} for k, v in metrics.items()])
            + "<h2>Exceptions by category</h2><p>Categories can overlap, so do not add their amounts.</p>"
            + _table(by_category) + "<h2>Largest high-severity items needing attention</h2>"
            + _table(case_rows(open_cases[:20])) + "<h2>Exception register</h2>" + _table(case_rows(cases)))
