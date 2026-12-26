from decimal import Decimal
import pytest
from config.settings import RAW, read
from src.math_validator import (
    calculate_cagr,
    calculate_market_share,
    calculate_growth_rate,
    build_market,
)
from src.validation_engine import run


def test_arithmetic():
    assert calculate_market_share(25, 100) == 25
    assert calculate_growth_rate(20, 25) == 25
    assert abs(calculate_cagr(16, 25, 2) - 25) < Decimal("0.0001")


def test_invalid_bases():
    with pytest.raises(ValueError):
        calculate_market_share(1, 0)
    with pytest.raises(ValueError):
        calculate_cagr(10, 20, 0)


def test_controls():
    rows = read(RAW / "market_sales.csv")
    assert build_market(rows[:-1])[1]
    rows[0]["unit"] = "USD"
    assert build_market(rows)[1]
    assert build_market(threshold=24)[2]
    assert not build_market(threshold=25)[2]


def test_bad_units_and_negative_period():
    sample = read(RAW / "sample_claims.csv")
    out = run([dict(sample[8], value="25"), dict(sample[9], scope="Demo US 2025-2024")])
    assert all(r["status"] == "Partial" for r in out)


def test_precision():
    c = read(RAW / "sample_claims.csv")[8]
    assert run([dict(c, scope="Demo US 2024", value="22.22%")])[0]["status"] == "Verified"
