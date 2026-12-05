"""Simulate documented operator decisions on real Nura and Lost River DSMs."""

import argparse
import hashlib
import json
import platform
from dataclasses import asdict, dataclass
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from prepare_nura import ROOT, write_csv
from scipy.ndimage import gaussian_filter1d
from score import TOLERANCE_M, read_csv

import scarpkit as sk

VALIDATION = ROOT / "dist/validation"


@dataclass(frozen=True)
class Operator:
    name: str
    windows: tuple
    center: str
    method: str
    rotation_deg: float
    lateral_m: tuple
    width_m: tuple


STANDARD = ((-5, -2), (2, 5))
OPERATORS = (
    Operator("cartografico", STANDARD, "trace", "ols", 0, (0, 0), (0.5, 2)),
    Operator("proximo", ((-3, -0.8), (0.8, 3)), "local", "robust", 8, (0.35, 1), (0, 0.5)),
    Operator("distal", ((-7, -3.5), (3.5, 7)), "trace", "ols", -7, (-0.5, -1.5), (1.5, 4)),
    Operator("automatico", STANDARD, "auto", "robust", 4, (-0.25, -0.75), (0.25, 1)),
    Operator("recto", (), "trace", "robust", -4, (0.5, 1.5), (1, 3)),
)


@dataclass(frozen=True)
class Case:
    site: str
    cohort: str
    name: str
    sector: str
    feature: str
    dem: Path
    sha256: str
    status: str
    epsg: int
    origin: tuple
    direction: tuple
    scale: float
    step: float
    archived_windows: tuple = ()


def inputs(root, use_archived_windows):
    """Return geometry separately from reference values used for scoring."""
    cases, references = [], {}
    for name in ("nura", "nura_holdout"):
        folder = root / name
        for row in read_csv(folder / "crops.csv"):
            ident = row["case"]
            bearing = np.deg2rad(float(row["bearing"]))
            cases.append(Case(
                "Nura", name, ident, row["sector"], row["feature"],
                folder / "operadores" / ident / "superficie.tif", row["sha256"], row["status"],
                32643, (float(row["easting"]), float(row["northing"])),
                (np.cos(bearing), -np.sin(bearing)), 1, 0.1,
            ))
            references[ident] = float(row["field_vertical_m"])
    folder = root / "lost_river_catalogue"
    lines = gpd.read_file(next(folder.glob("Topographic_Profiles*/*.shp"))).set_index("ID")
    if not lines.index.is_unique or lines.crs.to_epsg() != 32612:
        raise ValueError("Duplicate Lost River profiles or unexpected trace CRS")
    crops = {r["profile_id"]: r for r in read_csv(folder / "dem_crops.csv")}
    published = {}
    if use_archived_windows:
        published = {r["profile_id"]: r for r in read_csv(folder / "catalogue_comparison.csv")}
    for row in read_csv(folder / "cohort.csv"):
        ident = row["profile_id"]
        line = lines.geometry.loc[int(ident)]
        along = np.subtract(line.coords[-1][:2], line.coords[0][:2])
        along /= np.linalg.norm(along)
        station = line.interpolate(float(row["station_m"]))
        origin = (station.x - along[1], station.y + along[0])
        crop = crops[ident]
        case = f"LR{ident}"
        status, windows = crop["status"], ()
        if use_archived_windows and status == "downloaded":
            archived = published[ident]
            if archived["pdf_status"] != "ok":
                status = archived["pdf_status"]
            else:
                mapped = float(row["station_m"])
                windows = tuple(tuple(float(archived[f"x_{side}_{bound}_m"]) - mapped
                                      for bound in ("min", "max")) for side in ("left", "right"))
        cases.append(Case(
            "Lost River", "catalogue", case, row["area"], row["type"],
            folder / f"profile_{ident}_dem.tif", crop["sha256"], status,
            32612, origin, tuple(along), 10, 0.3, windows,
        ))
        references[case] = abs(float(row["reference_m"]))
    return cases, references


