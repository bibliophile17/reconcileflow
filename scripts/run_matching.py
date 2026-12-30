"""Run matching on the generated data, then evaluate it."""
import json
from pathlib import Path
from src.evaluation.matching_metrics import evaluate_links
from src.ingestion.loaders import load_table
from src.normalization.normalize import normalize
from src.reconciliation.engine import reconcile, summarise
from src.schemas.fields import suggest_mapping

SOURCES = {"orders": ("orders", "iso"), "payments": ("gateway", "iso"),
           "settlement_lines": ("settlement_lines", "iso"),
           "refunds": ("refunds", "dd-mm-yyyy"), "settlements": ("settlements", "iso"),
           "bank": ("bank", "dd/mm/yyyy")}

def load_imports(folder):
    imports = {}
    for source_type, (name, date_format) in SOURCES.items():
        table = load_table(Path(folder) / "sources" / f"{name}.csv")
        mapping = suggest_mapping(source_type, table.columns)
        accepted, rejected = normalize(table, source_type, mapping, date_format)
        imports[source_type] = {"accepted": accepted, "rejected": rejected, "mapping": mapping}
    return imports

if __name__ == "__main__":
    results = reconcile(load_imports("data/generated"))
    print(json.dumps(summarise(results), indent=2))
    print(json.dumps(evaluate_links(results, "data/generated/ground_truth/order_payment_links.csv"), indent=2))
