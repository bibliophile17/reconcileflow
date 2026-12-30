"""Exception detection against ground truth, after reconciliation."""
import csv
import re

EXPECTED = {"bank_shortfall": ("deposit_shortfall", "settlement_id"),
            "missing_bank_deposit": ("missing_deposit", "settlement_id"),
            "delayed_settlement": ("delayed_settlement", "settlement_id"),
            "unexpected_deposit": ("unexpected_deposit", "narration"),
            "fee_overcharge": ("fee_rate_differs", "order_id"),
            "fee_arithmetic": ("fee_arithmetic", "order_id"),
            "duplicate_refund": ("duplicate_refund", "order_id"),
            "chargeback": ("open_chargeback", "order_id")}

def evaluate_findings(findings, truth_csv):
    with open(truth_csv, newline="", encoding="utf-8") as f:
        truth = list(csv.DictReader(f))
    report = {}
    for scenario, (category, key) in EXPECTED.items():
        expected = {r["entity_id"] for r in truth if r["scenario"] == scenario}
        found = set()
        for item in findings:
            if item.category != category:
                continue
            for record in item.records:
                value = record.values.get(key)
                if value:
                    found.add(re.search(r"UNKNOWN\d+", value).group() if key == "narration" else value)
        report[scenario] = {"planted": len(expected), "detected": len(expected & found),
                            "false_alarms": len(found - expected)}
    return report
