"""Optional OpenAI structured extraction, with an editable offline alternative."""

import json
import re
import requests
from config import settings
from config.settings import ROOT, COLS, UNKNOWN
from src.claim_router import FIELDS
from src.validation_engine import normalize_rows


def model_call(prompt, draft, schema):
    if not settings.KEY:
        raise ValueError("No API key configured. Use offline entry or configure .env and restart.")
    try:
        response = requests.post(
            "https://api.openai.com/v1/responses",
            timeout=45,
            headers={"Authorization": "Bearer " + settings.KEY},
            json={
                "model": settings.MODEL,
                "store": False,
                "input": draft,
                "instructions": (ROOT / "prompts" / prompt).read_text(encoding="utf-8"),
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "claim_review",
                        "schema": schema,
                        "strict": True,
                    }
                },
            },
        )
        response.raise_for_status()
        data = response.json()
        if data.get("status") != "completed":
            raise ValueError
        text = next(
            block["text"]
            for output in data["output"]
            for block in output.get("content", [])
            if block["type"] == "output_text"
        )
        result = json.loads(text)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except (
        requests.RequestException,
        StopIteration,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
    ):
        raise ValueError(
            "AI response unavailable or incomplete. Keep the draft and try manual entry."
        ) from None


def obj(fields):
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": fields,
        "required": list(fields),
    }


def extract(draft, use_ai=False):
    if not draft.strip() or len(draft) > 12000:
        raise ValueError("Enter 1–12,000 characters of public practice text.")
    if use_ai:
        props = {k: {"type": "string"} for k in COLS[1:]}
        props["field"]["enum"] = list(FIELDS)
        props["complete"]["enum"] = ["Y", "N"]
        schema = obj({"rows": {"type": "array", "items": obj(props)}})
        rows = model_call("extraction_prompt.txt", draft, schema).get("rows")
        if not isinstance(rows, list) or not rows:
            raise ValueError("No claim rows returned. Enter them manually.")
        for r in rows:
            if (
                not isinstance(r, dict)
                or set(r) != set(props)
                or not all(isinstance(v, str) for v in r.values())
                or not r["claim"].strip()
                or r["claim"] not in draft
                or r["field"] not in FIELDS
                or r["complete"] not in ("Y", "N")
            ):
                raise ValueError(
                    "An extracted quote or field is invalid. Check the draft manually."
                )
    else:
        rows = []
        for line in draft.splitlines():
            if not line.strip():
                continue
            r = dict(
                claim=line.strip(),
                entity=UNKNOWN,
                field="other",
                scope=UNKNOWN,
                value=UNKNOWN,
                complete="N",
            )
            nct = re.search(r"\bNCT\d{8}\b", line, re.I)
            phase = re.search(r"\bphase [1-4]\b", line, re.I)
            if nct and phase:
                r.update(entity=nct[0].upper(), field="design_phase", value=phase[0].title())
            rows.append(r)
    return normalize_rows([dict(row, id=f"D{i:02}") for i, row in enumerate(rows, 1)])


def uncovered(draft, rows):
    """Surface text outside quoted spans. The reviewer still checks atomic coverage."""
    for q in sorted({r["claim"] for r in rows if r["claim"].strip()}, key=len, reverse=True):
        draft = draft.replace(q, " ", 1)
    return draft.strip()


def wording_note(row):
    payload = {k: row[k] for k in ("claim", "scope", "value", "reference", "excerpt")}
    result = model_call(
        "comparison_prompt.txt", json.dumps(payload), obj({"note": {"type": "string"}})
    )
    if not isinstance(result.get("note"), str):
        raise ValueError("No comparison note returned.")
    return result["note"]
