"""Export a measurement, its input samples and its location together."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from matplotlib.figure import Figure
from qgis.core import (
    QgsFeature,
    QgsField,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant

from .engine import sk


def export_measurement(
    parent, swath, metadata, crs, metrics, upper, lower, *, center, notes,
    window_shift=None, evidence=None, alternatives=(), text=None,
):
    spatial = metrics.spatial_uncertainty
    center_error = metrics.center_uncertainty
    surface = metrics.surface_review
    record = sk.measurement_record(
        swath.distance,
        swath.mean,
        upper,
        lower,
        unit="m",
        source=metadata["dem_file"],
        notes=notes,
        scarp_center=center,
        method=metrics.method,
        window_shift=window_shift,
        elevation_sigma=spatial.elevation_sigma if spatial is not None else None,
        correlation_length=spatial.correlation_length if spatial is not None else None,
        center_sigma=center_error.center_sigma if center_error is not None else None,
        surface_tolerance=surface.tolerance if surface is not None else None,
    )
    record["sampling"] = metadata
    coverage = swath.coverage_summary(upper, lower)
    coverage["valid_samples_per_position"] = swath.valid_sample_counts.tolist()
    record["coverage"] = coverage
    if evidence:
        record["evidence"] = evidence
    if alternatives:
        record["interpretations"] = interpretation_comparison(record, swath, alternatives)
    with TemporaryDirectory(prefix=".scarpkit-", dir=parent) as temp:
        work = Path(temp)
        csv = work / "profile.csv"
        np.savetxt(
            csv,
            np.column_stack(
                (
                    swath.distance,
                    swath.mean,
                    swath.median,
                    swath.std,
                    swath.min,
                    swath.max,
                    swath.valid_sample_counts,
                    np.full(swath.distance.shape, swath.requested_samples_per_position),
                )
            ),
            delimiter=",",
            header="distance,elevation,median,std,min,max,valid_samples,requested_samples",
            comments="",
            fmt="%.17g",
        )
        record["input_csv"] = {
            "name": csv.name,
            "sha256": hashlib.sha256(csv.read_bytes()).hexdigest(),
            "distance_column": "distance",
            "elevation_column": "elevation",
        }
        (work / "measurement.json").write_text(
            json.dumps(record, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
            encoding="utf-8",
        )
        figure = Figure(figsize=(9, 5.4), layout="constrained")
        sk.plot_scarp(
            swath,
            metrics,
            upper,
            lower,
            title=text("Scarp morphometry") if text else "Scarp morphometry",
            ax=figure.subplots(),
            show_windows=True,
            **({"text": text} if text else {}),
        )
        figure.savefig(work / "profile.pdf")
        write_transect(work / "transect.gpkg", crs, metadata, record)
        destination = Path(parent) / work.name[1:]
        work.rename(destination)
    return destination


def interpretation_comparison(record, swath, alternatives):
    entries = []
    for alternative in alternatives:
        entry = sk.measurement_record(
            swath.distance, swath.mean, unit=record["unit"], source=record["source"],
            notes=alternative.notes, **alternative.parameters,
        )
        # All alternatives refer to the profile and software at the root of the report.
        for key in ("profile", "software", "source", "schema_version", "unit"):
            del entry[key]
        entry["name"] = alternative.name
        entry["evidence"] = alternative.evidence
        entry["coverage"] = swath.coverage_summary(
            alternative.parameters["upper_range"], alternative.parameters["lower_range"]
        )
        entries.append(entry)
    values = [record["metrics"]["vertical_separation"],
              *(entry["metrics"]["vertical_separation"] for entry in entries)]
    return {
        "definition": "Observed range across the exported measurement and named alternatives on this profile.",
        "minimum_vs": min(values),
        "maximum_vs": max(values),
        "span": max(values) - min(values),
        "alternatives": entries,
    }


def write_transect(path, crs, metadata, record):
    layer = QgsVectorLayer("LineString", "transect", "memory")
    layer.setCrs(crs)
    metrics = record["metrics"]
    stability = metrics["stability"]
    coverage = record["coverage"]
    affected = [
        name
        for name, region in coverage["regions"].items()
        if name != "profile" and region["incomplete_positions"]
    ]
    data = {
        "dem": metadata["dem_file"],
        "method": metrics["method"],
        "vs_m": metrics["vertical_separation"],
        "fit_se_m": metrics["uncertainty"],
        "sensitivity_min_m": stability["minimum"],
        "sensitivity_max_m": stability["maximum"],
        "width_m": metadata["width_m"],
        "flags": ", ".join(stability["reasons"]),
        "coverage_review": ", ".join(affected),
    }
    if metrics["spatial_uncertainty"] is not None:
        spatial = metrics["spatial_uncertainty"]
        data.update(
            spatial_sd_m=spatial["standard_error"],
            elevation_sigma_m=spatial["elevation_sigma"],
            correlation_length_m=spatial["correlation_length"],
        )
    if metrics["center_uncertainty"] is not None:
        center_error = metrics["center_uncertainty"]
        data.update(
            combined_sd_m=center_error["standard_error"],
            center_sigma_m=center_error["center_sigma"],
            center_gap_probability=center_error["gap_probability"],
            center_review=", ".join(center_error["reasons"]),
        )
    if metrics["surface_review"] is not None:
        surface = metrics["surface_review"]
        data.update(
            surface_tolerance_m=surface["tolerance"],
            upper_half_span_m=surface["upper"]["projection_span"],
            lower_half_span_m=surface["lower"]["projection_span"],
            upper_surface_review=surface["upper"]["status"],
            lower_surface_review=surface["lower"]["status"],
        )
    provider = layer.dataProvider()
    provider.addAttributes(
        [
            QgsField(
                key, QVariant.String if isinstance(value, str) else QVariant.Double
            )
            for key, value in data.items()
        ]
    )
    layer.updateFields()
    feature = QgsFeature(layer.fields())
    feature.setGeometry(
        QgsGeometry.fromPolylineXY(
            [QgsPointXY(*metadata[key]) for key in ("start", "end")]
        )
    )
    feature.setAttributes(list(data.values()))
    if not provider.addFeatures([feature])[0]:
        raise ValueError("Could not create the transect feature.")
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "transect"
    result = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, str(path), QgsProject.instance().transformContext(), options
    )
    if result[0] != QgsVectorFileWriter.WriterError.NoError:
        raise ValueError(f"Could not write GeoPackage. {result[1]}")
