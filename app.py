"""Run with python -m streamlit run app.py. Local, single-user educational demo."""

from collections import Counter
import csv
from datetime import datetime, timezone
import html
import hashlib
import io
import uuid

import pandas as pd
import streamlit as st

from config.settings import RAW, ROOT, RULES, KEY, LOG, COLS, read
from src.claim_extractor import extract, uncovered, wording_note
from src.claim_router import FIELDS
from src.evaluation import evaluate, extraction_coverage
from src.math_validator import build_market
from src.report_generator import pending, workbook, log_rows
from src.ppt_extractor import as_pptx, blocks, tool
from src.ppt_validator import prepare, slide_summary, validate_deck
from src.ppt_annotator import annotate
from src.evidence_search import search_pubmed
from src.demo_deck import demo_bytes
from src.validation_engine import STATUSES, run, adjudicate

st.set_page_config(page_title="ClaimCheck • Pharma", page_icon="🔎", layout="wide")
state = st.session_state
SAMPLES = read(RAW / "sample_claims.csv")
PPT_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
NAV = ["PowerPoint", "Input", "Results", "Review", "Analytics", "Reports"]
COLORS = {
    "Verified": "#087456",
    "Contradicted": "#AC3933",
    "Partial": "#93610C",
    "No source": "#526477",
}
st.markdown(
    """<style>
.block-container {max-width:1220px;padding-top:2rem;padding-bottom:3rem}
[data-testid="stHeader"]{background:transparent;position:relative;height:1rem}
h1,h2,h3{letter-spacing:-0.035em!important;color:#123944!important}
.kicker{font-weight:750;letter-spacing:.14em;color:#0D7663;font-size:.73rem;margin-bottom:.25rem}
.tile{border:1px solid #d9e6e2;border-radius:13px;padding:16px 18px 14px; background:#fcfefd}
.tile strong{display:block;font-size:2rem;line-height:1.23;font-weight:650}
.tile span{font-size:.88rem;color:#48636A;font-weight:550}
.tile i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px}
.evidence{border-radius:10px;background:#eef6f4;padding:13px 16px;margin:4px 0 10px;overflow-wrap:anywhere}
.claimline{font-size:1.06rem;font-weight:620;line-height:1.45;color:#133C44;overflow-wrap:anywhere}
div[data-testid="stMetricValue"]{font-size:1.8rem}
</style>""",
    unsafe_allow_html=True,
)


def save_log(rows):
    try:
        log_rows(rows)
    except OSError:
        st.warning("Could not save the local CSV. Close it in Excel, then download the workbook.")


def start(rows, name, online=False, save=True, limit=20, deck=None):
    market = build_market(threshold=limit)
    if deck:
        batch = validate_deck(deck["inventory"], rows, online, market)
    else:
        batch = run(rows, live=online, market=market)
    state.active_deck = dict(deck) if deck else None
    state.pop("annotated", None)
    uid = uuid.uuid4().hex[:10]
    for r in batch:
        r.update(deliverable=name, run_id=uid)
    state.batch, state.name, state.uid = batch, name, uid
    state.issues, state.alerts, state.threshold = market[1], market[2], limit
    state.logged = save
    if save:
        save_log(batch)


def edit(rows, draft="", origin="Example rows", token=""):
    state.edit_id = uuid.uuid4().hex
    state.buffer, state.original = rows, draft
    state.origin, state.token = origin, token


def go(name):
    state.next_page = name
    st.rerun()


def cards(rows):
    counts = Counter(r["status"] for r in rows)
    for col, k in zip(st.columns(4), STATUSES):
        color = COLORS[k]
        col.markdown(
            f'<div class="tile"><span><i style="background:{color}"></i>{k}</span>'
            f'<strong style="color:{color}">{counts[k]}</strong></div>',
            unsafe_allow_html=True,
        )


