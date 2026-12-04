"""Reconstruct Asal F7 profile paths and compare reserved scarp elevations."""

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pymupdf
import rasterio
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

from scarpkit import measure_scarp
from scarpkit.profiles import _affine_xy

DATA = Path(__file__).resolve().parents[2] / "dist/validation/auto_throw"
ANCHORS = {
    5: (192, 121, 32),
    10: (225, 143, 32),
    15: (258, 162, 32),
    20: (292, 188, 35),
    25: (324, 210, 35),
    40: (425, 280, 35),
    80: (675, 470, 35),
    130: (954, 775, 61),
}
LEFT, RIGHT = (100, 400), (1320, 1620)


def curve(document, ident):
    page_idx, panel = divmod(ident - 1, 5)
    page = document[page_idx]
    paths = [
        path
        for path in page.get_drawings()
        if len(path["items"]) in (169, 170) and path["color"] == (0.0, 0.0, 0.0)
    ]
    if len(paths) != 5:
        raise ValueError("The five vector curves could not be identified")
    path = sorted(paths, key=lambda draw: draw["rect"].y0)[panel]
    items = path["items"]
    xy = np.array([items[0][1]] + [item[-1] for item in items])
    x = np.arange(len(xy)) * 10.0
    if not np.allclose(np.diff(xy[:, 0]), 2.40737, atol=0.001):
        raise ValueError("Unexpected profile sample spacing in the PDF")
    words = [
        word
        for word in page.get_text("words")
        if word[2] < 89
        and word[4].lstrip("-").isdigit()
        and 72 + panel * 139.43 < (word[1] + word[3]) / 2 < 181 + panel * 139.43
    ]
    ticks = [(0.5 * (word[1] + word[3]) - 0.296875, float(word[4])) for word in words]
    if len(ticks) < 2:
        raise ValueError("Fewer than two readable elevation ticks")
    ticks = np.array(ticks)
    m, b = np.polyfit(ticks[:, 0], ticks[:, 1], 1)
    return x, m * xy[:, 1] + b


def identify_path(x, elevation, dem, inverse, anchor):
    px, py, degree = anchor
    end = np.array(
        [222000 + (px - 86) * 2000 / 304.5, 1288000 - (py - 382) * 2000 / 304]
    )
    wing = (x <= 420) | (x >= 1280)

    def sample(parameters):
        east_shift, north_shift, angle_shift = parameters
        angle = np.deg2rad(degree + angle_shift)
        across = np.array([np.sin(angle), np.cos(angle)])
        e, n = (end + [east_shift, north_shift])[:, None] - across[:, None] * x
        cols, rows = _affine_xy(inverse, e, n)
        return map_coordinates(dem, [rows - 0.5, cols - 0.5], order=1, cval=-5000)

    def residuals(parameters):
        return (sample(parameters) - elevation)[wing]

    runs = [
        least_squares(
            residuals, [east, north, 0], bounds=([-135, -135, -13], [135, 135, 13])
        )
        for east in (-40, 0, 40)
        for north in (-40, 0, 40)
    ]
    best = min(runs, key=lambda fit: fit.cost)
    actual = sample(best.x)
    difference = actual - elevation
    return actual, {
        "shift_e_m": best.x[0],
        "shift_n_m": best.x[1],
        "azimuth_deg": degree + best.x[2],
        "calibration_rmse_m": np.sqrt(np.mean(difference[wing] ** 2)),
        "reserved_face_rmse_m": np.sqrt(np.mean(difference[~wing] ** 2)),
    }


def solve(x, reference, actual):
    # Positive cross-distance goes from NE to SW. Infer upper and lower side
    # from the same nominal flanks. Use the archived-profile center in both fits.
    windows = (LEFT, RIGHT)
    heights = [np.median(reference[(x >= a) & (x <= b)]) for a, b in windows]
    upper, lower = windows if heights[0] >= heights[1] else windows[::-1]
    published = measure_scarp(x, reference, upper, lower, method="ols", window_shift=50)
    computed = measure_scarp(
        x, actual, upper, lower, published.scarp_center, method="ols", window_shift=50
    )
    return {
        "center_m": published.scarp_center,
        "archived_curve_vs_m": published.vertical_separation,
        "native_dem_vs_m": computed.vertical_separation,
        "vs_difference_m": computed.vertical_separation - published.vertical_separation,
        "window_span_m": computed.stability.maximum - computed.stability.minimum,
    }


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    root = args.data
    rows, profiles = [], []
    fig, axes = plt.subplots(4, 2, figsize=(11, 10), layout="constrained")
    with (
        pymupdf.open(root / "Fault_F7(A1_2_4)_Profiles_clean.pdf") as pdf,
        rasterio.open(root / "AsalDEM_UTM38N.tif") as src,
    ):
        if src.crs.to_epsg() != 32638 or src.res != (10.0, 10.0):
            raise ValueError("Expected the authors' 10 m Asal DEM in EPSG:32638")
        dem = src.read(1).astype(float)
        for ax, (ident, anchor) in zip(axes.flat, ANCHORS.items()):
            row = {
                "profile": ident,
                "anchor_px": anchor[0],
                "anchor_py": anchor[1],
                "anchor_azimuth_deg": anchor[2],
            }
            try:
                x, archived = curve(pdf, ident)
                actual, checks = identify_path(x, archived, dem, ~src.transform, anchor)
            except ValueError as exc:
                row["status"] = str(exc)
                ax.set_title(f"Perfil {ident} · referencia insuficiente")
                ax.set_axis_off()
            else:
                ax.axvspan(
                    420, 1280, color="#e9ddba", alpha=0.55, label="Cara reservada"
                )
                ax.plot(x, archived, c="#17607a", lw=1.7, label="Curva archivada")
                ax.plot(x, actual, c="#ae5631", ls="--", lw=1.3, label="DEM")
                rmse = checks["reserved_face_rmse_m"]
                row.update(checks)
                ax.set_title(f"Perfil {ident} · RMSE reservado {rmse:.2f} m")
                if rmse <= 5:
                    row.update(status="measured", **solve(x, archived, actual))
                else:
                    row["status"] = "Reserved RMSE exceeds 5 m"
                profiles.extend(
                    {"profile": ident, "distance_m": t, "archived_m": a, "dem_m": b}
                    for t, a, b in zip(x, archived, actual)
                )
            rows.append(row)
    first = next(ax for ax in axes.flat if len(ax.lines))
    first.legend(loc="best", frameon=False, fontsize=8)
    fig.suptitle("Asal F7 · reconstrucción del muestreo desde el DEM original")
    fig.supxlabel("Distancia sobre el transecto (m)")
    fig.supylabel("Elevación en la referencia del DEM (m)")
    fig.savefig(root / "asal_comparacion.png", dpi=170)
    fig.savefig(root / "asal_comparacion.pdf")
    write(root / "asal_comparacion.csv", rows)
    write(root / "asal_perfiles.csv", profiles)
    print(
        f"{sum(row['status'] == 'measured' for row in rows)}/{len(rows)} reconstructions passed"
    )


if __name__ == "__main__":
    main()
