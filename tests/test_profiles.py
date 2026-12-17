import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from scipy.special import erf
from shapely.geometry import LineString

import scarpkit as sk
from scarpkit.profiles import _axis, _sample_swath


def test_axis_keeps_exact_fit_boundaries_after_projected_roundoff():
    sampled = _axis(4000.0 + 2e-10, 10.0)
    assert np.array_equal(sampled, np.arange(-2000.0, 2001.0, 10.0))
    local = _axis(20.0 + 2e-10, 0.2, span_roundoff=4e-9)
    assert np.array_equal(local, np.linspace(-10.0, 10.0, 101))
    assert _axis(20.0001, 0.2, span_roundoff=4e-9).size == 102


@pytest.mark.parametrize("unit,factor", [("ft", 0.3048), ("us-ft", 1200 / 3937)])
def test_curved_trace_preserves_physical_swath_when_crs_units_change(tmp_path, unit, factor):
    profiles = []
    rows, cols = np.indices((40, 40))
    elevations = 0.3 * (10 * cols + 5) + 0.1 * (395 - 10 * rows)
    coords = np.array([(100, 0), (100, 100), (200, 200)]) + [500000, 4000000]
    for suffix, to_m in (("m", 1.0), (unit, factor)):
        crs = f"+proj=utm +zone=12 +datum=WGS84 +units={suffix} +no_defs"
        dem, trace = tmp_path / f"{suffix}.tif", tmp_path / f"{suffix}.gpkg"
        with rasterio.open(
            dem, "w", driver="GTiff", width=40, height=40, count=1,
            dtype="float64", crs=crs,
            transform=from_origin(500000 / to_m, 4000400 / to_m, 10 / to_m, 10 / to_m),
        ) as dst:
            dst.write(elevations, 1)
            dst.set_band_unit(1, "m")
        line = LineString(coords / to_m)
        gpd.GeoDataFrame(geometry=[line], crs=crs).to_file(trace)
        profile = sk.extract_swath(
            dem, trace, length=40 / to_m, width=10 / to_m, step=2 / to_m,
            station=99 / (100 + np.sqrt(20000)),
        )
        profiles.append((profile, to_m))
    original, converted = profiles[0][0], profiles[1][0]
    assert converted.azimuth_deg == pytest.approx(original.azimuth_deg, abs=1e-7)
    assert converted.distance * factor == pytest.approx(original.distance, abs=1e-8)
    assert converted.mean * factor == pytest.approx(original.mean, abs=1e-7)


def test_coverage_counts_partial_and_empty_interpolation_support():
    # A plane with no slope in the profile direction can show an apparent
    # change in elevation if the lower side of the swath loses coverage.
    dem = np.tile(np.arange(10.0)[:, None], (1, 20))
    cols, rows = np.meshgrid(np.arange(2.5, 18.5), np.arange(2.5, 7.5))
    distance = np.arange(16.0)
    dem[:4, 10:17] = np.nan
    dem[:, 17:] = np.nan
    swath = _sample_swath(dem, rows, cols, distance, width=4, azimuth_deg=90)
    assert swath.requested_samples_per_position == 5
    assert swath.valid_sample_counts.tolist() == [5] * 8 + [3] * 7 + [0]
    assert np.allclose(swath.mean[:-1], [4] * 8 + [5] * 7)
    assert np.isnan(swath.mean[-1])
    summary = swath.coverage_summary((12, 15), (0, 4))["regions"]
    assert summary["upper_window"]["empty_positions"] == 1
    assert summary["lower_window"]["incomplete_positions"] == 0
    assert summary["scarp_face"] == {
        "positions": 9,
        "incomplete_positions": 5,
        "empty_positions": 0,
        "minimum_valid_samples": 3,
    }


def test_swath_extraction_and_measurement(tmp_path):
    """Prueba el flujo completo: DEM GeoTIFF + traza GeoJSON -> Swath -> Métricas."""
    size = 200
    x_coords = np.linspace(500000, 500199, size)
    y_coords = np.linspace(9900199, 9900000, size)
    xx, _ = np.meshgrid(x_coords, y_coords)

    true_vs = 3.0
    z_dem = (true_vs / 2.0) * (1.0 - erf((xx - 500100.0) / 3.0))

    dem_file = tmp_path / "synthetic_scarp.tif"
    transform = from_origin(500000, 9900200, 1.0, 1.0)
    with rasterio.open(
        dem_file,
        "w",
        driver="GTiff",
        height=size,
        width=size,
        count=1,
        dtype="float64",
        crs="EPSG:32718",
        transform=transform,
    ) as dst:
        dst.write(z_dem, 1)

    fault_file = tmp_path / "fault.geojson"
    fault_line = LineString([(500100.0, 9900020.0), (500100.0, 9900180.0)])
    gdf = gpd.GeoDataFrame(
        {"name": ["Test Fault"]}, geometry=[fault_line], crs="EPSG:32718"
    )
    gdf.to_file(fault_file, driver="GeoJSON")

    swath = sk.extract_swath(dem_file, fault_file, length=120.0, width=30.0, step=0.5)
    metrics = sk.measure_scarp(
        distance=swath.distance,
        elevation=swath.mean,
        upper_range=(-50, -15),
        lower_range=(15, 50),
    )

    assert np.isclose(metrics.vertical_separation, true_vs, atol=0.05)
    assert swath.mean.shape == swath.distance.shape