def evidence(r):
    if "slide" in r:
        st.text(f"Slide {r['slide']}  /  {r['location']}")
        if r["warning"]:
            st.caption(r["warning"])
        if r["claim"] != r["original_text"]:
            with st.expander("Source block"):
                st.text(r["original_text"])
    status = r["status"]
    st.markdown(
        f'<div class="kicker" style="color:{COLORS[status]}">{html.escape(r["id"])} &nbsp; / &nbsp; {status.upper()}</div>'
        f'<div class="claimline">{html.escape(r["claim"])}</div>',
        unsafe_allow_html=True,
    )
    st.text(f"{r['entity']}   /   {r['scope']}   /   {r['field']}")
    a, b = st.columns(2)
    for col, key, label in [(a, "value", "Submitted"), (b, "reference", "Reference")]:
        col.caption(label)
        col.markdown(
            f'<div class="evidence">{html.escape(r[key] or "XX")}</div>', unsafe_allow_html=True
        )
    st.text(r["reason"])
    if r["source"]:
        st.text(r["source"] + "  /  " + r["locator"])
    if r["url"].startswith("https://"):
        st.link_button("Open evidence ↗", r["url"])
    if r["excerpt"]:
        with st.expander("Additional source details"):
            st.text(r["excerpt"])
    if r["reviewer"]:
        st.text(f"{r['decision']} by {r['reviewer']} • {r['corrected']} • {r['note']}")


