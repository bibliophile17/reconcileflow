"""Run settlement reconciliation on the generated data, then evaluate it."""
import json
from scripts.run_matching import load_imports
from src.evaluation.settlement_metrics import evaluate_findings
from src.settlement.reconcile import reconcile_settlements, summarise_findings

if __name__ == "__main__":
    # 2% fee and 18% tax on fee: the synthetic agreement used by the generator
    findings = reconcile_settlements(load_imports("data/generated"), fee_schedule=(200, 1800))
    for row in summarise_findings(findings):
        print(f"{row['area']:11}{row['category']:28}{row['status']:13}{row['count']:6}{row['absolute_difference_paise']:12}")
    print(json.dumps(evaluate_findings(findings, "data/generated/ground_truth/scenarios.csv")))
