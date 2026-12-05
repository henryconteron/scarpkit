"""Read a window of a local DEM and pass its samples to the shared interpolator."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.core import QgsCoordinateReferenceSystem

from .engine import _axis, _sample_swath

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


def raster_info(layer):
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


def sample_raster(layer, transect, elevation_unit, band_number=1):
    dataset, xy_to_m, crs = raster_info(layer)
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
    if not 1 <= band_number <= dataset.RasterCount:
        raise ValueError("Select an existing elevation band.")
    if (np.ceil(length / step) + 1) * (np.ceil(width / step) + 1) > 1_000_000:
        raise ValueError(
            "This swath exceeds one million requested samples. Increase the step or reduce its size."
        )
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

    transform = dataset.GetGeoTransform(can_return_null=True)
    inverse = gdal.InvGeoTransform(transform) if transform else None
    if inverse is None:
        raise ValueError("The DEM needs an invertible affine geotransform.")
    col = inverse[0] + inverse[1] * east + inverse[2] * north
    row = inverse[3] + inverse[4] * east + inverse[5] * north
    # Include the neighboring pixel centers needed by bilinear interpolation.
    x0 = max(0, int(np.floor(col.min() - 0.5)))
    y0 = max(0, int(np.floor(row.min() - 0.5)))
    x1 = min(dataset.RasterXSize, int(np.floor(col.max() - 0.5)) + 2)
    y1 = min(dataset.RasterYSize, int(np.floor(row.max() - 0.5)) + 2)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("The transect falls outside the DEM.")
    if (x1 - x0) * (y1 - y0) > 6_000_000:
        raise ValueError(
            "The raster window is too large. Use a shorter transect or a coarser DEM."
        )
    band = dataset.GetRasterBand(band_number)
    raster_window = (x0, y0, x1 - x0, y1 - y0)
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
    digest = hashlib.sha256(data.astype("<f8", copy=False).tobytes()).hexdigest()
    scale, offset = band.GetScale(), band.GetOffset()
    scale = 1.0 if scale is None else scale
    offset = 0.0 if offset is None else offset
    data = (data * scale + offset) * ELEVATION_UNITS[elevation_unit]
    azimuth = float(np.degrees(np.arctan2(*direction)) % 360)
    swath = _sample_swath(data, row - y0, col - x0, distance, width, azimuth)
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
        "gdal_geotransform": list(transform),
        "raster_window_col_row_width_height": list(raster_window),
        "masked_raw_window_sha256": digest,
        "gdal_version": gdal.VersionInfo("RELEASE_NAME"),
        "pixel_size": [
            float(np.hypot(transform[1], transform[4])),
            float(np.hypot(transform[2], transform[5])),
        ],
        "band_scale": scale,
        "band_offset": offset,
        "aggregation": "mean",
        "interpolation": "bilinear at cell centers, valid support required",
    }
    metadata["pixel_size_m"] = [size * xy_to_m for size in metadata["pixel_size"]]
    return swath, metadata, crs
