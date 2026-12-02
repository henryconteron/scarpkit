import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy.special import erf
from shapely.geometry import LineString
import scarpkit as sk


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
    gdf = gpd.GeoDataFrame({"name": ["Test Fault"]}, geometry=[fault_line], crs="EPSG:32718")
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