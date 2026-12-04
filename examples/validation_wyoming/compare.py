"""Compare scarpkit with the WSGS appendix profiles and georeferenced LiDAR."""
import argparse
import csv
from io import BytesIO
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pymupdf
import rasterio
from figure_controls import MAP_SEGMENTS, PLOTS
from PIL import Image
from pyproj import Transformer
from scipy import ndimage, optimize

from scarpkit import measure_scarp
from scarpkit.profiles import _sample_swath

DEFAULT_DATA = Path(__file__).resolve().parents[2] / "dist" / "validation" / "wyoming"
TO_UTM = Transformer.from_crs(4326, 26912, always_xy=True)


def figure_data(report):
    figures = {}
    with pymupdf.open(report) as pdf:
        for page_number in sorted({spec[0] for spec in PLOTS.values()}):
            page = pdf[page_number - 1]
            image_ref = page.get_images()[0][0]
            embedded = pdf.extract_image(image_ref)["image"]
            with Image.open(BytesIO(embedded)) as image:
                rgb = image.convert("RGB")
            preview = rgb.copy()
            preview.thumbnail((1480, 1200))
            figures[page_number] = (np.asarray(rgb).astype(np.int16), preview.size)
    return figures


def extract_dots(figure, left, right, top, bottom):
    rgb, (preview_width, preview_height) = figure
    sx, sy = rgb.shape[1] / preview_width, rgb.shape[0] / preview_height
    left, right = round(left * sx), round(right * sx)
    top, bottom = round(top * sy), round(bottom * sy)
    strip = rgb[top - 5:bottom + 6, left - 5:right + 6]
    red, green, blue = np.moveaxis(strip, -1, 0)
    mask = (red > 155) & (red - green > 115) & (red - blue > 115)
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    parts = ndimage.find_objects(labels)
    coords = []
    for idx, region in enumerate(parts, 1):
        rows, cols = region
        width, height = cols.stop - cols.start, rows.stop - rows.start
        pixels = labels[region] == idx
        count = pixels.sum()
        if width < 7 or height < 4 or width > 17 or height > 17:
            continue
        if not (0.52 <= width / height <= 2.6 and count / (width * height) >= 0.48):
            continue
        dy, dx = ndimage.center_of_mass(pixels)
        coords.append(((left - 5 + cols.start + dx) / sx, (top - 5 + rows.start + dy) / sy))
    return np.array(sorted(coords))


def score(method, x, z, lower, upper, center):
    try:
        result = measure_scarp(x, z, upper, lower, center, method=method, assess_stability=False)
        return result.vertical_separation
    except ValueError:
        return np.nan


def digitize_profile(name, spec, figures):
    page, left, right, span, top, bottom, (y1, z1), (y2, z2), picks, _, _ = spec
    x_factor = span / (right - left)
    z_factor = (z2 - z1) / (y2 - y1)
    dots = extract_dots(figures[page], left, right, top, bottom)
    # For evenly spaced lidar samples, remove red annotations off the sampling grid.
    if spec[-1] == "lidar":
        xs = dots[:, 0]
        spacing = np.arange(0.68, 1.65, 0.001) / x_factor
        phase = np.exp(2j * np.pi * xs[:, None] / spacing)
        match = np.argmax(abs(phase.sum(axis=0)))
        period = spacing[match]
        phase_shift = np.angle(phase[:, match].sum()) * period / (2 * np.pi)
        residual = (xs - phase_shift + period / 2) % period - period / 2
        dots = dots[abs(residual) < max(1.2, period * 0.17)]
        ids = np.rint((dots[:, 0] - phase_shift) / period).astype(int)
        groups = [dots[ids == i] for i in np.unique(ids)]
        track = np.array([np.median(grp, axis=0) for grp in groups])
        for i, grp in enumerate(groups):
            if len(grp) > 1:
                near = track[max(0, i-2):i+3, 1]
                estimate = np.median(near)
                keep = abs(grp[:, 1] - estimate) < 15
                if keep.any():
                    track[i] = grp[keep].mean(axis=0)
        dots = track
    nearest = [np.argmin(abs(dots[:, 0] - px)) for px in (picks[0], picks[1], picks[3], picks[4])]
    use_windows = [dots[nearest[0], 0], dots[nearest[1], 0], dots[nearest[2], 0], dots[nearest[3], 0]]
    # Half a pixel of margin retains the measured endpoints after conversion.
    windows = np.array(use_windows) + [-0.5, 0.5, -0.5, 0.5]
    x = (dots[:, 0] - left) * x_factor
    z = z1 + (dots[:, 1] - y1) * z_factor
    low_x, high_x = ((windows - left) * x_factor).reshape(2, 2)
    if name == "DH6":
        low_x, high_x = high_x, low_x
    return x, z, low_x, high_x, (picks[2] - left) * x_factor, abs(z_factor)


