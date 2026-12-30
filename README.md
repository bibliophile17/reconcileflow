# ReconcileFlow
Evidence-first reconciliation of orders, gateway payments, settlements, refunds and bank deposits.
Portfolio demonstration on synthetic data. **Not certified accounting software.**

## Setup (Windows, Python 3.11+)
    py -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -m pytest -q
    .\.venv\Scripts\python -m streamlit run app.py

In the app, open Overview and load the synthetic demo.

## Commands
`python -m scripts.demo` (end-to-end exports), `python -m scripts.evaluate` (evaluation report),
`python -m scripts.generate_sample_data` (files for manual upload).

## Workflow
Import and map, validate, match, check settlements and refunds, review exceptions, audit, export.

## Documents (docs/)
ARCHITECTURE, MATCHING_METHODOLOGY, ACCOUNTING_ASSUMPTIONS, EVALUATION_REPORT, DEMO_SCRIPT.

## Limitations
Synthetic data only; real-world accuracy is unverified. Reviewer names are typed, not authenticated.
SQLite is local to one machine. The audit hash chain detects edits but not removal of the newest entries,
and someone with the file can rebuild it. Uploaded files and imports are not saved; exceptions (with their
source rows) and decisions are. Approve and reject are final. INR only. No PDF export.
