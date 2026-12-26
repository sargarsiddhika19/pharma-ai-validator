"""All file locations are relative to the project, even when started elsewhere."""

import csv
import json
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LOG = ROOT / "data" / "processed" / "validation_log.csv"
RULES = json.loads((ROOT / "config/validation_rules.json").read_text(encoding="utf-8"))
UNKNOWN = RULES["unknown_value"]
load_dotenv(ROOT / ".env")
MODEL = os.getenv("OPENAI_MODEL") or "gpt-4.1-mini"
KEY = os.getenv("OPENAI_API_KEY", "")
COLS = ["id", "claim", "entity", "field", "scope", "value", "complete"]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def reference_data():
    return read(RAW / "drug_reference.csv") + read(RAW / "trial_reference.csv")
