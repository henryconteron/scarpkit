"""Reproduce targeted method checks against the source revisions in the report.

Run from the checkout with scarpkit, NumPy and pandas installed. External source
snapshots stay in dist/tool_comparison. Only SPARTA's find_scarp is executed.
The other external checks evaluate the mathematical expressions read in source.
"""

import hashlib
import importlib.util
import json
import platform
import subprocess
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

import scarpkit as sk

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dist/tool_comparison"
REVISIONS = {
    "sparta": "d64197d4f141269ef011525a78da5acde9d04aca",
    "MCSST_2019": "ac2ba7fc2fed1e1321029ea253f7914963cd840b",
    "FaultVerticalSeparation": "78ab01cba72fd11f6a189c251b1872ceacc55b85",
    "LaDiCaoz_v2": "89a433db5ce8c38dce9948286f55ad1bb8bb74ee",
}


def sampling_check():
    path = DATA / "sparta_git/scripts/find_scarp.py"
    spec = importlib.util.spec_from_file_location("sparta_find_review", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = []
    for step in (1.0, 5.0):
        x = np.arange(0, 401, step)
        z = 100 - np.tan(np.deg2rad(20)) * np.clip(x - 100, 0, 200)
        frame = pd.DataFrame({"dist": x, "elevation_smooth": z})
        found, crest, base = module.find_scarp(frame, 30, 5)
        rows.append({
            "spacing_m": step,
            "physical_face_slope_deg": 20,
            "requested_slope_threshold_deg": 30,
            "flagged_samples": int(found.scarp.sum()),
            "crest_m": crest,
            "base_m": base,
            "max_difference_used_as_slope": float(found.dzdx.max()),
        })
    assert rows[0]["flagged_samples"] == 0
    assert rows[1]["flagged_samples"] == 1
    return rows


def covariance_check():
    # Independent draws in MCSST's revised notebook discard this cross term.
    notebook = DATA / "MCSST_2019_git/JupyterNotebook/MCSST_jupyternotebook_revised.ipynb"
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    code = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "code")
    assert "HW_fit.bse[1]" in code and "HW_fit.bse[0]" in code
    x = np.linspace(100, 200, 101)
    design = np.column_stack((np.ones(x.size), x))
    covariance = np.linalg.inv(design.T @ design) * 0.1**2
    x0 = float(x.mean())
    vector = np.array([1.0, x0])
    joint_sd = np.sqrt(vector @ covariance @ vector)
    independent_sd = np.sqrt(covariance[0, 0] + x0**2 * covariance[1, 1])
    centered = np.column_stack((np.ones(x.size), x - x0))
    centered_sd = np.sqrt(np.linalg.inv(centered.T @ centered)[0, 0] * 0.1**2)
    assert np.isclose(joint_sd, centered_sd)
    return {
        "execution": "algebraic consequence of independent coefficient sampling",
        "center_m": x0,
        "joint_prediction_sd_m": float(joint_sd),
        "independent_prediction_sd_m": float(independent_sd),
        "independent_to_joint_ratio": float(independent_sd / joint_sd),
        "centered_prediction_sd_m": float(centered_sd),
    }


def intercept_check():
    source = (DATA / "auto_throw/M2_site_offsets.m").read_text(encoding="latin1")
    assert "sigma_b = ((sigma^2)/Delta_prime)*sum(x.^2)" in source
    assert "sigma_b_left*randn(1)" in source
    rows = []
    for scale in (1.0, 10.0):
        x = np.arange(11.0) * scale
        sigma = 0.1 * scale
        delta = x.size * np.sum(x**2) - np.sum(x)**2
        expression = sigma**2 / delta * np.sum(x**2)
        rows.append({
            "linear_unit_scaling": scale,
            "expression_used_as_sd": float(expression),
            "correct_intercept_sd": float(np.sqrt(expression)),
        })
    assert np.isclose(rows[1]["expression_used_as_sd"] / rows[0]["expression_used_as_sd"], 100)
    return {
        "execution": "source expression evaluated independently, MATLAB workflow unexecuted",
        "rows": rows,
    }


def oversampling_check():
    # Interpolation adds no observations. OLS SE still counts the extra samples.
    native = np.arange(-40.0, 41.0)
    z = 100 + np.clip(3 - native / 2, 0, 6) + 0.12 * np.sin(native / 3)
    rows = []
    for step in (1.0, 0.1):
        x = np.linspace(-40, 40, round(80 / step) + 1)
        metrics = sk.measure_scarp(
            x, np.interp(x, native, z), (-32, -12), (12, 32),
            scarp_center=0, method="ols",
        )
        rows.append({
            "spacing_m": step,
            "separation_m": metrics.vertical_separation,
            "conditional_se_m": metrics.uncertainty,
            "upper_fit_samples": metrics.upper_fit.retained,
        })
    return {
        "execution": "scarpkit on the same information with added linear interpolation",
        "rows": rows,
        "coarse_to_dense_se_ratio": rows[0]["conditional_se_m"] / rows[1]["conditional_se_m"],
    }


def main():
    snapshots = {}
    for name, expected in REVISIONS.items():
        folder = DATA / (name + "_git")
        revision = subprocess.check_output(["git", "-C", str(folder), "rev-parse", "HEAD"], text=True).strip()
        if revision != expected:
            raise ValueError(f"Source revision changed for {name}: {revision}")
        snapshots[name] = revision
    archive = ROOT / "dist/validation/auto_throw/Auto_Throw_code_2025.zip"
    digest = hashlib.md5(archive.read_bytes(), usedforsecurity=False).hexdigest()
    if digest != "d051be22c7d691e20d29146334e08ad2":
        raise ValueError("Auto_Throw archive differs from the published snapshot")
    with ZipFile(archive) as original:
        member = "Auto_Throw_code_2025/Auto_Throw_code_2025/Auto_Throw_functions/M2_site_offsets.m"
        if original.read(member) != (DATA / "auto_throw/M2_site_offsets.m").read_bytes():
            raise ValueError("Extracted Auto_Throw source differs from its archive")
    inspected = {
        "sparta": "scripts/find_scarp.py",
        "MCSST_2019": "JupyterNotebook/MCSST_jupyternotebook_revised.ipynb",
        "FaultVerticalSeparation": "CALCULATE_SCARP_HEIGHT/line_fitting.m",
        "LaDiCaoz_v2": "LaDiCaoz_2v2.mlapp",
    }
    source_hashes = {}
    for name, relative in inspected.items():
        folder = DATA / (name + "_git")
        content = (folder / relative).read_bytes()
        recorded = subprocess.check_output(["git", "-C", str(folder), "show", "HEAD:" + relative])
        # Git may convert text line endings in a Windows checkout.
        if content.replace(b"\r\n", b"\n") != recorded.replace(b"\r\n", b"\n"):
            raise ValueError(f"Inspected source modified in {name}")
        source_hashes[name] = hashlib.sha256(recorded).hexdigest()
    results = {
        "scarpkit_version": sk.__version__,
        "scarpkit_revision": subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip(),
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "source_revisions": snapshots,
        "inspected_git_blob_sha256": source_hashes,
        "auto_throw_archive_md5": digest,
        "sparta_sampling": sampling_check(),
        "mcsst_coefficient_covariance": covariance_check(),
        "auto_throw_intercept_scale": intercept_check(),
        "scarpkit_interpolation_se": oversampling_check(),
    }
    path = Path(__file__).with_name("results.json")
    path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
