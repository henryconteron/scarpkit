from __future__ import annotations

from pathlib import Path
from textwrap import fill

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.transforms import offset_copy

from .morphometry import ScarpMetrics, _profile_array
from .profiles import SwathProfile
from .reporting import _fit_diagnostics


def _format_text(message, **values):
    return message.format(**values) if values else message


def mark_incomplete_coverage(ax: Axes, swath: SwathProfile, *, text=_format_text) -> None:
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
            label=text("Incomplete DEM coverage"),
        )


def _window_masks(x, z, upper_range, lower_range):
    """Return the finite samples that fall inside each fitting window."""
    return (
        (x >= upper_range[0]) & (x <= upper_range[1]) & np.isfinite(z),
        (x >= lower_range[0]) & (x <= lower_range[1]) & np.isfinite(z),
    )


def _surface_lines(metrics: ScarpMetrics, x, z, upper_mask, lower_mask):
    """Return the elevation functions of both fitted surfaces.

    Older, manually constructed ScarpMetrics do not carry the fitted lines, so
    those fall back to a straight fit through the same samples.
    """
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
    return upper_line, lower_line


def _draw_fitted_surfaces(
    ax: Axes,
    x,
    z,
    metrics: ScarpMetrics,
    upper_line,
    lower_line,
    upper_mask,
    lower_mask,
    upper_range,
    lower_range,
    *,
    text=_format_text,
    label: str | None = None,
) -> None:
    """Draw both fitted surfaces, their projections and the measured gap."""
    x0 = metrics.scarp_center
    x_u_ext = np.linspace(min(upper_range[0], x0), max(upper_range[1], x0), 50)
    x_l_ext = np.linspace(min(lower_range[0], x0), max(lower_range[1], x0), 50)

    ax.plot(
        x[upper_mask],
        upper_line(x[upper_mask]),
        color="#d95f02",
        linewidth=2.2,
        label=label,
    )
    ax.plot(
        x_u_ext, upper_line(x_u_ext), color="#d95f02", linestyle="--", linewidth=1.2
    )

    ax.plot(x[lower_mask], lower_line(x[lower_mask]), color="#d95f02", linewidth=2.2)
    ax.plot(
        x_l_ext, lower_line(x_l_ext), color="#d95f02", linestyle="--", linewidth=1.2
    )

    scaled, face = metrics.scaled_slope, metrics.face_fit
    if scaled and scaled.segment:
        ax.plot(*zip(*scaled.segment), color="#006b69", lw=2.5, label=text("Slope at scale"))
    if face and face.segment:
        ax.plot(*zip(*face.segment), color="#784885", lw=2, label=text("Fitted face"))
        if face.intersections:
            ax.plot(*zip(*face.intersections), "o:", color="#784885", markersize=4)
    z_u0 = upper_line(x0)
    z_l0 = lower_line(x0)
    ax.annotate(
        "",
        xy=(x0, z_u0),
        xytext=(x0, z_l0),
        arrowprops={"arrowstyle": "<->", "color": "#b30000", "lw": 1.8},
    )


