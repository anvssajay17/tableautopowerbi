import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.validator import HeuristicValidator


def test_lod_calculate_without_filter_removal():
    v = HeuristicValidator()
    r = v.validate("CALCULATE(SUM(Sales[Sales]))", "{ FIXED [Region] : SUM([Sales]) }", "COMPLEX")
    assert any(w.rule_version == "v1.0.1" for w in r.warnings)


def test_lod_calculate_with_allexcept_no_warning():
    v = HeuristicValidator()
    r = v.validate("CALCULATE(SUM(Sales[Sales]), ALLEXCEPT(Sales, Sales[Region]))", "{ FIXED [Region] : SUM([Sales]) }", "COMPLEX")
    assert not any(w.rule_version == "v1.0.1" for w in r.warnings)


def test_sumx_triggers_v1_0_2():
    v = HeuristicValidator()
    r = v.validate("SUMX(Sales, Sales[Qty] * Sales[Price])", "SUM([Qty] * [Price])", "SAFE")
    assert any(w.rule_version == "v1.0.2" for w in r.warnings)


def test_unknown_function_triggers_v1_0_4():
    v = HeuristicValidator()
    r = v.validate("FAKEFUNC(Sales[Col])", "FAKEFUNC([Col])", "SAFE")
    assert any(w.rule_version == "v1.0.4" for w in r.warnings)


def test_valid_formula_no_errors():
    v = HeuristicValidator()
    r = v.validate("SUM(Sales[Sales])", "SUM([Sales])", "SAFE")
    assert r.passed
    assert not any(w.severity == "error" for w in r.warnings)