def grid_controls(site):
    if site == "uhl":
        lon = -110 - np.array([30, 29, 28]) / 60
        lat = 43 + np.array([49, 48, 47]) / 60
        x_at_top = np.array([259, 473, 687])
        x_at_bottom = np.array([257, 471, 686])
        y_at_left = np.array([154.5, 450, 745.5])
        y_at_right = np.array([156.5, 452, 748])
        left, right, top, bottom = 160, 756, 100, 845
    else:
        lon = -110 - np.array([26, 25]) / 60
        lat = 43 + np.array([51, 50]) / 60
        x_at_top, x_at_bottom = np.array([378, 663]), np.array([376, 662])
        y_at_left, y_at_right = np.array([336.5, 730.5]), np.array([338, 731.5])
        left, right, top, bottom = 159, 756, 98, 844
    pix_x = x_at_top[None, :] + (y_at_left[:, None] - top) / (bottom - top) * (x_at_bottom - x_at_top)[None, :]
    pix_y = y_at_left[:, None] + (pix_x - left) / (right - left) * (y_at_right - y_at_left)[:, None]
    design = np.column_stack((pix_x.ravel(), pix_y.ravel(), np.ones(pix_x.size)))
    lon_grid, lat_grid = np.meshgrid(lon, lat)
    utm = np.column_stack(TO_UTM.transform(lon_grid.ravel(), lat_grid.ravel()))
    matrix = np.linalg.lstsq(design, utm, rcond=None)[0]
    rmse = np.sqrt(np.mean(np.sum((design @ matrix - utm)**2, axis=1)))
    # A small tie-point residual checks the affine solve, not map endpoint accuracy.
    return matrix, rmse


def open_dem(site, root):
    filename = {"uhl": "uhl_opr_1484.tif", "davis": "davis_3dep_crop.tif"}[site]
    with rasterio.open(root / filename) as src:
        return src.read(1, masked=True).astype(float).filled(np.nan), ~src.transform


def sample(dem, inverse, x, origin, unit):
    xy = origin + x[:, None] * unit
    cols, rows = inverse @ (xy[:, 0], xy[:, 1])
    row0, row1 = max(0, int(np.floor(rows.min())) - 2), min(dem.shape[0], int(np.ceil(rows.max())) + 2)
    col0, col1 = max(0, int(np.floor(cols.min())) - 2), min(dem.shape[1], int(np.ceil(cols.max())) + 2)
    # scarpkit sampling on the exact plotted distance positions.
    return _sample_swath(dem[row0:row1, col0:col1], rows[None, :] - row0, cols[None, :] - col0, x, 0, 0).mean


def register_profile(dem, inverse, x, z, origin, unit, map_length):
    """Diagnostic fit to the plotted topography, independent of the VSO target."""
    midpoint_offset = (x[0] + x[-1]) / 2
    midpoint = origin + midpoint_offset * unit
    along_limit = min(120, 12 + abs(map_length - (x[-1] - x[0])) / 2)
    perpendicular = np.array([-unit[1], unit[0]])

    def get_geometry(offsets):
        along, across, degrees = offsets
        angle = np.radians(degrees)
        direction = np.cos(angle) * unit + np.sin(angle) * perpendicular
        center = midpoint + along * unit + across * perpendicular
        return center - midpoint_offset * direction, direction

    def objective(offsets):
        start, direction = get_geometry(offsets)
        try:
            obs = sample(dem, inverse, x, start, direction)
            delta = obs - z
            if not np.isfinite(delta).all():
                return 1e6
            return np.std(delta)
        except ValueError:
            return 1e6

    outcome = optimize.differential_evolution(
        objective, [(-along_limit, along_limit), (-12, 12), (-8, 8)],
        seed=17, maxiter=36, popsize=8, tol=0.002,
    )
    if outcome.fun >= 1e6:
        return None
    return (*get_geometry(outcome.x), outcome.x, outcome.fun)


