"""Reprocess the full set of archived Lost River example picks without retuning."""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat

from scarpkit import measure_scarp

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples/data/lost_river"


def records():
    for transect in range(1, 4):
        east, north, z = np.loadtxt(DATA / f"transect_{transect}.xyz").T
        picks = loadmat(DATA / f"transect_{transect}.mat", simplify_cells=True)[
            "transect_results"
        ]
        if isinstance(picks, dict):
            picks = [picks]
        for index, pick in enumerate(picks, start=1):
            # Invert the authors' rotation on the rounded UTM coordinates in the XYZ.
            strike = np.deg2rad(pick["strike_major_fault"])
            x = (
                east * np.cos(strike)
                - north * np.sin(strike)
                - pick["coordinate_shift"][0]
            )
            l1, l2, center, r1, r2 = pick["x_rot"][:5]
            left, right = (l1, l2), (r1, r2)
            # Archived throw is the signed vertical separation (right minus left).
            reference = float(pick["throw"])
            upper, lower = (right, left) if reference >= 0 else (left, right)
            left_n, right_n = [
                int(np.sum((x > a) & (x < b) & np.isfinite(z)))
                for a, b in (left, right)
            ]
            row = {
                "transect": transect,
                "pick": index,
                "quality_source": pick["quality"],
                "published_vs_m": abs(reference),
                "source_center_m": center,
                "left_start_m": l1,
                "left_end_m": l2,
                "right_start_m": r1,
                "right_end_m": r2,
                "n_left": left_n,
                "n_right": right_n,
                "ols_fixed_m": None,
                "robust_fixed_m": None,
                "robust_auto_m": None,
                "auto_center_m": None,
                "status": "insufficient fit samples",
                "flags": "",
            }
            auto = None
            if min(left_n, right_n) >= 3:
                # MATLAB excludes window endpoints. Preserve that convention for all fits.
                u = (np.nextafter(upper[0], np.inf), np.nextafter(upper[1], -np.inf))
                l = (np.nextafter(lower[0], np.inf), np.nextafter(lower[1], -np.inf))
                ordinary = measure_scarp(
                    x, z, u, l, center, method="ols", assess_stability=False
                )
                fixed = measure_scarp(x, z, u, l, center, assess_stability=False)
                auto = measure_scarp(x, z, u, l)
                row.update(
                    ols_fixed_m=ordinary.vertical_separation,
                    robust_fixed_m=fixed.vertical_separation,
                    robust_auto_m=auto.vertical_separation,
                    auto_center_m=auto.scarp_center,
                    status="measured",
                    flags="; ".join(auto.stability.reasons),
                )
            yield row, x, z, auto


def main():
    fig, axes = plt.subplots(3, 2, figsize=(10, 9.5), layout="constrained")
    fig.suptitle("Lost River · published picks and scarpkit on the same profiles",
                 fontsize=14, fontweight="bold")
    rows = []
    for ax, (row, x, z, auto) in zip(axes.flat, records()):
        rows.append(row)
        center = row["source_center_m"]
        start, stop = row["left_start_m"], row["right_end_m"]
        margin = (stop - start) * 0.15
        section = (x >= start - margin) & (x <= stop + margin)
        ax.plot(x[section] - center, z[section], ".-", color="#245d79", lw=1, ms=3,
                label="Archived elevations")
        for side in ("left", "right"):
            ax.axvspan(
                row[f"{side}_start_m"] - center,
                row[f"{side}_end_m"] - center,
                color="#c29d54",
                alpha=0.23,
                label="Published fit windows" if side == "left" else "_nolegend_",
            )
        ax.axvline(0, color="0.45", lw=1, ls=":", label="Published center")
        label = "Insufficient fit samples"
        if auto is not None:
            xc = auto.scarp_center
            for i, fit in enumerate((auto.upper_fit, auto.lower_fit)):
                end = fit.x_min if fit.x_min < xc else fit.x_max
                positions = np.array([end, xc])
                ax.plot(positions - center, fit.elevation_at(positions), "--",
                        color="#9c372e", lw=1.2,
                        label="Projected fits" if i == 0 else "_nolegend_")
            ax.plot(
                [xc - center] * 2,
                [auto.lower_fit.elevation_at(xc), auto.upper_fit.elevation_at(xc)],
                color="#9c372e",
                marker="_",
                lw=2,
            )
            difference = auto.vertical_separation - row["published_vs_m"]
            label = f"scarpkit {auto.vertical_separation:.3f} m ({difference:+.3f} m)"
        ax.set_title(
            f"Transect {row['transect']} · pick {row['pick']}\n"
            f"Reference {row['published_vs_m']:.3f} m / {label}",
            fontsize=10,
        )
        ax.ticklabel_format(style="plain", useOffset=False)
    axes[0, 0].legend(loc="upper left", fontsize=7.5, frameon=False)
    fig.supxlabel("Distance from published fault location (m)")
    fig.supylabel("Elevation (m)")
    fig.savefig(ROOT / "docs/benchmark_lost_river.png", dpi=180)
    plt.close(fig)
    with (ROOT / "docs/benchmark_lost_river.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    measured = [r for r in rows if r["status"] == "measured"]
    for field in ("ols_fixed_m", "robust_fixed_m", "robust_auto_m"):
        residuals = np.array([r[field] - r["published_vs_m"] for r in measured])
        print(
            f"{field}: {len(measured)}/{len(rows)}, MAE {np.abs(residuals).mean():.4f} m, "
            f"max abs {np.abs(residuals).max():.4f} m"
        )


if __name__ == "__main__":
    main()
