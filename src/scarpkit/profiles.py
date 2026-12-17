from __future__ import annotations

import io
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from scipy.ndimage import map_coordinates

if TYPE_CHECKING:
    import geopandas as gpd
    from shapely.geometry import LineString

#: Statistical columns always written by :func:`swath_csv_text`.
SWATH_CSV_COLUMNS = ("distance", "elevation", "median", "std", "min", "max")
#: Extra columns written when the swath kept its interpolation coverage.
SWATH_COVERAGE_COLUMNS = ("valid_samples", "requested_samples")


def _real_array(values):
    """Keep masked samples missing when NumPy drops the mask during stacking."""
    if np.iscomplexobj(values):
        raise ValueError("Las muestras del perfil deben ser números reales.")
    if np.ma.isMaskedArray(values):
        return np.ma.asarray(values, dtype=float).filled(np.nan)
    return np.asarray(values)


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
    valid_sample_counts: np.ndarray | None = None
    requested_samples_per_position: int | None = None
    unit: str | None = None

    def coverage_summary(self, upper_range=None, lower_range=None) -> dict | None:
        """Count valid interpolation results over the profile and selected windows."""
        counts, requested = (
            self.valid_sample_counts,
            self.requested_samples_per_position,
        )
        if counts is None or requested is None:
            return None
        regions = {"profile": counts}
        if upper_range is not None and lower_range is not None:
            left, right = sorted(
                (upper_range, lower_range), key=lambda bounds: bounds[0]
            )
            for name, (start, stop) in (
                ("upper_window", upper_range),
                ("lower_window", lower_range),
                ("scarp_face", (left[1], right[0])),
            ):
                regions[name] = counts[
                    (self.distance >= start) & (self.distance <= stop)
                ]
        return {
            "requested_samples_per_position": requested,
            "regions": {
                name: {
                    "positions": int(region.size),
                    "incomplete_positions": int(np.count_nonzero(region < requested)),
                    "empty_positions": int(np.count_nonzero(region == 0)),
                    "minimum_valid_samples": int(region.min()) if region.size else None,
                }
                for name, region in regions.items()
            },
        }

    def to_csv(self, path: str | Path) -> Path:
        """Write the profile samples as CSV and return the written path.

        Distances and elevations share the profile's linear unit. Columns follow
        :data:`SWATH_CSV_COLUMNS`, plus :data:`SWATH_COVERAGE_COLUMNS` when the
        swath kept its interpolation coverage. Values are written with 17
        significant digits and ``\\n`` line endings, so the stored samples can be
        read back without loss.
        """
        destination = Path(path)
        text = swath_csv_text(self)
        with destination.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        return destination


def swath_csv_text(swath: SwathProfile) -> str:
    """Serialise a swath profile exactly as :meth:`SwathProfile.to_csv` writes it."""
    if np.ma.is_masked(swath.distance) or np.ma.is_masked(swath.valid_sample_counts):
        raise ValueError("Las distancias y los recuentos de cobertura no pueden estar enmascarados.")
    columns = [
        swath.distance,
        swath.mean,
        swath.median,
        swath.std,
        swath.min,
        swath.max,
    ]
    names = list(SWATH_CSV_COLUMNS)
    counts, requested = (
        swath.valid_sample_counts,
        swath.requested_samples_per_position,
    )
    if counts is not None and requested is not None:
        columns += [counts, np.full(np.shape(swath.distance), requested)]
        names += list(SWATH_COVERAGE_COLUMNS)
    shapes = {np.shape(column) for column in columns}
    if len(shapes) != 1 or len(next(iter(shapes))) != 1:
        raise ValueError(
            "Las columnas del perfil deben ser arreglos 1D de igual longitud."
        )
    buffer = io.StringIO()
    np.savetxt(
        buffer,
        np.column_stack([_real_array(col) for col in columns]),
        delimiter=",",
        header=",".join(names),
        comments="",
        fmt="%.17g",
    )
    return buffer.getvalue()


def _extract_single_line(gdf: gpd.GeoDataFrame) -> LineString:
    """Extrae o fusiona la geometría lineal principal de un GeoDataFrame."""
    from shapely.geometry import LineString, MultiLineString
    from shapely.ops import linemerge

    if gdf.geometry.isna().any() or gdf.geometry.is_empty.any():
        raise ValueError("La traza contiene una geometría vacía.")
    if not gdf.geom_type.isin(["LineString", "MultiLineString"]).all():
        raise ValueError("La traza debe contener únicamente geometrías lineales.")
    if len(gdf) == 1 and isinstance(gdf.geometry.iloc[0], LineString):
        return gdf.geometry.iloc[0]  # Preserve digitizing direction and station origin.
    geom = (
        gdf.geometry.union_all()
        if hasattr(gdf.geometry, "union_all")
        else gdf.geometry.unary_union
    )
    if isinstance(geom, MultiLineString):
        merged = linemerge(geom)
        if isinstance(merged, MultiLineString):
            raise ValueError(  # noqa: TRY004
                "Selecciona una sola traza conectada y sin ramificaciones."
            )
        return merged
    if isinstance(geom, LineString):
        return geom
    raise ValueError("La capa vectorial debe contener geometrías de tipo LineString.")


