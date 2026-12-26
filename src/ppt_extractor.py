"""Read a trusted presentation in memory. Blocks retain the original slide and shape IDs."""

import base64
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, BadZipFile

from PIL import Image, ImageOps
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE as ST, PP_PLACEHOLDER
from src.claim_extractor import model_call, obj

MAX_BYTES = 30 * 1024**2
MAX_SLIDES = 100
MAX_BLOCKS = 600


def tool(name):
    found = shutil.which(name)
    if found:
        return found
    folder = (
        "LibreOffice/program/soffice.exe" if name == "soffice" else "Tesseract-OCR/tesseract.exe"
    )
    for root in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.getenv(root):
            p = Path(os.environ[root]) / folder
            if p.is_file():
                return str(p)
    return None


def as_pptx(blob, filename):
    """Only local LibreOffice handles legacy .ppt. Never send the file to a conversion site."""
    if len(blob) > MAX_BYTES:
        raise ValueError("Use a presentation up to 30 MB.")
    suffix = Path(filename).suffix.lower()
    if suffix == ".ppt":
        office = tool("soffice")
        if not office:
            raise ValueError(
                "Open this .ppt in PowerPoint and use Save As > .pptx, or install LibreOffice locally."
            )
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            original = work / "legacy.ppt"
            original.write_bytes(blob)
            try:
                subprocess.run(
                    [
                        office,
                        "-env:UserInstallation=" + (work / "profile").as_uri(),
                        "--headless",
                        "--norestore",
                        "--convert-to",
                        "pptx",
                        "--outdir",
                        str(work),
                        str(original),
                    ],
                    capture_output=True,
                    timeout=70,
                    check=True,
                )
                blob = (work / "legacy.pptx").read_bytes()
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError(
                    "Local conversion failed. Save as .pptx in PowerPoint first."
                ) from exc
    elif suffix != ".pptx":
        raise ValueError("Choose a .pptx or .ppt file.")
    try:
        with ZipFile(io.BytesIO(blob)) as archive:
            if (
                len(blob) > MAX_BYTES
                or len(archive.infolist()) > 6000
                or sum(p.file_size for p in archive.infolist()) > 180 * 1024**2
            ):
                raise ValueError("Expanded presentation is too large. Split it into smaller decks.")
            if "ppt/presentation.xml" not in archive.namelist() or any(
                "vbaproject" in p.lower() for p in archive.namelist()
            ):
                raise ValueError("Use a standard macro-free .pptx.")
    except BadZipFile as exc:
        raise ValueError("Cannot open this file. Save an unencrypted copy as .pptx.") from exc
    return blob


def picture_text(shape, method):
    if method == "Skip":
        return "", "Image not transcribed. Check visually."
    try:
        with Image.open(io.BytesIO(shape.image.blob)) as im:
            if im.width * im.height > 16000000:
                return "", "Picture too large. Inspect manually."
            im.thumbnail((2000, 2000))
            pic = ImageOps.exif_transpose(im).convert("RGBA")
            white = Image.new("RGB", pic.size, "white")
            white.paste(pic, mask=pic.getchannel("A"))
            stream = io.BytesIO()
            white.save(stream, format="PNG")
        if method == "OCR":
            binary = tool("tesseract")
            if not binary:
                return "", "Tesseract missing. Install it or inspect the picture manually."
            result = subprocess.run(
                [binary, "stdin", "stdout", "-l", "eng", "--psm", "6"],
                input=stream.getvalue(),
                check=True,
                capture_output=True,
                timeout=18,
            )
            text = result.stdout.decode("utf8", errors="replace")
        else:
            image64 = base64.b64encode(stream.getvalue()).decode("ascii")
            message = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "Read only visible claims and explicitly labeled chart values.",
                        },
                        {"type": "input_image", "image_url": "data:image/png;base64," + image64},
                    ],
                }
            ]
            text = model_call("image_prompt.txt", message, obj({"text": {"type": "string"}}))[
                "text"
            ]
        return (
            text.strip(),
            "Check transcription against the original picture."
            if text.strip()
            else "No legible text found.",
        )
    except Exception:
        return "", "Image transcription failed. Inspect manually."


