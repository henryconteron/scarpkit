"""Portable sessions for sampled QGIS transects, including unfinished picks."""
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from qgis.core import QgsCoordinateReferenceSystem

from .engine import sk
from .raster import ELEVATION_UNITS
from .review import Interpretation, ProfileReview

SWATH_STATISTICS = ("median", "std", "min", "max")
ARRAYS = ("distance", "mean", *SWATH_STATISTICS, "valid_sample_counts")
OPTIONS = ("slope_scale", "window_shift", "surface_tolerance", "elevation_sigma", "correlation_length", "center_sigma")
PARAMETERS = {"upper_range", "lower_range", "scarp_center", "method", "stability_tolerance", "fit_scarp_face", *OPTIONS}


def encode_arrays(swath, names):
    arrays = {}
    for name in names:
        values = getattr(swath, name)
        arrays[name] = np.where(np.isfinite(values), values.astype(object), None).tolist()
    return arrays


def encode(profile):
    swath, review = profile["swath"], profile["review"]
    return {
        **{k: v for k, v in profile.items() if k not in ("swath", "review", "crs")},
        "samples": encode_arrays(swath, ARRAYS), "requested": swath.requested_samples_per_position,
        "notes": review.notes, "evidence": review.evidence,
        "alternatives": [
            {"name": a.name, "parameters": a.parameters, "notes": a.notes, "evidence": a.evidence}
            for a in review.alternatives
        ],
    }


def save_session(path, profiles, active):
    destination = Path(path)
    temp = None
    try:
        with NamedTemporaryFile("w", dir=destination.parent, delete=False, encoding="utf-8") as f:
            temp = Path(f.name)
            json.dump({"format": "scarpkit-session", "version": 1, "software": sk.__version__,
                       "active": active, "profiles": [encode(p) for p in profiles]},
                      f, ensure_ascii=False, allow_nan=False)
        os.replace(temp, destination)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def archived_statistics(path, record):
    if "input_csv" not in record:
        if "swath_statistics" in record:
            return {k: record["swath_statistics"][k] for k in SWATH_STATISTICS}
        # With at most one valid sample, all four statistics are determined exactly.
        if max(record["coverage"]["valid_samples_per_position"], default=0) <= 1:
            mean = record["profile"]["elevation"]
            return {"median": mean, "min": mean, "max": mean,
                    "std": [None if v is None else 0.0 for v in mean]}
        raise ValueError("This older JSON lacks swath statistics. Open the original session or the archived measurement.json with its profile.csv.")
    csv = path.with_name("profile.csv")
    if not csv.is_file():
        raise ValueError("Place the original profile.csv beside measurement.json and open it again.")
    if hashlib.sha256(csv.read_bytes()).hexdigest() != record["input_csv"]["sha256"]:
        raise ValueError("The profile.csv checksum differs from the archived measurement.")
    table = np.atleast_1d(np.genfromtxt(csv, delimiter=",", names=True))
    if any(
        not np.array_equal(table[col], np.asarray(record["profile"][col], float), equal_nan=True)
        for col in ("distance", "elevation")
    ):
        raise ValueError("The CSV and measurement profile differ.")
    coverage = record["coverage"]
    if (not np.array_equal(table["valid_samples"], coverage["valid_samples_per_position"])
            or not np.all(table["requested_samples"] == coverage["requested_samples_per_position"])):
        raise ValueError("The CSV and measurement coverage differ.")
    return {k: table[k] for k in SWATH_STATISTICS}


def from_measurement(path, record):
    if "sampling" not in record or "coverage" not in record:
        raise ValueError("Choose a QGIS measurement or a scarpkit session.")
    if record["unit"] != "m":
        raise ValueError("Expected a QGIS measurement in metres.")
    coverage = record["coverage"]
    statistics = archived_statistics(path, record)
    meta = dict(record["sampling"])
    meta.pop("projection_center", None)
    comparisons = record.get("interpretations", {})
    if not isinstance(comparisons, dict):
        raise TypeError("Invalid archived interpretations.")
    return {
        "sampling": meta, "source": "", "parameters": record["parameters"],
        "samples": {"distance": record["profile"]["distance"], "mean": record["profile"]["elevation"],
                    "valid_sample_counts": coverage["valid_samples_per_position"], **statistics},
        "requested": coverage["requested_samples_per_position"],
        "notes": record.get("notes", ""), "evidence": record.get("evidence", {}),
        "alternatives": comparisons.get("alternatives", []),
    }


