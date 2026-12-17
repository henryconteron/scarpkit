"""Regression cases for profile masks and inclusive, shifted fitting windows."""
import json

import matplotlib.pyplot as plt
import numpy as np
import pytest

import scarpkit as sk


def profile(reverse):
    x = np.arange(-40, 41)
    z = np.ma.array(np.clip(4 - x, 0, 8), mask=False)
    if reverse:
        z = z[::-1]
    a, b = (-32., -12.), (12., 32.)
    return x, z, dict(upper_range=b if reverse else a, lower_range=a if reverse else b,
                      method="ols", scarp_center=0.)


@pytest.mark.parametrize("reverse", [False, True])
def test_masked_integer_dem_never_exposes_sentinel(reverse):
    x, z, p = profile(reverse)
    i = 60 if reverse else 20
    z[i] = -9999
    z.mask[i] = True
    record, metrics = sk.measurement_record_and_metrics(x, z, unit="m", source="test", **p)
    assert metrics.upper_fit.available == 20
    assert metrics.vertical_separation == pytest.approx(8.)
    assert record["profile"]["elevation"][i] is None
    assert "-9999" not in json.dumps(record, allow_nan=False)
    assert sk.measure_scarp(**record["profile"], **record["parameters"]) == metrics
    assert sk.review_extrapolation(x, z, **p).nominal == pytest.approx(8.)
    assert sk.review_window_scales(x, z, p["upper_range"], p["lower_range"], 0.).status == "coverage"
    fig, ax = sk.plot_measurement(x, z, metrics, p["upper_range"], p["lower_range"])
    try:
        assert np.isnan(ax.lines[0].get_ydata()[i])
    finally:
        plt.close(fig)
    assert z.data[i] == -9999 and z.mask[i]


@pytest.mark.parametrize("reverse", [False, True])
def test_masked_face_and_axis_are_not_usable_samples(reverse):
    x, z, p = profile(reverse)
    axis = np.ma.masked_where(x == -23, x)
    with pytest.raises(ValueError, match="distance"):
        sk.measure_scarp(axis, z, **p)
    z[40] = -9999
    z.mask[40] = True
    with pytest.raises(ValueError, match="huecos"):
        sk.measure_scarp(x, z, **p)
    with pytest.raises(ValueError, match="maximum"):
        sk.peak_review(x, z, p, p)
    assert sk.suggest_windows(x, z, 0.).status == "gap"


@pytest.mark.parametrize("reverse", [False, True])
def test_masks_reach_comparisons_and_coverage_checks(reverse):
    x, z, p = profile(reverse)
    z.mask[73 if reverse else 7] = True
    original = sk.measure_scarp(x, z, **p)
    with pytest.raises(ValueError, match="missing"):
        sk.compare_windows(x, z, original, p, upper=(0., 1.))
    probes = list(sk.edge_sensitivity(x, z, original, p))
    assert probes[2].comparison is None and "missing" in probes[2].reason
    trial = sk.compare_windows(x, z, original, p, lower=(0., 1.))
    coverage = np.ma.masked_where(x == 0, np.ones(x.shape, dtype=bool))
    assert sk.suggest_windows(x, z, 0., complete=coverage).status == "gap"
    audit = sk.stability_steps(x, z, original, p, trial, complete=coverage)
    for _ in range(16):
        next(audit)
    with pytest.raises(StopIteration) as done:
        next(audit)
    assert "coverage" in done.value.value.original.warnings


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("origin", [0., 500000.])
@pytest.mark.parametrize("step", [None, 0.1])
def test_decimal_window_shifts_match_all_nine_index_refits(reverse, origin, step):
    indices = np.arange(21.)
    x = origin + indices * 0.1
    z = np.clip(1 - (indices - 10.) / 2, 0, 2)
    z[4] += 0.5
    if reverse:
        z = z[::-1]
    c = x[10]

    def fit(a, b, review=False):
        upper = x[[1 + a, 7 + a]]
        lower = x[[13 + b, 19 + b]]
        if reverse:
            upper, lower = lower, upper
        return sk.measure_scarp(x, z, upper, lower, c, method="ols",
                                assess_stability=review, window_shift=step)

    initial = fit(0, 0, True)
    reference = [fit(i, j).vertical_separation for i in range(-1, 2) for j in range(-1, 2)]
    assert initial.scarp_center == c
    assert initial.vertical_separation == reference[4]
    assert initial.stability.valid_combinations == 9
    assert initial.stability.minimum == min(reference)
    assert initial.stability.maximum == max(reference)


def test_user_limits_and_intentional_subsample_offset_are_preserved():
    x = np.arange(21.) * 0.1
    z = np.clip(1 - (np.arange(21.) - 10.) / 2, 0, 2)
    z[4] += 0.5
    upper = np.array([np.nextafter(x[1], np.inf), x[7]])
    lower = x[[13, 19]]
    before = upper.copy()
    c = np.nextafter(x[10], np.inf)
    shift = 0.1 - 1.e-10
    result = sk.measure_scarp(x, z, upper, lower, c, method="ols", window_shift=shift)
    expected = [sk.measure_scarp(x, z, upper + i * shift, lower + j * shift,
                                 c, method="ols", assess_stability=False).vertical_separation
                for i in (-1, 0, 1) for j in (-1, 0, 1)]
    np.testing.assert_array_equal(upper, before)
    assert result.scarp_center == c and result.upper_fit.available == 6
    assert result.stability.valid_combinations == 9
    assert result.stability.minimum == min(expected)
    assert result.stability.maximum == max(expected)