def powerpoints():
    st.subheader("Check a PowerPoint")
    st.caption(
        "Use a trusted public presentation up to 30 MB and 100 slides. Use only content you can store in the local history. External lookups are optional. Use .pptx for best fidelity."
    )
    source = st.radio(
        "Presentation source", ["Upload presentation", "Try the 3-slide demo"], horizontal=True
    )
    if source == "Upload presentation":
        up = st.file_uploader("PowerPoint file", type=["pptx", "ppt"], key="presentation_file")
        if up is None:
            st.info(
                "To try a text box, a table and a chart without a file, choose the 3-slide demo above."
            )
            return
        name = up.name
        data = up.getvalue()
        if name.lower().endswith(".ppt"):
            st.warning(
                "Legacy .ppt needs local LibreOffice. Conversion may change formatting. You can also save a .pptx in PowerPoint."
            )
    else:
        if "practice_deck" not in state:
            state.practice_deck = demo_bytes()
        name = "practice.pptx"
        data = state.practice_deck
        st.download_button("Download practice deck", data, name, PPT_MIME)
    images = st.selectbox(
        "Embedded pictures",
        ["Skip", "OCR"] + (["Vision"] if KEY else []),
        format_func=lambda k: {
            "Skip": "Flag pictures for manual review",
            "OCR": "Read locally with Tesseract (English)",
            "Vision": "Send embedded pictures to OpenAI vision",
        }[k],
    )
    if images == "OCR" and not tool("tesseract"):
        st.warning("Tesseract is not installed. Pictures will be flagged for manual review.")
    ai = st.checkbox(
        "Use OpenAI to extract claims from slide text, table rows and transcriptions",
        disabled=not KEY,
    )
    if not KEY:
        st.caption(
            "Local rules work without a key. For AI extraction and vision, configure .env and restart."
        )
    if ai or images == "Vision":
        st.warning(
            "Online AI processing may incur charges. Up to 12 text batches and 15 embedded pictures. Use public material only."
        )
        if not st.checkbox("I authorize sending the selected public content to OpenAI."):
            return
    token = (name, hashlib.sha256(data).hexdigest(), images, ai)
    if st.button("Read slides", type="primary"):
        state.pop("prepared", None)
        try:
            with st.spinner("Reading slide objects and preparing rows…"):
                body = as_pptx(data, name)
                draft, problems = prepare(blocks(body, images), ai)
            state.prepared = dict(
                token=token, data=body, inventory=draft, problems=problems, editor=uuid.uuid4().hex
            )
        except ValueError as exc:
            st.error(str(exc))
        except Exception:
            st.error("Could not read this deck. Try saving a fresh .pptx copy in PowerPoint.")
    deck = state.get("prepared")
    if not deck or deck["token"] != token:
        return
    draft = deck["inventory"]
    for msg in deck["problems"]:
        st.warning(msg)
    st.markdown("#### Check the extracted rows")
    total = len({b["slide"] for b in draft})
    st.caption(
        f"{total} slides and {len(draft)} rows. Uncheck headings and nonclaims. Confirm the entity, value, scope and units before checking. Missing or uncertain values stay Partial."
    )
    cautions = [b for b in draft if b["warning"]]
    if cautions:
        with st.expander(f"{len(cautions)} picture, chart or extraction cautions", expanded=True):
            st.dataframe(
                pd.DataFrame(cautions)[["slide", "location", "warning"]],
                hide_index=True,
                height=min(210, 38 + 35 * len(cautions)),
            )
    with st.expander("Inspect original blocks and see field examples"):
        st.dataframe(
            pd.DataFrame(draft)[["id", "slide", "location", "text", "method"]], hide_index=True
        )
        st.write(
            "The local checks use the bundled AKEEGA label, original US approval, MAGNITUDE protocol and Demo US sales. Other studies can use an NCT ID, design_phase or trial_status and the scope Registry latest. Enter Label lookup for a brand to retrieve a candidate label. Enable online lookups below for those scopes."
        )
        st.dataframe(pd.DataFrame(SAMPLES)[["entity", "field", "scope", "value"]], hide_index=True)
    grid = [
        "include",
        "slide",
        "id",
        "claim",
        "field",
        "entity",
        "scope",
        "value",
        "complete",
        "location",
    ]
    edited = st.data_editor(
        pd.DataFrame(draft)[grid],
        hide_index=True,
        key="pptedit" + deck["editor"],
        disabled=["slide", "id", "location"],
        height=min(490, len(draft) * 35 + 40),
        column_config={
            "field": st.column_config.SelectboxColumn(options=list(FIELDS)),
            "complete": st.column_config.SelectboxColumn("Complete", options=["Y", "N"]),
            "include": st.column_config.CheckboxColumn("Check"),
            "slide": st.column_config.NumberColumn("Slide", width="small"),
            "claim": st.column_config.TextColumn("Claim", width="large"),
        },
    )
    rows = edited.fillna("").to_dict("records")
    n = sum(bool(row["include"]) for row in rows)
    with st.expander("Split a compound statement into two checks"):
        st.caption(
            "Duplicate the row, then edit each copy to describe just one fact. Both keep their source location."
        )
        original_id = st.selectbox(
            "Source row ID", [r["id"] for r in rows], key="split" + deck["editor"]
        )
        if st.button("Duplicate row", disabled=len(draft) >= 600):
            expanded = []
            for orig, edited_row in zip(draft, rows):
                saved = {**orig, **edited_row}
                expanded.append(saved)
                if saved["id"] == original_id:
                    expanded.append(
                        dict(
                            saved,
                            id=f"S{saved['slide']:02}-{len(draft) + 1:03}",
                            complete="N",
                            include=True,
                            method="Manual split",
                        )
                    )
            deck["inventory"] = expanded
            deck["editor"] = uuid.uuid4().hex
            st.rerun()
    st.caption(
        f"{n} included, {len(draft) - n} skipped. Excel retains the original blocks. Set Complete to Y only when the claim is fully specified."
    )
    online = st.checkbox(
        "Look up eligible public study IDs, application IDs and brands online", key="pptlive"
    )
    if online:
        st.caption(
            "Requests go to ClinicalTrials.gov and openFDA. Local historical scopes stay local."
        )
    ack = st.checkbox(
        "I reviewed the claims and included rows against the presentation.",
        key="approved" + deck["editor"],
    )
    if st.button("Validate slides", type="primary", disabled=not ack or n == 0):
        try:
            with st.spinner("Checking claims…"):
                start(rows, name, online, deck=deck)
            go("Results")
        except ValueError as exc:
            st.error(str(exc))