def test_plane_at_pixel_centers_and_nondivisible_length(tmp_path):
    transform = from_origin(500000, 1000, 2, 2)
    dem_path = tmp_path / "plane.tif"
    rows, cols = np.indices((20, 20))
    z = 3 * (2 * cols + 1) + (999 - 2 * rows)
    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        width=20,
        height=20,
        count=1,
        dtype="float64",
        crs="EPSG:32612",
        transform=transform,
    ) as dst:
        dst.write(z.astype(float), 1)
    path = tmp_path / "line.shp"  # Deliberately missing .prj.
    gpd.GeoDataFrame(
        geometry=[LineString([(500019, 965), (500019, 995)])], crs="EPSG:32612"
    ).to_file(path)
    path.with_suffix(".prj").unlink()
    with pytest.raises(ValueError, match="fault_crs"):
        sk.extract_swath(dem_path, path)
    profile = sk.extract_swath(
        dem_path, path, length=13, width=4, step=3, fault_crs="EPSG:32612"
    )
    assert np.allclose(profile.mean, 3 * (19 + profile.distance) + 980)
    assert profile.distance[[0, -1]].tolist() == [-6.5, 6.5]
    assert np.max(np.diff(profile.distance)) <= 3
    assert profile.azimuth_deg == pytest.approx(90)


def test_band_scale_offset_units_and_swath_label(tmp_path):
    # The stored raster rises by one raw count per pixel. Each count represents
    # two US survey feet, and the vertical offset is also in US survey feet.
    path = tmp_path / "scaled.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=13,
        height=9,
        count=1,
        dtype="int16",
        crs="EPSG:32612",
        transform=from_origin(100, 209, 1, 1),
    ) as out:
        out.write(np.tile(np.arange(13, dtype="int16"), (9, 1)), 1)
        out.scales, out.offsets = (2.0,), (100.0,)
        out.set_band_unit(1, "US survey foot")
    line = tmp_path / "line.geojson"
    gpd.GeoDataFrame(
        geometry=[LineString([(106.5, 202), (106.5, 207)])], crs="EPSG:32612"
    ).to_file(line)
    swath = sk.extract_swath(path, line, length=16, width=0, step=1)
    assert swath.unit == "m"
    assert np.array_equal(swath.valid_sample_counts, [0, 0] + [1] * 13 + [0, 0])
    assert np.allclose(swath.mean[2:-2], (2 * np.arange(13) + 100) * 1200 / 3937)
    with rasterio.open(path, "r+") as out:
        out.set_band_unit(1, "ft")
    with pytest.raises(ValueError, match="elevation_unit"):
        sk.extract_swath(path, line, length=4)
    swath = sk.extract_swath(path, line, length=4, width=0, step=1, elevation_unit="ft")
    assert np.allclose(swath.mean, (2 * np.arange(4, 9) + 100) * 0.3048)


def test_station_requires_an_unambiguous_trace_and_preserves_single_line_direction():
    from scarpkit.profiles import _extract_single_line

    first = LineString([(3, 3), (1, 3)])
    second = LineString([(8, 8), (10, 8)])
    assert list(
        _extract_single_line(gpd.GeoDataFrame(geometry=[first])).coords
    ) == list(first.coords)
    with pytest.raises(ValueError, match="conectada"):
        _extract_single_line(gpd.GeoDataFrame(geometry=[first, second]))


@pytest.mark.parametrize("step", [0.1, 0.197, 12.474])
def test_utm_pixel_centres_leave_true_interpolation_gaps(step):
    from scarpkit.profiles import _grid_positions, _interpolate_grid

    gt = from_origin(190000, 9890000, step, step)
    east = np.full(3, 190000 + 1.5 * step)
    north = 9890000 - step * np.array([.5, .5001, .4999])
    c, r = _grid_positions(east, north, gt.to_gdal(), (~gt).to_gdal())
    data = np.full((3, 3), np.nan)
    data[0, 1] = 7.
    np.testing.assert_equal(_interpolate_grid(data, r, c), [7., np.nan, np.nan])
