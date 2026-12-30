"""One reconciliation run, independent of the UI."""
from src.reconciliation.engine import reconcile
from src.review.cases import build_cases
from src.settlement.reconcile import reconcile_settlements

SETTLEMENT = {"payments", "settlement_lines", "settlements", "bank", "refunds"}

def run(imports, fee_schedule=None, max_delay_days=3, window_days=1):
    results = reconcile(imports, window_days)
    findings = (reconcile_settlements(imports, fee_schedule, max_delay_days)
                if SETTLEMENT <= imports.keys() else [])
    return results, findings, build_cases(results, findings, imports)