def literature(r):
    with st.expander("Search PubMed for supporting literature"):
        st.caption(
            "Sends only the search terms below to PubMed. Read the papers before recording a decision. A title alone cannot verify a claim."
        )
        key = "lookup" + state.uid + r["id"]
        terms = st.text_input("Public search terms", key=key + "q", max_chars=240)
        if st.button("Find papers", key=key + "submit"):
            try:
                state[key] = (terms, search_pubmed(terms))
            except ValueError as err:
                state.pop(key, None)
                st.warning(str(err))
        if state.get(key) and state[key][0] == terms:
            if not state[key][1]:
                st.info("No matching articles found.")
            for item in state[key][1]:
                st.text(item["title"])
                st.link_button(f"{item['journal']} {item['date']}  ↗", item["url"])


def inputs():
    st.subheader("Prepare a claim set")
    st.caption("Use public practice material only. Each row should describe one checkable fact.")
    source = st.radio(
        "Input method", ["Example rows", "Paste draft", "Upload CSV"], horizontal=True
    )
    if source == "Example rows":
        a, b = st.columns([1, 2])
        if a.button("Reload 12 examples"):
            edit(SAMPLES)
        b.download_button(
            "Download CSV template", (RAW / "sample_claims.csv").read_bytes(), "sample_claims.csv"
        )
    elif source == "Paste draft":
        draft = st.text_area(
            "Draft",
            value="MAGNITUDE (NCT03748641) is a Phase 2 trial.",
            height=105,
            max_chars=12000,
        )
        ai = st.checkbox(
            "Send this public draft to OpenAI for structured extraction", disabled=not KEY
        )
        st.caption(
            "Offline mode creates one editable row per line and recognizes NCT IDs and phases. "
            + (
                "AI extraction may incur API charges."
                if KEY
                else "For AI extraction configure .env and restart."
            )
        )
        if st.button("Prepare rows"):
            try:
                edit(extract(draft, ai), draft, source)
            except ValueError as exc:
                st.error(str(exc))
                return
    else:
        file = st.file_uploader("Select a UTF-8 CSV using the template columns", type="csv")
        if file and st.button("Import rows"):
            try:
                if file.size > 1000000:
                    raise ValueError("Use a file smaller than 1 MB.")
                reader = csv.DictReader(io.StringIO(file.getvalue().decode("utf-8-sig")))
                if not set(COLS).issubset(reader.fieldnames or []):
                    raise ValueError("Needed columns: " + ", ".join(COLS))
                imported = [{k: r[k] or "" for k in COLS} for r in reader]
                if not 0 < len(imported) <= RULES["max_claims"]:
                    raise ValueError("Import 1–100 rows.")
                edit(imported, origin=source, token=file.file_id)
            except (csv.Error, ValueError) as exc:
                st.error(str(exc))
                return
    if source == "Example rows" and state.origin != source:
        edit(SAMPLES)
    if source == "Paste draft" and (state.origin != source or state.original != draft):
        st.info("Choose Prepare rows after editing the draft. Then check each fact in the table.")
        return
    if source == "Upload CSV" and (
        not file or state.origin != source or file.file_id != state.token
    ):
        st.info("Select a file and click Import rows to see the editor.")
        return
    with st.expander("Field formats, example scopes and online lookups"):
        st.markdown("""**Drug** — use `AKEEGA / niraparib` with `named_descriptor` and `US label 2025-12`.
Use a brand alone for an indication or original approval. See the reference rows below for the full indication format.

**Study** — for NCT03748641 use `MAGNITUDE protocol amendment 6` with `design_phase`.
Use `Registry latest` for a live phase or status. The online option also checks original dates for scopes like
`US NDA216793 original`. Use `Label lookup` to retrieve a candidate listing for manual review.

**Sales** — use `Alpha`, `Beta` or `Gamma` and `Demo US 2025`, with values like `25%` or `25 USD million`.
Use `Market` for total. For growth or CAGR use `Demo US 2023-2025`. XX means unknown.""")
        st.dataframe(
            pd.DataFrame(read(RAW / "drug_reference.csv") + read(RAW / "trial_reference.csv"))[
                ["entity", "field", "scope", "value"]
            ],
            hide_index=True,
        )
    st.markdown("#### Rows to check")
    st.caption(
        "The editor below is the input for the next run. Set complete to Y only after checking all qualifiers. Add or remove rows as needed."
    )
    if state.original:
        st.text(state.original)
    frame = st.data_editor(
        pd.DataFrame(state.buffer, columns=COLS),
        num_rows="dynamic",
        hide_index=True,
        key="editor" + state.edit_id,
        column_config={
            "complete": st.column_config.SelectboxColumn(options=["Y", "N"]),
            "field": st.column_config.SelectboxColumn(options=list(FIELDS)),
            "claim": st.column_config.TextColumn(width="large"),
        },
    )
    rows = frame.fillna("").to_dict("records")
    if state.original:
        missing = uncovered(state.original, rows)
        if missing:
            st.warning("Draft text outside the quoted spans. Check for omissions.")
            st.text(missing)
    name = st.text_input("Deliverable name", "Pharma research note", max_chars=120)
    online = st.checkbox("Enable live FDA and registry checks for eligible scopes")
    if online:
        st.caption(
            "Sends public brand names, application numbers or NCT IDs to the corresponding public APIs. Dated local scopes stay local."
        )
    threshold = st.number_input(
        "Flag sales changes above (%)", 0, 1000, int(RULES["period_change_alert_percent"])
    )
    approved = st.checkbox(
        "I checked the rows against the original text and want to start a new run.",
        key="ack" + state.edit_id,
    )
    if st.button("Validate claims", type="primary", disabled=not approved):
        try:
            with st.spinner("Checking evidence and calculations…"):
                start(rows, name.strip() or "Draft", online, True, threshold)
            go("Results")
        except ValueError as exc:
            st.error(str(exc))


