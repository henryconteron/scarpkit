"""Regression tests for experimental screens using synthetic controls."""

import numpy as np
import pytest

from scarpkit import measure_scarp, review_window_scales
from scarpkit.multiscale import _change_scale, _projection


def profile():
    x = np.arange(80.0) * 5
    z = 500.0 - 0.08 * x + np.where(x < 190, 30.0, 0.0)
    return x, z, (50.0, 135.0), (240.0, 325.0), 190.0


def test_bias_and_weak_signal_are_not_approval():
    x, z, u, l, c = profile()
    baseline = review_window_scales(x, z, u, l, c)
    assert baseline.all_checks_available and not baseline.alert
    z[x < 190] += 40
    assert not review_window_scales(x, z, u, l, c).alert
    z = 500.0 - 0.08 * x
    weak = review_window_scales(x, z, u, l, c)
    assert weak.status == "weak" and not weak.evaluable and not weak.alert
    assert not weak.all_checks_available


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_overlap_noise_matches_two_explicit_weight_vectors(method):
    x, z, _, _, c = profile()
    z = z + np.random.default_rng(2026).normal(0.0, 0.25, len(z))
    z[13] += 2.0
    a = _projection(x, z, 10, 28, c, method)
    b = _projection(x, z, 8, 26, c, method)

    def predict(proj):
        valid = (
            (x >= proj.fit.x_min)
            & (x <= proj.fit.x_max)
            & ~np.isin(x, proj.fit.excluded_distances)
        )
        w = np.zeros(len(x))
        design = np.column_stack([np.ones(sum(valid)), x[valid] - c])
        w[valid] = np.linalg.pinv(design)[0]
        assert w @ z == pytest.approx(proj.height)
        return w

    delta = predict(a) - predict(b)
    assert _change_scale(a, b) == pytest.approx(a.mad * np.linalg.norm(delta))
    assert _change_scale(a, a) == 0


def test_outer_trend_rejects_an_isolated_spike_and_respects_gaps():
    x, z, u, l, c = profile()
    z[9] += 25.0
    r = review_window_scales(x, z, u, l, c)
    assert not r.upper.gradient_alert
    z[9] = np.nan
    r = review_window_scales(x, z, u, l, c)
    assert r.upper.exterior_count == 0
    assert r.upper.gradient_reason == "coverage"
    assert r.upper.omissions == ("coverage",) * 3
    assert not r.upper.alert and not r.all_checks_available
    assert r.lower.gradient_supported and r.evaluable


@pytest.mark.parametrize("step", [5.0, 7.5, 10.0])
def test_uniform_lags_and_unit_conversion(step):
    x, z, u, l, c = profile()
    r = review_window_scales(x, z, u, l, c, window_shift=step)
    assert r.upper.gradient_supported == (step != 7.5)
    assert r.upper.gradient_reason == ("spacing" if step == 7.5 else "")
    rev = review_window_scales(
        -x[::-1], z[::-1], (-u[1], -u[0]), (-l[1], -l[0]), -c, window_shift=step
    )
    assert r.upper == rev.upper and r.lower == rev.lower


def test_irregular_samples_keep_shift_review_separate():
    x, z, u, l, c = profile()
    x[15] += 0.1
    r = review_window_scales(x, z, u, l, c)
    assert r.complete and not r.all_checks_available
    assert r.upper.gradient_reason == "spacing" and not r.upper.gradient_alert


def test_coherent_block_change_preserves_fits_and_marks_supported_side():
    x, z, u, l, c = profile()
    # A balanced block spans half the interval. A one-sample shift changes support.
    z[(x >= 95) & (x <= 135)] += 8.0
    before = measure_scarp(x, z, u, l, c)
    r = review_window_scales(x, z, u, l, c)
    assert r.upper.gradient_alert and not r.lower.alert
    assert r.evaluable and r.alert
    assert "retention" in r.upper.omissions
    again = measure_scarp(x, z, u, l, c)
    assert repr(again) == repr(before)
    for factor in (1e-3, 3.28084, 100.0):
        check = review_window_scales(
            x * factor,
            z * factor,
            np.multiply(u, factor),
            np.multiply(l, factor),
            c * factor,
        )
        assert check.alert and check.upper.gradient_alert


def test_no_unsupported_check_is_labeled_as_complete():
    x, z, u, l, c = profile()
    assert review_window_scales(x, z, (0.0, 75.0), (320.0, 395.0), c).evaluable is False
    assert review_window_scales(x, z, (0.0, 25.0), l, c).status == "short"
    z[(x >= 50) & (x <= 70)] += 10.0
    r = review_window_scales(x, z, u, l, c)
    assert r.status == "retention" and not r.alert and not r.evaluable


def test_original_majority_block_does_not_produce_false_certainty():
    x, z, u, l, c = profile()
    z[(x >= 90) & (x <= 135)] += 8.0
    r = review_window_scales(x, z, u, l, c)
    assert r.status == "retention" and not r.alert and not r.evaluable
