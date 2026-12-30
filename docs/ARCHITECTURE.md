# Architecture
    loaders -> normalization -> reconciliation + settlement -> review cases -> SQLite -> reports / UI

| Package (src/) | Job |
|---|---|
| ingestion, schemas, normalization | Read CSV/XLSX as text, map columns, convert, reject with reasons |
| reconciliation, settlement | Deterministic checks. No UI, database or ground truth |
| review | Build exception cases and define allowed transitions |
| database | SQLite: append-only cases, runs and audit, protected by triggers |
| reporting | CSV and HTML exports |
| evaluation | The only package that reads ground truth |

`pipeline.py` runs one reconciliation. `app.py` only displays and collects input.
An exception ID is a hash of the category, finding and source files and rows, so an identical re-run keeps
its decisions and a changed finding needs a fresh review. Status is derived from the audit log.
Money is integer paise throughout.
