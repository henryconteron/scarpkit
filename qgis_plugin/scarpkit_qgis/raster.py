"""Read a window of a local DEM and pass its samples to the shared interpolator."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import QgsCoordinateReferenceSystem

from .engine import _axis, _grid_positions, _interpolate_grid, _reduce_swath

ELEVATION_UNITS = {
    "metres": 1.0,
    "international feet": 0.3048,
    "US survey feet": 1200 / 3937,
}


@dataclass(frozen=True)
class Transect:
    start: tuple[float, float]
    end: tuple[float, float]
    width_m: float
    step_m: float

    @property
    def direction(self):
        vector = np.subtract(self.end, self.start)
        return vector / np.linalg.norm(vector)

    def footprint(self, xy_to_m):
        across = self.direction[::-1] * np.array([-1.0, 1.0])
        offset = across * (self.width_m / (2 * xy_to_m))
        return np.array(
            [
                self.start - offset,
                self.end - offset,
                self.end + offset,
                self.start + offset,
            ]
        )


def raster_info(layer, band_number=None):
    if layer is None or layer.providerType() != "gdal":
        raise ValueError("Select a local GDAL raster layer.")
    source = Path(layer.source())
    if not source.is_file():
        raise ValueError(
            "Select a local DEM file. Remote and virtual layers require a local copy."
        )
    dataset = gdal.Open(str(source), gdal.GA_ReadOnly)
    if dataset is None:
        raise ValueError("The DEM could not be opened.")
    if band_number is not None:
        if not 1 <= band_number <= dataset.RasterCount:
            raise ValueError("Select an existing elevation band.")
        # GDAL reads the file directly, bypassing NoData edits on the QGIS
        # provider. Never silently use a different mask from the selected band.
        provider = layer.dataProvider()
        if provider.userNoDataValues(band_number) or (
            provider.sourceHasNoDataValue(band_number)
            and not provider.useSourceNoDataValue(band_number)
        ):
            raise ValueError(
                "The selected band overrides the DEM NoData settings. "
                "Save a raster with the intended NoData mask and reload it."
            )
    srs = dataset.GetSpatialRef()
    if srs is None or not srs.IsProjected():
        raise ValueError(
            "The DEM needs a projected coordinate system. Reproject it in QGIS first."
        )
    crs = QgsCoordinateReferenceSystem()
    if not crs.createFromWkt(dataset.GetProjection()) or crs != layer.crs():
        raise ValueError(
            "The layer CRS differs from the CRS stored in the DEM. Reproject or correct the file."
        )
    xy_to_m = srs.GetLinearUnits()
    if not np.isfinite(xy_to_m) or xy_to_m <= 0:
        raise ValueError("The DEM has no usable horizontal unit.")
    return dataset, xy_to_m, crs


def elevation_unit_for_band(layer, band):
    if layer is None:
        return None
    try:
        dataset, _, _ = raster_info(layer)
        if not 1 <= band <= dataset.RasterCount:
            return None
        unit = dataset.GetRasterBand(band).GetUnitType().strip().lower()
    except (ValueError, RuntimeError):
        return None
    if unit in ("m", "meter", "meters", "metre", "metres"):
        return "metres"
    if unit in ("us survey foot", "us survey feet", "us-ft", "ftus"):
        return "US survey feet"
    # A plain ft tag does not distinguish between the two foot definitions.
    return None


def sample_raster(layer, transect, elevation_unit, band_number=1):
    dataset, xy_to_m, crs = raster_info(layer, band_number)
    start, end = np.asarray(transect.start), np.asarray(transect.end)
    width, step = transect.width_m, transect.step_m
    length = float(np.linalg.norm(end - start) * xy_to_m)
    if (
        not np.all(np.isfinite([length, width, step]))
        or length <= 0
        or width < 0
        or step <= 0
    ):
        raise ValueError(
            "Use two distinct endpoints, a nonnegative width and a positive step."
        )
    distance, east, north = straight_grid(transect, xy_to_m)
    row, col, transform = _pixel_coordinates(dataset, band_number, east, north)
    window = _support_window(dataset, row, col)
    band = dataset.GetRasterBand(band_number)
    scale, offset = _band_scale_offset(band)
    if window[2] * window[3] <= 6_000_000:
        data = _read_masked_band(band, window)
        evidence = {
            "raster_window_col_row_width_height": list(window),
            "masked_raw_window_sha256": _window_digest(data),
        }
        data = (data * scale + offset) * ELEVATION_UNITS[elevation_unit]
        sampled = _interpolate_grid(data, row - window[1], col - window[0])
    else:
        windows = []
        sampled = _sample_tiles(dataset, band, row, col, elevation_unit, windows)
        evidence = {"masked_raw_windows": windows}
    direction = transect.direction
    azimuth = float(np.degrees(np.arctan2(*direction)) % 360)
    swath = _reduce_swath(sampled, distance, width, azimuth)
    swath.unit = "m"
    metadata = {
        "dem_file": Path(layer.source()).name,
        "crs": crs.authid() or "custom",
        "crs_wkt": crs.toWkt(),
        "start": list(transect.start),
        "end": list(transect.end),
        "width_m": width,
        "requested_step_m": step,
        "length_m": length,
        "azimuth_grid_deg": azimuth,
        "elevation_band": band_number,
        "vertical_input_unit": elevation_unit,
        "horizontal_unit_to_m": xy_to_m,
        "aggregation": "mean",
        "interpolation": "bilinear at cell centers, valid support required",
        "gdal_geotransform": list(transform),
        "gdal_version": gdal.VersionInfo("RELEASE_NAME"),
        "pixel_size": [float(np.hypot(transform[1], transform[4])),
                       float(np.hypot(transform[2], transform[5]))],
        "band_scale": scale,
        "band_offset": offset,
        **evidence,
    }
    metadata["pixel_size_m"] = [size * xy_to_m for size in metadata["pixel_size"]]
    return swath, metadata, crs


def straight_grid(transect, xy_to_m):
    start, end = np.asarray(transect.start), np.asarray(transect.end)
    length = np.linalg.norm(end - start) * xy_to_m
    width, step = transect.width_m, transect.step_m
    check_sample_count(length, width, step)
    direction = transect.direction
    across = direction[::-1] * np.array([-1.0, 1.0])
    # The Euclidean distance between two large projected coordinates can differ
    # from the requested transect length through cancellation in the subtraction.
    coordinate_roundoff_m = 4 * np.spacing(np.max(np.abs([start, end]))) * xy_to_m
    distance = _axis(length, step, span_roundoff=coordinate_roundoff_m)
    offsets = _axis(width, step)
    center = start + (end - start) / 2
    east, north = (
        center[:, None, None]
        + direction[:, None, None] * distance[None, None, :] / xy_to_m
        + across[:, None, None] * offsets[None, :, None] / xy_to_m
    )
    return distance, east, north


def check_sample_count(length, width, step):
    if (np.ceil(length / step) + 1) * (np.ceil(width / step) + 1) > 1_000_000:
        raise ValueError(
            "This swath exceeds one million requested samples. Increase the step or reduce its size."
        )


def _pixel_coordinates(dataset, band_number, east, north):
    if not 1 <= band_number <= dataset.RasterCount:
        raise ValueError("Select an existing elevation band.")
    transform = dataset.GetGeoTransform(can_return_null=True)
    inverse = gdal.InvGeoTransform(transform) if transform else None
    if inverse is None:
        raise ValueError("The DEM needs an invertible affine geotransform.")
    col, row = _grid_positions(east, north, transform, inverse)
    return row, col, transform


def _support_window(dataset, row, col):
    # Include the neighboring pixel centers needed by bilinear interpolation.
    x0 = max(0, int(np.floor(col.min() - 0.5)))
    y0 = max(0, int(np.floor(row.min() - 0.5)))
    x1 = min(dataset.RasterXSize, int(np.floor(col.max() - 0.5)) + 2)
    y1 = min(dataset.RasterYSize, int(np.floor(row.max() - 0.5)) + 2)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("The transect falls outside the DEM.")
    return x0, y0, x1 - x0, y1 - y0


def _window_digest(data):
    return hashlib.sha256(data.astype("<f8", copy=False).tobytes()).hexdigest()


def _read_masked_band(band, raster_window):
    raw = band.ReadAsArray(*raster_window)
    if raw is None or np.iscomplexobj(raw):
        raise ValueError("Could not read a real-valued elevation band in the transect.")
    data = raw.astype(float)
    if not band.GetMaskFlags() & gdal.GMF_ALL_VALID:
        mask = band.GetMaskBand().ReadAsArray(*raster_window)
        if mask is None:
            raise ValueError("Could not read the DEM validity mask.")
        data[mask == 0] = np.nan
    data[~np.isfinite(data)] = np.nan
    return data


def _band_scale_offset(band):
    scale, offset = band.GetScale(), band.GetOffset()
    return (1.0 if scale is None else scale), (0.0 if offset is None else offset)


def sample_profile_grid(dataset, band_number, east, north, elevation_unit):
    """Read bounded windows around samples, even for long diagonal profiles."""
    rows, cols, _ = _pixel_coordinates(dataset, band_number, east, north)
    return _sample_tiles(dataset, dataset.GetRasterBand(band_number), rows, cols, elevation_unit)


def _sample_tiles(dataset, band, rows, cols, elevation_unit, windows=None):
    shape = rows.shape
    rows, cols = rows.ravel(), cols.ravel()
    sampled = np.full(rows.size, np.nan)
    valid = np.flatnonzero(
        (rows >= 0.5) & (rows <= dataset.RasterYSize - 0.5)
        & (cols >= 0.5) & (cols <= dataset.RasterXSize - 0.5)
    )
    if not valid.size:
        raise ValueError("El perfil queda fuera de los centros de celda del DEM.")
    tile_size = 512
    tile_columns = (dataset.RasterXSize + tile_size - 1) // tile_size
    x = (cols[valid] - 0.5).astype(np.int64)
    y = (rows[valid] - 0.5).astype(np.int64)
    tile = (y // tile_size) * tile_columns + x // tile_size
    order = np.argsort(tile)
    scale, offset = _band_scale_offset(band)
    for group in np.split(order, np.flatnonzero(np.diff(tile[order])) + 1):
        # Overlap by one cell for interpolation across a tile boundary.
        x0, y0 = int(x[group].min()), int(y[group].min())
        x1 = min(int(x[group].max()) + 2, dataset.RasterXSize)
        y1 = min(int(y[group].max()) + 2, dataset.RasterYSize)
        window = (x0, y0, x1 - x0, y1 - y0)
        data = _read_masked_band(band, window)
        if windows is not None:
            windows.append({"col_row_width_height": list(window), "sha256": _window_digest(data)})
        data = (data * scale + offset) * ELEVATION_UNITS[elevation_unit]
        indices = valid[group]
        sampled[indices] = _interpolate_grid(data, rows[indices] - y0, cols[indices] - x0)
    return sampled.reshape(shape)