def extract(case, operator, guide):
    index = int(case.site == "Lost River")
    along = np.array(case.direction)
    normal = np.array([-along[1], along[0]])
    theta = np.deg2rad(operator.rotation_deg)
    direction = along * np.cos(theta) + normal * np.sin(theta)
    tangent = np.array([-direction[1], direction[0]])
    origin = case.origin + operator.lateral_m[index] * normal
    # extract_swath uses the clockwise normal of its input line.
    geometry = {"type": "LineString", "coordinates": [
        (origin - 5 * tangent).tolist(), (origin + 5 * tangent).tolist(),
    ]}
    guide.write_text(json.dumps({
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": f"EPSG:{case.epsg}"}},
        "features": [{"type": "Feature", "geometry": geometry, "properties": {}}],
    }), encoding="utf-8")
    half = 8 * case.scale
    if case.archived_windows:
        half = max(abs(bound) for window in case.archived_windows for bound in window)
        half += max(10, max(b - a for a, b in case.archived_windows) * 0.25)
    width = operator.width_m[index]
    swath = sk.extract_swath(case.dem, guide, length=2 * half, width=width,
                            step=case.step, elevation_unit="m")
    start, end = origin - half * direction, origin + half * direction
    return swath, {
        "rotation_deg": operator.rotation_deg, "lateral_m": operator.lateral_m[index],
        "width_m": width, "step_m": case.step, "epsg": case.epsg,
        "start_e": start[0], "start_n": start[1], "end_e": end[0], "end_n": end[1],
    }


def candidates(case, operator):
    if case.archived_windows:
        for sign, (start, end) in zip((-1, 1), case.archived_windows):
            nearest = min(abs(start), abs(end))
            delta = sign * min(0.2 * (end - start), 0.4 * nearest)
            factors = {"proximo": (-1,), "distal": (1,), "recto": (0, -0.5, 0.5)}
            yield tuple((start + factor * delta, end + factor * delta)
                        for factor in factors.get(operator.name, (0,)))
    elif operator.windows:
        for interval in operator.windows:
            yield (tuple(case.scale * bound for bound in interval),)
    else:
        for sign in (-1, 1):
            yield tuple(tuple(sorted((sign * near * case.scale, sign * (near + 3) * case.scale)))
                        for near in (2, 3, 4))


def select_windows(swath, operator, case):
    x, z = swath.distance, swath.mean
    windows = []
    for options in candidates(case, operator):
        if len(options) == 1:
            windows.append(options[0])
            continue
        scores = []
        for index, window in enumerate(options):
            take = (x >= window[0]) & (x <= window[1])
            if take.sum() < 3 or np.any(swath.valid_sample_counts[take] != swath.requested_samples_per_position):
                continue
            selected = x[take]
            design = np.column_stack((np.ones(take.sum()), selected - selected.mean()))
            values = z[take] - z[take].mean()
            coefficients = np.linalg.lstsq(design, values, rcond=None)[0]
            rmse = float(np.sqrt(np.mean((values - design @ coefficients) ** 2)))
            scores.append((rmse, index, window))
        if not scores:
            raise ValueError("No supported candidate fitting window")
        windows.append(min(scores)[2])
    return tuple(windows)


