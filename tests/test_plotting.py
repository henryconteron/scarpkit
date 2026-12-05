import matplotlib
import numpy as np
from scipy.special import erf

import scarpkit as sk

matplotlib.use("Agg")


def test_plot_scarp_saves_figure(tmp_path):
    """Verifica que plot_scarp genere y guarde una figura sin errores."""
    x = np.linspace(-50, 50, 201)
    z = 1.25 * (1.0 - erf(x / 3.0))
    z[(x > -30) & (x < -26)] += 5

    swath = sk.SwathProfile(
        distance=x,
        mean=z,
        median=z,
        std=np.full_like(z, 0.15),
        min=z - 0.3,
        max=z + 0.3,
        width=30.0,
        azimuth_deg=90.0,
        valid_sample_counts=np.where((x >= 20) & (x <= 25), 3, 5),
        requested_samples_per_position=5,
    )
    metrics = sk.measure_scarp(x, z, upper_range=(-45, -15), lower_range=(15, 45),
                             elevation_sigma=0.1, correlation_length=4,
                             scarp_center=0, center_sigma=1, surface_tolerance=0.2)

    out_pdf = tmp_path / "scarp_figure.pdf"
    fig, ax = sk.plot_scarp(
        swath=swath,
        metrics=metrics,
        upper_range=(-45, -15),
        lower_range=(15, 45),
        title="Synthetic Fault Scarp Profile",
        save_path=out_pdf,
        unit="ft",
    )

    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 0
    assert "ft (1 SE)" in ax.texts[-1].get_text()
    assert "Window shifts (9/9)" in ax.texts[-1].get_text()
    assert "Spatial model SD:" in ax.texts[-1].get_text()
    assert "Spatial + center model SD:" in ax.texts[-1].get_text()
    assert "Surface halves (tolerance 0.2 ft)" in ax.texts[-1].get_text()
    assert "Incomplete coverage in lower window" in ax.texts[-1].get_text()
    coverage = next(
        c for c in ax.collections if c.get_label() == "Incomplete DEM coverage"
    )
    assert np.array_equal(coverage.get_offsets()[:, 0], x[(x >= 20) & (x <= 25)])
    plotted = next(line for line in ax.lines if line.get_label() == "Fitted surfaces")
    assert np.allclose(
        plotted.get_ydata(), metrics.upper_fit.elevation_at(plotted.get_xdata())
    )
    assert metrics.upper_fit.retained < metrics.upper_fit.available
    assert fig is ax.figure
