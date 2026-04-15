from __future__ import annotations

import pytest

from app.services.portfolio_parser import parse_portfolio_csv


def test_valid_minimal():
    csv = b"ticker,shares\nAAPL,10\nMSFT,5\n"
    result = parse_portfolio_csv(csv)
    assert len(result) == 2
    assert result[0]["ticker"] == "AAPL"
    assert result[0]["shares"] == 10.0
    assert result[0]["avg_cost"] is None


def test_valid_full():
    csv = b"ticker,shares,avg_cost,isin,exchange_mic\nAAPL,10,155.5,US0378331005,XNAS\n"
    result = parse_portfolio_csv(csv)
    assert result[0]["avg_cost"] == 155.5
    assert result[0]["isin"] == "US0378331005"
    assert result[0]["exchange_mic"] == "XNAS"


def test_cost_basis_alias():
    csv = b"ticker,shares,cost_basis\nAAPL,10,150\n"
    result = parse_portfolio_csv(csv)
    assert result[0]["avg_cost"] == 150.0


def test_missing_required_column():
    csv = b"symbol,qty\nAAPL,10\n"
    with pytest.raises(ValueError, match="missing required column"):
        parse_portfolio_csv(csv)


def test_empty_file():
    with pytest.raises(ValueError, match="empty"):
        parse_portfolio_csv(b"")


def test_non_numeric_shares():
    csv = b"ticker,shares\nAAPL,ten\n"
    with pytest.raises(ValueError, match="not a valid number"):
        parse_portfolio_csv(csv)


def test_zero_shares():
    csv = b"ticker,shares\nAAPL,0\n"
    with pytest.raises(ValueError, match="positive"):
        parse_portfolio_csv(csv)


def test_too_many_rows(monkeypatch):
    # Patch the settings object that portfolio_parser actually references
    import app.services.portfolio_parser as pp_module
    monkeypatch.setattr(pp_module.settings, "MAX_PORTFOLIO_ROWS", 2)
    rows = "\n".join(f"T{i},{i}" for i in range(1, 5))
    csv = f"ticker,shares\n{rows}\n".encode()
    with pytest.raises(ValueError, match="exceeds the maximum"):
        parse_portfolio_csv(csv)


def test_ticker_uppercased():
    csv = b"ticker,shares\naapl,10\n"
    result = parse_portfolio_csv(csv)
    assert result[0]["ticker"] == "AAPL"
