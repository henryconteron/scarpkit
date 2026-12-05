"""Compare local PyOSP DEM cells with scarpkit on the same cross-profile footprint."""

from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.ticker import MaxNLocator, StrMethodFormatter
from rasterio.plot import plotting_extent
from rasterio.transform import rowcol, xy

import scarpkit as sk
from scarpkit.profiles import _extract_single_line, _profile_frame

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dist/pyosp"
DOCS_DIR = ROOT / "docs"


@dataclass(frozen=True)
class Case:
    name: str
    title: str
    unit: str
    crs: str
    length: float
    width: float
    step: float
    upper: tuple
    lower: tuple


LICKING = Case(
    "licking",
    "Licking River terraces",
    "ft",
    "EPSG:3089",
    4000,
    500,
    50,
    (-1650, -1150),
    (-850, -350),
)
TETON = Case(
    "teton",
    "Teton range front",
    "m",
    "EPSG:26912",
    4000,
    400,
    10,
    (-1050, -700),
    (500, 1800),
)


def native_cell_means(src, dem, center, tangent, normal, width, distance):
    """Group original pixel centers in cross-distance bins within the exact rectangle."""
    rows, cols = np.nonzero(np.isfinite(dem))
    east, north = xy(src.transform, rows, cols)
    dx, dy = np.asarray(east) - center[0], np.asarray(north) - center[1]
    across = dx * normal[0] + dy * normal[1]
    along = dx * tangent[0] + dy * tangent[1]
    inside = np.abs(along) <= width / 2
    edges = np.r_[distance[0], (distance[:-1] + distance[1:]) / 2, distance[-1]]
    count = np.histogram(across[inside], bins=edges)[0]
    totals = np.histogram(
        across[inside], bins=edges, weights=dem[rows[inside], cols[inside]]
    )[0]
    return np.divide(
        totals, count, out=np.full(distance.size, np.nan), where=count > 0
    ), count


def longitudinal_context(src, dem, line, station, offsets, spacing):
    """Native-cell cross sections centered along the full baseline, retaining gaps."""
    indices = np.arange(
        np.ceil(-station / spacing), np.floor((line.length - station) / spacing) + 1
    )
    chainages = station + indices * spacing
    summary = np.full((chainages.size, 5), np.nan)
    for i, chainage in enumerate(chainages):
        center, _, normal = _profile_frame(line, chainage, src.crs.linear_units_factor[1])
        points = center + offsets[:, None] * normal
        rows, cols = rowcol(src.transform, points[:, 0], points[:, 1])
        rows, cols = np.asarray(rows), np.asarray(cols)
        if np.any((rows < 0) | (rows >= src.height) | (cols < 0) | (cols >= src.width)):
            continue
        z = dem[rows, cols]
        if np.isfinite(z).all():
            summary[i, :4] = np.percentile(z, [0, 25, 75, 100])
            summary[i, 4] = np.mean(z)
    valid = np.flatnonzero(np.isfinite(summary[:, 4]))
    if valid.size < 2:
        raise ValueError(
            "Insufficient complete longitudinal sections in this DEM clip."
        )
    covered = slice(valid[0], valid[-1] + 1)
    return chainages[covered], summary[covered].T


