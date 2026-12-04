"""Check the exact blinded ZIP in QGIS without creating a human submission."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from qgis.core import QgsApplication, QgsRasterLayer, QgsVectorLayer


def check(data, work):
    with ZipFile(data / "nura_prueba_operadores.zip") as archive:
        archive.extractall(work)
    with ZipFile(work / "scarpkit_qgis.zip") as archive:
        archive.extractall(work)
    sys.path.insert(0, str(work))

    from scarpkit_qgis.export import export_measurement
    from scarpkit_qgis.raster import Transect, sample_raster
    from scarpkit_qgis.scarpkit import measure_scarp

    failures = []
    for case in sorted((work / "casos").iterdir()):
        archived = json.loads(
            (data / "diagnosticos" / f"{case.name}.json").read_text(encoding="utf-8")
        )
        dem = QgsRasterLayer(str(case / "superficie.tif"), case.name, "gdal")
        guide = QgsVectorLayer(str(case / "guia.gpkg"), "guide", "ogr")
        assert dem.isValid() and guide.isValid()
        line = next(guide.getFeatures()).geometry().asPolyline()
        x1, y1, x2, y2 = line[0].x(), line[0].y(), line[1].x(), line[1].y()
        center = np.array([(x1 + x2) / 2, (y1 + y2) / 2])
        normal = np.array([y2 - y1, x1 - x2])
        direction = normal / np.linalg.norm(normal)
        transect = Transect(
            tuple(center - 8 * direction), tuple(center + 8 * direction), 0.5, 0.1
        )
        swath, metadata, crs = sample_raster(dem, transect, "metres")
        parameters = archived["parameters"]
        z = np.asarray(archived["profile"]["elevation"], dtype=float)
        metrics = measure_scarp(swath.distance, swath.mean, **parameters)
        if not (
            np.allclose(swath.mean, z, equal_nan=True, atol=1e-7, rtol=0)
            and abs(
                metrics.vertical_separation - archived["metrics"]["vertical_separation"]
            )
            < 1e-7
        ):
            failures.append(case.name)
        result = export_measurement(
            work,
            swath,
            metadata,
            crs,
            metrics,
            parameters["upper_range"],
            parameters["lower_range"],
            center=0,
            notes="Software check only.",
        )
        assert {path.name for path in result.iterdir()} == {
            "profile.csv",
            "profile.pdf",
            "measurement.json",
            "transect.gpkg",
        }
        exported = json.loads((result / "measurement.json").read_text(encoding="utf-8"))
        assert (
            abs(
                metrics.vertical_separation - exported["metrics"]["vertical_separation"]
            )
            < 1e-7
        )
        print(f"{case.name}: QGIS {metrics.vertical_separation:.6f} m, four exports")
    assert not failures, f"QGIS/Python disagreement in {failures}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    app = QgsApplication([], True)
    app.initQgis()
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        check(args.data, Path(temp))


if __name__ == "__main__":
    main()
