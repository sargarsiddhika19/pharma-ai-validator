"""Look up one registry study by its exact NCT identifier."""

import re
import requests
from config.settings import RULES


def get_study(nct):
    nct = nct.upper()
    if not re.fullmatch(r"NCT\d{8}", nct):
        raise ValueError("Use NCT followed by eight digits.")
    response = requests.get(
        "https://clinicaltrials.gov/api/v2/studies/" + nct, timeout=RULES["request_timeout_seconds"]
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    protocol = response.json()["protocolSection"]
    identity = protocol["identificationModule"]
    if identity["nctId"] != nct:
        raise ValueError("Study identity mismatch.")
    status = protocol["statusModule"]
    phases = protocol.get("designModule", {}).get("phases", [])
    return dict(
        source="ClinicalTrials.gov",
        source_id=nct,
        tier="1",
        url="https://clinicaltrials.gov/study/" + nct,
        locator="Registry update " + status["lastUpdatePostDateStruct"]["date"],
        design_phase=" / ".join(p.replace("PHASE", "Phase ").replace("_", " ") for p in phases),
        trial_status=status.get("overallStatus", "").replace("_", " ").title(),
        excerpt=identity.get("briefTitle", "")
        + " • "
        + protocol.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name", "")
        + " • Start "
        + status.get("startDateStruct", {}).get("date", "unknown"),
    )
