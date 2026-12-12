import matplotlib
import matplotlib.pyplot as plt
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


def _measured_profile():
    x = np.linspace(-50, 50, 201)
    z = 1.25 * (1.0 - erf(x / 3.0))
    z[(x > -30) & (x < -26)] += 5
    return x, z, sk.measure_scarp(x, z, upper_range=(-45, -15), lower_range=(15, 45))


def test_plot_measurement_draws_a_profile_without_swath_context(tmp_path):
    x, z, metrics = _measured_profile()
    out_png = tmp_path / "profile.png"

    fig, ax = sk.plot_measurement(
        x,
        z,
        metrics,
        (-45, -15),
        (15, 45),
        title="Measured profile",
        save_path=out_png,
        dpi=120,
        unit="m",
    )

    assert out_png.stat().st_size > 0
    stats = ax.texts[-1].get_text()
    assert "m (1 SE)" in stats
    assert "Window shifts (9/9)" in stats
    assert "Azimuth" not in stats and "Width" not in stats
    assert ax.get_xlabel() == "Cross-profile distance (m)"
    assert ax.get_ylabel() == "Elevation (m)"
    plotted = next(line for line in ax.lines if line.get_label() == "Elevation profile")
    assert np.array_equal(plotted.get_xdata(), x)
    fitted = next(line for line in ax.lines if line.get_label() == "Fitted surfaces")
    assert np.allclose(
        fitted.get_ydata(), metrics.upper_fit.elevation_at(fitted.get_xdata())
    )
    assert fig is ax.figure
    plt.close(fig)


def test_plot_measurement_marks_excluded_samples_when_windows_are_requested(tmp_path):
    x, z, metrics = _measured_profile()
    assert metrics.upper_fit.excluded_distances

    fig, ax = sk.plot_measurement(
        x, z, metrics, (-45, -15), (15, 45), save_path=tmp_path / "windows.png",
        show_windows=True,
    )

    excluded = next(c for c in ax.collections if c.get_label() == "Excluded samples")
    expected = np.sort(
        np.concatenate(
            [
                metrics.upper_fit.excluded_distances,
                metrics.lower_fit.excluded_distances,
            ]
        )
    )
    assert np.array_equal(excluded.get_offsets()[:, 0], expected)
    plt.close(fig)


def test_plot_measurement_rejects_mismatched_columns():
    x, z, metrics = _measured_profile()

    try:
        sk.plot_measurement(x, z[:-1], metrics, (-45, -15), (15, 45))
    except ValueError as exc:
        assert "arreglos 1D de igual longitud" in str(exc)
    else:
        raise AssertionError("plot_measurement accepted mismatched columns")


def test_plot_scarp_can_leave_the_summary_box_out():
    """La interfaz de QGIS muestra el resumen fuera de la gráfica."""
    x = np.linspace(-50, 50, 201)
    z = 1.25 * (1.0 - erf(x / 3.0))
    swath = sk.SwathProfile(
        distance=x, mean=z, median=z, std=np.full_like(z, 0.15),
        min=z - 0.3, max=z + 0.3, width=30.0, azimuth_deg=90.0,
    )
    metrics = sk.measure_scarp(x, z, upper_range=(-45, -15), lower_range=(15, 45))
    kwargs = dict(swath=swath, metrics=metrics, upper_range=(-45, -15), lower_range=(15, 45))

    _, with_box = sk.plot_scarp(**kwargs)
    _, without_box = sk.plot_scarp(**kwargs, stats_box=False)

    assert any("1 SE" in t.get_text() for t in with_box.texts)
    assert not any("1 SE" in t.get_text() for t in without_box.texts)
    plt.close("all")
