from hypothesis import given, settings, strategies as st

from autonomo_tax.calc import irpf
from autonomo_tax.calc.common import apply_scale
from autonomo_tax.calc.irpf import irpf_annual, tax_part
from autonomo_tax.calc.m130 import modelo_130

GEN = [{"up_to": 10000, "rate": 0.10}, {"up_to": 20000, "rate": 0.20}, {"up_to": None, "rate": 0.30}]
SAV = [{"up_to": 5000, "rate": 0.10}, {"up_to": None, "rate": 0.20}]
money = st.floats(min_value=0, max_value=500_000, allow_nan=False, allow_infinity=False)


@given(a=money, b=money)
def test_scale_non_decreasing(a, b):
    lo, hi = sorted((a, b))
    assert apply_scale(lo, GEN) <= apply_scale(hi, GEN) + 1e-9


@given(delta=st.floats(min_value=0, max_value=0.01))
def test_scale_continuous_at_bracket_edges(delta):
    for edge in (10000, 20000):
        assert abs(apply_scale(edge + delta, GEN) - apply_scale(edge, GEN)) <= 0.01
        assert abs(apply_scale(edge - delta, GEN) - apply_scale(edge, GEN)) <= 0.01


@given(g=money, s=money, m=st.floats(min_value=0, max_value=30_000))
def test_tax_part_never_negative(g, s, m):
    assert tax_part(g, s, m, GEN, SAV)["total"] >= 0


@given(g=money, s=money, m=st.floats(min_value=0, max_value=30_000), d=st.floats(min_value=0, max_value=5000))
def test_tax_part_non_decreasing_in_general_base(g, s, m, d):
    assert tax_part(g + d, s, m, GEN, SAV)["total"] >= tax_part(g, s, m, GEN, SAV)["total"] - 0.011


@given(g=money, s=money, m=st.floats(min_value=0, max_value=30_000))
def test_tax_part_continuous_in_one_cent_steps(g, s, m):
    a, b = tax_part(g, s, m, GEN, SAV)["total"], tax_part(g + 0.01, s, m, GEN, SAV)["total"]
    assert abs(b - a) <= 0.021


@settings(max_examples=60, deadline=None)
@given(a=st.floats(min_value=0, max_value=300_000), b=st.floats(min_value=0, max_value=300_000),
       exp=st.floats(min_value=0, max_value=100_000), married=st.booleans())
def test_annual_tax_non_decreasing_in_income_and_never_negative(a, b, exp, married):
    lo, hi = sorted((round(a, 2), round(b, 2)))
    prof = {"family": {"married": married, "spouse_income": 0 if married else None}}

    def integra(x):
        r = irpf_annual(2025, prof, x, [{"amount": exp}], region="vc")["result"]
        assert r["individual"]["cuota_integra"] >= 0
        return r["individual"]["cuota_integra"]

    assert integra(lo) <= integra(hi) + 1e-9


@settings(max_examples=60, deadline=None)
@given(x=st.floats(min_value=0, max_value=200_000))
def test_annual_tax_continuous_one_cent(x):
    x = round(x, 2)
    f = lambda v: irpf_annual(2025, {}, v, [], region="vc")["result"]["individual"]["cuota_integra"]
    assert abs(f(x + 0.01) - f(x)) <= 0.03


@settings(max_examples=100, deadline=None)
@given(q=st.integers(1, 4), inc=st.floats(-1e6, 1e6), exp=st.floats(-1e6, 1e6), prior=st.floats(0, 1e6),
       wh=st.floats(0, 1e6), pyn=st.one_of(st.none(), st.floats(0, 50000)))
def test_130_never_negative(q, inc, exp, prior, wh, pyn):
    r = modelo_130(2025, q, inc, exp, prior, wh, prior_year_net=pyn)["result"]
    assert r["payment"] >= 0 and r["carry_forward"] >= 0
