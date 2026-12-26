"""Prepare auditable slide rows with optional model assistance and conservative fallback."""

import json
import re
from collections import defaultdict
from config.settings import COLS
from src.claim_extractor import model_call, obj, uncovered
from src.claim_router import FIELDS
from src.ppt_extractor import MAX_BLOCKS
from src.validation_engine import run, STATUSES
from src.report_generator import pending


def local_claim(text):
    """A limited grammar. Never guess a drug or a market from a number alone."""
    raw = text.strip().rstrip(".")

    def row(entity="XX", field="other", scope="XX", value="XX", complete="Y"):
        return dict(
            claim=text, entity=entity, field=field, scope=scope, value=value, complete=complete
        )

    if re.search(
        r"\b(not|never|no|except|possibly|without|neither|might|may|could|unlikely)\b", raw, re.I
    ) and not re.fullmatch(r"NCT\d{8} (?:is|status is) active,? not recruiting", raw, re.I):
        return row(complete="N")
    m = re.fullmatch(
        r"(?:MAGNITUDE\s*\(?)?(NCT\d{8})\)?\s*(?:is|was|[-–:])?\s*(?:a )?phase\s*([1-4])(?: (?:clinical )?(?:trial|study))?",
        raw,
        re.I,
    )
    if m:
        nct = m[1].upper()
        return row(
            nct,
            "design_phase",
            "MAGNITUDE protocol amendment 6" if nct == "NCT03748641" else "Registry latest",
            "Phase " + m[2],
        )
    m = re.fullmatch(
        r"(NCT\d{8}) (?:is|status is) (completed|recruiting|terminated|withdrawn|active,? not recruiting)",
        raw,
        re.I,
    )
    if m:
        return row(m[1].upper(), "trial_status", "Registry latest", m[2])
    m = re.fullmatch(
        r"AKEEGA (?:was (?:originally |first )?approved in the (?:US|United States) in|received its original US approval in) (\d{4})",
        raw,
        re.I,
    )
    if m:
        return row(
            "AKEEGA",
            "approval_year",
            "US NDA216793 original",
            m[1],
            "Y" if re.search("original|first", raw, re.I) else "N",
        )
    m = re.fullmatch(
        r"(?:The AKEEGA highlights identify |In AKEEGA, |AKEEGA / )(niraparib|abiraterone acetate) (?:as|is) (?:a|an|the) (PARP|CYP17|ARPI)(?: inhibitor)?",
        raw,
        re.I,
    )
    if m:
        return row(
            "AKEEGA / " + m[1].lower(),
            "named_descriptor",
            "US label 2025-12",
            m[2].upper() + (" inhibitor" if raw.lower().endswith(" inhibitor") else ""),
        )
    m = re.fullmatch(
        r"([\w-]+) (?:had|held|has) (\d+(?:\.\d+)?)% (?:market )?share of Demo US in (\d{4})",
        raw,
        re.I,
    )
    if m:
        return row(m[1], "market_share", "Demo US " + m[3], m[2] + "%")
    m = re.fullmatch(
        r"Brand = ([\w-]+) \| Market = (Demo US) \| Year = (\d{4}) \| Share = (\d+(?:\.\d+)?%)",
        raw,
        re.I,
    )
    if m:
        return row(m[1], "market_share", "Demo US " + m[3], m[4])
    m = re.fullmatch(
        r"(Demo US \d{4}) \| Sales \(USD million\) \| ([\w-]+) = (\d+(?:\.\d+)?)", raw, re.I
    )
    if m:
        return row(m[2], "sales", m[1], m[3] + " USD million")
    return row(complete="N")