def fit(swath, operator, case, surface_tolerance=None):
    left, right = select_windows(swath, operator, case)
    scale = case.scale
    x, z = swath.distance, swath.mean
    region = (x >= left[0]) & (x <= right[1])
    coverage = swath.valid_sample_counts[region].min() / swath.requested_samples_per_position
    if coverage < 1:
        return {"status": "incomplete DSM support", "min_coverage": coverage}
    center = 0.0
    if operator.center == "auto":
        center = None
    elif operator.center == "local":
        distance = x[region]
        elevation = gaussian_filter1d(z[region], 0.2 * scale / np.median(np.diff(distance)))
        radius = 0.6 * scale
        if case.archived_windows:
            radius = max(case.step, min(radius, 0.7 * min(-left[1], right[0])))
        around = abs(distance) <= radius
        center = float(distance[around][np.argmax(abs(np.gradient(elevation, distance)[around]))])
    a = np.median(z[(x >= left[0]) & (x <= left[1])])
    b = np.median(z[(x >= right[0]) & (x <= right[1])])
    upper, lower = (left, right) if a >= b else (right, left)
    options = {"scarp_center": center, "method": operator.method}
    nominal = sk.measure_scarp(x, z, upper, lower, surface_tolerance=surface_tolerance, **options)
    shift = 0.75 * scale
    wider = sk.measure_scarp(x, z, upper, lower, window_shift=shift, **options)
    result = {
        "status": "measured", "min_coverage": coverage,
        "upper_start_m": upper[0], "upper_end_m": upper[1],
        "lower_start_m": lower[0], "lower_end_m": lower[1],
        "method": operator.method, "requested_center_m": center,
        "measured_center_m": nominal.scarp_center, "vs_m": nominal.vertical_separation,
        "fit_se_m": nominal.uncertainty,
        "default_flags": "|".join(nominal.stability.reasons),
        "default_window_span_m": nominal.stability.maximum - nominal.stability.minimum,
        "default_window_combinations": nominal.stability.valid_combinations,
        "wide_shift_m": shift,
        "wide_flags": "|".join(wider.stability.reasons),
        "wide_window_span_m": wider.stability.maximum - wider.stability.minimum,
        "wide_window_combinations": wider.stability.valid_combinations,
        "center_span_m": nominal.stability.center_range_maximum - nominal.stability.center_range_minimum,
    }
    if nominal.surface_review is not None:
        result["surface_tolerance_m"] = surface_tolerance
        for side in ("upper", "lower"):
            checked = getattr(nominal.surface_review, side)
            result[f"{side}_half_span_m"] = checked.projection_span
            result[f"{side}_surface_status"] = checked.status
    return result


def measure(cases, root, surface_tolerance=None):
    rows = []
    with TemporaryDirectory() as temp:
        guide = Path(temp) / "guide.geojson"
        for case in cases:
            nominal = OPERATORS[0]
            info = {"site": case.site, "cohort": case.cohort, "case": case.name,
                    "sector": case.sector, "feature": case.feature,
                    "dem_path": case.dem.relative_to(root).as_posix(), "dem_sha256": case.sha256}
            missing = case.status not in ("cropped", "downloaded")
            if not missing:
                if not case.dem.is_file():
                    raise FileNotFoundError(case.dem)
                if hashlib.sha256(case.dem.read_bytes()).hexdigest() != case.sha256:
                    raise ValueError(f"Unexpected raster hash for {case.name}")
            profiles = {}
            for mode in ("common", "redrawn", "geometry_only"):
                for operator in OPERATORS:
                    geometry = nominal if mode == "common" else operator
                    interpreter = nominal if mode == "geometry_only" else operator
                    row = {**info, "mode": mode, "operator": operator.name}
                    if missing:
                        rows.append({**row, "status": case.status})
                        continue
                    try:
                        if geometry.name not in profiles:
                            profiles[geometry.name] = extract(case, geometry, guide)
                        profile, sampling = profiles[geometry.name]
                        row.update(sampling)
                        row.update(fit(profile, interpreter, case, surface_tolerance))
                    except ValueError as exc:
                        row["status"] = str(exc)
                    rows.append(row)
    return rows


