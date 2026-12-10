"""Create a portable record of a measurement from an already extracted profile."""

from __future__ import annotations

import hashlib
import platform
from dataclasses import asdict
from importlib.resources import files

import numpy as np
import scipy

from . import __version__
from .morphometry import ScarpMetrics, measure_scarp


def measurement_record_and_metrics(
    distance,
    elevation,
    upper_range,
    lower_range,
    *,
    unit: str,
    source: str,
    scarp_center=None,
    method="robust",
    stability_tolerance=0.20,
    window_shift=None,
    elevation_sigma=None,
    correlation_length=None,
    center_sigma=None,
    surface_tolerance=None,
    notes="",
    reference_vs=None,
    reference_source=None,
    agreement_tolerance=None,
) -> tuple[dict, ScarpMetrics]:
    """Measure once and return the portable record together with its metrics.

    Accepts the same inputs as :func:`measurement_record`. The metrics object is
    the one the record was built from, so callers that also plot or inspect the
    fits do not measure the profile twice.
    """
    if not unit.strip() or not source.strip():
        raise ValueError("Indica la unidad lineal común y el origen del perfil.")
    compare = any(
        v is not None for v in (reference_vs, reference_source, agreement_tolerance)
    )
    if compare:
        if not reference_source or not reference_source.strip() or reference_vs is None:
            raise ValueError(
                "La comparación requiere separación de referencia y fuente."
            )
        values = (
            [reference_vs]
            if agreement_tolerance is None
            else [reference_vs, agreement_tolerance]
        )
        if not np.isfinite(values).all() or min(values) < 0:
            raise ValueError(
                "La referencia y la tolerancia deben ser magnitudes finitas no negativas."
            )
    x, z = np.asarray(distance, dtype=float), np.asarray(elevation, dtype=float)
    metrics = measure_scarp(
        x,
        z,
        upper_range,
        lower_range,
        scarp_center,
        method=method,
        stability_tolerance=stability_tolerance,
        window_shift=window_shift,
        elevation_sigma=elevation_sigma,
        correlation_length=correlation_length,
        center_sigma=center_sigma,
        surface_tolerance=surface_tolerance,
    )
    result = asdict(metrics)
    if not np.isfinite(metrics.scarp_height):
        result["scarp_height"] = None
    record = {
        "schema_version": 1,
        "source": source,
        "notes": notes,
        "unit": unit,
        "software": {
            "scarpkit": __version__,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "morphometry_sha256": hashlib.sha256(
                files(__package__).joinpath("morphometry.py").read_bytes()
            ).hexdigest(),
        },
        "profile": {
            "distance": x.tolist(),
            "elevation": [float(v) if np.isfinite(v) else None for v in z],
        },
        "parameters": {
            "upper_range": [float(v) for v in upper_range],
            "lower_range": [float(v) for v in lower_range],
            "scarp_center": None if scarp_center is None else float(scarp_center),
            "method": method,
            "stability_tolerance": float(stability_tolerance),
        },
        "metrics": result,
        "uncertainty_definition": "One conditional standard error for the two fitted surfaces at the selected center.",
        "center_range_definition": "Range of separation magnitudes over all centers between the inner window bounds, holding both fitted lines fixed. This is a geometric sensitivity range.",
    }
    if window_shift is not None:
        record["parameters"]["window_shift"] = float(window_shift)
    if surface_tolerance is not None:
        record["parameters"]["surface_tolerance"] = float(surface_tolerance)
        record["surface_review_definition"] = (
            "For each surface, refit retained points in two disjoint distance halves. "
            "The projection span is the range of both partial fits and the nominal fit "
            "at the chosen center. Each half needs at least three retained samples. "
            "The tolerance is an absolute review threshold in the profile's linear unit."
        )
    if elevation_sigma is not None:
        record["parameters"].update(
            elevation_sigma=float(elevation_sigma),
            correlation_length=float(correlation_length),
        )
        record["spatial_uncertainty_definition"] = (
            "One conditional standard deviation of signed surface separation under "
            "Cij = elevation_sigma^2 * exp(-abs(xi-xj)/correlation_length), including "
            "covariance across both windows. Fits, exclusions and center are fixed. "
            "Near zero separation the absolute magnitude is not normally distributed."
        )
    if center_sigma is not None:
        record["parameters"]["center_sigma"] = float(center_sigma)
        record["center_uncertainty_definition"] = (
            "Standard deviation of signed separation with an independent normal "
            "center, fixed fitting windows and retained samples, including spatial "
            "fit covariance and the center/slope interaction. Gaussian center tails "
            "are retained. This standard deviation does not define a normal confidence "
            "interval for the absolute separation."
        )
    if compare:
        difference = metrics.vertical_separation - float(reference_vs)
        record["reference_comparison"] = {
            "source": reference_source,
            "reference_vs": float(reference_vs),
            "difference": difference,
        }
        if agreement_tolerance is not None:
            record["reference_comparison"].update(
                tolerance=float(agreement_tolerance),
                within_tolerance=bool(abs(difference) <= agreement_tolerance),
            )
    return record, metrics


def measurement_record(
    distance,
    elevation,
    upper_range,
    lower_range,
    *,
    unit: str,
    source: str,
    scarp_center=None,
    method="robust",
    stability_tolerance=0.20,
    window_shift=None,
    elevation_sigma=None,
    correlation_length=None,
    center_sigma=None,
    surface_tolerance=None,
    notes="",
    reference_vs=None,
    reference_source=None,
    agreement_tolerance=None,
) -> dict:
    """Compute a measurement and retain the inputs needed to repeat it.

    Distances, elevations and both windows must already use the same linear unit.
    source identifies the survey/DEM and transect. notes can record how surfaces
    were correlated and how the profile was extracted. Nonfinite elevations are
    stored as JSON null. A missing (null) requested center means automatic.
    """
    record, _ = measurement_record_and_metrics(
        distance,
        elevation,
        upper_range,
        lower_range,
        unit=unit,
        source=source,
        scarp_center=scarp_center,
        method=method,
        stability_tolerance=stability_tolerance,
        window_shift=window_shift,
        elevation_sigma=elevation_sigma,
        correlation_length=correlation_length,
        center_sigma=center_sigma,
        surface_tolerance=surface_tolerance,
        notes=notes,
        reference_vs=reference_vs,
        reference_source=reference_source,
        agreement_tolerance=agreement_tolerance,
    )
    return record