def model_rows(group):
    props = {k: {"type": "string"} for k in COLS[1:] + ["block"]}
    props["field"]["enum"] = list(FIELDS)
    props["complete"]["enum"] = ["Y", "N"]
    schema = obj({"rows": {"type": "array", "items": obj(props)}})
    answer = model_call("deck_prompt.txt", json.dumps(group, ensure_ascii=False), schema)
    mapped = defaultdict(list)
    if not isinstance(answer.get("rows"), list):
        raise ValueError("Missing list.")
    for r in answer["rows"]:
        if (
            not isinstance(r, dict)
            or set(r) != set(props)
            or not all(isinstance(v, str) for v in r.values())
            or r["block"] not in group
            or not r["claim"].strip()
            or r["claim"] not in group[r["block"]]
            or r["field"] not in FIELDS
            or r["complete"] not in ["Y", "N"]
        ):
            raise ValueError("Invalid source quotation.")
        mapped[r["block"]].append({k: r[k] for k in COLS[1:]})
    return mapped


def prepare(items, ai=False):
    # Batch by length and preserve origin using stable block keys, never model slide numbers.
    source = {str(i): b for i, b in enumerate(items, 1)}
    batches = []
    current = {}
    for key, b in source.items():
        if (
            b["kind"] in ("Empty", "Unparsed", "Header")
            or b["text"] == "Image requires visual review."
        ):
            continue
        if len(current) >= 32 or sum(map(len, current.values())) + len(b["text"]) > 9500:
            batches.append(current)
            current = {}
        current[key] = b["text"]
    if current:
        batches.append(current)
    warnings = []
    extracted = {}
    if ai:
        if len(batches) > 12:
            raise ValueError("Over 12 AI batches. Split this file or use local mode.")
        for i, g in enumerate(batches, 1):
            try:
                extracted.update(model_rows(g))
            except ValueError:
                warnings.append(
                    f"AI batch {i} unavailable or inexact. Used local rules for those blocks."
                )
    draft = []
    for key, b in source.items():
        text = b["text"]
        proposed = extracted.get(key, [])
        if proposed:
            pairs = [(c, "AI") for c in proposed]
            remainder = uncovered(text, proposed)
            if re.search(r"\w", remainder):
                pairs.append((local_claim(remainder), "Remainder"))
        else:
            parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if b["kind"] == "Text" else [text]
            pairs = [(local_claim(t), "Local") for t in parts if t.strip()]
        for c, method in pairs:
            if b["kind"] in ("Picture", "Unparsed", "Empty", "Header") or method == "Remainder":
                c["complete"] = "N"
            draft.append(
                dict(
                    **b,
                    **c,
                    method=method,
                    id=f"S{b['slide']:02}-{len(draft) + 1:03}",
                    include=b["kind"] not in ("Header", "Chart title", "Title")
                    or c["field"] != "other",
                )
            )
    if len(draft) > MAX_BLOCKS:
        raise ValueError("More than 600 proposed rows. Split the file and retry.")
    return draft, warnings


def validate_deck(originals, edits, live, market):
    """Bind source metadata on the server so a changed value cannot move its source."""
    original = {r["id"]: r for r in originals}
    if len(edits) != len(originals) or set(r["id"] for r in edits) != set(original):
        raise ValueError("The row IDs changed. Read the deck again.")
    keep = [r for r in edits if r["include"]]
    if not keep:
        raise ValueError("Select at least one claim to check.")
    results = run(keep, live=live, market=market, limit=MAX_BLOCKS)
    for r in results:
        b = original[r["id"]]
        r.update(
            {
                k: b[k]
                for k in (
                    "slide",
                    "shape",
                    "kind",
                    "paragraph",
                    "table_row",
                    "method",
                    "location",
                    "warning",
                )
            }
        )
        r["original_text"] = b["text"]
    return results


def slide_summary(rows, original):
    out = []
    for n in sorted({b["slide"] for b in original}):
        part = [r for r in rows if r["slide"] == n]
        group = [b for b in original if b["slide"] == n]
        out.append(
            {
                "Slide": n,
                "Checked": len(part),
                **{s: sum(r["status"] == s for r in part) for s in STATUSES},
                "Open": sum(pending(r) for r in part),
                "Skipped": len(group) - len(part),
                "Cautions": sum(bool(b["warning"]) for b in group),
            }
        )
    return out
