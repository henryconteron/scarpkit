import numpy as np
import pytest

import scarpkit as sk


def scarp():
    x = np.linspace(-40, 40, 201)
    return x, 2200 + 0.03 * x + np.clip(-x, -4, 4)


@pytest.mark.parametrize("method", ["robust", "ols"])
def test_suggest_windows_reversible_at_given_center(method):
    x, z = scarp()
    before = z.copy()
    p = sk.suggest_windows(x, z, 0.5, method=method)
    assert p.status == "ok" and p.center == 0.5
    assert p.upper[1] < -4 and p.lower[0] > 4
    assert p.upper[1] < p.breaks[0] < p.center < p.breaks[1] < p.lower[0]
    m = sk.measure_scarp(x, z, p.upper, p.lower, p.center, method=method)
    assert m.vertical_separation == pytest.approx(8.0)
    q = sk.suggest_windows(-x[::-1], z[::-1], -0.5, method=method)
    assert q.status == "ok"
    for a, b in ((p.upper, q.upper), (p.lower, q.lower)):
        assert a == pytest.approx(-np.array(b[::-1]))
    np.testing.assert_array_equal(before, z)


@pytest.mark.parametrize(
    "shape",
    [
        lambda x: 0.14 * x,
        lambda x: np.zeros_like(x),
        lambda x: x * x,
        lambda x: np.maximum(x, 0),
        lambda x: np.clip(np.abs(x) - 6, 0, 3),
        lambda x: -np.sign(x),
        lambda x: np.where(x >= 0, 1.0, 0.0),
        lambda x: np.clip(-x - 7, -2, 2) + np.clip(-x + 7, -2, 2),
        lambda x: np.exp(x / 35),
    ],
)
def test_no_pair_on_unresolved_or_ambiguous_shapes(shape):
    x, _ = scarp()
    q = sk.suggest_windows(x, shape(x), 0.0)
    assert q.status != "ok" and q.upper is q.lower is None


def test_no_bridge_across_missing_data_or_swath_coverage():
    x, z = scarp()
    keep = abs(x) > 0.6
    assert sk.suggest_windows(x, z, 0, complete=keep).status == "gap"
    assert sk.suggest_windows(x[keep], z[keep], 0).status == "gap"
    z[~keep] = np.nan
    assert sk.suggest_windows(x, z, 0).status == "gap"
    assert sk.suggest_windows(x, z, 0.5).status == "gap"


def test_support_is_limited_by_native_resolution():
    x, z = scarp()
    assert sk.suggest_windows(x, z, 0, pixel_size=5).status == "short"
    assert sk.suggest_windows(x, z, 39).status == "short"
    assert sk.suggest_windows(x, z, 40).status == "center"
    assert sk.suggest_windows(x[:12], z[:12], 0).status == "short"


def test_noise_and_surface_tolerance():
    x, z = scarp()
    z += np.random.default_rng(11).normal(0, 0.04, len(x))
    q = sk.suggest_windows(x, z, 0)
    assert q.status == "ok"
    assert sk.suggest_windows(x, z, 0, surface_tolerance=1.0e-6).status == "tolerance"


def test_validate_inputs():
    x, z = scarp()
    for kw in [
        {"pixel_size": 0},
        {"surface_tolerance": -1},
        {"method": "auto"},
        {"complete": [True]},
    ]:
        with pytest.raises(ValueError):
            sk.suggest_windows(x, z, 0, **kw)
    with pytest.raises(ValueError):
        sk.suggest_windows(x[::-1], z, 0)
    with pytest.raises(ValueError):
        sk.suggest_windows(x, z, np.nan)


def test_long_profile_preserves_margin_and_repeats_at_a_second_scale():
    x = np.linspace(-1000, 1000, 2001)
    z = 1200 + np.clip(-x, -60, 60)
    q = sk.suggest_windows(x, z, 0)
    assert q.status == "ok"
    assert q.support >= 1 and q.upper[1] < -60 and q.lower[0] > 60
    assert q.upper_spread == pytest.approx(0) and q.lower_spread == pytest.approx(0)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_noisy_plane_is_not_a_scarp(seed):
    x, _ = scarp()
    z = 0.5 * x + np.random.default_rng(seed).normal(0, 0.025, len(x))
    assert sk.suggest_windows(x, z, 0).status != "ok"


def test_channel_across_center():
    x, z = scarp()
    z -= 14 * np.exp(-((x / 2) ** 2))
    assert sk.suggest_windows(x, z, 0).status != "ok"
