"""Route only supported fields, leaving interpretation to a reviewer."""

PRODUCT = ("named_descriptor", "mechanism", "indication", "initial_us_date", "approval_year")
TRIAL = ("design_phase", "trial_status")
MATH = ("market_share", "sales", "total", "growth", "cagr")
FIELDS = PRODUCT + TRIAL + MATH + ("interpretation", "other")


def route(field):
    if field in PRODUCT:
        return "FDA"
    if field in TRIAL:
        return "Registry"
    if field in MATH:
        return "Sales"
    return "Manual"
