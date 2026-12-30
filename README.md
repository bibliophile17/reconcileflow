# ReconcileFlow

### Evidence-First Financial Reconciliation Platform

**Every transaction accounted for. Every discrepancy explained. Every decision traceable.**

ReconcileFlow is a portfolio project that demonstrates how financial reconciliation workflows can be structured around deterministic matching, evidence-backed exception handling, human review and auditable decisions.

It brings together order records, payment gateway transactions, settlement reports, refunds and bank deposits into one reconciliation workflow.

> **Project status:** Portfolio demonstration using synthetic data. It is not certified accounting software and has not been validated against live financial institution data.

## Why this project?

Financial reconciliation often involves multiple files with inconsistent schemas, duplicate records, timing differences, fees, refunds and incomplete references.

A useful workflow must do more than identify matching amounts. It should:

- Normalize inconsistent source data.
- Match transactions using explainable rules.
- Avoid automatically confirming uncertain matches.
- Identify and categorize discrepancies.
- Preserve the evidence behind each decision.
- Allow reviewers to investigate and record outcomes.
- Maintain a traceable history of review actions.

ReconcileFlow was built to demonstrate these principles in a working application.

## Core capabilities

### 1. Multi-source ingestion and normalization

- Import orders, gateway payments, refunds, settlement batches, settlement lines and bank statements.
- Map different source column names into a common internal schema.
- Validate required fields and transaction values.
- Preserve source references and row-level evidence.

### 2. Deterministic transaction matching

- Match orders against gateway payments.
- Reconcile gateway transactions against settlement records.
- Identify unmatched, duplicate, amount-mismatch and ambiguous records.
- Use matching scores to prioritize suggestions rather than automatically approving uncertain matches.
- Keep matching logic separate from evaluation ground truth.

### 3. Settlement and refund reconciliation

- Check settlement batch totals and individual transaction lines.
- Identify fee discrepancies and arithmetic differences.
- Reconcile full and partial refunds.
- Identify chargebacks, reversals and delayed settlements.
- Compare expected settlements against bank deposits.
- Flag missing and unexpected deposits for investigation.

### 4. Human-in-the-loop exception review

- Centralized exception review workspace.
- Filter and investigate discrepancies.
- Inspect associated transaction evidence and source records.
- Record reviewer decisions with required reasons or notes.
- Support investigation, clarification and escalation workflows.
- Persist exception decisions using SQLite.

### 5. Audit trail and reporting

- Record reviewer actions, timestamps, status changes and reasons.
- Maintain a hash-linked audit history.
- Export reconciliation and exception information for further analysis.
- Keep operational review separate from matching and evaluation logic.

## Technology stack

| Area                | Technology            |
| ------------------- | --------------------- |
| Language            | Python                |
| Application         | Streamlit             |
| Data processing     | Pandas                |
| Database            | SQLite                |
| File handling       | CSV, Excel / openpyxl |
| Financial precision | Integer paise         |
| Testing             | pytest                |
| Version control     | Git, GitHub           |

The application is designed to run locally without paid APIs or external LLM dependencies.

## Architecture

```text
Source Files
    |
    v
Ingestion & Column Mapping
    |
    v
Validation & Normalization
    |
    v
Deterministic Matching Engine
    |
    +---- Order ↔ Gateway
    |
    +---- Gateway ↔ Settlement
    |
    +---- Refund & Chargeback Checks
    |
    +---- Settlement ↔ Bank
    |
    v
Exception Classification
    |
    v
Human Review Workspace
    |
    v
SQLite Decisions & Audit History
    |
    v
Reports & Exports
```

## Run locally

### Requirements

- Python 3.11 or newer
- Git
- Windows, macOS or Linux

### Windows PowerShell

Clone the repository:

```powershell
git clone https://github.com/bibliophile17/reconcileflow.git
cd reconcileflow
```

Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run the tests:

```powershell
python -m pytest -q
```

Launch the application:

```powershell
python -m streamlit run app.py
```

Open the local Streamlit URL displayed in the terminal.

## Try the synthetic demonstration

The project includes a synthetic data generator:

```powershell
python -m scripts.generate_sample_data
```

The generated source files are placed under:

```text
data/generated/sources/
```

Available source files:

| File                   | Description                   |
| ---------------------- | ----------------------------- |
| `orders.csv`           | Customer order records        |
| `gateway.csv`          | Payment gateway transactions  |
| `refunds.csv`          | Refund records                |
| `settlements.csv`      | Settlement batch summaries    |
| `settlement_lines.csv` | Individual settlement entries |
| `bank.csv`             | Bank deposit records          |

Use the application's Overview and synthetic demo workflow, or upload the corresponding source files through the relevant import sections.

Ground-truth files, where provided, are reserved for evaluation. They must never be used by the matching engine to make transaction decisions.

## Testing and evaluation

The project includes automated tests for core reconciliation behavior, data validation, matching logic, settlement calculations and exception handling.

Run:

```powershell
python -m pytest -q
```

Additional project commands:

```powershell
python -m scripts.demo
python -m scripts.evaluate
```

The evaluation workflow is intended to measure matching and discrepancy-detection behavior against known synthetic scenarios.

Synthetic test performance should not be interpreted as real-world accounting accuracy.

## Engineering principles

- **Evidence before decisions:** every exception should be explainable through its underlying records.
- **Safe abstention:** uncertain matches should be reviewed rather than automatically confirmed.
- **Financial precision:** monetary calculations use integer paise to avoid floating-point rounding errors.
- **Separation of concerns:** ingestion, matching, evaluation, persistence and review are handled separately.
- **Human oversight:** reviewer decisions are explicit and recorded.
- **Traceability:** source references and review history remain connected to exceptions.
- **Honest evaluation:** synthetic ground truth is used for measurement, not as an input to matching.

## Documentation

Further technical details are available in `docs/`:

- `ARCHITECTURE.md` — system structure and design decisions.
- `MATCHING_METHODOLOGY.md` — matching rules and methodology.
- `ACCOUNTING_ASSUMPTIONS.md` — reconciliation assumptions.
- `EVALUATION_REPORT.md` — synthetic evaluation results.
- `DEMO_SCRIPT.md` — demonstration walkthrough.

## Current limitations

This is an independently developed portfolio demonstration, not a production accounting platform.

- Uses synthetic data; real-world accuracy has not been established.
- Supports INR rather than multi-currency accounting.
- SQLite is local to one machine.
- Reviewer names are entered manually and are not authenticated identities.
- The audit hash chain can detect certain modifications, but it is not tamper-proof; someone with access to the database can rebuild it.
- Uploaded files and imports are not retained as a permanent source archive.
- Exceptions and their source rows, along with review decisions, are persisted.
- Approve and reject actions are final.
- PDF export is not currently supported.

## Author

**GitHub:** [@bibliophile17](https://github.com/bibliophile17)

Built as a hands-on exploration of financial data workflows, deterministic reconciliation, exception management, human oversight and auditability.

---
