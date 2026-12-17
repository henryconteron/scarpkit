"""Paired edge diagnostics share the measurement engine and never edit picks."""
from dataclasses import replace

import numpy as np
import pytest

import scarpkit as sk
from scarpkit.window_stability import _changes


def profile(center=None, reverse=False, method="robust", **kw):
    x = np.arange(-200., 201., 5.)
    z = 580. - .04*x + np.clip((10.-x)/20., 0., 1.)*6. + .1*np.sin(x/7.)
    a, b = (-145., -45.), (45., 140.)
    if reverse:
        x, z, a, b = -x[::-1], z[::-1], (45., 145.), (-140., -45.)
        if center is not None:
            center = -center
    p = dict(upper_range=a, lower_range=b, scarp_center=center, method=method, **kw)
    return x, z, sk.measure_scarp(x, z, **p), p


def finish(steps):
    for i in range(16):
        assert next(steps) is None, i
    with pytest.raises(StopIteration) as st:
        next(steps)
    return st.value.value


@pytest.mark.parametrize("method", ["ols", "robust"])
@pytest.mark.parametrize("center", [None, 5.])
@pytest.mark.parametrize("reverse", [True, False])
def test_pair_matches_direct_comparisons(method, center, reverse):
    x, z, m, p = profile(center, reverse, method, slope_scale=15., fit_scarp_face=True,
                         window_shift=5., surface_tolerance=.5, elevation_sigma=.4,
                         correlation_length=10., center_sigma=1. if center is not None else None)
    trial = list(sk.edge_sensitivity(x, z, m, p))[2].comparison
    x.setflags(write=False)
    z.setflags(write=False)
    before = repr((m, p, trial))
    report = finish(sk.stability_steps(x, z, m, p, trial))
    assert not report.face_changed and not report.peak_lost
    assert report.changes[0].added == 1 and not report.changes[0].removed
    for col, origin, options in ((report.original, m, p),
                                 (report.alternative, trial.expanded, trial.parameters)):
        assert col.count == 8
        direct = list(sk.edge_sensitivity(x, z, origin, options))
        for move, ref in zip(col.moves, direct):
            actual = sk.measure_scarp(x, z, **ref.comparison.parameters)
            assert move.delta == actual.vertical_separation - origin.vertical_separation
            assert move.percent == pytest.approx(100 * move.delta / origin.vertical_separation)
        assert col.maximum == max(abs(r.comparison.delta) for r in direct)
        assert col.percent == pytest.approx(100 * col.maximum / origin.vertical_separation)
    assert repr((m, p, trial)) == before


def test_mask_uses_positions_and_does_not_count_a_removed_point_as_reinstated():
    x, z, m, p = profile()
    t = list(sk.edge_sensitivity(x, z, m, p))[3].comparison
    old = replace(m, upper_fit=replace(m.upper_fit, excluded_distances=(-145., -80.)))
    new = replace(t.expanded, upper_fit=replace(t.expanded.upper_fit, excluded_distances=(-45.,)))
    change, = _changes(x, z, old, p, new, t.parameters)
    assert (change.side, change.added, change.removed) == ("A", 0, 1)
    assert change.excluded == (-45.,)
    assert change.reinstated == (-80.,)


def test_incomplete_grid_does_not_report_partial_maximum():
    x, z, m, p = profile()
    p["upper_range"] = (x[0], -45.)
    m = sk.measure_scarp(x, z, **p)
    t = list(sk.edge_sensitivity(x, z, m, p))[3].comparison
    r = finish(sk.stability_steps(x, z, m, p, t))
    assert r.original.count == 7 and r.alternative.count == 8
    assert r.original.maximum is None and r.original.percent is None
    assert r.original.moves[2].reason and r.original.moves[2].delta is None


def test_gap_and_center_on_first_position_require_review():
    x, z, m, p = profile(-45.)
    t = sk.compare_windows(x, z, m, p, upper=(0., 5.))
    complete = np.ones(x.size, bool)
    complete[x == -150] = False
    r = finish(sk.stability_steps(x, z, m, p, t, complete=complete))
    for col in (r.original, r.alternative):
        assert "center at face boundary" in col.warnings and "coverage" in col.warnings
    with pytest.raises(ValueError):
        next(sk.stability_steps(x, z, m, p, t, complete=complete[:-1]))


def test_mismatched_center_options_or_reversed_surface_order():
    x, z, m, p = profile()
    t = sk.compare_windows(x, z, m, p, upper=(0., 5.))
    for fake in (replace(t, ordered=False), replace(t, expanded=replace(t.expanded, scarp_center=100.)),
                 replace(t, parameters=dict(t.parameters, method="ols"))):
        with pytest.raises(ValueError):
            next(sk.stability_steps(x, z, m, p, fake))


def test_interrupt_and_restart_are_independent():
    x, z, m, p = profile()
    t = list(sk.edge_sensitivity(x, z, m, p))[0].comparison
    steps = sk.stability_steps(x, z, m, p, t)
    next(steps)
    steps.close()
    r = finish(sk.stability_steps(x, z, m, p, t))
    assert r.face_changed and r.original.count == r.alternative.count == 8


def test_second_column_missing_test_and_mismatched_original():
    x, z, m, p = profile()
    p["upper_range"] = (x[1], -45.)
    m = sk.measure_scarp(x, z, **p)
    trial = list(sk.edge_sensitivity(x, z, m, p))[2].comparison
    r = finish(sk.stability_steps(x, z, m, p, trial))
    assert r.original.count == 8 and r.alternative.count == 7
    assert r.alternative.maximum is None and r.alternative.percent is None
    with pytest.raises(ValueError, match="changed"):
        next(sk.stability_steps(x, z, m, dict(p, scarp_center=m.scarp_center+1.), trial))


def test_no_data_in_a_surface_is_flagged_even_without_coverage_metadata():
    x, z, m, p = profile()
    z[x == -90.] = np.nan
    m = sk.measure_scarp(x, z, **p)
    trial = list(sk.edge_sensitivity(x, z, m, p))[2].comparison
    r = finish(sk.stability_steps(x, z, m, p, trial))
    assert "coverage" in r.original.warnings and "unknown_coverage" in r.alternative.warnings


def test_near_zero_reference_has_no_percentage(monkeypatch):
    from scarpkit import window_stability as mod
    x, z, m, p = profile()
    trial = list(sk.edge_sensitivity(x, z, m, p))[2].comparison
    real = list(sk.edge_sensitivity(x, z, m, p))
    monkeypatch.setattr(mod, "edge_sensitivity", lambda *a, **kw: iter(real))
    near = replace(m, vertical_separation=1.e-15)
    r = finish(sk.stability_steps(x, z, near, p, trial))
    assert r.original.percent is None
    assert all(move.percent is None for move in r.original.moves)
    assert r.alternative.percent is not None
