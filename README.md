# ReconcileFlow

### Evidence-First Financial Reconciliation Platform

**Deterministic matching. Explainable exceptions. Traceable human decisions.**

ReconcileFlow is a Python-based financial reconciliation application designed to demonstrate how transaction data from multiple financial sources can be normalized, matched, investigated and reconciled through a controlled workflow.

It connects order records, payment gateway transactions, refunds, settlement reports and bank deposits, with a focus on data integrity, explainability and human oversight.

**Project type:** Independent engineering portfolio project  
**Status:** Working local application  
**Data:** Synthetic financial transactions  
**Interface:** Streamlit  
**Persistence:** SQLite

---

## 1. Problem Statement

Financial reconciliation is rarely a straightforward comparison of two amounts.

Different systems use different transaction identifiers, column names, timestamps and reporting formats. Realistic reconciliation scenarios also involve:

- Duplicate payment and refund records.
- Missing or unmatched transactions.
- Partial and full refunds.
- Settlement timing differences.
- Processing fees and fee discrepancies.
- Chargebacks and reversals.
- Missing, short or unexpected bank deposits.

A reliable reconciliation workflow must identify discrepancies without incorrectly confirming transactions.

ReconcileFlow explores this problem through a structured, evidence-first approach.

## 2. What It Does

### Source ingestion and normalization

Processes six financial data sources:

| Source           | Purpose                        |
| ---------------- | ------------------------------ |
| Orders           | Original transaction records   |
| Gateway          | Payment processor transactions |
| Refunds          | Refund transactions            |
| Settlements      | Settlement batch summaries     |
| Settlement lines | Individual settlement entries  |
| Bank             | Bank deposit records           |

The ingestion workflow supports source-column mapping, normalization and validation before reconciliation.

### Deterministic matching engine

Implements rule-based transaction matching across financial sources.

Key capabilities:

- Order-to-payment matching.
- Payment-to-settlement matching.
- Duplicate detection.
- Unmatched transaction identification.
- Amount discrepancy detection.
- Review suggestions for uncertain matches.

A key design principle is **safe abstention**: a weak or ambiguous match should be surfaced for investigation rather than automatically confirmed.

### Settlement and financial checks

The settlement reconciliation workflow examines:

- Gross transaction totals.
- Processing fees.
- Net settlement calculations.
- Refund adjustments.
- Chargebacks and reversals.
- Settlement timing.
- Bank deposit discrepancies.

Financial calculations use integer paise to avoid floating-point rounding errors.

### Exception review and human oversight

Exceptions are intended to be investigated through a centralized review workflow.

The review process supports:

- Exception classification and filtering.
- Inspection of supporting transaction evidence.
- Reviewer decisions and explanations.
- Status transitions and validation.
- Persistent review records.
- Audit history.

Matching and reviewer decisions are separate operations. The application does not treat a suggested match as an approved financial decision.

### Persistence and reporting

SQLite provides local persistence for review-related records.

The project also includes reconciliation and evaluation workflows to inspect detected discrepancies and compare matching results against synthetic ground truth.

---

## 3. Architecture

```text
       FINANCIAL SOURCE FILES
                 |
                 v
       INGESTION & COLUMN MAPPING
                 |
                 v
        VALIDATION & NORMALIZATION
                 |
                 v
       DETERMINISTIC MATCHING ENGINE
                 |
          +------+------+
          |             |
          v             v
    ORDER / PAYMENT   PAYMENT /
       MATCHING       SETTLEMENT
          |             |
          +------+------+
                 |
                 v
       SETTLEMENT RECONCILIATION
                 |
                 v
        EXCEPTION CLASSIFICATION
                 |
                 v
        HUMAN REVIEW WORKSPACE
                 |
                 v
        SQLITE PERSISTENCE
                 |
                 v
        AUDIT HISTORY & EXPORTS
```

The design separates ingestion, matching, reconciliation, evaluation and review responsibilities rather than putting all business logic inside the Streamlit interface.

---

## 4. Technology Stack

| Component              | Technology    |
| ---------------------- | ------------- |
| Programming language   | Python        |
| User interface         | Streamlit     |
| Data manipulation      | Pandas        |
| Database               | SQLite        |
| Spreadsheet processing | openpyxl      |
| Data formats           | CSV, XLSX     |
| Financial arithmetic   | Integer paise |
| Automated testing      | pytest        |
| Version control        | Git           |

The application is designed to run locally without requiring paid APIs or external LLM services.

---

## 5. Getting Started

### Prerequisites

- Python 3.11+
- Git
- Windows, macOS or Linux

### Clone the repository

```bash
git clone https://github.com/bibliophile17/reconcileflow.git
cd reconcileflow
```

### Create a virtual environment

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Generate demonstration data

```bash
python -m scripts.generate_sample_data
```

### Run automated tests

```bash
python -m pytest -q
```

### Run matching

```bash
python -m scripts.run_matching
```

### Run settlement reconciliation

```bash
python -m scripts.run_settlement
```

### Launch the application

```bash
python -m streamlit run app.py
```

Streamlit will display the local application URL in the terminal.

---

## 6. Demonstration Data

The synthetic data generator creates financial records containing both normal transactions and deliberately introduced reconciliation scenarios.

Generated source files are stored in:

```text
data/
└── generated/
    ├── sources/
    │   ├── orders.csv
    │   ├── gateway.csv
    │   ├── refunds.csv
    │   ├── settlements.csv
    │   ├── settlement_lines.csv
    │   └── bank.csv
    │
    └── ground_truth/
```

Ground-truth records are reserved for evaluating matching and discrepancy-detection results. They are not used as inputs to the matching engine.

---

## 7. Engineering Decisions

Several implementation choices are deliberate.

**Financial precision**

Monetary values are represented using integer paise instead of binary floating-point arithmetic.

**Deterministic matching**

Matching decisions are based on explicit rules rather than opaque model-generated conclusions.

**Safe abstention**

When the available evidence is insufficient, the system should expose uncertainty instead of forcing a match.

**Separation of evaluation and execution**

Ground truth is reserved for measuring system behavior, not influencing transaction matching.

**Human accountability**

Review decisions require an explicit reviewer action and supporting explanation.

**Data lineage**

Transaction evidence should retain its connection to the original source records, including source references and row-level context.

---

## 8. Testing and Evaluation

The project includes automated tests covering the reconciliation engine and its supporting workflows.

The testing approach focuses on:

- Expected matching behavior.
- Duplicate and missing transaction handling.
- Amount and settlement discrepancies.
- Refund and chargeback scenarios.
- Financial arithmetic.
- Exception review and state transitions.
- Persistence and audit history.

Run the complete suite:

```bash
python -m pytest -q
```

Synthetic evaluation results are useful for verifying known scenarios, but they do not establish accuracy on real payment processor or bank data.

---

## 9. Limitations and Scope

ReconcileFlow is a local engineering demonstration, not a production financial control system.

Current boundaries include:

- Synthetic data rather than live financial institution integrations.
- INR-focused demonstration data.
- Local SQLite persistence rather than a distributed database.
- No external accounting-system integrations.
- No authenticated multi-user reviewer infrastructure.
- No claim of regulatory compliance or production security certification.
- Synthetic evaluation results cannot establish real-world reconciliation accuracy.

These limitations are documented to distinguish implemented functionality from future production requirements.

---

## 10. Repository

**GitHub:** https://github.com/bibliophile17/reconcileflow

ReconcileFlow demonstrates practical engineering work across financial data ingestion, deterministic transaction matching, exception handling, data validation, persistence and human-in-the-loop workflows.
