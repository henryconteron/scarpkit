import matplotlib
import numpy as np
from scipy.special import erf
import scarpkit as sk

matplotlib.use("Agg")


def test_plot_scarp_saves_figure(tmp_path):
    """Verifica que plot_scarp genere y guarde una figura sin errores."""
    x = np.linspace(-50, 50, 201)
    z = 1.25 * (1.0 - erf(x / 3.0))

    swath = sk.SwathProfile(
        distance=x,
        mean=z,
        median=z,
        std=np.full_like(z, 0.15),
        min=z - 0.3,
        max=z + 0.3,
        width=30.0,
        azimuth_deg=90.0,
    )
    metrics = sk.measure_scarp(x, z, upper_range=(-45, -15), lower_range=(15, 45))

    out_pdf = tmp_path / "scarp_figure.pdf"
    fig, ax = sk.plot_scarp(
        swath=swath,
        metrics=metrics,
        upper_range=(-45, -15),
        lower_range=(15, 45),
        title="Synthetic Fault Scarp Profile",
        save_path=out_pdf,
    )

    assert out_pdf.exists()
    assert out_pdf.stat().st_size > 0