def results():
    subset = state.batch
    slide = "All slides"
    if state.active_deck:
        summary = slide_summary(state.batch, state.active_deck["inventory"])
        with st.expander(f"Slide summary   /   {len(summary)} slides", expanded=True):
            st.dataframe(
                pd.DataFrame(summary), hide_index=True, height=min(220, 38 + 35 * len(summary))
            )
            st.caption(
                "Checked counts included rows only. Skipped rows and cautions are listed on the Extraction sheet."
            )
        slide = st.selectbox(
            "View slide",
            ["All slides"] + [str(item["Slide"]) for item in summary],
            key="slide" + state.uid,
        )
        subset = [r for r in state.batch if slide == "All slides" or str(r["slide"]) == slide]
    cards(subset)
    st.write("")
    left, right = st.columns([1.55, 1], gap="large")
    with left:
        st.subheader("Claim register")
        selected = st.selectbox(
            "Filter results",
            ["All results", "Needs review"] + STATUSES,
            label_visibility="collapsed",
            key="filter" + state.uid,
        )
        rows = [
            r
            for r in subset
            if selected == "All results"
            or r["status"] == selected
            or (selected == "Needs review" and pending(r))
        ]
        if not rows:
            st.info("No claims in this filter.")
            return
        fields = ["id", "entity", "value", "status", "decision"]
        data = pd.DataFrame(rows)[fields]
        data.columns = ["ID", "Subject", "Submitted", "Status", "Decision"]
        if state.active_deck:
            data.insert(0, "Slide", [r["slide"] for r in rows])
        st.dataframe(data, hide_index=True, height=min(480, 38 + 35 * len(rows)), width="stretch")
        st.caption(
            "Statuses reflect the initial comparison. Reviewer decisions are tracked separately."
        )
    with right:
        st.subheader("Evidence")
        ids = [r["id"] for r in rows]
        idx = next((i for i, r in enumerate(rows) if pending(r)), 0)
        choice = st.selectbox(
            "Inspect claim",
            ids,
            index=idx,
            key="inspect" + state.uid + selected + slide,
            format_func=lambda k: k + "  •  " + rows[ids.index(k)]["entity"],
            label_visibility="collapsed",
        )
        r = rows[ids.index(choice)]
        evidence(r)
        if st.button("Review this claim", type="primary"):
            state.focus = choice
            go("Review")
        literature(r)


