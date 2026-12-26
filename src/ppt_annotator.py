"""Mark a new in-memory copy. Never replace the author's statements or original notes."""

import io
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Pt
from src.ppt_extractor import shapes

INK = {"Partial": "FFDF92", "Contradicted": "FFB3B3", "No source": "D9DFEB"}
RANK = {"No source": 1, "Partial": 2, "Contradicted": 3}


def highlight(paragraph, color):
    for run in paragraph.runs:
        props = run._r.get_or_add_rPr()
        for old in props.xpath("./a:highlight"):
            props.remove(old)
        highlight = parse_xml(
            f'<a:highlight {nsdecls("a")}><a:srgbClr val="{color}"/></a:highlight>'
        )
        props.insert_element_before(
            highlight,
            "a:uLnTx",
            "a:uLn",
            "a:uFillTx",
            "a:uFill",
            "a:latin",
            "a:ea",
            "a:cs",
            "a:sym",
            "a:hlinkClick",
            "a:hlinkMouseOver",
            "a:extLst",
        )
        run.font.color.rgb = RGBColor.from_string("182D37")


def annotate(blob, rows, inventory):
    pres = Presentation(io.BytesIO(blob))
    for n, slide in enumerate(pres.slides, 1):
        checked = [r for r in rows if r["slide"] == n]
        skipped = [
            b for b in inventory if b["slide"] == n and b["id"] not in {r["id"] for r in checked}
        ]
        by_id = {s.shape_id: s for s in shapes(slide.shapes)}
        warnings = []
        for r in sorted(checked, key=lambda r: RANK.get(r["status"], 0)):
            if r["status"] not in INK:
                continue
            shape = by_id.get(r["shape"])
            if shape is None:
                continue
            color = INK[r["status"]]
            try:
                if r["kind"] in ("Text", "Title"):
                    highlight(shape.text_frame.paragraphs[r["paragraph"]], color)
                elif r["kind"] == "Table":
                    for cell in shape.table.rows[r["table_row"]].cells:
                        if not cell.is_spanned:
                            cell.fill.solid()
                            cell.fill.fore_color.rgb = RGBColor.from_string(color)
                            for p in cell.text_frame.paragraphs:
                                highlight(p, color)
                elif r["kind"] == "Picture":
                    shape.line.color.rgb = RGBColor.from_string(color)
                    shape.line.width = Pt(3)
                elif r["kind"] in ("Chart", "Chart title") and shape.has_chart:
                    from pptx.oxml.ns import qn

                    chart = shape.chart._chartSpace
                    sp = chart.find(qn("c:spPr"))
                    if sp is None:
                        sp = parse_xml(f"<c:spPr {nsdecls('c')}/>")
                        chart.insert_element_before(
                            sp,
                            "c:txPr",
                            "c:externalData",
                            "c:printSettings",
                            "c:userShapes",
                            "c:extLst",
                        )
                    for ln in sp.xpath("./a:ln"):
                        sp.remove(ln)
                    border = parse_xml(
                        f'<a:ln {nsdecls("a")} w="38100"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill></a:ln>'
                    )
                    sp.insert_element_before(
                        border, "a:effectLst", "a:effectDag", "a:scene3d", "a:sp3d", "a:extLst"
                    )
            except (AttributeError, IndexError, KeyError, ValueError, TypeError):
                warnings.append(r["id"] + " appears in notes only.")
        notes = slide.notes_slide.notes_text_frame
        if notes is None:
            raise ValueError("Slide notes are unavailable in this template. Use the Excel report.")
        lines = [
            f"ClaimCheck review — slide {n}",
            f"{len(checked)} checked, {len(skipped)} skipped",
            "Initial flags: red = contradicted, amber = partial, grey = no source. Read final decisions below.",
        ]
        for r in checked:
            lines.extend(
                [
                    "",
                    f"{r['id']} — {r['status']} — {r['decision']} — {r['location']}",
                    r["claim"],
                    r["reason"],
                ]
            )
            if r["reference"] != "XX":
                lines.append("Reference value: " + r["reference"])
            if r["source"]:
                lines.append("Evidence: " + r["source"] + " / " + r["locator"] + " " + r["url"])
            if r["warning"]:
                lines.append(r["warning"])
            if r["reviewer"]:
                lines.append(f"Review by {r['reviewer']}: {r['corrected']} {r['note']}")
        for b in skipped:
            lines.append("Skipped " + b["id"] + " — " + b["location"] + " — " + b["claim"])
        lines.extend(warnings)
        for line in lines:
            notes.add_paragraph().text = line
    buf = io.BytesIO()
    pres.save(buf)
    return buf.getvalue()