def _stats_text(
    metrics: ScarpMetrics,
    unit: str,
    *,
    swath: SwathProfile | None = None,
    coverage: dict | None = None,
    text=_format_text,
) -> str:
    """Assemble the measurement summary drawn beside the profile."""
    height = (
        f"{metrics.scarp_height:.2f} {unit}"
        if np.isfinite(metrics.scarp_height)
        else text("undefined")
    )
    lines = [
        (
            f"$V_s$ = {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} {unit} ({text('1 SE')})"
            f"    $H$ = {height}"
        ),
        f"$\\theta_{{max}}$ = {metrics.max_slope_deg:.1f}°",
    ]
    if swath is not None:
        lines[-1] += (
            f"    {text('Azimuth')} {swath.azimuth_deg:.0f}°"
            f"    {text('Width')} {swath.width:.0f} {unit}"
        )
    scaled, face = metrics.scaled_slope, metrics.face_fit
    if scaled:
        summary = text(scaled.status)
        if scaled.segment:
            width = scaled.segment[1][0] - scaled.segment[0][0]
            summary = f"{scaled.angle_deg:.2f}° ({width:.3g} {unit})"
        lines.append(text("Slope at scale") + " · " + summary)
    if face:
        summary = f"{face.angle_deg:.2f}° · " if face.angle_deg is not None else ""
        summary += f"H = {face.height:.2f} {unit}" if face.height is not None else text(face.status)
        lines.append(text("Fitted face") + " · " + summary)
    if metrics.stability is not None:
        s = metrics.stability
        lines.append(
            text(
                "Window shifts ({count}/9): {low:.2f}–{high:.2f} {unit} at ±{step:.3g} {unit}",
                count=s.valid_combinations, low=s.minimum, high=s.maximum, unit=unit, step=s.step,
            )
        )
        if s.center_range_minimum is not None:
            lines.append(
                text(
                    "Moving center between windows (fixed fits): {low:.2f}–{high:.2f} {unit}",
                    low=s.center_range_minimum, high=s.center_range_maximum, unit=unit,
                )
            )
        if s.reasons:
            lines.append(fill(text("Review: {reasons}", reasons=", ".join(map(text, s.reasons))), width=44))
        if "fit sensitive to exclusions" in s.reasons:
            lines.append(text("All samples: {value:.2f} {unit}", value=s.all_sample_separation, unit=unit))
    if metrics.spatial_uncertainty is not None:
        spatial = metrics.spatial_uncertainty
        lines.append(
            f"{text('Spatial model SD')}: {spatial.standard_error:.3g} {unit}"
            f" (σ={spatial.elevation_sigma:.3g}, L={spatial.correlation_length:.3g} {unit})"
        )
    if metrics.center_uncertainty is not None:
        center = metrics.center_uncertainty
        lines.append(
            f"{text('Spatial + center model SD')}: {center.standard_error:.3g} {unit}"
            f" ({text('center')} σ={center.center_sigma:.3g} {unit})"
        )
        if center.reasons:
            lines.append(fill(text("Review: {reasons}", reasons=", ".join(map(text, center.reasons))), width=44))
    if metrics.surface_review is not None:
        review = metrics.surface_review
        checks = []
        for label, side in (("upper", review.upper), ("lower", review.lower)):
            label = text(label)
            if side.projection_span is None:
                checks.append(text("{label} needs ≥3 samples per half", label=label))
            else:
                check = f"{label} {side.projection_span:.3g} {unit}"
                checks.append(check + (f" ({text('review')})" if side.status == "sensitive" else ""))
        lines.append(text("Surface halves (tolerance {value:.3g} {unit})", value=review.tolerance, unit=unit))
        lines.append(fill(" · ".join(checks), width=54))
    if coverage is not None:
        regions = coverage["regions"]
        affected = [
            text(region.replace("_", " "))
            for region in ("upper_window", "lower_window", "scarp_face")
            if regions[region]["incomplete_positions"]
        ]
        if affected:
            lines.append(
                fill(text("Incomplete coverage in {regions}", regions=", ".join(affected)), width=44)
            )
    return "\n".join(lines)


def _add_stats_box(fig: Figure, ax: Axes, stats_text: str) -> None:
    """Place the summary box under the axis, clear of the fitted face."""
    # Constrained layout reserves a caption below the axis.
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
    *,
    text=_format_text,
    stats_box: bool = True,
) -> tuple[Figure, Axes]:
    """Genera una figura científica del swath profile y el ajuste morfométrico del escarpe.

    ``stats_box=False`` omite el recuadro de resultados, para interfaces que
    muestran el resumen fuera de la gráfica.
    """
    x = _profile_array(swath.distance)
    z = _profile_array(swath.mean)
    unit = unit or swath.unit or "m"

    if ax is None:
        fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    else:
        fig = ax.figure

    ax.fill_between(
        x, swath.min, swath.max, color="#d9d9d9", alpha=0.5, label=text("Min–Max envelope")
    )
    ax.fill_between(
        x,
        z - swath.std,
        z + swath.std,
        color="#74a9cf",
        alpha=0.35,
        label=text("Mean ± 1 SD within swath"),
    )
    ax.plot(x, z, color="#045a8d", linewidth=1.8, label=text("Mean elevation profile"))
    mark_incomplete_coverage(ax, swath, text=text)

    x0 = metrics.scarp_center
    upper_mask, lower_mask = _window_masks(x, z, upper_range, lower_range)

    if show_windows:
        ax.axvspan(*upper_range, color="#387c81", alpha=0.13, label=text("Upper window"))
        ax.axvspan(*lower_range, color="#b47a24", alpha=0.15, label=text("Lower window"))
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
                label=text("Excluded samples"),
            )

    upper_line, lower_line = _surface_lines(metrics, x, z, upper_mask, lower_mask)
    _draw_fitted_surfaces(
        ax,
        x,
        z,
        metrics,
        upper_line,
        lower_line,
        upper_mask,
        lower_mask,
        upper_range,
        lower_range,
        text=text,
        label=text("Fitted surfaces"),
    )

    if stats_box:
        stats_text = _stats_text(
            metrics,
            unit,
            swath=swath,
            coverage=swath.coverage_summary(upper_range, lower_range),
            text=text,
        )
        for interval, fitted in ((upper_range, metrics.upper_fit), (lower_range, metrics.lower_fit)):
            if fitted and interval is not None and fitted.excluded_distances:
                info = _fit_diagnostics(x, z, interval, fitted)
                if "near-zero residuals after exclusions" in info["reasons"]:
                    stats_text += "\n" + text("Near-zero residuals after screening. Check elevation resolution.")
                    break
        _add_stats_box(fig, ax, stats_text)

    ax.set_xlabel(text("Cross-profile distance ({unit})", unit=unit), fontsize=10.5)
    ax.set_ylabel(text("Elevation ({unit})", unit=unit), fontsize=10.5)
    if title:
        ax.set_title(title, fontsize=11.5, fontweight="bold")

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle=":", alpha=0.5)
    if stats_box and fig.get_constrained_layout():
        # Reserve space outside the data for both ascending and descending profiles.
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False, fontsize=9)
    else:
        ax.legend(loc="best", frameon=True, fontsize=9)

    if save_path is not None:
        fig.savefig(save_path, dpi=dpi)

    return fig, ax


