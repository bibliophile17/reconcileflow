"""Turn matching results and settlement findings into review cases. Nothing is changed."""
import hashlib
import json
from src.reconciliation.engine import day

HIGH = {"missing_deposit", "deposit_shortfall", "deposit_excess", "unexpected_deposit", "open_chargeback",
        "chargeback_without_payment", "refunded_and_charged_back", "refunds_exceed_payment",
        "missing_payment", "possible_double_charge", "order_id_amount_differs"}
LOW = {"duplicate_payment", "duplicate_refund", "duplicate_order", "delayed_settlement",
       "delayed_deposit", "payment_link_unproven"}

def _evidence(r):
    return {"source": r.source_type, "file": r.file_name, "row": r.row_number, "sha256": r.sha256,
            "raw": r.raw, "values": r.values}

def _case(area, category, status, reason, records, diff, extra=""):
    evidence = [_evidence(r) for r in records]
    key = json.dumps([area, category, extra, reason, diff, sorted((e["sha256"], e["file"], e["row"]) for e in evidence)])
    amounts = [r.values.get("amount_paise") or r.values.get("net_paise") or 0 for r in records]
    dates = [day(r.values["occurred_at"]).isoformat() for r in records if r.values.get("occurred_at")]
    return {"id": "RF-" + hashlib.sha256(key.encode()).hexdigest()[:12], "area": area,
            "category": category, "detected_as": status, "reason": reason,
            "severity": "high" if category in HIGH else "low" if category in LOW else "medium",
            "amount_paise": abs(diff) if diff else abs(amounts[0]) if amounts else 0,
            "date": min(dates) if dates else None, "evidence": evidence}

def build_cases(results, findings, imports):
    cases = [_case("order_payment", r.rule, r.status, r.reason, r.left + r.right, r.amount_diff_paise)
             for r in results if r.pair == "order_payment" and r.status != "confirmed"]
    skip = {"duplicate_payment", "rejected_source_row"}  # already covered above and below
    cases += [_case(f.area, f.category, f.status, f.reason, f.records, f.difference_paise)
              for f in findings if f.status != "confirmed" and f.category not in skip]
    for name, data in imports.items():
        for r in data.get("rejected", []):
            text = f"{name} {r.file_name} row {r.row_number}: {'; '.join(r.reasons)}"
            cases.append(_case("intake", "rejected_source_row", "needs_review", text, (), None,
                               text + str(r.raw)))
    return list({c["id"]: c for c in cases}.values())
