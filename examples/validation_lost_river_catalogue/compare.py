"""Run scarpkit on archived Lost River transects and native-grid DEM crops."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pymupdf
import rasterio
from profile_vectors import cohort, lines, vectors

from scarpkit import measure_scarp
from scarpkit.profiles import _affine_xy, _sample_swath

DEFAULT_DATA = (
    Path(__file__).resolve().parents[2] / "dist" / "validation" / "lost_river_catalogue"
)


def fit(x, z, windows, center, method="ols"):
    left, right = windows
    lm = (x >= left[0]) & (x <= left[1])
    rm = (x >= right[0]) & (x <= right[1])
    if (
        np.count_nonzero(lm & np.isfinite(z)) < 3
        or np.count_nonzero(rm & np.isfinite(z)) < 3
    ):
        raise ValueError("Fewer than three positions in a fitting window")
    upper, lower = (
        (left, right) if np.nanmedian(z[lm]) > np.nanmedian(z[rm]) else (right, left)
    )
    return measure_scarp(
        x, z, upper, lower, center, method=method, assess_stability=False
    )


def sample(path, xy, along, offsets, x):
    normal = np.array([-along[1], along[0]])
    swath = xy[None, :, :] + offsets[:, None, None] * normal
    with rasterio.open(path) as src:
        if src.crs.to_epsg() != 32612:
            raise ValueError(f"Unexpected crop CRS {src.crs}")
        data = src.read(1, masked=True).astype("float64").filled(np.nan)
        data = data * src.scales[0] + src.offsets[0]
        cols, rows = _affine_xy(~src.transform, swath[:, :, 0], swath[:, :, 1])
        res = src.res
    return _sample_swath(data, rows, cols, x, np.ptp(offsets), 0), res


def sample_native_cells(path, origin, along, x):
    """Diagnostic equivalent of the published MATLAB cell-selection geometry."""
    normal = np.array([-along[1], along[0]])
    with rasterio.open(path) as src:
        values = src.read(1, masked=True).astype(float).filled(np.nan)
        values = values * src.scales[0] + src.offsets[0]
        cols, rows = np.meshgrid(
            np.arange(src.width) + 0.5, np.arange(src.height) + 0.5, sparse=True
        )
        east, north = _affine_xy(src.transform, cols, rows)
        east, north = east - origin[0], north - origin[1]
        cross = east * normal[0] + north * normal[1]
        valid = np.isfinite(values) & (cross >= 0) & (cross <= 2)
        distances = east * along[0] + north * along[1]
        distances = distances[valid]
        values = values[valid]
    order = np.argsort(distances)
    positions, elevations = distances[order], values[order]
    start = np.searchsorted(positions, x)
    stop = np.searchsorted(positions, x + 0.3)
    summed = np.r_[0.0, np.cumsum(elevations)]
    return np.divide(
        summed[stop] - summed[start],
        stop - start,
        where=stop > start,
        out=np.full(x.shape, np.nan),
    )


def write_csv(path, records):
    fields = list(dict.fromkeys(k for row in records for k in row))
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def compare(root):
    results, points = [], []
    geometry = lines(root)
    with (root / "dem_crops.csv").open(encoding="utf-8", newline="") as handle:
        crops = {int(row["profile_id"]): row for row in csv.DictReader(handle)}
    for source in cohort(root):
        ident = int(source["profile_id"])
        reference = float(source["reference_m"])
        row = {
            **source,
            "reference_abs_m": abs(reference),
            "pdf_status": "ok",
            "dem_status": crops[ident]["status"],
        }
        path = root / f"TopographicProfileID_{ident}.pdf"
        try:
            with pymupdf.open(path) as pdf:
                x, z, center, windows, drawn_vs, center_delta, _, recovered = vectors(
                    pdf[0], float(source["station_m"])
                )
        except pymupdf.FileNotFoundError:
            row["pdf_status"] = "PDF unavailable"
            results.append(row)
            continue
        except ValueError as exc:
            row["pdf_status"] = str(exc)
            results.append(row)
            continue
        transect = geometry.loc[ident]
        length_error = abs(x[-1] - transect.length)
        if length_error > 0.4:
            row["pdf_status"] = (
                f"PDF length differs by {length_error:.3f} m from the original line"
            )
            results.append(row)
            continue

        # The two fit windows and everything between them must have valid support.
        section = (x >= windows[0][0]) & (x <= windows[1][1])
        x, z = x[section], z[section]
        row.update(
            length_difference_m=length_error,
            center_difference_m=center_delta,
            plot_center_m=center,
            reference_drawn_m=drawn_vs,
            x_left_min_m=windows[0][0],
            x_left_max_m=windows[0][1],
            recovery_left_rmse_m=recovered[0][1],
            recovery_right_rmse_m=recovered[1][1],
            recovery_left_candidates=recovered[0][2],
            recovery_right_candidates=recovered[1][2],
            x_right_min_m=windows[1][0],
            x_right_max_m=windows[1][1],
        )
        for key, pivot, method in (
            ("plot_fixed_ols_m", center, "ols"),
            ("plot_fixed_robust_m", center, "robust"),
            ("plot_auto_ols_m", None, "ols"),
        ):
            try:
                metrics = fit(x, z, windows, pivot, method)
                row[key] = metrics.vertical_separation
                if pivot is None:
                    row["plot_auto_center_m"] = metrics.scarp_center
            except ValueError as exc:
                row[f"{key}_status"] = str(exc)

        elevations = np.full(x.shape, np.nan)
        dem_path = root / f"profile_{ident}_dem.tif"
        if row["dem_status"] == "downloaded" and dem_path.is_file():
            xy = np.array([(p.x, p.y) for p in (transect.interpolate(t) for t in x)])
            endpoints = np.array(transect.coords)[[0, -1]]
            along = endpoints[1] - endpoints[0]
            along /= np.linalg.norm(along)
            # Primary analysis: use the published line as the swath axis.
            # The alternatives keep the same fit windows and diagnose band placement.
            for label, offsets in (
                ("centered", np.linspace(-1, 1, 11)),
                ("left", np.linspace(0, 2, 11)),
                ("right", np.linspace(-2, 0, 11)),
            ):
                try:
                    profile, resolution = sample(dem_path, xy, along, offsets, x)
                    if label == "left":
                        elevations = profile.mean
                        row["dem_x_resolution_m"], row["dem_y_resolution_m"] = (
                            resolution
                        )
                        row["dem_min_valid_samples"] = int(
                            profile.valid_sample_counts.min()
                        )
                    if np.any(profile.valid_sample_counts != 11):
                        raise ValueError("Incomplete 11-sample swath support")
                    delta = profile.mean - z
                    row[f"dem_{label}_elev_rmse_m"] = np.sqrt(np.mean(delta**2))
                    row[f"dem_{label}_shape_rmse_m"] = np.std(delta)
                    row[f"dem_{label}_elev_bias_m"] = np.mean(delta)
                    row[f"dem_{label}_fixed_ols_m"] = fit(
                        x, profile.mean, windows, center
                    ).vertical_separation
                    if label == "left":
                        row["dem_left_auto_ols_m"] = fit(
                            x, profile.mean, windows, None
                        ).vertical_separation
                        row["dem_status"] = "ok"
                except ValueError as exc:
                    row[f"dem_{label}_status"] = str(exc)
                    if label == "left":
                        row["dem_status"] = str(exc)
            binned = sample_native_cells(dem_path, endpoints[0], along, x)
            try:
                result = fit(x, binned, windows, center)
                row["dem_matlab_bin_ols_m"] = result.vertical_separation
                row["dem_matlab_bin_finite_fraction"] = np.isfinite(binned).mean()
                delta = binned - z
                row["dem_matlab_bin_shape_rmse_m"] = np.nanstd(delta)
                row["dem_matlab_bin_elev_bias_m"] = np.nanmean(delta)
            except ValueError as exc:
                row["dem_matlab_bin_status"] = str(exc)
        points.extend(
            {
                "profile_id": ident,
                "distance_m": t,
                "archived_elevation_m": a,
                "dem_elevation_m": b,
            }
            for t, a, b in zip(x, z, elevations)
        )
        results.append(row)
        print(
            ident,
            row["pdf_status"],
            row["dem_status"],
            [
                round(row.get(k, np.nan), 3)
                for k in (
                    "reference_abs_m",
                    "plot_fixed_ols_m",
                    "dem_left_fixed_ols_m",
                    "dem_matlab_bin_ols_m",
                    "dem_centered_elev_rmse_m",
                    "dem_left_elev_rmse_m",
                    "dem_right_elev_rmse_m",
                )
            ],
        )
    write_csv(root / "catalogue_comparison.csv", results)
    write_csv(root / "catalogue_profiles.csv", points)
    return results, points


def statistics(rows, key, target):
    d = np.array(
        [row[key] - row[target] for row in rows if key in row and target in row],
        dtype=float,
    )
    if len(d) == 0:
        return {"n": 0}
    return {
        "n": len(d),
        "bias_m": float(d.mean()),
        "mae_m": float(np.abs(d).mean()),
        "rmse_m": float(np.sqrt(np.mean(d**2))),
        "max_abs_m": float(np.abs(d).max()),
    }


def summarize(rows):
    methods = (
        "reference_drawn_m",
        "plot_fixed_ols_m",
        "plot_fixed_robust_m",
        "plot_auto_ols_m",
        "dem_centered_fixed_ols_m",
        "dem_left_auto_ols_m",
        "dem_left_fixed_ols_m",
        "dem_right_fixed_ols_m",
        "dem_matlab_bin_ols_m",
    )
    groups = {key: statistics(rows, key, "reference_abs_m") for key in methods}
    groups["left_dem_vs_archived_curve_same_fit"] = statistics(
        rows, "dem_left_fixed_ols_m", "plot_fixed_ols_m"
    )
    groups["cohort_n"] = len(rows)
    groups["by_area"] = {
        str(area): {
            key: statistics(
                [row for row in rows if int(row["area"]) == area],
                key,
                "reference_abs_m",
            )
            for key in (
                "plot_fixed_ols_m",
                "dem_left_fixed_ols_m",
                "dem_matlab_bin_ols_m",
            )
        }
        for area in sorted({int(row["area"]) for row in rows})
    }
    return groups


def plot_comparison(rows, points, root):
    fig, axes = plt.subplots(1, 2, figsize=(11.7, 5), layout="constrained")
    fig.suptitle(
        "Lost River · prueba con transectos originales", fontsize=16, fontweight="bold"
    )
    ax = axes[0]
    measured = [r for r in rows if "dem_left_fixed_ols_m" in r]
    upper = (
        max(
            [r["reference_abs_m"] for r in rows]
            + [r["dem_left_fixed_ols_m"] for r in measured]
        )
        + 0.5
    )
    ax.plot([0, upper], [0, upper], color=".55", ls="--", lw=1, label="Igualdad")
    colors = {2: "#13765b", 8: "#af5730", 12: "#365f9a"}
    for area, name in (
        (2, "Lime Creek"),
        (8, "Thousand Springs"),
        (12, "Jepson Canyon"),
    ):
        cases = [
            r for r in rows if int(r["area"]) == area and "dem_left_fixed_ols_m" in r
        ]
        ax.scatter(
            [r["reference_abs_m"] for r in cases],
            [r["dem_left_fixed_ols_m"] for r in cases],
            label=name,
            s=42,
            color=colors[area],
        )
    example = next(row for row in rows if int(row["profile_id"]) == 1063)
    if "dem_left_fixed_ols_m" in example:
        ax.annotate(
            "Perfil 1063",
            (example["reference_abs_m"], example["dem_left_fixed_ols_m"]),
            xytext=(9, -7),
            textcoords="offset points",
            fontsize=9,
        )
    ax.set(
        xlim=(0, upper),
        ylim=(0, upper),
        xlabel="Separación publicada (m)",
        ylabel="Separación de scarpkit desde el DEM (m)",
        title=f"{len(measured)} perfiles con cobertura completa",
    )
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    good = next(row for row in rows if int(row["profile_id"]) == 1291)
    series = [p for p in points if p["profile_id"] == 1291]
    distances = np.array([p["distance_m"] for p in series])
    elevations = np.array([p["archived_elevation_m"] for p in series])
    dem = np.array([p["dem_elevation_m"] for p in series])
    ax = axes[1]
    ax.plot(distances, elevations, color="#345e98", lw=2, label="Curva publicada")
    ax.plot(
        distances, dem, color="#d67938", lw=1.35, ls="--", label="Muestreo de scarpkit"
    )
    if "plot_center_m" in good:
        for side, label in (("left", "Ventanas de ajuste"), ("right", None)):
            ax.axvspan(
                good[f"x_{side}_min_m"],
                good[f"x_{side}_max_m"],
                color="#ddd0ad",
                alpha=0.5,
                label=label,
            )
        ax.axvline(
            good["plot_center_m"], color=".40", ls=":", lw=1, label="Centro publicado"
        )
    title = f"Perfil 1291 · {good['reference_abs_m']:.2f} m publicados"
    if "dem_left_fixed_ols_m" in good:
        title += f" y {good['dem_left_fixed_ols_m']:.2f} m medidos"
    ax.set(
        xlabel="Distancia sobre el transecto (m)",
        ylabel="Elevación (m)",
        title=title.replace(".", ","),
    )
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    for ax in axes:
        ax.grid(alpha=0.16)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(root / "catalogue_comparison.png", dpi=180, facecolor="white")
    fig.savefig(root / "catalogue_comparison.pdf", facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    rows, points = compare(args.data_dir)
    summary = summarize(rows)
    plot_comparison(rows, points, args.data_dir)
    (args.data_dir / "catalogue_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
