"""The correlated-noise screen must not remove support, picks or ordinary alerts."""

from dataclasses import replace

import numpy as np
import pytest

from scarpkit import measure_scarp, review_window_scales
from scarpkit.multiscale import FlankReview, _projection, _slope_check, _variance_factor


def base_fit(rho):
    x = np.arange(20.0)
    base = _projection(x, x * 0.1, 0, x.size, 30.0, "ols")
    return replace(base, se=1.0, correlation=rho)


@pytest.mark.parametrize("rho,expected", [(0.0, 1.0), (0.5, 3.0), (0.9999, 20.0)])
def test_correlation_capped_by_retained_count(rho, expected):
    assert _variance_factor(base_fit(rho)) == pytest.approx(expected)


@pytest.mark.parametrize("rho, effect, strong, borderline", [
    (0.0, 5.01, True, False),
    (0.5, 5.01, False, True),
    (0.5, 6.50, True, False),
    (0.5, 4.90, False, False),
])
def test_sustained_slope_only(rho, effect, strong, borderline):
    side = FlankReview((0.0, 0.0, 0.0), contrast=(effect, effect))
    result = _slope_check(side, base_fit(rho), -2.0, 10.0, 1.0, True)
    assert result == (strong, True, borderline)
    # A contradictory exterior cannot trigger either level.
    assert _slope_check(side, base_fit(rho), 2.0, 10.0, 1.0, True) == (False, False, False)


def test_repeated_loss_has_separate_evidence():
    side = FlankReview(
        (None, None, 0.0), contrast=(5.2, 5.2),
        omissions=("retention", "retention", ""),
    )
    assert _slope_check(side, base_fit(0.8), -2.0, 10.0, 1.0, False) == (True, True, False)


def block_profile():
    # Deterministic correlated perturbation for a regression test on both axes.
    x = np.arange(0.0, 400.0, 5.0)
    z = 500.0 - 0.05 * x + np.where(x < 200.0, 5.0, 0.0)
    rng = np.random.default_rng(20261213)
    noise = rng.normal(size=(177, 10))[-1]
    z += 0.2 * np.repeat(noise, 8)
    return x, z, (50.0, 155.0), (245.0, 350.0), 200.0


@pytest.mark.parametrize("unit", [0.001, 1.0, 3.28084])
def test_borderline_stays_visible_and_reversible(unit):
    x, z, u, l, c = block_profile()
    x, z, u, l, c = [np.asarray(a) * unit for a in (x, z, u, l, c)]
    original = measure_scarp(x, z, u, l, c)
    r = review_window_scales(x, z, u, l, c)
    flipped = review_window_scales(-x[::-1], z[::-1], -u[::-1], -l[::-1], -c)
    assert r.marginal and not r.alert and r.evaluable and r.all_checks_available
    assert (r.upper, r.lower) == (flipped.upper, flipped.lower)
    assert repr(measure_scarp(x, z, u, l, c)) == repr(original)
    # A true gap must not become a borderline classification.
    z[len(z) // 2] = np.nan
    gap = review_window_scales(x, z, u, l, c)
    assert gap.status == "coverage" and not gap.evaluable and not gap.marginal