def shapes(root):
    for sh in root:
        if sh.shape_type == ST.GROUP:
            yield from shapes(sh.shapes)
        else:
            yield sh


def tidy(txt):
    return " ".join(str(txt).split())


def blocks(blob, images="Skip"):
    try:
        pres = Presentation(io.BytesIO(blob))
        if not 1 <= len(pres.slides) <= MAX_SLIDES:
            raise ValueError
    except Exception as exc:
        raise ValueError("Use a readable presentation containing 1–100 slides.") from exc
    items = []
    pictures = 0
    for number, slide in enumerate(pres.slides, 1):
        before = len(items)
        for shape in shapes(slide.shapes):

            def emit(kind, text, detail="", para=-1, row=-1, warning=""):
                if len(items) >= MAX_BLOCKS:
                    raise ValueError("Over 600 content blocks. Split the presentation first.")
                if len(text) > 3600:
                    raise ValueError(
                        f"Slide {number} contains a very long item. Split the paragraph or table."
                    )
                items.append(
                    dict(
                        slide=number,
                        shape=shape.shape_id,
                        kind=kind,
                        location=f"{shape.name} {detail}".strip(),
                        paragraph=para,
                        table_row=row,
                        text=tidy(text),
                        warning=warning,
                    )
                )

            if shape.has_table:
                cells = [[tidy(cell.text) for cell in row.cells] for row in shape.table.rows]
                header = cells[0]
                first = 1 if shape.table.first_row and len(cells) > 1 else 0
                if first and any(header):
                    emit("Header", " / ".join(header), "header", row=0)
                for i, vals in enumerate(cells[first:], first):
                    if any(vals):
                        line = " | ".join(
                            f"{h} = {v}" if first and h else v for h, v in zip(header, vals) if v
                        )
                        emit("Table", line, f"row {i + 1}", row=i)
            elif shape.has_chart:
                try:
                    chart = shape.chart
                    title = (
                        tidy(chart.chart_title.text_frame.text)
                        if chart.has_title and chart.chart_title.has_text_frame
                        else ""
                    )
                    if title:
                        emit("Chart title", title, "title")
                    for plot in chart.plots:
                        labels = [str(cat.label) for cat in plot.categories]
                        for series in plot.series:
                            for i, v in enumerate(series.values):
                                category = labels[i] if i < len(labels) else f"point {i + 1}"
                                emit(
                                    "Chart",
                                    f"{title} | {series.name} | {category} = {v}",
                                    f"{series.name} / {category}",
                                    warning="Cached chart value. Confirm units and formatting.",
                                )
                    if not any(
                        r["slide"] == number
                        and r["shape"] == shape.shape_id
                        and r["kind"] == "Chart"
                        for r in items
                    ):
                        emit(
                            "Unparsed",
                            "Chart has no accessible values.",
                            warning="Review this chart visually.",
                        )
                except Exception:
                    emit(
                        "Unparsed",
                        "Could not read every chart value.",
                        warning="Review chart axes and values visually.",
                    )
            elif shape.shape_type == ST.PICTURE or (
                shape.is_placeholder and hasattr(shape, "image")
            ):
                pictures += 1
                if pictures <= 15:
                    text, warning = picture_text(shape, images)
                else:
                    text, warning = "", "Exceeded 15-picture limit. Check manually."
                for i, line in enumerate(text.splitlines() or ["Image requires visual review."], 1):
                    if line.strip():
                        emit("Picture", line, f"line {i}", warning=warning)
            elif shape.has_text_frame:
                for i, p in enumerate(shape.text_frame.paragraphs):
                    if tidy(p.text):
                        kind = (
                            "Title"
                            if shape.is_placeholder
                            and shape.placeholder_format.type
                            in (PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE)
                            else "Text"
                        )
                        emit(kind, p.text, f"paragraph {i + 1}", para=i)
            else:
                emit(
                    "Unparsed",
                    "Object requires manual review.",
                    warning="Unsupported PowerPoint object.",
                )
        if len(items) == before:
            items.append(
                dict(
                    slide=number,
                    shape=-1,
                    location="Slide",
                    kind="Empty",
                    text="No readable content.",
                    paragraph=-1,
                    table_row=-1,
                    warning="Check backgrounds and content manually.",
                )
            )
    return items
