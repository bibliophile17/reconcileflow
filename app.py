"""ReconcileFlow UI. All logic lives in src/."""
import os
import tempfile
from pathlib import Path
import streamlit as st
from scripts.generate_sample_data import generate
from scripts.run_matching import load_imports
from src.database.store import Store
from src.evaluation.metrics import financial_metrics, workload
from src.evaluation.synthetic import evaluate_synthetic
from src.ingestion.loaders import load_table
from src.money import format_paise
from src.normalization.normalize import check_mapping, normalize
from src.normalization.values import DATE_FORMATS, matching_formats
from src.pipeline import SETTLEMENT, run
from src.reconciliation.engine import summarise
from src.reporting.reports import case_rows, html_report, to_csv
from src.review.workflow import STATUSES, allowed_actions
from src.schemas.fields import SCHEMAS, suggest_mapping
from src.settlement.reconcile import summarise_findings

st.set_page_config(page_title="ReconcileFlow", layout="wide")
state = st.session_state
imports = state.setdefault("imports", {})
store = Store(os.environ.get("RECONCILEFLOW_DB", "data/reconcileflow.db"))
page = st.sidebar.radio("Workspace", ["Overview", "Data intake", "Reconciliation", "Exceptions",
                                      "Audit trail", "Evaluation", "Reports"])
st.sidebar.caption("Demonstration only. Use synthetic data. Reviewer names are typed, not authenticated. "
                   "Data stays in a local SQLite file.")
st.title(page)
cases = store.cases()

def by_category():
    groups = {}
    for c in cases:
        row = groups.setdefault(c["category"], {"category": c["category"], "count": 0, "paise": 0})
        row["count"] += 1
        row["paise"] += c["amount_paise"]
    return [{"category": g["category"], "count": g["count"], "amount_inr": format_paise(g["paise"])}
            for g in sorted(groups.values(), key=lambda g: -g["paise"])]

def metrics():
    saved = state.get("output")
    values = financial_metrics(saved[0], saved[1], cases) if saved else {}
    return {**values, **workload(cases, store.audit_log())}

def execute(schedule, delay, window):
    results, findings, new_cases = run(imports, schedule, delay, window)
    store.save_run(new_cases)
    state.output = (results, findings)

if page == "Overview":
    if st.button("Load synthetic demo data and reconcile", type="primary"):
        with tempfile.TemporaryDirectory() as folder:
            generate(folder)
            imports.clear()
            imports.update(load_imports(folder))
        execute((200, 1800), 3, 1)
        st.rerun()
    if not cases:
        st.info("Load the demo, or import files under Data intake and run reconciliation.")
    else:
        if "output" not in state:
            st.info("Showing saved exceptions. Run reconciliation again to see matched value.")
        st.table([{"measure": k, "value": str(v)} for k, v in metrics().items()])
        st.subheader("Key discrepancies")
        st.caption("Categories can overlap, so their amounts are not additive.")
        st.dataframe(by_category(), hide_index=True)

elif page == "Data intake":
    source_type = st.selectbox("Source type", list(SCHEMAS))
    upload = st.file_uploader("CSV or XLSX (first sheet only)", type=["csv", "xlsx"])
    if upload:
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / Path(upload.name).name
                path.write_bytes(upload.getvalue())
                table = load_table(path)
        except Exception as error:  # show any unreadable file to the user
            st.error(f"Could not read the file: {error}")
            st.stop()
        key = f"{source_type}-{table.sha256}"
        guess, options = suggest_mapping(source_type, table.columns), ["(not mapped)", *table.columns]
        st.dataframe([row for _, row in table.rows[:10]])
        mapping = {}
        for field, (_, required, _) in SCHEMAS[source_type].items():
            choice = st.selectbox(field + (" *" if required else ""), options,
                                  index=options.index(guess.get(field, options[0])), key=f"{key}-{field}")
            mapping[field] = None if choice == options[0] else choice
        date_format = "iso"
        if mapping.get("occurred_at"):
            found = matching_formats([row[mapping["occurred_at"]] for _, row in table.rows[:200]])
            date_format = st.selectbox("Date format", list(DATE_FORMATS), key=f"{key}-fmt",
                                       index=list(DATE_FORMATS).index(found[0]) if len(found) == 1 else None)
        errors = check_mapping(source_type, mapping, table.columns)
        for message in errors:
            st.error(message)
        if not errors and date_format:
            accepted, rejected = normalize(table, source_type, mapping, date_format)
            st.write(f"{len(accepted)} rows accepted, {len(rejected)} rejected")
            if rejected:
                st.dataframe([{"row": r.row_number, "reasons": "; ".join(r.reasons), "source": str(r.raw)}
                              for r in rejected])
            if st.button("Import accepted rows", disabled=not accepted):
                imports[source_type] = {"file": table.file_name, "mapping": mapping,
                                        "accepted": accepted, "rejected": rejected}
                state.pop("output", None)
                st.success("Imported.")
    st.table([{"source": k, "accepted": len(v["accepted"]), "rejected": len(v["rejected"])}
              for k, v in imports.items()])

