"""Source types, canonical fields and header aliases."""
import re

# field: (kind, required_column, blank_allowed)
_ID, _OPT_ID = ("id", True, False), ("id", False, True)
SCHEMAS = {
    "orders": {"order_id": _ID, "amount": ("positive", True, False),
               "occurred_at": ("time", True, False), "customer_ref": _OPT_ID,
               "currency": ("currency", False, False)},
    "payments": {"txn_id": ("id", True, True), "order_id": _OPT_ID,
                 "amount": ("positive", True, False), "occurred_at": ("time", True, False),
                 "currency": ("currency", False, False), "status": ("text", False, True)},
    "refunds": {"refund_ref": _ID, "txn_id": _OPT_ID, "order_id": _OPT_ID,
                "amount": ("positive", True, False), "occurred_at": ("date", True, False),
                "currency": ("currency", False, False)},
    "settlement_lines": {"settlement_id": _ID, "line_type": ("text", True, False),
                         "order_id": _OPT_ID, "txn_id": _OPT_ID,
                         "amount": ("signed", True, False), "fee": ("signed", True, False),
                         "tax": ("signed", True, False), "net": ("signed", True, False),
                         "adjustment_ref": _OPT_ID},
    "settlements": {"settlement_id": _ID, "bank_ref": _ID,
                    "occurred_at": ("date", True, False), "net": ("signed", True, False)},
    "bank": {"occurred_at": ("date", True, False), "narration": ("text", True, False),
             "amount": ("positive", True, False), "bank_ref": _OPT_ID},
}

ALIASES = {
    "order_id": "order_id order_no order_number order_ref merchant_reference",
    "customer_ref": "customer_ref customer_id customer_reference buyer_ref",
    "txn_id": "txn_id transaction_id txn_ref payment_reference gateway_ref original_txn gateway_transaction",
    "refund_ref": "refund_ref refund_reference refund_id",
    "amount": "amount amt order_total refund_amt gross gross_amount credit",
    "occurred_at": "occurred_at transaction_date placed_at captured_utc refund_date settled_on value_date date",
    "currency": "currency ccy",
    "status": "status payment_status",
    "line_type": "line_type transaction_type",
    "settlement_id": "settlement_id batch_id",
    "adjustment_ref": "adjustment_ref adjustment_reference dispute_id",
    "fee": "fee gateway_fee",
    "tax": "tax_on_fee tax gst",
    "net": "net net_amount",
    "bank_ref": "bank_ref utr bank_reference",
    "narration": "narration description particulars",
}

def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())

def suggest_mapping(source_type: str, columns) -> dict:
    """Exact alias matches only. Two candidate columns means no suggestion."""
    result = {}
    for field in SCHEMAS[source_type]:
        known = {_key(a) for a in ALIASES[field].split()}
        hits = [c for c in columns if _key(c) in known]
        if len(hits) == 1:
            result[field] = hits[0]
    return result
