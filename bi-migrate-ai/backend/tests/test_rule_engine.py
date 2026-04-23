import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.rule_engine import translate_safe, translate_check


def test_sum():
    r = translate_safe("SUM([Sales])", "Sales Sum", "Sales", [])
    assert r is not None
    assert r.dax_formula == "SUM(Sales[Sales])"


def test_avg():
    r = translate_safe("AVG([Profit])", "Avg Profit", "Sales", [])
    assert r is not None
    assert r.dax_formula == "AVERAGE(Sales[Profit])"


def test_division():
    r = translate_safe("[Sales] / [Quantity]", "Sales per Unit", "Sales", [])
    assert r is not None
    assert "DIVIDE" in r.dax_formula
    assert "Sales[Sales]" in r.dax_formula
    assert "Sales[Quantity]" in r.dax_formula


def test_countd():
    r = translate_check("COUNTD([Customer ID])", "Unique Customers", "Sales", [])
    assert r is not None
    assert r.dax_formula == "DISTINCTCOUNT(Sales[Customer ID])"


def test_zn():
    r = translate_check("ZN([Profit])", "Safe Profit", "Sales", [])
    assert r is not None
    assert "ISBLANK" in r.dax_formula


def test_complex_lod_returns_none():
    r = translate_safe("{ FIXED [Region] : SUM([Sales]) }", "LOD", "Sales", [])
    assert r is None


def test_datediff():
    r = translate_check("DATEDIFF('day', [Order Date], [Ship Date])", "Days to Ship", "Sales", [])
    assert r is not None
    assert "DATEDIFF" in r.dax_formula
    assert "DAY" in r.dax_formula


def test_contains():
    r = translate_safe('CONTAINS([Region], "East")', "Is East", "Sales", [])
    assert r is not None
    assert "CONTAINSSTRING" in r.dax_formula
