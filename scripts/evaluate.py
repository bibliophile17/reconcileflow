"""Write docs/EVALUATION_REPORT.md from actual results."""
from pathlib import Path
from src.evaluation.synthetic import evaluate_synthetic

def table(rows):
    head = list(rows[0])
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(r[h]) for h in head) + " |" for r in rows]
    return "\n".join(lines)

if __name__ == "__main__":
    approaches, detection = evaluate_synthetic()
    text = f"""# Evaluation report (synthetic data, seed 42)

Regenerate with `python -m scripts.evaluate`. These figures are NOT real-world accuracy: the same author
wrote the generator and the matcher.

## Order-payment matching approaches
{table(approaches)}

A link means the payment belongs to the order, even if the amount is wrong, so recall below 1.0 includes
links deliberately held back. Abstention rate is the share of payment rows sent to review or only suggested.
Order ID only confirms more links but accepts wrong amounts and duplicate copies. Amount and date needs no IDs
but can link unrelated records. The ordered rules hold uncertain items back. Auto-accepting candidates raises
recall at the risk of false matches.

## Exception detection
{table(detection)}
"""
    Path("docs/EVALUATION_REPORT.md").write_text(text, encoding="utf-8")
    print(text)
