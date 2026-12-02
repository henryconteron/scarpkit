from dataclasses import dataclass
from pathlib import Path
import geopandas as gpd
import numpy as np
import rasterio
from scipy.ndimage import map_coordinates
from shapely.geometry import LineString, MultiLineString
from shapely.ops import linemerge


@dataclass
class SwathProfile:
    """Perfil topográfico de franja (swath) perpendicular a una traza de falla."""

    distance: np.ndarray
    mean: np.ndarray
    median: np.ndarray
    std: np.ndarray
    min: np.ndarray
    max: np.ndarray
    width: float
    azimuth_deg: float


def _extract_single_line(gdf: gpd.GeoDataFrame) -> LineString:
    """Extrae o fusiona la geometría lineal principal de un GeoDataFrame."""
    geom = gdf.geometry.union_all()
    if isinstance(geom, MultiLineString):
        merged = linemerge(geom)
        if isinstance(merged, MultiLineString):
            return max(merged.geoms, key=lambda g: g.length)
        return merged
    if isinstance(geom, LineString):
        return geom
    raise ValueError("La capa vectorial debe contener geometrías de tipo LineString.")


def extract_swath(
    dem_path: str | Path,
    fault_path: str | Path,
    length: float = 200.0,
    width: float = 40.0,
    step: float = 0.5,
    station: float = 0.5,
) -> SwathProfile:
    """Extrae un swath profile perpendicular a una traza de falla sobre un DEM."""
    if not (0.0 <= station <= 1.0):
        raise ValueError("station debe estar entre 0.0 y 1.0.")

    fault_gdf = gpd.read_file(fault_path)
    if fault_gdf.empty:
        raise ValueError("El archivo vectorial de la falla está vacío.")

    with rasterio.open(dem_path) as src:
        if src.crs is not None and src.crs.is_geographic:
            raise ValueError(
                "El DEM está en coordenadas geográficas (grados). "
                "Reproyéctalo a un sistema métrico (ej. UTM) antes de extraer perfiles."
            )

        if src.crs is not None and fault_gdf.crs is not None and fault_gdf.crs != src.crs:
            fault_gdf = fault_gdf.to_crs(src.crs)

        line = _extract_single_line(fault_gdf)
        total_len = line.length
        center_dist = station * total_len
        center_pt = line.interpolate(center_dist)

        delta = min(5.0, total_len * 0.05) if total_len > 0 else 1.0
        p1 = line.interpolate(max(0.0, center_dist - delta))
        p2 = line.interpolate(min(total_len, center_dist + delta))

        dx = p2.x - p1.x
        dy = p2.y - p1.y
        norm_t = np.hypot(dx, dy)
        if norm_t == 0:
            raise ValueError("No se pudo determinar la orientación de la traza de falla.")

        tx, ty = dx / norm_t, dy / norm_t
        nx, ny = ty, -tx

        azimuth_deg = float((np.degrees(np.arctan2(nx, ny))) % 360.0)

        dist_along = np.arange(-length / 2.0, (length / 2.0) + step, step)
        offsets_across = np.arange(-width / 2.0, (width / 2.0) + step, step)
        xx, yy = np.meshgrid(dist_along, offsets_across)

        eastings = center_pt.x + xx * nx + yy * tx
        northings = center_pt.y + xx * ny + yy * ty

        dem_data = src.read(1).astype(float)
        if src.nodata is not None:
            dem_data[dem_data == src.nodata] = np.nan

        cols, rows = ~src.transform @ (eastings.ravel(), northings.ravel())
        sampled_z = map_coordinates(
            dem_data,
            [rows, cols],
            order=1,
            mode="constant",
            cval=np.nan,
        ).reshape(xx.shape)

    return SwathProfile(
        distance=dist_along,
        mean=np.nanmean(sampled_z, axis=0),
        median=np.nanmedian(sampled_z, axis=0),
        std=np.nanstd(sampled_z, axis=0),
        min=np.nanmin(sampled_z, axis=0),
        max=np.nanmax(sampled_z, axis=0),
        width=float(width),
        azimuth_deg=azimuth_deg,
    )