"""Arithmetic on fictional data. Check scope, row counts and totals before computing."""

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from config.settings import RAW, RULES, read

D = Decimal


def calculate_market_share(part, total):
    if total <= 0 or part < 0 or part > total:
        raise ValueError("Check the market total and component.")
    return 100 * part / total


def calculate_growth_rate(start, end):
    if start <= 0 or end < 0:
        raise ValueError("Growth needs a positive baseline and nonnegative end.")
    return 100 * (end / start - 1)


def calculate_cagr(start, end, years):
    if years <= 0 or start <= 0 or end < 0:
        raise ValueError("Check interval, starting value and ending value.")
    return 100 * ((D(end) / D(start)) ** (D(1) / years) - 1)


def build_market(rows=None, controls=None, threshold=None):
    rows = read(RAW / "market_sales.csv") if rows is None else rows
    controls = read(RAW / "market_controls.csv") if controls is None else controls
    limit = RULES["period_change_alert_percent"] if threshold is None else threshold
    data, issues, alerts = {}, [], []
    keys = [(r["market"], r["year"]) for r in controls]
    if not keys or len(set(keys)) != len(keys):
        issues.append("Missing or repeated market controls.")
    if set(keys) != {(r["market"], r["year"]) for r in rows}:
        issues.append("Market or year differs from the control file.")
    for ctl in controls:
        market, year = ctl["market"], ctl["year"]
        group = [r for r in rows if (r["market"], r["year"]) == (market, year)]
        try:
            values = {r["brand"].casefold(): D(r["sales"]) for r in group}
            if len(values) != len(group) or len(group) != int(ctl["rows"]):
                raise ValueError("Duplicate brand or incorrect row count")
            if any(v < 0 or not v.is_finite() for v in values.values()):
                raise ValueError("Invalid sales")
            if any(r["unit"] != ctl["unit"] or r["source_id"] != ctl["source_id"] for r in group):
                raise ValueError("Unit or source ID mismatch")
            if sum(values.values()) != D(ctl["total"]):
                raise ValueError("Total differs from control")
            data[(market.casefold(), int(year))] = (values, ctl)
        except (ValueError, InvalidOperation, TypeError) as exc:
            issues.append(f"{market} {year} • {exc}")
    for (market, year), (brands, ctl) in data.items():
        prev, before = data.get((market, year - 1), ({}, {}))
        if before and before["unit"] != ctl["unit"]:
            issues.append(f"{market} {year} • units changed")
        for brand, amount in brands.items():
            if prev.get(brand, 0) > 0:
                change = calculate_growth_rate(prev[brand], amount)
                if abs(change) > D(str(limit)):
                    alerts.append(
                        f"{ctl['market']} {brand.title()} {year} • {change:+.1f}% vs prior year"
                    )
    return data, issues, alerts


def compare_number(c, market):
    """Return status, explanation and the supporting calculation."""
    data, issues, _ = market
    if issues:
        return "Partial", "Sales controls failed. Check Analytics.", {}
    match = re.fullmatch(r"(.+) (\d{4})(?:-(\d{4}))?", c["scope"])
    if not match:
        return "Partial", "Use Market YYYY or Market YYYY-YYYY.", {}
    name, a, b = match.groups()
    brand, field = c["entity"].casefold(), c["field"]
    if bool(b) != (field in ("growth", "cagr")):
        return "Partial", "Period does not fit this metric.", {}
    try:
        first, ctl = data[name.casefold(), int(a)]
        unit = ctl["unit"] if field in ("sales", "total") else "%"
        total = sum(first.values())
        ids = ctl["source_id"]
        if field == "total":
            if brand != "market":
                return "Partial", "Use Market as the entity for total market sales.", {}
            result, formula = total, " + ".join(map(str, first.values()))
        elif field == "sales":
            result, formula = first[brand], "Reported sales"
        elif field == "market_share":
            result = calculate_market_share(first[brand], total)
            formula = f"100 × {first[brand]} / {total}"
        else:
            last, ctl2 = data[name.casefold(), int(b)]
            if ctl2["unit"] != ctl["unit"] or int(b) <= int(a):
                raise ValueError("Inconsistent units or interval")
            ids += " / " + ctl2["source_id"]
            x, y, n = first[brand], last[brand], int(b) - int(a)
            if field == "growth":
                result, formula = calculate_growth_rate(x, y), f"100 × ({y}/{x} - 1)"
            else:
                result, formula = calculate_cagr(x, y, n), f"100 × (({y}/{x})^(1/{n}) - 1)"
    except KeyError:
        return "No source", "No sales for this market, period or brand.", {}
    except (ValueError, InvalidOperation) as err:
        return "Partial", str(err), {}
    ref = dict(
        value=f"{result:.4f}".rstrip("0").rstrip(".") + ("%" if unit == "%" else " " + unit),
        source="Fictional sales • calculation only",
        source_id=ids,
        locator=f"market_sales.csv • {c['scope']} • {formula}",
        tier="Demo",
    )
    numeric = re.fullmatch(r"([+-]?\d{1,15}(?:\.\d{1,4})?)\s*" + re.escape(unit), c["value"], re.I)
    if not numeric:
        return "Partial", f"Supply a number and the unit {unit}.", ref
    given = D(numeric[1])
    expected = result.quantize(D(1).scaleb(given.as_tuple().exponent), rounding=ROUND_HALF_UP)
    if expected == given:
        return "Verified", "Matches the calculation at the reported precision.", ref
    return "Contradicted", "Reported figure differs from the calculation.", ref