elif page == "Reconciliation":
    window = st.number_input("Candidate date window (days)", 0, 7, 1)
    delay = st.number_input("Allowed settlement delay (days)", 0, 30, 3)
    schedule = None
    if st.checkbox("I have the agreed fee schedule"):
        schedule = (int(st.number_input("Fee (basis points)", 0, 10000, 200)),
                    int(st.number_input("Tax on fee (basis points)", 0, 10000, 1800)))
    ready = {"orders", "payments"} <= imports.keys()
    if not ready:
        st.info("Import at least orders and payments first.")
    elif not SETTLEMENT <= imports.keys():
        st.warning("Settlement checks need payments, settlement lines, settlements, bank and refunds.")
    if st.button("Run reconciliation", disabled=not ready):
        execute(schedule, delay, window)
        st.success("Run saved.")
    if "output" in state:
        results, findings = state.output
        st.subheader("Matching (paise)")
        st.dataframe([{"pair": p, "status": s, **n} for p, d in summarise(results).items() for s, n in d.items()])
        if findings:
            st.subheader("Settlement and refunds (paise)")
            st.dataframe(summarise_findings(findings))

elif page == "Exceptions":
    if not cases:
        st.info("No exceptions saved yet.")
        st.stop()
    a, b, c = st.columns(3)
    types = a.multiselect("Type", sorted({x["category"] for x in cases}))
    severities = b.multiselect("Severity", ["high", "medium", "low"])
    statuses = c.multiselect("Status", STATUSES)
    minimum = a.number_input("Minimum amount (whole INR)", 0, step=100) * 100
    start = b.date_input("From date", None)
    end = c.date_input("To date", None)
    shown = [x for x in cases if (not types or x["category"] in types)
             and (not severities or x["severity"] in severities) and (not statuses or x["status"] in statuses)
             and x["amount_paise"] >= minimum
             and (not x["date"] or ((not start or x["date"] >= start.isoformat())
                                    and (not end or x["date"] <= end.isoformat())))]
    st.caption(f"{len(shown)} of {len(cases)} exceptions. Undated items are not removed by date filters.")
    st.dataframe(case_rows(shown), hide_index=True)
    if shown:
        labels = {x["id"]: f"{x['id']} | {x['category']} | INR {format_paise(x['amount_paise'])}" for x in shown}
        chosen = st.selectbox("Investigate", list(labels), format_func=labels.get)
        case = next(x for x in shown if x["id"] == chosen)
        st.write(f"**{case['reason']}** (detected as {case['detected_as']}, now {case['status']})")
        for e in case["evidence"]:
            with st.expander(f"{e['source']}: {e['file']} row {e['row']}", expanded=True):
                st.write("Original values", e["raw"])
                st.write("Normalised values", e["values"])
        st.dataframe([h for h in store.audit_log() if h["case_id"] == chosen])
        actions = allowed_actions(case["status"])
        if not actions:
            st.info("This decision is final.")
        else:
            with st.form(f"decide-{chosen}-{case['status']}"):
                action = st.selectbox("Action", actions, index=None)
                reviewer = st.text_input("Your name (not authenticated)")
                reason = st.text_area("Reason or note (required)")
                if st.form_submit_button("Record decision"):
                    try:
                        store.decide(chosen, action, reviewer, reason, case["status"])
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))

elif page == "Audit trail":
    log = store.audit_log()
    if store.verify_audit():
        st.success("Hash chain is consistent. This detects edits, but not removal of the newest entries.")
    else:
        st.error("Audit history has been altered.")
    st.dataframe(log, hide_index=True)
    st.download_button("Download audit CSV", to_csv(log), "audit_log.csv")

elif page == "Evaluation":
    st.caption("Synthetic data with known answers. Not real-world accuracy.")
    if st.button("Run synthetic evaluation"):
        state.evaluation = evaluate_synthetic()
    if "evaluation" in state:
        st.subheader("Matching approaches")
        st.dataframe(state.evaluation[0], hide_index=True)
        st.subheader("Exception detection")
        st.dataframe(state.evaluation[1], hide_index=True)
    st.subheader("Review workload")
    st.table([{"measure": k, "value": str(v)} for k, v in workload(cases, store.audit_log()).items()])

else:
    if not cases:
        st.info("Run reconciliation first.")
    else:
        st.download_button("Exception report (CSV)", to_csv(case_rows(cases)), "exceptions.csv")
        st.download_button("Audit history (CSV)", to_csv(store.audit_log()), "audit_log.csv")
        st.download_button("Full report (HTML)", html_report(metrics(), by_category(), cases),
                           "reconciliation_report.html", "text/html")
