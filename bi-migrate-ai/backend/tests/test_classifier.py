import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.classifier import classify


def test_sum_is_safe():
    r = classify("SUM([Sales])", "Sales Sum", [])
    assert r.bucket == "SAFE"


def test_count_is_check():
    r = classify("COUNT([Order ID])", "Order Count", [])
    assert r.bucket == "CHECK"


def test_lod_is_complex():
    r = classify("{ FIXED [Region] : SUM([Sales]) }", "Region Sales", [])
    assert r.bucket == "COMPLEX"


def test_running_sum_is_complex():
    r = classify("RUNNING_SUM(SUM([Sales]))", "Running Sales", [])
    assert r.bucket == "COMPLEX"


def test_manual_flag():
    r = classify("SUM([Sales])", "Sales Sum", ["MANUAL_cycle"])
    assert r.bucket == "MANUAL"


def test_nested_elseif_is_complex():
    r = classify("IF [A] > 1 THEN 'a' ELSEIF [A] > 2 THEN 'b' ELSE 'c' END", "Complex IF", [])
    assert r.bucket == "COMPLEX"


def test_zn_is_check():
    r = classify("ZN([Profit])", "Safe Profit", [])
    assert r.bucket == "CHECK"