def review():
    st.subheader("Review exceptions")
    target = state.pop("focus", None)
    if target:
        state["allrows" + state.uid] = True
        state["item" + state.uid] = target
    allrows = st.checkbox("Include matched and resolved claims", key="allrows" + state.uid)
    choices = {r["id"]: r for r in state.batch if allrows or pending(r)}
    if not choices:
        st.success("No pending reviews. The report is ready.")
        return
    rid = st.selectbox(
        "Choose a claim",
        list(choices),
        key="item" + state.uid,
        format_func=lambda i: f"{i}  •  {choices[i]['entity']}  •  {choices[i]['decision']}",
    )
    r = choices[rid]
    a, b = st.columns(2, gap="large")
    with a:
        evidence(r)
        literature(r)
        if KEY and st.button("Send wording and evidence to OpenAI for a note"):
            try:
                state["ai_" + state.uid + rid] = wording_note(r)
            except ValueError as exc:
                st.warning(str(exc))
        if state.get("ai_" + state.uid + rid):
            st.text(state["ai_" + state.uid + rid])
            st.caption("Advisory note only. It cannot change the decision.")
    with b:
        with st.form("review" + state.uid + rid):
            person = st.text_input("Reviewer", r["reviewer"], max_chars=80)
            pick = st.selectbox("Decision", ["Unresolved", "Confirmed", "Corrected", "Rejected"])
            st.caption(
                "Confirmed means the original is supported. Record additional evidence in the note."
            )
            correction = st.text_input(
                "Corrected value, if applicable",
                r["corrected"] or (r["reference"] if r["status"] == "Contradicted" else ""),
                max_chars=500,
            )
            error = st.selectbox(
                "Error type",
                [
                    "",
                    "Ingredient or class",
                    "Indication",
                    "Date",
                    "Trial field",
                    "Calculation",
                    "Missing evidence",
                    "Other",
                ],
            )
            note = st.text_area("Reason and supporting source", r["note"], max_chars=2000)
            if st.form_submit_button("Save review", type="primary"):
                try:
                    updated = adjudicate(r, pick, person, note, correction, error)
                    if not state.logged:
                        save_log(state.batch)
                        state.logged = True
                    save_log([updated])
                    r.update(updated)
                    state.pop("annotated", None)
                    state.flash = f"Saved review for {rid}. The original comparison is preserved."
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))


def analytics():
    st.subheader("Run analytics")
    cards(state.batch)
    st.write("")
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown("#### Results by field")
        df = pd.DataFrame(state.batch)
        st.bar_chart(
            pd.crosstab(df.field, df.status).reindex(columns=STATUSES, fill_value=0),
            color=list(COLORS.values()),
            height=260,
        )
    with b:
        st.markdown("#### Data checks")
        st.caption(f"Fictional sales • period change threshold {state.threshold}%")
        if not state.issues:
            st.success("Market definitions, totals, row counts and units agree with controls.")
        for msg in state.issues:
            st.error(msg)
        for msg in state.alerts:
            st.text(msg)
        st.write("Reviewer error types")
        errors = Counter(r["error_type"] for r in state.batch if r["error_type"])
        st.text(
            ", ".join(f"{name} ({n})" for name, n in errors.items()) or "No classified errors yet."
        )
    st.divider()
    st.subheader("Offline regression checks")
    st.caption(
        "Template-based test cases measure the structured checker only. This is not a clinical or independent model accuracy study."
    )
    limit = st.radio("Sample size", [20, 100], horizontal=True)
    metrics, examples = evaluate(limit)
    st.dataframe(
        pd.DataFrame(metrics.items(), columns=["Measure", "Score and count"]), hide_index=True
    )
    with st.expander("Inspect expected and actual statuses"):
        st.dataframe(pd.DataFrame(examples), hide_index=True)
    with st.expander("Measure extraction coverage manually"):
        st.caption(
            "Count facts against a separately annotated draft. Count each faithfully extracted fact once."
        )
        expected = st.number_input("Facts in the annotated draft", 0, 1000, 0)
        captured = st.number_input("Facts captured faithfully", 0, 1000, 0)
        try:
            st.write("Extraction coverage", extraction_coverage(captured, expected))
        except ValueError as err:
            st.error(str(err))


