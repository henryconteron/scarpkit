"""Portable sessions for sampled QGIS transects, including unfinished picks."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from qgis.core import QgsCoordinateReferenceSystem

from .engine import sk
from .raster import ELEVATION_UNITS
from .review import Interpretation, ProfileReview

ARRAYS = ("distance", "mean", "median", "std", "min", "max", "valid_sample_counts")
OPTIONS = ("window_shift", "surface_tolerance", "elevation_sigma", "correlation_length", "center_sigma")


def encode(profile):
    swath, review = profile["swath"], profile["review"]
    arrays = {}
    for name in ARRAYS:
        values = getattr(swath, name)
        arrays[name] = np.where(np.isfinite(values), values.astype(object), None).tolist()
    return {
        **{k: v for k, v in profile.items() if k not in ("swath", "review", "crs")},
        "samples": arrays, "requested": swath.requested_samples_per_position,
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


def from_measurement(path, record):
    # Old QGIS exports store the envelopes in a companion CSV.
    csv = path.with_name("profile.csv")
    if hashlib.sha256(csv.read_bytes()).hexdigest() != record["input_csv"]["sha256"]:
        raise ValueError("The profile.csv checksum differs from the archived measurement.")
    table = np.genfromtxt(csv, delimiter=",", names=True, ndmin=1)
    if record["unit"] != "m" or any(
        not np.array_equal(table[col], np.asarray(record["profile"][col], float), equal_nan=True)
        for col in ("distance", "elevation")
    ):
        raise ValueError("The CSV and measurement profile differ.")
    coverage = record["coverage"]
    if (not np.array_equal(table["valid_samples"], coverage["valid_samples_per_position"])
            or not np.all(table["requested_samples"] == coverage["requested_samples_per_position"])):
        raise ValueError("The CSV and measurement coverage differ.")
    meta = dict(record["sampling"])
    meta.pop("projection_center", None)
    comparisons = record.get("interpretations", {})
    if not isinstance(comparisons, dict):
        raise TypeError("Invalid archived interpretations.")
    return {
        "sampling": meta, "source": "", "parameters": record["parameters"],
        "samples": {name: table[col] for name, col in zip(ARRAYS, (
            "distance", "elevation", "median", "std", "min", "max", "valid_samples"))},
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
    if type(meta["elevation_band"]) is not int or meta["elevation_band"] < 1:
        raise ValueError("Invalid DEM band.")
    arrays = {k: np.asarray(raw["samples"][k], dtype=float) for k in ARRAYS}
    x = arrays["distance"]
    if (x.ndim != 1 or len(x) < 2 or not np.isfinite(x).all() or np.any(np.diff(x) <= 0)
            or any(a.shape != x.shape or np.isinf(a).any() for a in arrays.values())):
        raise ValueError("Invalid profile samples.")
    counts, requested = arrays["valid_sample_counts"], raw["requested"]
    if (type(requested) is not int or requested < 1 or not np.isfinite(counts).all()
            or np.any((counts != np.floor(counts)) | (counts < 0) | (counts > requested))
            or any(not np.array_equal(counts > 0, np.isfinite(arrays[k])) for k in ARRAYS[1:-1])):
        raise ValueError("Invalid sample coverage.")
    arrays["valid_sample_counts"] = counts.astype(int)
    swath = sk.SwathProfile(**arrays, width=meta["width_m"], azimuth_deg=meta["azimuth_grid_deg"],
                            requested_samples_per_position=requested, unit="m")
    for key in ("upper_range", "lower_range"):
        bounds = p.get(key)
        if bounds is not None and (np.shape(bounds) != (2,) or not np.isfinite(bounds).all()
                                   or bounds[0] >= bounds[1]):
            raise ValueError("Invalid fitting window.")
    if p["method"] not in ("ols", "robust") or p.get("stability_tolerance", 0.2) != 0.2:
        raise ValueError("Unsupported fitting settings.")
    for key in (*OPTIONS, "scarp_center"):
        if p.get(key) is not None and (type(p[key]) not in (float, int) or not np.isfinite(p[key])):
            raise ValueError("Invalid measurement setting.")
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
        metrics = sk.measure_scarp(x, swath.mean, **alt["parameters"])
        evidence, notes = checked_review(alt)
        review.alternatives.append(Interpretation(name, alt["parameters"], metrics, evidence, notes))
    return {"sampling": meta, "source": raw["source"], "parameters": p, "review": review,
                "swath": swath, "crs": crs, "selection": selection, "station_percent": station, "setup_length": length, "fault_id": fault_id}


def read_session(path):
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
    return [decode(p) for p in profiles], active
