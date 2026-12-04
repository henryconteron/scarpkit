"""Compare vertical separation against the published SPARTA v1.0.0 synthetic catalogue."""

import csv
from io import BytesIO
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
from openpyxl import load_workbook

from scarpkit import measure_scarp

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "examples/data/sparta/Synthetic_Catalogs_data.zip"
GROUPS = (
    ("SC_NN_SS_1", "Clean", "Small"),
    ("SC_NN_LS_1", "Clean", "Large"),
    ("SC_N_SS_1", "Noisy", "Small"),
    ("SC_N_LS_1", "Noisy", "Large"),
)
UPPER, LOWER = (0, 75), (375, 399)


def compare(archive_path=CATALOGUE):
    results = []
    with ZipFile(archive_path) as archive:
        book = load_workbook(
            BytesIO(archive.read("Synthetic_Catalog_Parameters.xlsx")),
            read_only=True,
            data_only=True,
        )
        for (name, noise, size), spacing in product(GROUPS, (1, 5)):
            catalogue = name[:-1] + str(spacing)
            sheet = book[catalogue].values
            headers = [h.strip() if isinstance(h, str) else h for h in next(sheet)]
            params = [dict(zip(headers, row)) for row in sheet if row[0] is not None]
            with archive.open(catalogue + ".csv") as file:
                profiles = np.loadtxt(file, delimiter=",").reshape(
                    -1, 400 // spacing, 2
                )
            if len(profiles) != len(params):
                raise ValueError(f"Profile and reference counts differ in {catalogue}")
            for index, (profile, row) in enumerate(zip(profiles, params), start=1):
                x, z = profile.T
                if not np.array_equal(x, np.arange(0, 400, spacing)):
                    raise ValueError(
                        f"Invalid {spacing} m sampling in {catalogue}, profile {index}"
                    )
                center = row["Scarp Location (m)"] + row["Scarp Width (m)"] / 2
                lower = (LOWER[0], x[-1])
                fixed = measure_scarp(
                    x, z, UPPER, lower, scarp_center=center, assess_stability=False
                )
                auto = measure_scarp(x, z, UPPER, lower)
                baseline = measure_scarp(
                    x, z, UPPER, lower, method="ols", assess_stability=False
                )
                results.append(
                    {
                        "catalogue": catalogue,
                        "profile": index,
                        "noise": noise,
                        "size": size,
                        "spacing_m": spacing,
                        "published_signed_m": row["Scarp Height Real (m)"],
                        "reference_m": abs(row["Scarp Height Real (m)"]),
                        "reference_center_m": center,
                        "auto_center_m": auto.scarp_center,
                        "fixed_vs_m": fixed.vertical_separation,
                        "auto_vs_m": auto.vertical_separation,
                        "ols_vs_m": baseline.vertical_separation,
                        "shift_min_m": auto.stability.minimum,
                        "shift_max_m": auto.stability.maximum,
                        "valid_shifts": auto.stability.valid_combinations,
                        "review_flags": "; ".join(auto.stability.reasons),
                    }
                )
        book.close()
    return results


def main():
    results = compare()
    out = ROOT / "docs"
    with (out / "benchmark_sparta.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)

    fig, axes = plt.subplots(
        2, 2, figsize=(9, 8), layout="constrained", sharex=True, sharey="row"
    )
    x_high = max(r["reference_m"] for r in results) + 2
    for row_axes, noise in zip(axes, ("Clean", "Noisy")):
        group = [r for r in results if r["noise"] == noise]
        y_high = max(x_high, max(max(r["auto_vs_m"], r["ols_vs_m"]) for r in group) + 2)
        for ax, spacing in zip(row_axes, (1, 5)):
            selected = [r for r in group if r["spacing_m"] == spacing]
            ax.plot([0, x_high], [0, x_high], "--", color="0.55", lw=1, label="1:1")
            errors = []
            for field, label, color in (
                ("ols_vs_m", "OLS", "#b88c65"),
                ("auto_vs_m", "Robust", "#08786f"),
            ):
                ax.scatter(
                    [r["reference_m"] for r in selected],
                    [r[field] for r in selected],
                    s=10,
                    alpha=0.5,
                    color=color,
                    label=label,
                )
                residual = np.array([r[field] - r["reference_m"] for r in selected])
                rmse = np.sqrt(np.mean(residual**2))
                errors.append(f"{label} {rmse:.2f} m")
                print(
                    f"{noise}, {spacing} m, {label}: n={len(residual)}, "
                    f"MAE={np.abs(residual).mean():.3f} m, RMSE={rmse:.3f} m"
                )
            ax.set(
                title=f"{noise} profiles · {spacing} m spacing · n = {len(selected)}",
                xlim=(-1, x_high),
                ylim=(-1, y_high),
            )
            ax.text(
                0.04,
                0.94,
                "RMSE   " + "   /   ".join(errors),
                transform=ax.transAxes,
            )
            ax.grid(alpha=0.17)
    axes[0, 0].legend(loc="lower right", fontsize=8)
    fig.supxlabel("Published SPARTA midpoint separation (m)")
    fig.supylabel("scarpkit vertical separation (m)")
    fig.savefig(out / "benchmark_sparta.png", dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    main()
