import pickle

import numpy as np
import pytest

from scarpkit import measure_scarp, review_extrapolation


@pytest.fixture
def profile():
    x = np.arange(0., 400., 5.)
    z = np.where(x < 127.5, 120 - .05 * x, 100 - .02 * x)
    return x, z


def test_read_only(profile):
    x, z = profile
    args = (x, z, (0, 75), (375, 395), 127.5)
    kwargs = dict(surface_tolerance=.2, elevation_sigma=.5, correlation_length=5,
                  center_sigma=2, slope_scale=20, fit_scarp_face=True)
    saved = pickle.dumps((args, measure_scarp(*args, **kwargs)))
    result = review_extrapolation(*args)
    assert result.extension.window == (320, 395)
    assert result.extension.fit.available == 16 and result.lower.fit.available == 5
    assert result.contrast == pytest.approx(16.175)
    assert result.delta == pytest.approx(0)
    assert result.extension.split.status == "unrated"
    assert result.lower.split.status == "insufficient_samples"
    assert saved == pickle.dumps((args, measure_scarp(*args, **kwargs)))


@pytest.mark.parametrize("method", ["ols", "robust"])
def test_same_center_and_estimator(profile, method):
    x, z = profile
    z[-3] += 10
    args = (x, z, (0, 75), (375, 395), 127.5)
    r = review_extrapolation(*args, method=method, surface_tolerance=.1)
    expected = measure_scarp(x, z, (0, 75), (320, 395), 127.5, method=method)
    assert r.contrast == pytest.approx(expected.vertical_separation)
    assert r.extension.split.status == ("sensitive" if method == "ols" else "within_tolerance")
    rev = review_extrapolation(395-x[::-1], z[::-1], (320, 395), (0, 20), 267.5, method=method)
    assert rev.contrast == pytest.approx(r.contrast)
    assert rev.extension.window == (0, 75)
    flip = review_extrapolation(x, -z, (375, 395), (0, 75), 127.5, method=method)
    assert flip.side == "upper" and flip.contrast == pytest.approx(r.contrast)


@pytest.mark.parametrize("lower,center,status", [
    ((380, 395), 127.5, "count"), ((350, 395), 127.5, "count"),
    ((375, 395), 370, "distance"), ((375, 395), 270, "space"),
])
def test_missing_is_not_agreement(profile, lower, center, status):
    r = review_extrapolation(*profile, (0, 75), lower, center)
    assert r.status == status
    assert r.delta is r.contrast is r.extension is r.ordered is None


def test_gap_and_sparse_sampling(profile):
    x, z = profile
    z[-2] = np.nan
    assert review_extrapolation(x, z, (0, 75), (370, 395), 127.5).status == "gap"
    assert review_extrapolation(x[:-2], z[:-2], (0, 75), (370, 395), 127.5).status == "count"
    take = (x != 345) & (x != 390)
    assert review_extrapolation(x[take], z[take], (0, 75), (370, 395), 127.5).status == "gap"


def test_reversed_surface_order(profile):
    x, z = profile
    r = review_extrapolation(x, -z, (0, 75), (375, 395), 127.5, surface_tolerance=1)
    assert not r.original_ordered and r.ordered is False
    assert r.contrast == pytest.approx(16.175)
    assert r.delta is None


def test_opposite_sign_hides_delta(profile):
    x, z = profile
    z = np.where(x < 127.5, 1., 0.)
    z[x >= 375] = 2.
    r = review_extrapolation(x, z, (0, 75), (375, 395), 127.5)
    assert r.ordered and not r.original_ordered and r.delta is None
    assert r.contrast == pytest.approx(r.nominal)


def test_centroid_tie_under_translation(profile):
    x, z = profile
    for shift in [0., 1e6]:
        xx = shift + x * .013
        r = review_extrapolation(xx, z, (xx[0], xx[9]), (xx[71], xx[79]), xx[67])
        assert r.status == "distance"
