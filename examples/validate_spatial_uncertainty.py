"""Check the supplied spatial covariance on interpolation and seeded simulations."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import scarpkit as sk

ROOT = Path(__file__).resolve().parents[1]


def main():
    x = np.arange(-40.0, 41.0)
    truth = np.clip(3 - x / 2, 0, 6)
    z = 100 + truth + 0.12 * np.sin(x / 3)
    parameters = {"upper_range": (-32, -12), "lower_range": (12, 32),
                  "scarp_center": 0, "method": "ols", "assess_stability": False}
    density = []
    for spacing in (1.0, 0.5, 0.2, 0.1):
        positions = np.linspace(-40, 40, round(80 / spacing) + 1)
        result = sk.measure_scarp(
            positions, np.interp(positions, x, z), **parameters,
            elevation_sigma=0.12, correlation_length=4,
        )
        density.append({"spacing_m": spacing,
                        "vs_m": result.vertical_separation,
                        "fit_se_m": result.uncertainty,
                        "spatial_sd_m": result.spatial_uncertainty.standard_error})
    covariance = 0.12**2 * np.exp(-np.abs(x[:, None] - x[None, :]) / 4)
    noise = np.random.default_rng(105).standard_normal((2000, x.size)) @ np.linalg.cholesky(covariance).T
    estimates, conditional = [], []
    for realization in noise:
        result = sk.measure_scarp(x, truth + realization, **parameters)
        estimates.append(result.vertical_separation)
        conditional.append(result.uncertainty)
    residual = np.abs(np.array(estimates) - 6)
    coverage = [{"model": "independent residual fit SE",
                 "coverage_95": float(np.mean(residual <= 1.96 * np.array(conditional)))}]
    for length in (1, 4, 12):
        result = sk.measure_scarp(x, truth, **parameters,
                                  elevation_sigma=0.12, correlation_length=length)
        sd = result.spatial_uncertainty.standard_error
        coverage.append({"model": f"exponential L={length} m",
                         "assumed_length_m": length, "sd_m": sd,
                         "coverage_95": float(np.mean(residual <= 1.96 * sd))})
    record = {"scarpkit_version": sk.__version__, "seed": 105, "realizations": 2000,
              "true_sigma_m": 0.12, "true_length_m": 4, "true_vs_m": 6,
              "interpolation": density, "coverage": coverage}
    (ROOT / "docs/spatial_uncertainty.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), layout="constrained")
    axes[0].plot([1/r["spacing_m"] for r in density], [r["fit_se_m"] for r in density],
                 "o-", label="Independent residual fit SE")
    axes[0].plot([1/r["spacing_m"] for r in density], [r["spatial_sd_m"] for r in density],
                 "o-", label="Supplied spatial model SD")
    axes[0].set(xlabel="Samples per metre after interpolation", ylabel="Conditional uncertainty (m)",
                title="Same original profile information")
    axes[0].legend(fontsize=8)
    axes[1].bar(np.arange(4), [r["coverage_95"] * 100 for r in coverage], color="#245d79")
    axes[1].axhline(95, color="#9c372e", ls="--", label="Nominal 95%")
    axes[1].set_xticks(np.arange(4), ["Fit SE", "L=1 m", "L=4 m", "L=12 m"])
    axes[1].set(ylabel="Intervals containing the true separation (%)", ylim=(0, 100),
                title="2,000 simulations, true L = 4 m")
    axes[1].legend(fontsize=8)
    fig.savefig(ROOT / "docs/spatial_uncertainty.png", dpi=180)
    plt.close(fig)
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
