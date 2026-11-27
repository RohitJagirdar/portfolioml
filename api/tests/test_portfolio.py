import pytest

from app.portfolio import parse_csv


def test_parses_rows_and_defaults_to_nse():
    rows = parse_csv(b"ticker,shares,avg_cost\nreliance,10,2450\n500325.BO,5,\n")
    assert [(r.ticker, r.symbol, r.shares, r.avg_cost) for r in rows] == [
        ("RELIANCE", "RELIANCE.NS", 10, 2450),
        ("500325.BO", "500325.BO", 5, None),
    ]


def test_handles_excel_bom_and_thousands_separators():
    rows = parse_csv('﻿Ticker,Shares\nTCS,"1,000"\n'.encode())
    assert rows[0].shares == 1000


@pytest.mark.parametrize(
    "csv, message",
    [
        (b"name,qty\nTCS,1\n", "must have columns"),
        (b"ticker,shares\nTCS,ten\n", "not a number"),
        (b"ticker,shares\nTCS,-1\n", "must be positive"),
        (b"ticker,shares\nTCS,1\ntcs,2\n", "more than once"),
        (b"ticker,shares\n", "no holdings"),
    ],
)
def test_rejects_bad_input(csv, message):
    with pytest.raises(ValueError, match=message):
        parse_csv(csv)