def draw_case(case, axes):
    directory = DATA_DIR / (case.name + "_pyosp")
    path = directory / (case.name + "_dem_sample.tif")
    baseline = directory / "baseline.shp"
    if not path.is_file():
        raise FileNotFoundError("Prepare the examples first with python examples/prepare_pyosp.py")
    swath = sk.extract_swath(
        path,
        baseline,
        case.length,
        case.width,
        case.step,
        station=0.5,
        fault_crs=case.crs,
        elevation_unit="crs",
    )
    metrics = sk.measure_scarp(swath.distance, swath.mean, case.upper, case.lower)
    ax_map, ax_along, ax_cross = axes
    with rasterio.open(path) as src:
        if src.crs != rasterio.crs.CRS.from_string(case.crs):
            raise ValueError(f"Unexpected DEM CRS for {case.name}")
        traces = gpd.read_file(baseline)
        if traces.crs is None:
            traces = traces.set_crs(case.crs)
        line = _extract_single_line(traces.to_crs(src.crs))
        station = 0.5 * line.length
        center, tangent, normal = _profile_frame(line, station, src.crs.linear_units_factor[1])
        dem = (
            src.read(1, masked=True).astype(float).filled(np.nan) * src.scales[0]
            + src.offsets[0]
        )
        native, count = native_cell_means(
            src, dem, center, tangent, normal, case.width, swath.distance
        )
        chain, (low, q1, q3, high, mean) = longitudinal_context(
            src, dem, line, station, swath.distance, spacing=200
        )
        extent = plotting_extent(src)
    ax_map.imshow(dem, extent=extent, cmap="terrain", interpolation="nearest")
    ax_map.plot(*line.xy, color="#9e1947", lw=1.8, label="PyOSP baseline")
    corners = np.array(
        [
            center + a * case.length / 2 * normal + b * case.width / 2 * tangent
            for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
        ]
    )
    ax_map.plot(*corners.T, color="#112f46", lw=2, label="scarpkit swath")
    ax_map.scatter(*center, s=22, color="#112f46")
    ax_map.set(
        xlim=extent[:2],
        ylim=extent[2:],
        title=case.title,
        xlabel=f"Easting ({case.unit})",
        ylabel=f"Northing ({case.unit})",
    )
    for axis in (ax_map.xaxis, ax_map.yaxis):
        axis.set_major_locator(MaxNLocator(3))
        axis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax_map.legend(loc="lower left", fontsize=8)

    ax_along.fill_between(chain, low, high, color="#dadeda", label="Minimum–maximum")
    ax_along.fill_between(chain, q1, q3, color="#94c7bc", label="25th–75th percentile")
    ax_along.plot(chain, mean, color="#1d645b", lw=2, label="Cross-section mean")
    ax_along.axvline(station, ls="--", color="#9e1947", label="Selected station")
    ax_along.set(
        title="Local DEM along the baseline",
        xlabel=f"Distance from baseline start ({case.unit})",
        ylabel=f"Elevation ({case.unit})",
    )
    ax_along.xaxis.set_major_locator(MaxNLocator(5))
    ax_along.legend(loc="best", fontsize=8)
    ax_along.grid(alpha=0.2)

    _, single = sk.plot_scarp(
        swath,
        metrics,
        case.upper,
        case.lower,
        title=case.title,
        unit=case.unit,
        save_path=DOCS_DIR / f"benchmark_{case.name}.png",
        dpi=180,
    )
    plt.close(single.figure)
    sk.plot_scarp(swath, metrics, case.upper, case.lower, unit=case.unit, ax=ax_cross)
    paired = np.isfinite(native) & np.isfinite(swath.mean)
    if paired.sum() < 3:
        raise ValueError("Insufficient paired cross-profile bins.")
    residual = swath.mean[paired] - native[paired]
    rmse = np.sqrt(np.mean(residual**2))
    ax_cross.plot(
        swath.distance,
        native,
        ".",
        color="#301934",
        ms=2.8,
        label="Native DEM bin means",
    )
    ax_cross.legend(loc="upper right", fontsize=7.5)
    ax_cross.set_title(f"Same swath  ·  RMSE {rmse:.2f} {case.unit}")
    np.savetxt(
        DOCS_DIR / f"benchmark_{case.name}.csv",
        np.column_stack((swath.distance, native, swath.mean, count)),
        delimiter=",",
        fmt=("%.6f", "%.6f", "%.6f", "%d"),
        comments="",
        header=f"distance_{case.unit},native_mean_{case.unit},scarpkit_mean_{case.unit},native_cells",
    )

    # Use the same projection point so a change in face detection cannot move the comparison.
    native_metrics = sk.measure_scarp(
        swath.distance,
        native,
        case.upper,
        case.lower,
        scarp_center=metrics.scarp_center,
    )
    stability = metrics.stability
    print(
        f"{case.title}: station={station:.1f} {case.unit}, x0={metrics.scarp_center:g}, "
        f"Vs={metrics.vertical_separation:.2f} +/- {metrics.uncertainty:.2f} {case.unit} (1 SE), "
        f"H={metrics.scarp_height:.2f} {case.unit}, slope={metrics.max_slope_deg:.1f} deg; "
        f"{paired.sum()}/{len(paired)} paired bins, RMSE={rmse:.2f} {case.unit}; "
        f"native-cell Vs at same x0={native_metrics.vertical_separation:.2f} {case.unit}; "
        f"window shifts: Vs={stability.minimum:.2f} to {stability.maximum:.2f} {case.unit}; "
        f"{', '.join(stability.reasons) or 'no review flags'}"
    )


def run_single_case(case):
    fig, axes = plt.subplots(1, 3, figsize=(16, 4), layout="constrained")
    try:
        draw_case(case, axes)
    finally:
        plt.close(fig)


def run_licking_benchmark():
    run_single_case(LICKING)


def run_teton_benchmark():
    run_single_case(TETON)


def main():
    fig, axes = plt.subplots(
        2, 3, figsize=(16, 10), width_ratios=(1, 1.22, 1.48), layout="constrained"
    )
    for case, row in zip((LICKING, TETON), axes):
        draw_case(case, row)
    fig.savefig(DOCS_DIR / "benchmark_comparison.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    main()
