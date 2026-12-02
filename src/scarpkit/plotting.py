from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np

from .morphometry import ScarpMetrics
from .profiles import SwathProfile


def plot_scarp(
    swath: SwathProfile,
    metrics: ScarpMetrics,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    title: str | None = None,
    save_path: str | Path | None = None,
    dpi: int = 300,
) -> tuple[Figure, Axes]:
    """Genera una figura científica del swath profile y el ajuste morfométrico del escarpe."""
    x = swath.distance
    z = swath.mean

    fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)

    ax.fill_between(x, swath.min, swath.max, color="#d9d9d9", alpha=0.5, label="Min–Max envelope")
    ax.fill_between(
        x,
        z - swath.std,
        z + swath.std,
        color="#74a9cf",
        alpha=0.35,
        label=r"Mean $\pm 1\sigma$",
    )
    ax.plot(x, z, color="#045a8d", linewidth=1.8, label="Mean elevation profile")

    x0 = metrics.scarp_center
    upper_mask = (x >= upper_range[0]) & (x <= upper_range[1])
    lower_mask = (x >= lower_range[0]) & (x <= lower_range[1])

    m_u, b_u = np.polyfit(x[upper_mask], z[upper_mask], deg=1)
    m_l, b_l = np.polyfit(x[lower_mask], z[lower_mask], deg=1)

    x_u_ext = np.linspace(min(upper_range[0], x0), max(upper_range[1], x0), 50)
    x_l_ext = np.linspace(min(lower_range[0], x0), max(lower_range[1], x0), 50)

    ax.plot(
        x[upper_mask],
        m_u * x[upper_mask] + b_u,
        color="#d95f02",
        linewidth=2.2,
        label="Fitted surfaces",
    )
    ax.plot(x_u_ext, m_u * x_u_ext + b_u, color="#d95f02", linestyle="--", linewidth=1.2)

    ax.plot(x[lower_mask], m_l * x[lower_mask] + b_l, color="#d95f02", linewidth=2.2)
    ax.plot(x_l_ext, m_l * x_l_ext + b_l, color="#d95f02", linestyle="--", linewidth=1.2)

    z_u0 = m_u * x0 + b_u
    z_l0 = m_l * x0 + b_l
    ax.annotate(
        "",
        xy=(x0, z_u0),
        xytext=(x0, z_l0),
        arrowprops=dict(arrowstyle="<->", color="#b30000", lw=1.8),
    )

    stats_text = (
        f"$V_s$ = {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} m\n"
        f"$H$ = {metrics.scarp_height:.2f} m\n"
        f"$\\theta_{{max}}$ = {metrics.max_slope_deg:.1f}°\n"
        f"Azimuth = {swath.azimuth_deg:.0f}° (width: {swath.width:.0f} m)"
    )
    ax.text(
        0.03,
        0.06,
        stats_text,
        transform=ax.transAxes,
        fontsize=9.5,
        verticalalignment="bottom",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor="#cccccc", alpha=0.92),
    )

    ax.set_xlabel("Distance across fault scarp (m)", fontsize=10.5)
    ax.set_ylabel("Elevation (m)", fontsize=10.5)
    if title:
        ax.set_title(title, fontsize=11.5, fontweight="bold")

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper right", frameon=True, fontsize=9)

    if save_path is not None:
        fig.savefig(save_path, dpi=dpi)

    return fig, ax