"""Deterministic decisions. A scoped field match is not approval of an entire sentence."""

from datetime import date, datetime, timezone
import re
import requests
from config.settings import COLS, RULES, UNKNOWN, reference_data
from src import fda_service as fda, clinical_trials_service as trials
from src.claim_router import route
from src.math_validator import build_market, compare_number

STATUSES = ["Verified", "Contradicted", "Partial", "No source"]


def norm(text):
    return " ".join(text.casefold().split())


def normalize_rows(rows, limit=None):
    limit = limit or RULES["max_claims"]
    if not 0 < len(rows) <= limit:
        raise ValueError(f"Provide between 1 and {limit} rows.")
    clean, ids = [], set()
    for i, row in enumerate(rows, 1):
        if not set(COLS).issubset(row):
            raise ValueError("The CSV needs these columns: " + ", ".join(COLS))
        c = {k: str(row[k] if row[k] is not None else "").strip() for k in COLS}
        if any(len(v) > 4000 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", v) for v in c.values()):
            raise ValueError(f"Invalid or very long content in row {i}.")
        c["id"] = c["id"] or f"R{i:03}"
        if c["id"] in ids or not c["claim"]:
            raise ValueError(f"Row {i} needs a unique ID and nonempty claim.")
        ids.add(c["id"])
        c["complete"] = c["complete"].upper()
        c["field"] = c["field"].lower()
        clean.append(c)
    return clean


def enough_sources(refs):
    # Origin IDs identify the underlying dataset, even when two publishers cite it.
    limits = RULES["required_sources"]

    def count(tier):
        return len({r["source_id"] for r in refs if r["tier"] == tier and r["source_id"]})

    return count("1") >= limits["tier_1"] or count("2") >= limits["independent_tier_2"]


def pick_refs(claim, refs):
    matched = [
        r for r in refs if all(norm(r[k]) == norm(claim[k]) for k in ("entity", "scope", "field"))
    ]
    if claim["field"] == "indication":
        # Multiple disease states can appear in one version of a label.
        state = [
            s for s in ("mcrpc", "mcspc") if re.search(r"\b" + s + r"\b", norm(claim["value"]))
        ]
        if len(state) == 1:
            matched = [r for r in matched if state[0] in norm(r["value"])]
    return matched


def compare(c, refs):
    if not refs:
        return "No source", "No evidence for this entity, field and scope.", {}
    ref = refs[0].copy()
    if len(refs) > 1:
        ref["excerpt"] = "\n".join(f"{r['source_id']} • {r['value']} • {r['url']}" for r in refs)
    if len({norm(r["value"]) for r in refs}) != 1:
        ref["value"] = UNKNOWN
        return "Partial", "Multiple values. Check scope and resolve conflicting evidence.", ref
    if not all(
        all(r.get(k) for k in ("source", "source_id", "url", "locator", "value")) for r in refs
    ):
        return "Partial", "Reference lacks a value or provenance.", ref
    if c["field"] in ("initial_us_date", "approval_year", "design_phase", "trial_status"):
        if not enough_sources(refs):
            return "Partial", "Insufficient independent evidence.", ref
    elif not any(r["tier"] == "1" for r in refs):
        return "Partial", "Check an approved label.", ref
    v, actual = norm(c["value"]), norm(ref["value"])
    f = c["field"]
    if f == "trial_status":
        v, actual = v.replace(",", ""), actual.replace(",", "")
    if v == actual:
        return "Verified", "Matches the reference field and scope.", ref
    conflict = False
    if f == "initial_us_date":
        try:
            conflict = date.fromisoformat(v).isoformat() == v
        except ValueError:
            pass
    if f == "approval_year":
        conflict = bool(re.fullmatch(r"\d{4}", v))
    if f == "design_phase":
        conflict = all(re.fullmatch("phase [1-4]", p) for p in (actual, v))
    if f == "trial_status":
        allowed = {
            "recruiting",
            "active not recruiting",
            "withdrawn",
            "completed",
            "terminated",
            "not yet recruiting",
            "suspended",
            "enrolling by invitation",
        }
        conflict = {v, actual} <= allowed
    if f in ("named_descriptor", "mechanism"):
        suffix = " inhibitor" if f == "named_descriptor" else " inhibition"
        if {v, actual} == {"parp" + suffix, "cyp17" + suffix}:
            return "Contradicted", "This label assigns the term to the other ingredient.", ref
    if conflict:
        return "Contradicted", "Different value for the same event or study field.", ref
    return "Partial", "Check wording, population and qualifiers against the source.", ref


def lookup(c, cache):
    """Live requests are opt-in and limited per run. Historical scopes stay local."""
    entity, field, scope = c["entity"], c["field"], c["scope"]

    def once(key, fn, *args):
        if key not in cache:
            if len(cache) >= RULES["max_live_requests"]:
                raise ValueError("Live request limit reached")
            cache[key] = None
            try:
                cache[key] = fn(*args)
            except Exception:
                cache[key] = False
                raise
        if cache[key] is False:
            raise ValueError("Previous lookup failed")
        return cache[key]

    try:
        if route(field) == "Registry" and norm(scope) == "registry latest":
            record = once(entity.upper(), trials.get_study, entity)
            return compare(c, [dict(record, value=record[field])] if record else [])
        if route(field) == "FDA" and field in ("approval_year", "initial_us_date"):
            code = re.fullmatch(r"US ((?:BLA|ANDA|NDA)\d{6}) original", scope, flags=re.I)
            if code:
                app = code[1].upper()
                rows = once((entity, app), fda.original_approval, app, entity)
                if field == "approval_year":
                    rows = [dict(r, value=r["value"][:4]) for r in rows]
                return compare(c, rows)
        if route(field) == "FDA" and norm(scope) == "label lookup":
            brand = entity.split("/")[0].strip()
            found = once(("label", brand), fda.label_candidates, brand)
            if found:
                return (
                    "Partial",
                    "Candidate listing only. Check the approved label and version.",
                    found[0],
                )
            return "No source", "No exact brand listing found.", {}
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return (
            "Partial",
            "Live lookup failed or returned invalid data. Retry or inspect source.",
            {},
        )
    return None


def run(rows, live=False, refs=None, market=None, limit=None):
    rows = normalize_rows(rows, limit)
    refs = reference_data() if refs is None else refs
    market = build_market() if market is None else market
    cache, results = {}, []
    for c in rows:
        channel = route(c["field"])
        source_mode = "Local"
        if channel == "Manual":
            decision = "Partial", "Interpretation or unsupported field. Review manually.", {}
        elif c["complete"] != "Y" or any(
            norm(c[k]) in ("", "xx", "unknown", norm(UNKNOWN)) for k in ("value", "scope", "entity")
        ):
            decision = "Partial", "Missing value, context or confirmation.", {}
        elif channel == "Sales":
            decision = compare_number(c, market)
        else:
            decision = lookup(c, cache) if live else None
            if decision is not None:
                source_mode = "Online"
            elif norm(c["scope"]) in ("registry latest", "label lookup"):
                decision = "Partial", "Enable online lookups for this scope.", {}
            else:
                decision = compare(c, pick_refs(c, refs))
        status, reason, ref = decision
        results.append(
            dict(
                **c,
                status=status,
                reason=reason,
                route=channel,
                mode=source_mode,
                reference=ref.get("value") or UNKNOWN,
                source=ref.get("source", ""),
                source_id=ref.get("source_id", ""),
                url=ref.get("url", ""),
                locator=ref.get("locator", ""),
                excerpt=ref.get("excerpt", ""),
                tier=ref.get("tier", ""),
                checked=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                needs_review=status in RULES["human_review_required"],
                decision="Pending" if status != "Verified" else "Auto match",
                reviewer="",
                note="",
                corrected="",
                reviewed="",
                error_type="",
                verified="Y" if status == "Verified" else "",
            )
        )
    return results


def adjudicate(row, decision, reviewer, note, corrected="", error_type=""):
    if not reviewer.strip() or not note.strip():
        raise ValueError("Enter a reviewer name and reason.")
    if decision == "Corrected" and not corrected.strip():
        raise ValueError("Enter the corrected value.")
    if decision not in ("Corrected", "Confirmed", "Rejected", "Unresolved"):
        raise ValueError("Choose a valid decision.")
    return dict(
        row,
        decision=decision,
        reviewer=reviewer.strip(),
        note=note.strip(),
        corrected=corrected.strip() if decision == "Corrected" else "",
        reviewed=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        error_type=error_type,
        verified={"Confirmed": "Y", "Unresolved": ""}.get(decision, "N"),
    )
