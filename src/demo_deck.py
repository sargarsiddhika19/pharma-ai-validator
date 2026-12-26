"""Small in-memory test fixture so users can try the upload workflow without client files."""

from io import BytesIO
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.text import MSO_ANCHOR


def demo_bytes():
    doc = Presentation()
    doc.slide_width = Inches(13.333)
    doc.slide_height = Inches(7.5)
    navy = "103D49"
    green = "08745D"

    def slide(title):
        s = doc.slides.add_slide(doc.slide_layouts[5])
        s.shapes.title.left = Inches(0.7)
        s.shapes.title.width = Inches(12)
        s.shapes.title.top = Inches(0.5)
        s.shapes.title.height = Inches(1.0)
        s.shapes.title.text = title
        p = s.shapes.title.text_frame.paragraphs[0]
        p.alignment = 1
        style(p, 30, navy, True)
        s.notes_slide.notes_text_frame.text = (
            "Practice material with deliberately incorrect inputs. Check each example."
        )
        return s

    def style(p, size, color, bold):
        p.font.name = "Calibri"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = RGBColor.from_string(color)

    def line(s, text, y):
        box = s.shapes.add_textbox(Inches(0.74), Inches(y), Inches(11.9), Inches(1.1))
        box.text_frame.word_wrap = True
        box.text = text
        style(box.text_frame.paragraphs[0], 22, navy, False)

    s = slide("Practice claims for review")
    line(s, "AKEEGA was first approved in the US in 2022.", 1.95)
    line(s, "In AKEEGA, niraparib is a PARP inhibitor.", 3.15)
    line(s, "In AKEEGA, abiraterone acetate is a PARP inhibitor.", 4.35)
    line(s, "MAGNITUDE (NCT03748641) is a Phase 2 trial.", 5.55)
    s = slide("Reported shares in a fictional market")
    tab = s.shapes.add_table(4, 4, Inches(0.8), Inches(2), Inches(11.7), Inches(4)).table
    for i, values in enumerate(
        [
            ["Brand", "Market", "Year", "Share"],
            ["Alpha", "Demo US", "2025", "28%"],
            ["Beta", "Demo US", "2025", "50%"],
            ["Delta", "Demo US", "2025", "7%"],
        ]
    ):
        for j, v in enumerate(values):
            cell = tab.cell(i, j)
            cell.text = v
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.21)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(
                navy if not i else "EFF5F4" if i % 2 else "F8FAFB"
            )
            style(cell.text_frame.paragraphs[0], 20, "FFFFFF" if not i else navy, not i)
    s = slide("Reported sales in a fictional market")
    data = CategoryChartData()
    data.categories = ["Alpha", "Beta", "Gamma"]
    data.add_series("Sales (USD million)", [25, 55, 25])
    chart = s.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.85), Inches(1.7), Inches(11.5), Inches(5), data
    ).chart
    chart.has_title = True
    chart.chart_title.text_frame.text = "Demo US 2025"
    chart.has_legend = True
    chart.plots[0].has_data_labels = True
    chart.series[0].format.fill.solid()
    chart.series[0].format.fill.fore_color.rgb = RGBColor.from_string(green)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()