def score(rows, reference):
    pairs, by_case = [], []
    sites = tuple(dict.fromkeys(r["site"] for r in rows))
    modes = ("common", "redrawn", "geometry_only")
    for r in rows:
        r["reference_m"] = reference[r["case"]]
        if r["status"] == "measured":
            r["difference_m"] = r["vs_m"] - r["reference_m"]
            r["within_tolerance"] = abs(r["difference_m"]) <= TOLERANCE_M
    summary = {}
    for site in sites:
        summary[site] = {}
        for mode in modes:
            group = [r for r in rows if (r["site"], r["mode"]) == (site, mode)]
            measured = [r for r in group if r["status"] == "measured"]
            ids = tuple(dict.fromkeys(r["case"] for r in group))
            group_pairs, cases = [], []
            for ident in ids:
                values = [r for r in measured if r["case"] == ident]
                case = {"site": site, "mode": mode, "case": ident, "resolved": len(values),
                        "reference_m": reference[ident]}
                if values:
                    offsets = [r["vs_m"] for r in values]
                    case.update(min_m=min(offsets), max_m=max(offsets),
                                median_m=float(np.median(offsets)), span_m=max(offsets) - min(offsets),
                                every_result_outside_tolerance=all(not r["within_tolerance"] for r in values))
                for a, b in combinations(values, 2):
                    distance = abs(a["vs_m"] - b["vs_m"])
                    group_pairs.append({
                        "site": site, "mode": mode, "case": ident,
                        "operator_a": a["operator"], "operator_b": b["operator"],
                        "absolute_difference_m": distance, "within_tolerance": distance <= TOLERANCE_M,
                    })
                cases.append(case)
            errors = np.array([r["difference_m"] for r in measured])
            distances = [r["absolute_difference_m"] for r in group_pairs]
            spans = [r["span_m"] for r in cases if r["resolved"] >= 2]
            complete = [r for r in cases if r["resolved"] == len(OPERATORS)]
            summary[site][mode] = {
                "attempts": len(group), "measured": len(measured),
                "cases_with_pairs": len(spans), "cases_with_all_operators": len(complete),
                "pairs": len(distances), "pairs_within_tolerance": sum(r["within_tolerance"] for r in group_pairs),
                "median_pair_difference_m": float(np.median(distances)) if distances else None,
                "median_case_span_m": float(np.median(spans)) if spans else None,
                "mae_m": float(np.abs(errors).mean()) if errors.size else None,
                "bias_m": float(errors.mean()) if errors.size else None,
                "measurements_within_tolerance": sum(r["within_tolerance"] for r in measured),
                "all_agree_but_outside_reference_tolerance": [r["case"] for r in complete
                    if r["span_m"] <= TOLERANCE_M and r["every_result_outside_tolerance"]],
                "by_operator": {}, "window_warnings": {},
            }
            record = summary[site][mode]
            for operator in OPERATORS:
                outcomes = [r for r in measured if r["operator"] == operator.name]
                record["by_operator"][operator.name] = {
                    "measured": len(outcomes),
                    "within_tolerance": sum(r["within_tolerance"] for r in outcomes),
                    "mae_m": float(np.mean([abs(r["difference_m"]) for r in outcomes])) if outcomes else None,
                }
            for label in ("default", "wide"):
                record["window_warnings"][label] = {
                    "outside_flagged": sum(not r["within_tolerance"] and "window sensitivity" in r[f"{label}_flags"] for r in measured),
                    "inside_flagged": sum(r["within_tolerance"] and "window sensitivity" in r[f"{label}_flags"] for r in measured),
                    "incomplete_combinations": sum(r[f"{label}_window_combinations"] < 9 for r in measured),
                }
            reviewed = [r for r in measured if "surface_tolerance_m" in r]
            if reviewed:
                record["surface_review"] = {}
                for label, inside in (("outside", False), ("inside", True)):
                    group_review = [r for r in reviewed if r["within_tolerance"] == inside]
                    flagged = [r for r in group_review if "sensitive" in (
                        r["upper_surface_status"], r["lower_surface_status"],
                    )]
                    record["surface_review"][label] = {
                        "measurements": len(group_review), "flagged": len(flagged),
                        "flagged_without_default_window_warning": sum(
                            "window sensitivity" not in r["default_flags"] for r in flagged
                        ),
                        "insufficient_on_either_surface": sum("insufficient_samples" in (
                            r["upper_surface_status"], r["lower_surface_status"],
                        ) for r in group_review),
                    }
            pairs.extend(group_pairs)
            by_case.extend(cases)
    return summary, pairs, by_case