def compare(root):
    figures = figure_data(root / "wsgs-2022-ofr-04.pdf")
    results = []
    profiles = []
    lidar = {}
    for name, spec in PLOTS.items():
        x, z, lower, upper, center, digit_step = digitize_profile(name, spec, figures)
        preferred, mean, sd = spec[-2]
        rec = {
            "profile": name, "source": spec[-1], "pdf_page": spec[0],
            "published_preferred_m": preferred, "published_mean_m": mean, "published_sd_m": sd,
            "plot_count": len(x), "plot_vertical_pixel_m": digit_step,
            "plot_lower_start_m": lower[0], "plot_lower_end_m": lower[1],
            "plot_upper_start_m": upper[0], "plot_upper_end_m": upper[1],
            "plot_center_m": center,
            "plot_ols_m": score("ols", x, z, lower, upper, center),
            "plot_robust_m": score("robust", x, z, lower, upper, center),
            "plot_auto_ols_m": score("ols", x, z, lower, upper, None),
        }
        sampled = np.full(x.shape, np.nan)
        registered = np.full(x.shape, np.nan)
        if name in MAP_SEGMENTS:
            site = "uhl" if name.startswith("UH") else "davis"
            if site not in lidar:
                lidar[site] = (*open_dem(site, root), *grid_controls(site))
            dem, inverse, matrix, geo_rmse = lidar[site]
            segment = np.column_stack((MAP_SEGMENTS[name], np.ones(2))) @ matrix
            start, end = segment
            length = np.linalg.norm(end - start)
            unit = (end - start) / length
            # The unmodified map-based prediction aligns midpoints of the plotted and
            # mapped portions. Station coordinates and exact cropping are unpublished.
            midpoint = segment.mean(axis=0)
            origin = midpoint - (x[0] + x[-1]) / 2 * unit
            region = (x >= min(lower[0], upper[0])) & (x <= max(lower[1], upper[1]))
            try:
                sampled = sample(dem, inverse, x, origin, unit)
            except ValueError:
                pass
            error = np.sqrt(np.mean((sampled[region] - z[region])**2))
            rec.update(
                map_start_e=float(start[0]), map_start_n=float(start[1]),
                map_end_e=float(end[0]), map_end_n=float(end[1]),
                map_control_rmse_m=geo_rmse, map_length_m=length,
                dem_source={"uhl": "USGS OPR 1484", "davis": "USGS 3DEP 1M x54y486"}[site],
                map_profile_origin_e=origin[0], map_profile_origin_n=origin[1],
                map_profile_end_e=origin[0] + x[-1] * unit[0], map_profile_end_n=origin[1] + x[-1] * unit[1],
                map_profile_rmse_m=error,
                map_valid_fraction=np.isfinite(sampled).mean(),
                dem_ols_m=score("ols", x, sampled, lower, upper, center),
                dem_robust_m=score("robust", x, sampled, lower, upper, center),
            )
            if np.isfinite(sampled).all():
                rec["map_shape_rmse_m"] = float(np.std(sampled - z))
                rec["map_mean_elevation_difference_m"] = float(np.mean(sampled - z))
                fit = register_profile(dem, inverse, x, z, origin, unit, length)
                if fit is not None:
                    aligned_start, direction, shift, shape_error = fit
                    registered = sample(dem, inverse, x, aligned_start, direction)
                    rec.update(
                        registered_along_shift_m=shift[0],
                        registered_cross_shift_m=shift[1],
                        registered_angle_shift_deg=shift[2],
                        registered_shape_rmse_m=shape_error,
                        registered_mean_elevation_difference_m=np.mean(registered - z),
                        registered_ols_m=score("ols", x, registered, lower, upper, center),
                    )
        profiles.extend(zip([name] * len(x), x, z, sampled, registered))
        results.append(rec)
        print(name, len(x), *[f"{rec.get(k, np.nan):.3f}" for k in (
            "published_preferred_m", "plot_ols_m", "plot_robust_m", "map_length_m",
            "map_profile_rmse_m", "map_valid_fraction", "dem_ols_m", "registered_ols_m")])
    fields = list(dict.fromkeys(k for row in results for k in row))
    with (root / "comparacion.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)
    with (root / "perfiles.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["profile", "distance_m", "digitized_elevation_m", "dem_elevation_m", "registered_dem_elevation_m"])
        writer.writerows(profiles)



    return results, profiles


def summarize(results, key, label):
    pairs = [
        (row["profile"], row[key] - row["published_preferred_m"])
        for row in results if np.isfinite(row.get(key, np.nan))
    ]
    differences = np.array([difference for _, difference in pairs])
    worst, worst_error = max(pairs, key=lambda pair: abs(pair[1]))
    return {
        "comparacion": label,
        "n": len(pairs),
        "sesgo_m": differences.mean(),
        "mae_m": abs(differences).mean(),
        "rmse_m": np.sqrt(np.mean(differences**2)),
        "n_dentro_de_0_10_m": int(np.count_nonzero(abs(differences) <= 0.1)),
        "perfil_mayor_discrepancia": worst,
        "diferencia_maxima_m": worst_error,
    }


def plot_comparison(results, profiles, root):
    fig, axes = plt.subplots(2, 2, figsize=(11.3, 8.1), layout="constrained")
    fig.suptitle("Validación externa de scarpkit | Wyoming", fontsize=17, fontweight="bold")
    groups = (
        ("Gráficas del estudio · centro publicado", "plot_ols_m"),
        ("Gráficas del estudio · centro automático", "plot_auto_ols_m"),
        ("DEM LiDAR · transectos reconstruidos", "dem_ols_m"),
    )
    limit = max(row["published_preferred_m"] for row in results) + 0.4
    for ax, (title, key) in zip(axes.flat, groups):
        ax.plot([0, limit], [0, limit], color="#777f88", lw=1, ls="--", label="Igualdad")
        for source, color, icon, label in (
            ("field", "#107960", "o", "Medido en campo"),
            ("lidar", "#325b94", "s", "Medido con LiDAR"),
        ):
            subset = [
                row for row in results
                if row["source"] == source and np.isfinite(row.get(key, np.nan))
            ]
            if subset:
                ax.scatter(
                    [row["published_preferred_m"] for row in subset], [row[key] for row in subset],
                    s=34, color=color, marker=icon, alpha=0.84, label=label,
                )
        stat = summarize(results, key, title)
        plot_max = 4.4 if key == "dem_ols_m" else limit
        ax.set(
            title=title, xlim=(0, plot_max), ylim=(0, plot_max),
            xlabel="Separación publicada (m)", ylabel="Separación scarpkit (m)",
        )
        ax.text(
            0.03, 0.97, f"n = {stat['n']}   ·   diferencia media absoluta = {stat['mae_m']:.2f} m",
            transform=ax.transAxes, va="top", fontsize=9,
        )

    axes[0, 0].legend(loc="lower right", frameon=False, fontsize=8)
    ax = axes[1, 1]
    example = next(row for row in results if row["profile"] == "UH03")
    table = np.array([row[1:] for row in profiles if row[0] == "UH03"], dtype=float)
    x, plotted, dem, _ = table.T
    ax.plot(x, plotted - plotted[0], color="#107960", lw=2, label="Perfil publicado")
    ax.plot(x, dem - dem[0], color="#325b94", lw=2, label="DEM con transecto reconstruido")
    for side in ("lower", "upper"):
        ax.axvspan(example[f"plot_{side}_start_m"], example[f"plot_{side}_end_m"],
                   color="#dec89b", alpha=0.37)
    ax.axvline(example["plot_center_m"], color="#777f88", ls=":", lw=1)
    ax.set(title="UH03 · por qué importa el transecto",
           xlabel="Distancia en el perfil (m)", ylabel="Elevación relativa al inicio (m)")
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    for ax in axes.flat:
        ax.grid(alpha=0.19)
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(root / "comparacion.png", dpi=180, facecolor="white")
    fig.savefig(root / "comparacion.pdf", facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    results, profiles = compare(args.data_dir)
    summary = [
        summarize(subset, key, f"{label} | {scope}")
        for key, label in (
            ("plot_ols_m", "Perfil publicado, OLS, centro fijo"),
            ("plot_robust_m", "Perfil publicado, robusto, centro fijo"),
            ("plot_auto_ols_m", "Perfil publicado, OLS, centro automático"),
            ("dem_ols_m", "DEM, transecto reconstruido, OLS"),
            ("registered_ols_m", "DEM, transecto registrado por forma, OLS"),
        )
        for scope, subset in (
            ("todos", results),
            ("campo", [row for row in results if row["source"] == "field"]),
            ("LiDAR", [row for row in results if row["source"] == "lidar"]),
        )
        if any(np.isfinite(row.get(key, np.nan)) for row in subset)
    ]
    with (args.data_dir / "resumen.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    plot_comparison(results, profiles, args.data_dir)


if __name__ == "__main__":
    main()
