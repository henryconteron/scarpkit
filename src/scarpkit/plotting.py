from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.transforms import offset_copy

from .morphometry import ScarpMetrics
from .profiles import SwathProfile


def mark_incomplete_coverage(ax: Axes, swath: SwathProfile) -> None:
    """Mark positions with fewer valid samples than the sampling grid requests."""
    if (
        swath.valid_sample_counts is None
        or swath.requested_samples_per_position is None
    ):
        return
    incomplete = swath.distance[
        swath.valid_sample_counts < swath.requested_samples_per_position
    ]
    if incomplete.size:
        ax.scatter(
            incomplete,
            np.full(incomplete.size, 0.03),
            transform=ax.get_xaxis_transform(),
            color="#99362a",
            marker="|",
            s=45,
            label="Incomplete DEM coverage",
        )


def plot_scarp(
    swath: SwathProfile,
    metrics: ScarpMetrics,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    title: str | None = None,
    save_path: str | Path | None = None,
    dpi: int = 300,
    unit: str | None = None,
    ax: Axes | None = None,
    show_windows: bool = False,
) -> tuple[Figure, Axes]:
    """Genera una figura científica del swath profile y el ajuste morfométrico del escarpe."""
    x = swath.distance
    z = swath.mean
    unit = unit or swath.unit or "m"

    if ax is None:
        fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    else:
        fig = ax.figure

    ax.fill_between(
        x, swath.min, swath.max, color="#d9d9d9", alpha=0.5, label="Min–Max envelope"
    )
    ax.fill_between(
        x,
        z - swath.std,
        z + swath.std,
        color="#74a9cf",
        alpha=0.35,
        label="Mean ± 1 SD within swath",
    )
    ax.plot(x, z, color="#045a8d", linewidth=1.8, label="Mean elevation profile")
    mark_incomplete_coverage(ax, swath)

    x0 = metrics.scarp_center
    upper_mask = (x >= upper_range[0]) & (x <= upper_range[1]) & np.isfinite(z)
    lower_mask = (x >= lower_range[0]) & (x <= lower_range[1]) & np.isfinite(z)

    if show_windows:
        ax.axvspan(*upper_range, color="#387c81", alpha=0.13, label="Upper window")
        ax.axvspan(*lower_range, color="#b47a24", alpha=0.15, label="Lower window")
        ax.axvline(x0, color="#686868", linestyle=":", linewidth=1)
        excluded = [
            distance
            for fit in (metrics.upper_fit, metrics.lower_fit)
            if fit is not None
            for distance in fit.excluded_distances
        ]
        if excluded:
            mask = np.isin(x, excluded)
            ax.scatter(
                x[mask],
                z[mask],
                color="#99362a",
                marker="x",
                s=18,
                label="Excluded samples",
            )

    # Older, manually constructed ScarpMetrics do not carry the fitted lines.
    upper_line = (
        metrics.upper_fit.elevation_at
        if metrics.upper_fit is not None
        else np.poly1d(np.polyfit(x[upper_mask], z[upper_mask], deg=1))
    )
    lower_line = (
        metrics.lower_fit.elevation_at
        if metrics.lower_fit is not None
        else np.poly1d(np.polyfit(x[lower_mask], z[lower_mask], deg=1))
    )

    x_u_ext = np.linspace(min(upper_range[0], x0), max(upper_range[1], x0), 50)
    x_l_ext = np.linspace(min(lower_range[0], x0), max(lower_range[1], x0), 50)

    ax.plot(
        x[upper_mask],
        upper_line(x[upper_mask]),
        color="#d95f02",
        linewidth=2.2,
        label="Fitted surfaces",
    )
    ax.plot(
        x_u_ext, upper_line(x_u_ext), color="#d95f02", linestyle="--", linewidth=1.2
    )

    ax.plot(x[lower_mask], lower_line(x[lower_mask]), color="#d95f02", linewidth=2.2)
    ax.plot(
        x_l_ext, lower_line(x_l_ext), color="#d95f02", linestyle="--", linewidth=1.2
    )

    z_u0 = upper_line(x0)
    z_l0 = lower_line(x0)
    ax.annotate(
        "",
        xy=(x0, z_u0),
        xytext=(x0, z_l0),
        arrowprops={"arrowstyle": "<->", "color": "#b30000", "lw": 1.8},
    )

    height = (
        f"{metrics.scarp_height:.2f} {unit}"
        if np.isfinite(metrics.scarp_height)
        else "undefined"
    )
    stats_text = (
        f"$V_s$ = {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} {unit} (1 SE)"
        f"    $H$ = {height}\n"
        f"$\\theta_{{max}}$ = {metrics.max_slope_deg:.1f}°    "
        f"Azimuth {swath.azimuth_deg:.0f}°    Width {swath.width:.0f} {unit}"
    )
    if metrics.stability is not None:
        s = metrics.stability
        stats_text += (
            f"\nWindow shifts ({s.valid_combinations}/9): "
            f"{s.minimum:.2f}–{s.maximum:.2f} {unit}"
            f" at ±{s.step:.3g} {unit}"
        )
        if s.center_range_minimum is not None:
            stats_text += (
                f"\nMoving center between windows (fixed fits): "
                f"{s.center_range_minimum:.2f}–{s.center_range_maximum:.2f} {unit}"
            )
        if s.reasons:
            stats_text += "\n" + fill("Review: " + ", ".join(s.reasons), width=44)
        if "fit sensitive to exclusions" in s.reasons:
            stats_text += f"\nAll samples: {s.all_sample_separation:.2f} {unit}"
    if metrics.spatial_uncertainty is not None:
        spatial = metrics.spatial_uncertainty
        stats_text += (
            f"\nSpatial model SD: {spatial.standard_error:.3g} {unit}"
            f" (σ={spatial.elevation_sigma:.3g}, L={spatial.correlation_length:.3g} {unit})"
        )
    if metrics.center_uncertainty is not None:
        center = metrics.center_uncertainty
        stats_text += (
            f"\nSpatial + center model SD: {center.standard_error:.3g} {unit}"
            f" (center σ={center.center_sigma:.3g} {unit})"
        )
        if center.reasons:
            stats_text += "\n" + fill("Review: " + ", ".join(center.reasons), width=44)
    if metrics.surface_review is not None:
        review = metrics.surface_review
        checks = []
        for label, side in (("upper", review.upper), ("lower", review.lower)):
            if side.projection_span is None:
                checks.append(f"{label} needs ≥3 samples per half")
            else:
                check = f"{label} {side.projection_span:.3g} {unit}"
                checks.append(check + (" (review)" if side.status == "sensitive" else ""))
        stats_text += (
            f"\nSurface halves (tolerance {review.tolerance:.3g} {unit})\n"
            + fill(" · ".join(checks), width=54)
        )
    coverage = swath.coverage_summary(upper_range, lower_range)
    if coverage is not None:
        regions = coverage["regions"]
        affected = [
            region.replace("_", " ")
            for region in ("upper_window", "lower_window", "scarp_face")
            if regions[region]["incomplete_positions"]
        ]
        if affected:
            stats_text += "\n" + fill(
                "Incomplete coverage in " + ", ".join(affected), width=44
            )
    # Constrained layout reserves a caption below the axis, clear of the fitted face.
    caption = fig.get_constrained_layout()
    ax.text(
        0.01,
        0 if caption else 0.03,
        stats_text,
        transform=offset_copy(ax.transAxes, fig=fig, y=-37, units="points")
        if caption
        else ax.transAxes,
        fontsize=9,
        verticalalignment="top" if caption else "bottom",
        bbox={
            "boxstyle": "round,pad=0.4",
            "facecolor": "white",
            "edgecolor": "#cccccc",
            "alpha": 0.92,
        },
    )

    ax.set_xlabel(f"Cross-profile distance ({unit})", fontsize=10.5)
    ax.set_ylabel(f"Elevation ({unit})", fontsize=10.5)
    if title:
        ax.set_title(title, fontsize=11.5, fontweight="bold")

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper right", frameon=True, fontsize=9)

    if save_path is not None:
        fig.savefig(save_path, dpi=dpi)

    return fig, ax