def matched_changes(rows):
    """Compare each alternative to the cartographic rule on matching cases."""
    summaries = {}
    for site in dict.fromkeys(row["site"] for row in rows):
        measurements = {(r["case"], r["mode"], r["operator"]): r["vs_m"]
                        for r in rows if r["site"] == site and r["status"] == "measured"}
        changes = []
        for case, mode, operator in measurements:
            if mode != "common" or operator == OPERATORS[0].name:
                continue
            keys = [(case, "common", OPERATORS[0].name), (case, "common", operator),
                    (case, "geometry_only", operator), (case, "redrawn", operator)]
            if all(key in measurements for key in keys):
                baseline, *scenarios = [measurements[key] for key in keys]
                changes.append([abs(value - baseline) for value in scenarios])
        fields = ("interpretation_only_m", "geometry_only_m", "combined_m")
        summaries[site] = {"comparisons": len(changes)}
        if changes:
            summaries[site]["median_absolute_change"] = dict(zip(
                fields, np.median(changes, axis=0).tolist(),
            ))
    return summaries


def figure(cases, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 8.2), layout="constrained")
    for ax, site in zip(axes, ("Nura", "Lost River")):
        rows = [r for r in cases if r["mode"] == "redrawn" and r["site"] == site]
        for index, row in enumerate(rows):
            if row["resolved"]:
                ax.hlines(index, row["min_m"], row["max_m"], color="#568697", lw=2.5)
                ax.scatter(row["median_m"], index, s=20, c="#14516b", zorder=3)
            ax.scatter(row["reference_m"], index, s=21, marker="D", c="#ad442c", zorder=3)
        ax.set(yticks=range(len(rows)), yticklabels=[r["case"] for r in rows],
               title=site, xlabel="Separación topográfica o referencia (m)")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].plot([], [], "o-", c="#14516b", label="Rango y mediana de reglas simuladas")
    axes[0].plot([], [], "D", c="#ad442c", label="Referencia publicada")
    fig.legend(loc="outside lower center", ncols=2, frameon=False)
    fig.suptitle("Sensibilidad a decisiones de interpretación y trazado")
    fig.savefig(output / "simulacion.png", dpi=180)
    fig.savefig(output / "simulacion.pdf")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=VALIDATION)
    parser.add_argument("--output", type=Path, default=VALIDATION / "operator_simulation")
    parser.add_argument("--lost-river-archive-windows", action="store_true",
                        help="Use Lost River archived windows as starting geometry (follow-up)")
    parser.add_argument("--surface-tolerance", type=float,
                        help="Optional absolute tolerance (m) for the split-window review")
    args = parser.parse_args()
    if args.surface_tolerance is not None and (
        not np.isfinite(args.surface_tolerance) or args.surface_tolerance <= 0
    ):
        parser.error("--surface-tolerance must be finite and positive")
    args.output.mkdir(parents=True, exist_ok=True)
    cases, reference = inputs(args.data, args.lost_river_archive_windows)
    rows = measure(cases, args.data, args.surface_tolerance)
    summary, pairs, by_case = score(rows, reference)
    write_csv(args.output / "intentos.csv", rows)
    if pairs:
        write_csv(args.output / "pares.csv", pairs)
    else:
        (args.output / "pares.csv").write_text(
            "site,mode,case,operator_a,operator_b,absolute_difference_m,within_tolerance\n",
            encoding="utf-8",
        )
    write_csv(args.output / "casos.csv", by_case)
    figure(by_case, args.output)
    record = {"scarpkit": sk.__version__, "tolerance_m": TOLERANCE_M,
              "python": platform.python_version(), "numpy": np.__version__,
              "morphometry_sha256": hashlib.sha256(Path(sk.__file__).with_name("morphometry.py").read_bytes()).hexdigest(),
              "lost_river_archive_windows": args.lost_river_archive_windows,
              "surface_tolerance_m": args.surface_tolerance,
              "operators": [asdict(operator) for operator in OPERATORS],
              "matched_changes": matched_changes(rows), "results": summary}
    (args.output / "resumen.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} attempts, {sum(r['status'] == 'measured' for r in rows)} measurements")
    for site, modes in summary.items():
        for mode, record in modes.items():
            print(site, mode, {k: v for k, v in record.items() if k not in ("by_operator", "window_warnings")})


if __name__ == "__main__":
    main()