def decode(raw):
    if not isinstance(raw, dict):
        raise TypeError("Expected a saved profile.")
    meta, p = raw["sampling"], raw["parameters"]
    if not isinstance(meta, dict) or not isinstance(p, dict):
        raise TypeError("Invalid sampling or measurement settings.")
    station = raw.get("station_percent", 100 * meta.get("station_fraction", 0.5))
    length = raw.get("setup_length", meta["length_m"])
    selection, fault_id = raw.get("selection", "upper"), raw.get("fault_id", "")
    if (not np.isscalar(station) or not 0 <= station <= 100 or not np.isscalar(length)
            or not np.isfinite(length) or length <= 0 or selection not in ("upper", "lower", "center")
            or not isinstance(fault_id, str)):
        raise ValueError("Invalid saved profile controls.")
    crs = QgsCoordinateReferenceSystem()
    if not crs.createFromWkt(meta["crs_wkt"]) or meta["vertical_input_unit"] not in ELEVATION_UNITS:
        raise ValueError("Invalid profile CRS or elevation unit.")
    if not isinstance(meta["dem_file"], str) or not isinstance(raw["source"], str):
        raise TypeError("Invalid DEM source.")
    for key in ("width_m", "requested_step_m", "length_m", "azimuth_grid_deg", "horizontal_unit_to_m"):
        if not isinstance(meta[key], (int, float)) or not np.isfinite(meta[key]):
            raise ValueError("Invalid sampling geometry.")
    if min(meta["requested_step_m"], meta["length_m"], meta["horizontal_unit_to_m"]) <= 0 or meta["width_m"] < 0:
        raise ValueError("Invalid sampling distances.")
    if "pixel_size_m" not in meta:
        meta["pixel_size_m"] = [v * meta["horizontal_unit_to_m"] for v in meta["pixel_size"]]
    for pair in (meta["start"], meta["end"], meta["pixel_size_m"]):
        if np.shape(pair) != (2,) or not np.all(np.isfinite(pair)):
            raise ValueError("Invalid transect coordinates or pixel size.")
    if np.array_equal(meta["start"], meta["end"]):
        raise ValueError("The saved transect endpoints coincide.")
    if min(meta["pixel_size_m"]) <= 0:
        raise ValueError("Invalid transect coordinates or pixel size.")
    # QSpinBox represents band numbers with a signed C++ int.
    if type(meta["elevation_band"]) is not int or not 1 <= meta["elevation_band"] <= 2**31 - 1:
        raise ValueError("Invalid DEM band.")
    arrays = {k: np.asarray(raw["samples"][k], dtype=float) for k in ARRAYS}
    x = arrays["distance"]
    if (x.ndim != 1 or len(x) < 2 or not np.isfinite(x).all() or np.any(np.diff(x) <= 0)
            or any(a.shape != x.shape or np.isinf(a).any() for a in arrays.values())):
        raise ValueError("Invalid profile samples.")
    # The map projection uses the midpoint and length, whereas the fits use
    # the saved distances. A different reference would silently move the pick.
    dx, dy = np.subtract(meta["end"], meta["start"], dtype=float)
    map_length = np.hypot(dx, dy) * meta["horizontal_unit_to_m"]
    if not np.allclose([map_length, -2 * x[0], 2 * x[-1]], meta["length_m"], rtol=1e-9, atol=1e-6):
        raise ValueError("The sampled profile and the transect geometry disagree.")
    counts, requested = arrays["valid_sample_counts"], raw["requested"]
    if (type(requested) is not int or requested < 1 or not np.isfinite(counts).all()
            or np.any((counts != np.floor(counts)) | (counts < 0) | (counts > requested))
            or any(not np.array_equal(counts > 0, np.isfinite(arrays[k])) for k in ARRAYS[1:-1])):
        raise ValueError("Invalid sample coverage.")
    # Summation may move the mean a few ulps beyond the limits on a flat swath.
    tolerance = 1e-10 * np.maximum(1., np.maximum(abs(arrays["min"]), abs(arrays["max"])))
    if (np.any(arrays["mean"] < arrays["min"] - tolerance)
            or np.any(arrays["mean"] > arrays["max"] + tolerance)
            or np.any(arrays["std"] < 0) or np.any(arrays["median"] < arrays["min"])
            or np.any(arrays["median"] > arrays["max"])):
        raise ValueError("Invalid swath statistics.")
    arrays["valid_sample_counts"] = counts.astype(int)
    swath = sk.SwathProfile(**arrays, width=meta["width_m"], azimuth_deg=meta["azimuth_grid_deg"],
                            requested_samples_per_position=requested, unit="m")
    for key in ("upper_range", "lower_range"):
        bounds = p.get(key)
        if bounds is not None and (np.shape(bounds) != (2,) or not np.isfinite(bounds).all()
                                   or bounds[0] >= bounds[1]):
            raise ValueError("Invalid fitting window.")
    if (p.keys() - PARAMETERS or p["method"] not in ("ols", "robust")
            or p.get("stability_tolerance", 0.2) != 0.2):
        raise ValueError("Unsupported fitting settings.")
    for key in (*OPTIONS, "scarp_center"):
        if p.get(key) is not None and (type(p[key]) not in (float, int) or not np.isfinite(p[key])):
            raise ValueError("Invalid measurement setting.")
    if type(p.get("fit_scarp_face", False)) is not bool or (p.get("slope_scale") is not None and p["slope_scale"] <= 0):
        raise ValueError("Invalid face analysis settings.")
    def checked_review(item):
        evidence, notes = item.get("evidence", {}), item.get("notes", "")
        if not isinstance(evidence, dict) or not all(isinstance(v, str) for v in evidence.values()) or not isinstance(notes, str):
            raise ValueError("Invalid review text.")
        return evidence, notes
    evidence, notes = checked_review(raw)
    review = ProfileReview(evidence=evidence, notes=notes)
    if not isinstance(raw["alternatives"], list):
        raise TypeError("Expected a list of saved alternatives.")
    names = {"current"}
    for alt in raw["alternatives"]:
        if not isinstance(alt, dict):
            raise TypeError("Expected a saved alternative.")
        name = alt["name"]
        if not isinstance(name, str) or not name.strip() or name.strip().casefold() in names:
            raise ValueError("Each alternative must have a distinct name.")
        names.add(name.strip().casefold())
        params = alt["parameters"]
        if (not isinstance(params, dict) or params.keys() - PARAMETERS
                or type(params.get("fit_scarp_face", False)) is not bool):
            raise ValueError("Unsupported fitting settings.")
        metrics = sk.measure_scarp(x, swath.mean, **params)
        evidence, notes = checked_review(alt)
        review.alternatives.append(Interpretation(name, alt["parameters"], metrics, evidence, notes))
    return {"sampling": meta, "source": raw["source"], "parameters": p, "review": review,
                "swath": swath, "crs": crs, "selection": selection, "station_percent": station, "setup_length": length, "fault_id": fault_id}


