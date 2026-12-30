"""End-to-end demo from the command line: generate, reconcile, save and export."""
from pathlib import Path
from scripts.generate_sample_data import generate
from scripts.run_matching import load_imports
from src.database.store import Store
from src.evaluation.metrics import financial_metrics
from src.pipeline import run
from src.reporting.reports import case_rows, html_report, to_csv

def main(folder="data/demo"):
    folder = Path(folder)
    generate(folder)
    results, findings, new_cases = run(load_imports(folder), (200, 1800))
    store = Store(folder / "demo.db")
    store.save_run(new_cases)
    cases = store.cases()
    metrics = financial_metrics(results, findings, cases)
    (folder / "exceptions.csv").write_text(to_csv(case_rows(cases)), encoding="utf-8", newline="")
    (folder / "report.html").write_text(html_report(metrics, [], cases), encoding="utf-8")
    return metrics

if __name__ == "__main__":
    for name, value in main().items():
        print(f"{name}: {value}")
    print("Exports are in data/demo")
