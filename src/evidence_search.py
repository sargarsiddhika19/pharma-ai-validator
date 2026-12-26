"""Optional public literature discovery. A paper title is never a verification."""

import requests
import time

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def search_pubmed(query):
    if not 2 <= len(query.strip()) <= 240:
        raise ValueError("Use a short public search query.")
    try:

        def fetch(endpoint, **params):
            res = requests.get(
                BASE + endpoint + ".fcgi",
                params=dict(db="pubmed", retmode="json", **params),
                timeout=12,
            )
            res.raise_for_status()
            return res.json()

        ids = fetch("esearch", term=query.strip(), retmax=5, sort="relevance")["esearchresult"][
            "idlist"
        ]
        if not ids:
            return []
        time.sleep(0.36)
        records = fetch("esummary", id=",".join(ids))["result"]
        return [
            dict(
                url="https://pubmed.ncbi.nlm.nih.gov/" + pid + "/",
                title=records[pid]["title"],
                journal=records[pid].get("source", ""),
                date=records[pid].get("pubdate", ""),
            )
            for pid in ids
            if pid.isdigit()
        ]
    except (requests.RequestException, KeyError, ValueError, TypeError, AttributeError) as exc:
        raise ValueError("PubMed lookup failed. Retry or check the source manually.") from exc
