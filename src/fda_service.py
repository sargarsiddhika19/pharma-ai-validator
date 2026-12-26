"""Official endpoints only. An openFDA label is a candidate for human review."""

import re
from datetime import datetime
import requests
from config.settings import RULES

BASE = "https://api.fda.gov/drug/"


def fetch(endpoint, field, query):
    response = requests.get(
        BASE + endpoint + ".json",
        params={"search": f'{field}:"{query}"', "limit": 3},
        timeout=RULES["request_timeout_seconds"],
    )
    if response.status_code == 404:
        return []
    response.raise_for_status()
    return response.json()["results"]


def original_approval(application, brand):
    """For an original action only. Supplement dates never qualify."""
    if not re.fullmatch(r"(NDA|BLA|ANDA)\d{6}", application):
        raise ValueError("Use a US application ID such as NDA216793.")
    refs = []
    for item in fetch("drugsfda", "application_number", application):
        if item.get("application_number") != application:
            continue
        if not any(
            p.get("brand_name", "").casefold() == brand.casefold() for p in item.get("products", [])
        ):
            continue
        for action in item["submissions"]:
            if (action.get("submission_type"), action.get("submission_status")) != ("ORIG", "AP"):
                continue
            day = datetime.strptime(action["submission_status_date"], "%Y%m%d").date().isoformat()
            refs.append(
                dict(
                    value=day,
                    source="Drugs@FDA original action",
                    tier="1",
                    source_id=application,
                    locator=application + " • ORIG / AP • " + day,
                    url=BASE + "drugsfda.json?search=application_number:" + application,
                )
            )
    return refs


def label_candidates(brand):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 .-]{0,59}", brand):
        raise ValueError("Enter a simple brand name.")
    out = []
    for label in fetch("label", "openfda.brand_name", brand):
        brands = label.get("openfda", {}).get("brand_name", [])
        if brand.casefold() not in [b.casefold() for b in brands]:
            continue
        sid = label.get("id", "")
        if not re.fullmatch("[A-Za-z0-9-]+", sid):
            raise ValueError("Missing label ID.")
        excerpt = " ".join(
            label.get("indications_and_usage", [])[:1] + label.get("mechanism_of_action", [])[:1]
        )
        out.append(
            dict(
                source="openFDA listing • candidate only",
                source_id=sid,
                locator=f"Label effective {label.get('effective_time', 'unknown')}",
                url=BASE + "label.json?search=id:" + sid,
                excerpt=excerpt[:1800],
            )
        )
    return out