def reports():
    st.subheader("Export the review")
    st.caption(
        "The workbook contains All claims, Review queue and Summary. Unresolved decisions stay visible."
    )
    cols = st.columns(3)
    for col, title, n in zip(
        cols,
        ["All claims", "Open reviews", "Corrected"],
        [
            len(state.batch),
            sum(map(pending, state.batch)),
            sum(r["decision"] == "Corrected" for r in state.batch),
        ],
    ):
        col.metric(title, n)
    inventory = state.active_deck["inventory"] if state.active_deck else None
    if inventory:
        st.write(
            "The workbook also includes Slide summary and Extraction. The PowerPoint keeps original statements and adds initial flags plus reviewer decisions in speaker notes."
        )
        if st.button("Create annotated PowerPoint"):
            try:
                state.annotated = annotate(state.active_deck["data"], state.batch, inventory)
            except Exception:
                st.warning(
                    "This presentation could not be annotated. Download the workbook and try saving the deck as a new .pptx."
                )
        if state.get("annotated"):
            st.download_button(
                "Download annotated PowerPoint",
                state.annotated,
                "ClaimCheck_reviewed.pptx",
                PPT_MIME,
                type="primary",
            )
    payload = workbook(state.batch, state.issues, state.alerts, inventory)
    st.download_button(
        "Download Excel workbook",
        payload,
        "validation_report.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )
    if st.button("Save workbook in reports folder"):
        path = (
            ROOT
            / "reports"
            / f"validation_{state.uid}_{datetime.now(timezone.utc):%Y%m%d%H%M%S}.xlsx"
        )
        try:
            path.write_bytes(payload)
            st.success(f"Saved reports/{path.name}")
        except OSError:
            st.error("Could not write the file. Use the download button.")
    st.markdown("#### Local history")
    st.caption(
        "A new validation run and each review append events to data/processed/validation_log.csv. The initial preview is logged only when reviewed. This file includes earlier runs on this computer."
    )
    if LOG.with_name("validation_log_v2.csv").exists():
        st.download_button(
            "Download updated history",
            LOG.with_name("validation_log_v2.csv").read_bytes(),
            "validation_log_v2.csv",
            "text/csv",
        )
    if LOG.exists():
        st.download_button(
            "Download full local history", LOG.read_bytes(), "validation_log.csv", "text/csv"
        )
    st.dataframe(
        pd.DataFrame(state.batch)[["id", "status", "decision", "corrected", "reviewer", "note"]],
        hide_index=True,
    )


if "batch" not in state:
    start(SAMPLES, "Practice set", save=False, limit=RULES["period_change_alert_percent"])
    edit(SAMPLES)
if "nav" not in state:
    state.nav = "Results"
if "next_page" in state:
    state.nav = state.pop("next_page")
st.markdown('<div class="kicker">PHARMA   /   EVIDENCE REVIEW</div>', unsafe_allow_html=True)
a, b = st.columns([4, 1])
a.title("ClaimCheck")
b.button("New validation", on_click=lambda: state.update(nav="Input"), width="stretch")
st.caption(
    f"{state.name}   •   {len(state.batch)} claims   •   {sum(map(pending, state.batch))} awaiting review   •   {'Online evidence used' if any(r['mode'] == 'Online' for r in state.batch) else 'Local evidence'}"
)
page = st.segmented_control("Workspace", NAV, key="nav", label_visibility="collapsed") or "Results"
if "flash" in state:
    st.success(state.pop("flash"))
with st.container():
    {
        "PowerPoint": powerpoints,
        "Input": inputs,
        "Results": results,
        "Review": review,
        "Analytics": analytics,
        "Reports": reports,
    }[page]()
st.divider()
st.caption(
    "Educational content review • Check source versions before use. A field match does not establish medical accuracy or authorize publication."
)
