import numpy as np
import pytest

from scarpkit import measure_scarp, review_window_scales
from scarpkit.multiscale import _confirmed


def fixture():
    x = np.arange(-200.0, 205.0, 5.0)
    return (
        x,
        100.0 + 0.05 * x + np.where(x < 0, 15.0, 0.0),
        (-135.0, -50.0),
        (50.0, 135.0),
    )


def test_parallel_surfaces_and_physical_step():
    x, z, a, b = fixture()
    r = review_window_scales(x, z, a, b, 0.0, window_shift=2.0, pixel_size=8.0)
    assert r.complete and r.evaluable and not r.alert
    assert r.step == 8.0 and r.threshold == pytest.approx(3.0)
    assert r.upper.changes + r.lower.changes == pytest.approx([0.0] * 6, abs=1e-10)
    assert review_window_scales(x, z, a, b, 0.0, window_shift=15.0).step == 15.0
    assert not review_window_scales(x, z, a, b, 0.0, pixel_size=10.0).evaluable


@pytest.mark.parametrize("method", ["robust", "ols"])
def test_signed_changes_at_same_center_in_both_directions(method):
    x, z, a, b = fixture()
    z = z + 0.0004 * x * x
    before = z.copy()
    r = review_window_scales(x, z, a, b, 4.0, method=method)
    assert r.complete
    rev = review_window_scales(
        -x[::-1], z[::-1], (-a[1], -a[0]), (-b[1], -b[0]), -4.0, method=method
    )
    assert rev.upper == r.upper and rev.lower == r.lower

    def signed(u, l):
        m = measure_scarp(x, z, u, l, 4.0, method=method, assess_stability=False)
        return m.upper_fit.elevation_at(4.0) - m.lower_fit.elevation_at(4.0)

    vs = signed(a, b)
    for k, step in enumerate((5, 10, 15)):
        assert r.upper.changes[k] == pytest.approx(signed(np.subtract(a, step), b) - vs)
        assert r.lower.changes[k] == pytest.approx(signed(a, np.add(b, step)) - vs)
    assert np.array_equal(z, before)
    moved = review_window_scales(x, z + 1000.0, a, b, 4.0, method=method)
    assert moved.upper.changes == pytest.approx(r.upper.changes)
    assert moved.lower.changes == pytest.approx(r.lower.changes)
    assert moved.alert == r.alert


def test_support_and_order():
    x, z, a, b = fixture()
    valid = np.ones(len(z), dtype=bool)
    valid[x == 150] = False
    r = review_window_scales(x, z, a, b, 0.0, complete=valid)
    assert r.evaluable and not r.complete and r.lower.changes[2] is None
    valid[x == 0] = False
    assert not review_window_scales(x, z, a, b, 0.0, complete=valid).evaluable
    assert not review_window_scales(x, z, b, a, 0.0).order_ok
    assert not review_window_scales(
        x, z, (-200.0, -120.0), (120.0, 200.0), 0.0
    ).evaluable
    z[x == -100] = np.nan
    assert not review_window_scales(x, z, a, b, 0.0).evaluable


def test_gap_just_inside_shifted_edge():
    x = np.r_[0.0:3.0, 10.0:81.0]
    z = np.where(x < 35.0, 30.0, 20.0)
    r = review_window_scales(x, z, (12.0, 30.0), (45.0, 62.0), 35.0, window_shift=5.0)
    assert r.upper.changes == (None,) * 3 and r.lower.supported
    assert not r.alert and not r.complete
    mirror = review_window_scales(
        -x[::-1], z[::-1], (-30.0, -12.0), (-62.0, -45.0), -35.0, window_shift=5.0
    )
    assert mirror.upper == r.upper


def test_decimal_boundary_follows_nominal_sample_membership():
    x = np.arange(-30, 41) * 0.1
    z = 10.0 + x * x + np.where(x < 0.8, 15.0, 0.0)
    hi = (-1.2, 0.3)
    lo = (1.2, 3.0)
    r = review_window_scales(x, z, hi, lo, 1.0, method="ols")
    mask = (x >= hi[0]) & (x <= hi[1])
    original = np.flatnonzero(mask)

    def fit(idx):
        return np.polyval(np.polyfit(x[idx], z[idx], 1), 1.0)

    for k, y in enumerate(r.upper.changes, 1):
        assert y == pytest.approx(fit(original - k) - fit(original), abs=1e-10)


@pytest.mark.parametrize(
    "changes,full,expected",
    [
        ((1.0, 3.0, 0.0), True, False),
        ((1.2, 2.0, 0.0), True, False),
        ((1.2, -2.1, 0.0), True, False),
        ((1.2, 2.1, None), False, True),
        ((0.0, -1.1, -2.1), False, False),
        ((0.0, -1.1, -2.1), True, True),
        ((None, 2.2, 2.4), False, False),
        ((1.5, None, 3.0), False, False),
    ],
)
def test_consecutive_pairs(changes, full, expected):
    assert _confirmed(changes, 2.0, full) == expected


def test_short_or_invalid():
    x, z, a, b = fixture()
    assert not review_window_scales(x, z, (-50.0, -10.0), b, 0.0).evaluable
    for options in (
        {"method": "other"},
        {"window_shift": 0.0},
        {"pixel_size": np.nan},
        {"complete": np.ones(2)},
        {"stability_tolerance": -1.0},
    ):
        with pytest.raises(ValueError):
            review_window_scales(x, z, a, b, 0.0, **options)
    with pytest.raises(ValueError):
        review_window_scales(x, z, a, b, -100.0)
    with pytest.raises(ValueError):
        review_window_scales(x[::-1], z[::-1], a, b, 0.0)