def plot_measurement(
    distance,
    elevation,
    metrics: ScarpMetrics,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    *,
    title: str | None = None,
    save_path: str | Path | None = None,
    dpi: int = 300,
    unit: str = "m",
    ax: Axes | None = None,
    show_windows: bool = False,
    text=_format_text,
) -> tuple[Figure, Axes]:
    """Plot a measured profile taken from a CSV or from any distance/elevation pair.

    Unlike :func:`plot_scarp`, the input carries no swath statistics, so the
    figure shows the sampled elevation and both fitted surfaces without the
    min-max envelope, the within-swath SD band or the sampling azimuth and
    width. Windows, excluded samples and every review note in the metrics are
    still drawn. ``unit`` names the common linear unit of both columns.
    """
    x = _profile_array(distance)
    z = _profile_array(elevation)
    if x.shape != z.shape or x.ndim != 1:
        raise ValueError("distance y elevation deben ser arreglos 1D de igual longitud.")

    if ax is None:
        fig, axis = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    else:
        fig, axis = ax.figure, ax

    axis.plot(
        x,
        z,
        color="#045a8d",
        linewidth=1.8,
        label=text("Elevation profile"),
    )

    upper_mask, lower_mask = _window_masks(x, z, upper_range, lower_range)
    if show_windows:
        axis.axvspan(*upper_range, color="#387c81", alpha=0.13, label=text("Upper window"))
        axis.axvspan(*lower_range, color="#b47a24", alpha=0.15, label=text("Lower window"))
        axis.axvline(metrics.scarp_center, color="#686868", linestyle=":", linewidth=1)
        excluded = [
            position
            for fit in (metrics.upper_fit, metrics.lower_fit)
            if fit is not None
            for position in fit.excluded_distances
        ]
        if excluded:
            mask = np.isin(x, excluded)
            axis.scatter(
                x[mask],
                z[mask],
                color="#99362a",
                marker="x",
                s=18,
                label=text("Excluded samples"),
            )

    upper_line, lower_line = _surface_lines(metrics, x, z, upper_mask, lower_mask)
    _draw_fitted_surfaces(
        axis,
        x,
        z,
        metrics,
        upper_line,
        lower_line,
        upper_mask,
        lower_mask,
        upper_range,
        lower_range,
        text=text,
        label=text("Fitted surfaces"),
    )
    _add_stats_box(fig, axis, _stats_text(metrics, unit, text=text))

    axis.set_xlabel(text("Cross-profile distance ({unit})", unit=unit), fontsize=10.5)
    axis.set_ylabel(text("Elevation ({unit})", unit=unit), fontsize=10.5)
    if title:
        axis.set_title(title, fontsize=11.5, fontweight="bold")

    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.grid(True, linestyle=":", alpha=0.5)
    axis.legend(loc="best", frameon=True, fontsize=9)

    if save_path is not None:
        fig.savefig(save_path, dpi=dpi)

    return fig, axis
