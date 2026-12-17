"""Regressions for sensitivity to the interior edge of a single flank."""

from dataclasses import replace

import numpy as np
import pytest

from scarpkit import suggestions as s


def shape():
    return s._Candidate(
        radius=40,
        breaks=(-5, 5),
        left=(-30, -10),
        right=(10, 30),
        direction=-1,
        projections=(120.0, 100.0),
        spreads=(0.1, 0.2),
    )


def assess(a, b):
    # Farther inner edges raise the upper projection and lower the lower one.
    offset = (-b - 10.0) if b < 0 else (a - 10.0)
    height = 120.0 + offset / 2 if b < 0 else 100.0 - offset
    return ((a, b), height, 0.1, 0.0), "ok"


def test_moving_one_inner_edge_at_a_time_preserves_projection_sign():
    p = shape()
    high, low = s._probe_edges(p, assess, np.arange(-40, 41), 0, 1)
    assert [q.shift for q in high] == [1, 2, 3]
    assert [q.inner for q in high] == [0.5, 1.0, 1.5]
    assert [q.inner for q in low] == [1.0, 2.0, 3.0]
    assert all(q.outer == 0.0 for q in high + low)
    assert p == shape()


def test_probe_invariant_under_reversal():
    p = shape()
    mirror = replace(p, direction=1, projections=p.projections[::-1])
    x = np.arange(-40, 41)

    def other(a, b):
        (_bounds, h, spread, slope), reason = assess(-b, -a)
        return ((a, b), h, spread, -slope), reason

    assert s._probe_edges(p, assess, x, 0, 1) == s._probe_edges(mirror, other, x, 0, 1)


def test_missing_support_cannot_reduce_the_reported_change_to_zero():
    def rejected(a, b):
        return None, "tolerance"

    x = np.arange(-30, 31)
    high, low = s._probe_edges(shape(), rejected, x, 0, 1)
    assert len(high) == len(low) == 3
    assert all(q.inner is q.outer is q.translated is None for q in high + low)
    both = s._probe_edges(shape(), assess, x, 0, 1)
    assert all(
        q.inner is not None and q.outer is q.translated is None
        for side in both
        for q in side
    )


def test_native_step_and_order():
    def invert(a, b):
        return ((a, b), 0.0 if b < 0 else 150.0, 0.0, 0.0), "ok"

    high, low = s._probe_edges(shape(), invert, np.arange(-40, 41), 0, 4.0)
    assert len(high) == len(low) == 1
    assert high[0].shift == low[0].shift == 4.0
    assert all(q.inner is q.outer is q.translated is None for q in high + low)


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_clean_slope_no_effect_of_probes(method):
    x = np.arange(-100.0, 101.0)
    z = 1500.0 + 0.02 * x + np.clip(-x, -8.0, 8.0)
    normal = s.suggest_windows(x, z, 0, method=method)
    assert normal.can_apply and not normal.upper_probe and not normal.lower_probe
    p = s._search(x, z, 0.0, [60.0, 50.0, 42.0], 1.0, method, None, adaptive=True)
    assert p.adaptive and not p.can_apply
    valid = [r.inner for r in p.upper_probe + p.lower_probe if r.inner is not None]
    assert valid and max(map(abs, valid)) < 1.0e-9
