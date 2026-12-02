import numpy as np
from scipy.special import erf
import scarpkit as sk


def test_flat_surface_scarp():
    """Valida separación vertical y altura en un escarpe sintético sobre terreno plano."""
    x = np.linspace(-50, 50, 1001)
    true_vs = 2.50
    # Perfil suavizado por difusión centrado en x = 0
    z = (true_vs / 2.0) * (1.0 - erf(x / 3.0))

    metrics = sk.measure_scarp(
        distance=x,
        elevation=z,
        upper_range=(-45, -15),
        lower_range=(15, 45),
    )

    assert np.isclose(metrics.vertical_separation, true_vs, atol=0.01)
    assert np.isclose(metrics.scarp_height, true_vs, atol=0.02)
    assert np.isclose(metrics.scarp_center, 0.0, atol=0.2)


def test_tilted_regional_slope_scarp():
    """Valida que la separación vertical se recupere correctamente en una ladera inclinada."""
    x = np.linspace(-60, 60, 1201)
    true_vs = 3.20
    regional_slope = -0.08  # Pendiente regional del 8%
    z = regional_slope * x + (true_vs / 2.0) * (1.0 - erf(x / 2.5))

    metrics = sk.measure_scarp(
        distance=x,
        elevation=z,
        upper_range=(-55, -20),
        lower_range=(20, 55),
    )

    assert np.isclose(metrics.vertical_separation, true_vs, atol=0.02)
    assert metrics.scarp_height > metrics.vertical_separation