def _elevation_factor(tag, requested, horizontal_to_m):
    """Convert scaled band elevations to the projected distance unit."""
    factors = {
        "m": 1.0,
        "meter": 1.0,
        "metre": 1.0,
        "meters": 1.0,
        "metres": 1.0,
        "ft": 0.3048,
        "international foot": 0.3048,
        "international feet": 0.3048,
        "us-ft": 1200 / 3937,
        "ftus": 1200 / 3937,
        "us survey foot": 1200 / 3937,
        "us survey feet": 1200 / 3937,
    }
    if requested == "crs":
        return 1.0
    unit = (requested if requested is not None else tag or "").strip().lower()
    if not unit and requested is None:
        warnings.warn(
            "DEM elevation unit is missing. Assuming the horizontal CRS unit. "
            "Set elevation_unit from survey metadata.",
            UserWarning,
            stacklevel=3,
        )
        return 1.0
    if unit not in factors or (requested is None and unit == "ft"):
        raise ValueError(
            "Confirma elevation_unit: 'm', 'ft' (internacional), "
            "'us-ft' o 'crs' según la documentación del DEM."
        )
    return factors[unit] / horizontal_to_m


def _profile_frame(line: LineString, chainage: float, horizontal_to_m: float = 1.0):
    """Local tangent using a half-span of min(5 m, 5% of line length)."""
    if not np.isfinite(line.length) or line.length <= 0:
        raise ValueError("La traza debe tener longitud positiva y finita.")
    center = line.interpolate(chainage)
    delta = min(5.0 / horizontal_to_m, line.length * 0.05)
    p1 = line.interpolate(max(0.0, chainage - delta))
    p2 = line.interpolate(min(line.length, chainage + delta))
    tangent = np.array([p2.x - p1.x, p2.y - p1.y])
    norm = np.linalg.norm(tangent)
    if norm == 0:
        raise ValueError("No se pudo determinar la orientación de la traza.")
    tangent /= norm
    return np.array([center.x, center.y]), tangent, np.array([tangent[1], -tangent[0]])


def _axis(span: float, step: float, span_roundoff: float = 0.0) -> np.ndarray:
    if span == 0:
        return np.array([0.0])
    ratio = span / step
    nearest = round(ratio)
    # Constructing endpoints in projected coordinates can perturb an exact step count.
    tolerance = max(1e-10 * step, span_roundoff)
    if nearest and np.isclose(span, nearest * step, rtol=1e-12, atol=tolerance):
        span = nearest * step
        return np.linspace(-span / 2, span / 2, nearest + 1)
    return np.linspace(-span / 2, span / 2, int(np.ceil(ratio)) + 1)


def _grid_positions(east, north, transform, inverse):
    """Map to fractional pixels, snapping only roundoff at cell centres.

    Both affine transforms use GDAL order. Large projected origins can put
    an exact centre just outside the DEM or give a NoData neighbour weight.
    """
    dx, dy = east - transform[0], north - transform[3]
    sx = max(1., abs(transform[0]), np.max(np.abs(east)))
    sy = max(1., abs(transform[3]), np.max(np.abs(north)))

    def coordinate(a, b):
        raw = a * dx + b * dy
        tol = min(1e-6, 8 * np.finfo(float).eps * (abs(a) * sx + abs(b) * sy))
        centre = np.rint(raw - 0.5) + 0.5
        return np.where(abs(raw - centre) <= tol, centre, raw)

    return coordinate(inverse[1], inverse[2]), coordinate(inverse[4], inverse[5])


def _interpolate_grid(dem_data, rows, cols):
    """Interpolate at pixel-corner coordinates, requiring valid bilinear support."""
    dem_data = _real_array(dem_data)
    valid = np.isfinite(dem_data)
    indices = [rows - 0.5, cols - 0.5]
    sampled = map_coordinates(
        np.where(valid, dem_data, 0.0), indices, order=1, mode="constant", cval=np.nan
    )
    if not valid.all():
        support = map_coordinates(
            valid.astype(float), indices, order=1, mode="constant", cval=0
        )
        sampled[support < 1 - 1e-12] = np.nan
    return sampled


def _sample_swath(dem_data, rows, cols, distance, width, azimuth_deg) -> SwathProfile:
    sampled = _interpolate_grid(dem_data, rows, cols)
    return _reduce_swath(sampled, distance, width, azimuth_deg)


