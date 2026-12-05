"""Independently verify propagation of center and correlated surface errors."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import scarpkit as sk

ROOT = Path(__file__).resolve().parents[1]


def main():
    x = np.arange(-40.0, 41.0)
    z = np.where(x < 0, 100 + 0.1 * x, 94 - 0.15 * x)
    upper, lower, center = (-32, -12), (12, 32), 1.0
    sigma, length = 0.12, 4.0
    weights = np.zeros((2, x.size))
    for interval, sign in ((upper, 1), (lower, -1)):
        take = (x >= interval[0]) & (x <= interval[1])
        design = np.column_stack((np.ones(take.sum()), x[take] - center))
        weights[:, take] = sign * np.linalg.solve(design.T @ design, design.T)
    covariance = sigma**2 * np.exp(-abs(x[:, None] - x[None, :]) / length)
    coefficients = weights @ z
    joint_covariance = weights @ covariance @ weights.T
    rng = np.random.default_rng(915)
    draws = rng.multivariate_normal(coefficients, joint_covariance, 150000)
    rows = []
    for center_sd in (0, 0.5, 1, 2, 5, 10):
        measured = sk.measure_scarp(
            x, z, upper, lower, scarp_center=center, method="ols",
            elevation_sigma=sigma, correlation_length=length, center_sigma=center_sd,
        )
        result = measured.center_uncertainty
        gaps = draws[:, 0] + draws[:, 1] * rng.normal(0, center_sd, draws.shape[0])
        row = {
            "center_sigma_m": center_sd,
            "fixed_center_spatial_sd_m": measured.spatial_uncertainty.standard_error,
            "position_sd_m": result.position_standard_error,
            "interaction_sd_m": result.interaction_standard_error,
            "combined_sd_m": result.standard_error,
            "simulated_signed_gap_sd_m": float(np.std(gaps)),
            "center_gap_probability": result.gap_probability,
            "review": list(result.reasons),
        }
        assert np.isclose(row["combined_sd_m"], row["simulated_signed_gap_sd_m"], rtol=0.01)
        rows.append(row)
    record = {
        "scarpkit_version": sk.__version__, "seed": 915, "draws_per_case": draws.shape[0],
        "sigma_m": sigma, "correlation_length_m": length,
        "mean_center_m": center, "fitted_signed_gap_m": float(coefficients[0]),
        "fitted_slope_difference": float(coefficients[1]), "cases": rows,
    }
    (ROOT / "docs/center_uncertainty.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    fig, ax = plt.subplots(figsize=(7, 4.5), layout="constrained")
    ax.plot([r["center_sigma_m"] for r in rows], [r["combined_sd_m"] for r in rows],
            "-", label="Analytic combined SD")
    ax.plot([r["center_sigma_m"] for r in rows], [r["simulated_signed_gap_sd_m"] for r in rows],
            "o", label="Independent simulation SD")
    ax.axhline(rows[0]["combined_sd_m"], color="0.5", ls="--", label="Fixed center SD")
    ax.set(xlabel="Independent center standard deviation (m)",
           ylabel="Signed separation standard deviation (m)",
           title="Correlated surfaces and uncertain projection center")
    ax.legend()
    fig.savefig(ROOT / "docs/center_uncertainty.png", dpi=180)
    plt.close(fig)
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
