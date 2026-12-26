"""Keep an append-only local CSV history and build one workbook per run."""

import csv
import io
from collections import Counter
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from config.settings import LOG, RULES
from src.validation_engine import STATUSES

COLUMNS = {
    "checked": "Date (UTC)",
    "deliverable": "Deliverable",
    "id": "Claim ID",
    "claim": "Claim",
    "value": "AI / input value",
    "field": "Claim type",
    "entity": "Entity",
    "scope": "Scope",
    "status": "Initial status",
    "reason": "Reason",
    "source": "Source checked",
    "source_id": "Source ID",
    "locator": "Version / calculation",
    "url": "Evidence URL",
    "reference": "Reference value",
    "verified": "Original verified (Y/N)",
    "decision": "Final decision",
    "corrected": "Corrected value",
    "error_type": "Error type",
    "reviewer": "Reviewer",
    "note": "Review note",
    "reviewed": "Review time (UTC)",
    "mode": "Lookup",
    "tier": "Source tier",
    "run_id": "Run ID",
    "excerpt": "Supporting details",
    "complete": "Complete",
    "slide": "Slide",
    "location": "Slide location",
    "kind": "Content type",
    "method": "Extraction",
    "original_text": "Source block",
    "warning": "Extraction caution",
}
COLORS = {
    "Verified": "D9F2E6",
    "Contradicted": "FFE2DB",
    "Partial": "FFF0CA",
    "No source": "E4EBF1",
}


def safe(value):
    text = str(value)
    # Keep user-entered spreadsheet text literal.
    if text.lstrip().startswith(("=", "+", "-", "@")):
        text = "'" + text
    return "".join(ch for ch in text if ord(ch) >= 32 or ch in "\n\t")[:32000]


def pending(row):
    return row["decision"] in ("Pending", "Unresolved")


def log_rows(rows, path=LOG):
    path.parent.mkdir(exist_ok=True, parents=True)
    fresh = not path.exists() or path.stat().st_size == 0
    if not fresh:
        with path.open("r", encoding="utf-8-sig", newline="") as prev:
            old_header = next(csv.reader(prev), [])
        if old_header != list(COLUMNS.values()):
            path = path.with_name(path.stem + "_v2.csv")
            fresh = not path.exists() or not path.stat().st_size
    with path.open("a", newline="", encoding="utf-8-sig") as out:
        w = csv.writer(out)
        if fresh:
            w.writerow(COLUMNS.values())
        for row in rows:
            w.writerow([safe(row.get(k, "")) for k in COLUMNS])


def workbook(rows, issues=(), alerts=(), inventory=None):
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Empty report or duplicate claim IDs.")
    wb = Workbook()
    wb.remove(wb.active)
    queue = [r for r in rows if pending(r)]
    fields = (
        (["slide"] + [k for k in COLUMNS if k != "slide"])
        if inventory
        else list(COLUMNS)[: list(COLUMNS).index("slide")]
    )
    for name, items in (("All claims", rows), ("Review queue", queue)):
        ws = wb.create_sheet(name)
        ws.append([COLUMNS[k] for k in fields])
        for i, r in enumerate(items, 2):
            ws.append([r[k] if k == "slide" else safe(r.get(k, "")) for k in fields])
            ws.row_dimensions[i].height = 68
            cell = ws.cell(i, fields.index("status") + 1)
            cell.fill = PatternFill("solid", fgColor=COLORS[r["status"]])
            cell.font = Font(bold=True, color="163741")
            if r["url"].startswith("https://"):
                ws.cell(i, fields.index("url") + 1).hyperlink = r["url"]
                ws.cell(i, fields.index("url") + 1).style = "Hyperlink"
        ws.auto_filter.ref = ws.dimensions
        ws.freeze_panes = "E2" if inventory else "D2"
    summary = wb.create_sheet("Summary")
    summary.append(["Measure", "Result"])
    summary.append(["Run", safe(rows[0].get("run_id", ""))])
    summary.append(["Rules", RULES["version"]])
    summary.append(["All claims", len(rows)])
    for status in STATUSES:
        summary.append([status, sum(r["status"] == status for r in rows)])
    summary.append(["Open review items", len(queue)])
    summary.append(["Reviewed decisions", sum(bool(r["reviewed"]) for r in rows)])
    summary.append(["Corrections", sum(r["decision"] == "Corrected" for r in rows)])
    summary.append(["Review workload", f"{sum(r['needs_review'] for r in rows) / len(rows):.1%}"])
    for error, count in Counter(r["error_type"] for r in rows if r["error_type"]).items():
        summary.append([safe(error), count])
    summary.append(["Sales controls", "Issues found" if issues else "Passed"])
    for item in list(issues) + list(alerts):
        summary.append(["Sales check", safe(item)])
    summary.append(["Scope", "Educational use only. Fictional sales verify arithmetic only."])
    if inventory:
        from src.ppt_validator import slide_summary

        overview = wb.create_sheet("Slide summary", 0)
        grouped = slide_summary(rows, inventory)
        overview.append(list(grouped[0]))
        for item in grouped:
            overview.append(list(item.values()))
        overview.freeze_panes = "B2"
        audit = wb.create_sheet("Extraction")
        audit.append(
            ["Slide", "Row ID", "Location", "Source block", "Extraction", "Caution", "Checked"]
        )
        ids = {r["id"] for r in rows}
        for b in inventory:
            audit.append(
                [
                    b["slide"],
                    b["id"],
                    safe(b["location"]),
                    safe(b["text"]),
                    b["method"],
                    safe(b["warning"]),
                    "Yes" if b["id"] in ids else "No",
                ]
            )
            audit.row_dimensions[audit.max_row].height = 65
        audit.freeze_panes = "C2"
        audit.auto_filter.ref = audit.dimensions
    for ws in wb:
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.row_dimensions[1].height = 30
        if ws == summary:
            ws.freeze_panes = "A2"
        for i, k in enumerate(fields, 1):
            if i > ws.max_column:
                break
            width = (
                46
                if k in {"claim", "reason", "locator", "note", "excerpt", "url", "reference"}
                else 26
            )
            if ws == summary:
                if i > 2:
                    break
                width = 34 if i == 1 else 74
            if ws.title == "Slide summary":
                width = 18
            elif ws.title == "Extraction":
                width = [10, 18, 35, 75, 16, 44, 15][i - 1]
            elif inventory and ws != summary and (i == 1 or k == "slide"):
                width = 10
            ws.column_dimensions[get_column_letter(i)].width = width
        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="center")
                if cell.row == 1:
                    cell.fill = PatternFill("solid", fgColor="123D45")
                    cell.font = Font(bold=True, color="FFFFFF")
                elif cell.row % 2 == 0 and not cell.fill.patternType:
                    cell.fill = PatternFill("solid", fgColor="F0F7F6")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