def archived_differences(saved, current, alternatives):
    """Compare the archived values with the actual fits restored in the panel."""
    fields = (("vertical_separation", "Vs"), ("scarp_height", "H"),
              ("max_slope_deg", "θmax"), ("uncertainty", "SE"), ("scarp_center", "C"))
    results = [current, *(alt.metrics for alt in alternatives)]
    differences = []
    for index, (record, metrics) in enumerate(zip(saved, results), 1):
        if record is None:
            continue  # Old profiles without archived metrics cannot be compared.
        for key, symbol in fields:
            value = record.get(key)
            actual = getattr(metrics, key, None)
            if (key == "scarp_height" and key in record and value is None
                    and actual is not None and not math.isfinite(actual)):
                continue
            if (actual is not None and type(value) in (int, float)
                    and math.isclose(actual, value, rel_tol=1e-9, abs_tol=1e-9)):
                continue
            differences.append(f"{symbol} [{index}]")
    return differences


def read_session(path, *, audit=None):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError("Expected a scarpkit session or QGIS measurement.")
    if data.get("format") == "scarpkit-session":
        if type(data.get("version")) is not int or data["version"] != 1:
            raise ValueError("Unsupported session version.")
        profiles, active = data["profiles"], data["active"]
    else:
        profiles, active = [from_measurement(path, data)], 0
    if not isinstance(profiles, list) or type(active) is not int or not 0 <= active < len(profiles):
        raise ValueError("Invalid active profile.")
    states = [decode(p) for p in profiles]
    if audit is not None:
        software = data.get("software")
        version = software.get("scarpkit") if isinstance(software, dict) else software
        audit["version"] = version if isinstance(version, str) else None
        audit["metrics"] = []
        if data.get("format") != "scarpkit-session":
            for entry in [data, *profiles[0]["alternatives"]]:
                metrics = entry.get("metrics")
                if metrics is not None and not isinstance(metrics, dict):
                    raise ValueError("Invalid measurement setting.")
                audit["metrics"].append(metrics)
    return states, active
