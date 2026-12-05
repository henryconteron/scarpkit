"""Replay one redrawn transect per site and simulated operator in packaged QGIS."""

import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from qgis.core import Qgis, QgsApplication, QgsRasterLayer, QgsVectorLayer

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dist/validation"
ATOL = 1e-6


def replay(rows, data, output):
    from scarpkit_qgis.engine import sk
    from scarpkit_qgis.export import export_measurement
    from scarpkit_qgis.raster import Transect, sample_raster

    results = []
    for row in rows:
        layer = QgsRasterLayer(str(data / row["dem_path"]), row["case"], "gdal")
        if not layer.isValid() or layer.crs().authid() != f"EPSG:{row['epsg']}":
            raise ValueError(f"Unexpected raster or CRS for {row['case']}")
        transect = Transect(
            (float(row["start_e"]), float(row["start_n"])),
            (float(row["end_e"]), float(row["end_n"])),
            float(row["width_m"]), float(row["step_m"]),
        )
        swath, metadata, crs = sample_raster(layer, transect, "metres")
        upper = float(row["upper_start_m"]), float(row["upper_end_m"])
        lower = float(row["lower_start_m"]), float(row["lower_end_m"])
        center = float(row["requested_center_m"]) if row["requested_center_m"] else None
        shift = float(row["wide_shift_m"])
        tolerance = float(row["surface_tolerance_m"]) if row.get("surface_tolerance_m") else None
        metrics = sk.measure_scarp(swath.distance, swath.mean, upper, lower,
                                   scarp_center=center, method=row["method"], window_shift=shift,
                                   surface_tolerance=tolerance)
        parent = output / f"{row['case']}_{row['operator']}"
        parent.mkdir(exist_ok=True)
        result = export_measurement(
            parent, swath, metadata, crs, metrics, upper, lower, center=center,
            notes="Simulated operator scenario with archived DSM. Validation replay.",
            window_shift=shift,
        )
        if {p.name for p in result.iterdir()} != {
            "profile.csv", "profile.pdf", "measurement.json", "transect.gpkg"
        }:
            raise AssertionError("Incomplete QGIS export")
        record = json.loads((result / "measurement.json").read_text(encoding="utf-8"))
        check = sk.measure_scarp(**record["profile"], **record["parameters"])
        vector = QgsVectorLayer(str(result / "transect.gpkg"), "exported transect", "ogr")
        feature = next(vector.getFeatures())
        if not np.isclose(float(feature["vs_m"]), check.vertical_separation, atol=ATOL, rtol=0):
            raise AssertionError("Exported GeoPackage separation differs from JSON replay")
        delta = abs(check.vertical_separation - float(row["vs_m"]))
        if delta > ATOL or not np.isclose(check.scarp_center, float(row["measured_center_m"]), atol=ATOL, rtol=0):
            raise AssertionError(f"QGIS/Python discrepancy for {row['case']} {row['operator']}: {delta:.3g} m")
        if tolerance is not None:
            for side in ("upper", "lower"):
                review = getattr(check.surface_review, side)
                expected = row[f"{side}_half_span_m"]
                if expected:
                    assert np.isclose(review.projection_span, float(expected), atol=ATOL, rtol=0)
                else:
                    assert review.projection_span is None
                assert review.status == row[f"{side}_surface_status"]
                assert feature[f"{side}_surface_review"] == review.status
        results.append({"site": row["site"], "case": row["case"], "operator": row["operator"],
                        "vs_python_m": float(row["vs_m"]), "vs_qgis_m": check.vertical_separation,
                        "absolute_difference_m": delta})
    return {"version": sk.__version__, "qgis_version": Qgis.QGIS_VERSION,
            "tolerance_m": ATOL, "reproduced": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--attempts", type=Path, default=DATA / "operator_simulation/intentos.csv")
    parser.add_argument("--plugin", type=Path, default=ROOT / "dist/scarpkit_qgis.zip")
    parser.add_argument("--output", type=Path, default=DATA / "operator_simulation/qgis")
    args = parser.parse_args()
    selected = {}
    with args.attempts.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["mode"] == "redrawn" and row["status"] == "measured":
                selected.setdefault((row["site"], row["operator"]), row)
    if len(selected) != 10:
        raise ValueError(f"Expected a measured row for each site and operator, got {len(selected)}")
    args.output.mkdir(parents=True, exist_ok=True)
    app = QgsApplication([], False)
    app.initQgis()
    with TemporaryDirectory() as folder, ZipFile(args.plugin) as archive:
        archive.extractall(folder)
        sys.path.insert(0, folder)
        result = replay(selected.values(), args.data, args.output)
    result["plugin_sha256"] = hashlib.sha256(args.plugin.read_bytes()).hexdigest()
    (args.output / "resumen.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    worst = max(r["absolute_difference_m"] for r in result["reproduced"])
    print(f"{len(selected)} QGIS scenarios replayed; max Python difference {worst:.3g} m")


if __name__ == "__main__":
    main()
