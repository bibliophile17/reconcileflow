"""Generate fresh synthetic data in a temporary folder and score it."""
import tempfile
from pathlib import Path
from scripts.generate_sample_data import generate
from scripts.run_matching import load_imports
from src.evaluation.metrics import compare_approaches, exception_detection
from src.pipeline import run

def evaluate_synthetic(seed=42):
    with tempfile.TemporaryDirectory() as folder:
        generate(folder, seed=seed)
        imports = load_imports(folder)
        results, findings, _ = run(imports, (200, 1800))
        truth = Path(folder) / "ground_truth"
        rejected = {r.raw["order_no"] for r in imports["orders"]["rejected"]}
        return (compare_approaches(imports["orders"]["accepted"], imports["payments"]["accepted"],
                                   truth / "order_payment_links.csv", rejected),
                exception_detection(results, findings, truth / "scenarios.csv"))
