"""A hidden DEM sentinel must not enter a swath, its coverage or its CSV."""

import numpy as np
import pytest

from scarpkit.profiles import _interpolate_grid, _reduce_swath, swath_csv_text


@pytest.mark.parametrize("dtype", ["int16", "float64"])
def test_masked_dem_requires_complete_support_and_preserves_zero(dtype):
    band = np.ma.array(
        [[0, 2, -9999], [10, 12, 14]],
        mask=[[0, 0, 1], [0, 0, 0]],
        dtype=dtype,
    )
    rows = np.array([0.5, 0.5, 0.5, 0.5, 1.0, 1.5])
    cols = np.array([0.5, 1.5, 2.0, 2.5, 2.5, 2.5])
    expected = [0, 2, np.nan, np.nan, np.nan, 14]
    np.testing.assert_equal(_interpolate_grid(band, rows, cols), expected)
    assert band.data[0, 2] == -9999 and band.mask[0, 2]


def test_swath_statistics_and_counts_ignore_the_same_samples():
    values = np.ma.array(
        [[0, 5, -9999, 3], [10, -9999, np.inf, -np.inf]],
        mask=[[0, 0, 1, 0], [0, 1, 0, 0]],
    )
    swath = _reduce_swath(values, np.arange(4.0), 1.0, 90.0)
    np.testing.assert_equal(swath.valid_sample_counts, [2, 1, 0, 1])
    np.testing.assert_equal(swath.mean, [5, 5, np.nan, 3])
    np.testing.assert_equal(swath.median, swath.mean)
    np.testing.assert_equal(swath.std, [5, 0, np.nan, 0])
    np.testing.assert_equal(swath.min, [0, 5, np.nan, 3])
    np.testing.assert_equal(swath.max, [10, 5, np.nan, 3])
    assert "-9999" not in swath_csv_text(swath)


def test_csv_does_not_expose_underlying_values_or_invent_a_station():
    swath = _reduce_swath(np.array([[0.0, np.nan]]), np.arange(2.0), 0.0, 90.0)
    swath.mean = np.ma.array([0, -9999], mask=[0, 1])
    assert swath_csv_text(swath).splitlines()[-1] == "1,nan,nan,nan,nan,nan,0,1"
    swath.distance = np.ma.array([0, 1], mask=[0, 1])
    with pytest.raises(ValueError, match="enmascarados"):
        swath_csv_text(swath)


def test_complex_dem_is_rejected_before_discarding_the_imaginary_component():
    with pytest.raises(ValueError, match="reales"):
        _interpolate_grid(np.array([[3 + 2j]]), np.array([0.5]), np.array([0.5]))