def _reduce_swath(sampled, distance, width, azimuth_deg) -> SwathProfile:
    sampled = _real_array(sampled)
    if np.isinf(sampled).any():
        sampled = np.where(np.isfinite(sampled), sampled, np.nan)
    counts = np.count_nonzero(np.isfinite(sampled), axis=0)
    if not counts.any():
        raise ValueError("La franja no tiene muestras válidas dentro del DEM.")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return SwathProfile(
            distance=distance,
            mean=np.nanmean(sampled, axis=0),
            median=np.nanmedian(sampled, axis=0),
            std=np.nanstd(sampled, axis=0),
            min=np.nanmin(sampled, axis=0),
            max=np.nanmax(sampled, axis=0),
            width=float(width),
            azimuth_deg=azimuth_deg,
            valid_sample_counts=counts,
            requested_samples_per_position=sampled.shape[0],
        )


def extract_swath(
    dem_path: str | Path,
    fault_path: str | Path,
    length: float = 200.0,
    width: float = 40.0,
    step: float = 0.5,
    station: float = 0.5,
    fault_crs: str | None = None,
    *,
    elevation_unit: str | None = None,
) -> SwathProfile:
    """Perfil perpendicular, en unidades del CRS. step es la separación máxima.

    fault_crs identifica las coordenadas de una traza sin CRS. La interpolación
    bilineal necesita soporte válido en el DEM. Las columnas sin él devuelven NaN.
    elevation_unit declara la unidad de la banda después de aplicar escala y
    offset. Se convierte a la unidad horizontal. Sin etiqueta se asume la unidad
    del CRS y se avisa. Usa 'crs' para confirmar esa unidad explícitamente.
    La orientación local usa puntos a ambos lados de la estación, a una distancia
    de min(5 m, 5% de la longitud de la traza), recortada en sus extremos.
    """
    try:
        import geopandas as gpd
        import rasterio
        from rasterio.windows import Window
    except ModuleNotFoundError as exc:
        raise ImportError(
            "Para leer un DEM instala scarpkit con el extra [gis]."
        ) from exc

    if not (0.0 <= station <= 1.0):
        raise ValueError("station debe estar entre 0.0 y 1.0.")
    if (
        not np.all(np.isfinite([length, width, step]))
        or length <= 0
        or width < 0
        or step <= 0
    ):
        raise ValueError("length y step deben ser positivos y width no negativo.")

    fault_gdf = gpd.read_file(fault_path)
    if fault_gdf.empty:
        raise ValueError("El archivo vectorial de la falla está vacío.")

    with rasterio.open(dem_path) as src:
        if src.crs is None or not src.crs.is_projected:
            raise ValueError("El DEM necesita un CRS proyectado con unidades lineales.")
        unit_name, horizontal_to_m = src.crs.linear_units_factor
        factor = _elevation_factor(src.units[0], elevation_unit, horizontal_to_m)

        if fault_gdf.crs is None:
            if fault_crs is None:
                raise ValueError("La traza carece de CRS. Indica fault_crs.")
            fault_gdf = fault_gdf.set_crs(fault_crs)
        if fault_gdf.crs != src.crs:
            fault_gdf = fault_gdf.to_crs(src.crs)

        line = _extract_single_line(fault_gdf)
        center, (tx, ty), (nx, ny) = _profile_frame(
            line, station * line.length, horizontal_to_m
        )

        azimuth_deg = float((np.degrees(np.arctan2(nx, ny))) % 360.0)

        dist_along = _axis(length, step)
        offsets_across = _axis(width, step)
        xx, yy = np.meshgrid(dist_along, offsets_across)

        eastings = center[0] + xx * nx + yy * tx
        northings = center[1] + xx * ny + yy * ty

        cols, rows = _grid_positions(
            eastings, northings, src.transform.to_gdal(), (~src.transform).to_gdal()
        )
        col0 = max(0, int(np.floor(cols.min() - 0.5)))
        row0 = max(0, int(np.floor(rows.min() - 0.5)))
        col1 = min(src.width, int(np.floor(cols.max() - 0.5)) + 2)
        row1 = min(src.height, int(np.floor(rows.max() - 0.5)) + 2)
        if col1 <= col0 or row1 <= row0:
            raise ValueError("La franja no tiene muestras válidas dentro del DEM.")
        window = Window(col0, row0, col1 - col0, row1 - row0)
        data = _real_array(src.read(1, window=window, masked=True))
        data = (data * src.scales[0] + src.offsets[0]) * factor
        profile = _sample_swath(
            data, rows - row0, cols - col0, dist_along, width, azimuth_deg
        )
        profile.unit = "m" if unit_name in ("metre", "meter") else unit_name
        return profile


def _affine_xy(transform, x, y):
    """Apply a Rasterio affine to arrays across supported Affine versions."""
    return (
        transform.a * x + transform.b * y + transform.c,
        transform.d * x + transform.e * y + transform.f,
    )
