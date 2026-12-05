"""Check operator exports, then summarize repeatability and external differences."""

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path

import numpy as np
from prepare_nura import DATA, write_csv

import scarpkit as sk

TOLERANCE_M = 0.20


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = stream.readline()
        stream.seek(0)
        delimiter = ";" if ";" in header and "," not in header else ","
        return list(csv.DictReader(stream, delimiter=delimiter))


def verify_report(folder, case, reference):
    path = folder / f"{case}.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    parameters, sampling = report["parameters"], report["sampling"]
    if report["unit"] != "m" or parameters["scarp_center"] is None:
        raise ValueError("Expected metres and a manually chosen center")
    if parameters["method"] != "ols":
        raise ValueError("Expected ordinary least squares")
    if report["software"]["scarpkit"] != sk.__version__:
        raise ValueError("Scarpkit version differs from the scoring environment")
    if sampling["crs"] != "EPSG:32643" or sampling["elevation_band"] != 1:
        raise ValueError("Expected the original Nura grid and elevation band 1")
    if sampling["vertical_input_unit"] != "metres":
        raise ValueError("Expected the native DSM elevation unit in metres")
    for name, expected in (
        ("length_m", 16),
        ("width_m", 0.5),
        ("requested_step_m", 0.1),
    ):
        if not np.isclose(sampling[name], expected, rtol=0, atol=1e-6):
            raise ValueError(f"{name} differs from the fixed protocol")
    start, end = np.asarray(sampling["start"]), np.asarray(sampling["end"])
    if any(point.shape != (2,) or not np.isfinite(point).all() for point in (start, end)):
        raise ValueError("Invalid transect coordinates")
    expected_mid = np.array([float(reference["easting"]), float(reference["northing"])])
    angle = np.deg2rad(float(reference["bearing"]))
    expected_direction = np.array([np.cos(angle), -np.sin(angle)])
    if np.linalg.norm((start + end) / 2 - expected_mid) > 0.001:
        raise ValueError("Transect midpoint differs from the assigned case")
    if np.linalg.norm(end - start - 16 * expected_direction) > 0.001:
        raise ValueError("Transect direction differs from the assigned case")
    actual = sk.measure_scarp(**report["profile"], **parameters)
    if not np.isclose(
        actual.vertical_separation,
        report["metrics"]["vertical_separation"],
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Exported result does not replay")
    regions = report["coverage"]["regions"]
    if any(regions[name]["positions"] <= 0 or regions[name]["incomplete_positions"]
           for name in ("upper_window", "lower_window", "scarp_face")):
        raise ValueError("Incomplete DEM coverage in the measured section")
    return actual


def score(submissions, references):
    attempts, pairs, agreements = [], [], {}
    for folder in sorted(submissions.iterdir()):
        if not folder.is_dir():
            continue
        submitted = read_csv(folder / "registro.csv")
        rows = {row["caso"]: row for row in submitted}
        if len(rows) != len(submitted) or rows.keys() - references.keys():
            raise ValueError(f"Duplicate or unknown case in {folder.name}")
        for case, reference in references.items():
            row = rows.get(case, {})
            status = (row.get("estado") or "").strip().lower()
            description = (row.get("observaciones") or "").strip()
            if status == "abstencion" and not description:
                status = "abstencion_sin_motivo"
            elif status and status not in ("abstencion", "medido"):
                status = "invalid_status"
            attempt = {
                "operator": folder.name,
                "case": case,
                "sector": reference["sector"],
                "status": status or "missing",
                "notes": description,
            }
            if status == "medido":
                try:
                    result = verify_report(folder, case, reference)
                except (ValueError, OSError, KeyError, TypeError) as exc:
                    attempt.update(status="invalid_export", error=str(exc))
                else:
                    measured = result.vertical_separation
                    difference = measured - float(reference["field_vertical_m"])
                    attempt.update(
                        status="verified",
                        vs_m=measured,
                        field_difference_m=difference,
                        within_tolerance=abs(difference) <= TOLERANCE_M,
                        center_m=result.scarp_center,
                    )
                    agreements.setdefault(case, []).append((folder.name, measured))
            attempts.append(attempt)
    for case, results in agreements.items():
        for (a, first), (b, second) in combinations(results, 2):
            delta = abs(first - second)
            pairs.append(
                {
                    "case": case,
                    "sector": references[case]["sector"],
                    "operator_a": a,
                    "operator_b": b,
                    "absolute_difference_m": delta,
                    "within_tolerance": delta <= TOLERANCE_M,
                }
            )
    return attempts, pairs


def summarize_cases(attempts):
    for case in dict.fromkeys(row["case"] for row in attempts):
        rows = [row for row in attempts if row["case"] == case]
        values = [row["vs_m"] for row in rows if row["status"] == "verified"]
        span = max(values) - min(values) if len(values) >= 2 else None
        yield {
            "case": case,
            "sector": rows[0]["sector"],
            "assigned": len(rows),
            "verified": len(values),
            "abstentions": sum(row["status"].startswith("abstencion") for row in rows),
            "missing": sum(row["status"] == "missing" for row in rows),
            "invalid": sum(row["status"].startswith("invalid") for row in rows),
            "span_m": span,
            "within_tolerance": span <= TOLERANCE_M if span is not None else None,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submissions", type=Path)
    parser.add_argument("--crops", type=Path, default=DATA / "crops.csv")
    parser.add_argument("--output", type=Path, default=DATA / "evaluacion_operadores")
    args = parser.parse_args()
    references = {
        r["case"]: r for r in read_csv(args.crops) if r["status"] == "cropped"
    }
    attempts, pairs = score(args.submissions, references)
    if not attempts:
        raise ValueError("No operator submission directories were found")
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "intentos.csv", attempts)
    write_csv(args.output / "casos.csv", list(summarize_cases(attempts)))
    pair_path = args.output / "pares.csv"
    if pairs:
        write_csv(pair_path, pairs)
    else:
        pair_path.write_text(
            "case,sector,operator_a,operator_b,absolute_difference_m,within_tolerance\n",
            encoding="utf-8",
        )
    digest = []
    for sector in sorted({r["sector"] for r in attempts}):
        rows = [r for r in attempts if r["sector"] == sector]
        measured = [r for r in rows if r["status"] == "verified"]
        du = np.array([r["field_difference_m"] for r in measured])
        differences = [
            r["absolute_difference_m"] for r in pairs if r["sector"] == sector
        ]
        digest.append(
            {
                "sector": sector,
                "assigned": len(rows),
                "verified": len(measured),
                "bias_vs_field_m": float(du.mean()) if du.size else None,
                "mae_vs_field_m": float(abs(du).mean()) if du.size else None,
                "within_tolerance": sum(r["within_tolerance"] for r in measured),
                "operator_pairs": len(differences),
                "median_operator_delta_m": float(np.median(differences))
                if differences
                else None,
                "max_operator_delta_m": max(differences, default=None),
            }
        )
    write_csv(args.output / "resumen.csv", digest)
    print(
        f"{sum(r['status'] == 'verified' for r in attempts)}/{len(attempts)} "
        f"verified measurements, {len(pairs)} paired differences."
    )


if __name__ == "__main__":
    main()
