from dataclasses import dataclass
import numpy as np


@dataclass
class ScarpMetrics:
    """Resultados morfométricos de un perfil transversal a un escarpe de falla."""

    vertical_separation: float
    uncertainty: float
    scarp_height: float
    max_slope_deg: float
    scarp_center: float
    upper_slope_deg: float
    lower_slope_deg: float


def _fit_surface_at_x0(
    x: np.ndarray, z: np.ndarray, x0: float
) -> tuple[float, float, float, float]:
    """Ajusta una recta z = m*x + b y calcula su proyección y error estándar en x0."""
    n = len(x)
    if n < 3:
        raise ValueError("Se requieren al menos 3 puntos en cada segmento de superficie.")

    m, b = np.polyfit(x, z, deg=1)
    z_pred = m * x + b
    residuals = z - z_pred

    # Varianza residual y error estándar de la línea de regresión evaluada en x0
    s_err = np.sqrt(np.sum(residuals**2) / (n - 2))
    x_mean = np.mean(x)
    ss_x = np.sum((x - x_mean) ** 2)
    se_at_x0 = s_err * np.sqrt((1.0 / n) + ((x0 - x_mean) ** 2) / ss_x)

    z_at_x0 = m * x0 + b
    return float(m), float(b), float(z_at_x0), float(se_at_x0)


def measure_scarp(
    distance: np.ndarray,
    elevation: np.ndarray,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    scarp_center: float | None = None,
) -> ScarpMetrics:
    """Calcula los parámetros morfométricos principales de un escarpe de falla.

    Parameters
    ----------
    distance : np.ndarray
        Distancia a lo largo del perfil en metros (debe estar ordenada ascendentemente).
    elevation : np.ndarray
        Elevación en metros correspondiente a cada punto de distancia.
    upper_range : tuple[float, float]
        Intervalo (min, max) en metros para ajustar la superficie del bloque superior.
    lower_range : tuple[float, float]
        Intervalo (min, max) en metros para ajustar la superficie del bloque inferior.
    scarp_center : float | None, optional
        Posición x0 del centro del escarpe. Si es None, se detecta automáticamente
        en el punto de máxima pendiente entre ambos bloques.

    Returns
    -------
    ScarpMetrics
        Objeto con separación vertical, incertidumbre, altura de escarpe y pendientes.
    """
    x = np.asarray(distance, dtype=float)
    z = np.asarray(elevation, dtype=float)

    if x.shape != z.shape or x.ndim != 1:
        raise ValueError("distance y elevation deben ser arreglos 1D de igual longitud.")

    # Máscaras para las superficies de campo lejano (far-field)
    upper_mask = (x >= upper_range[0]) & (x <= upper_range[1])
    lower_mask = (x >= lower_range[0]) & (x <= lower_range[1])

    # Zona del escarpe comprendida entre ambos intervalos
    scarp_min = min(upper_range[1], lower_range[1])
    scarp_max = max(upper_range[0], lower_range[0])
    scarp_mask = (x >= scarp_min) & (x <= scarp_max)

    if np.sum(scarp_mask) < 3:
        raise ValueError("No hay suficientes puntos en la zona del escarpe entre los rangos dados.")

    x_scarp = x[scarp_mask]
    z_scarp = z[scarp_mask]

    # Gradiente topográfico en la zona del escarpe
    dz_dx = np.gradient(z_scarp, x_scarp)
    max_idx = int(np.argmax(np.abs(dz_dx)))
    max_gradient = float(dz_dx[max_idx])
    max_slope_deg = float(np.degrees(np.arctan(np.abs(max_gradient))))

    x0 = float(x_scarp[max_idx]) if scarp_center is None else float(scarp_center)
    z0 = float(np.interp(x0, x, z))

    # Ajuste lineal de superficies superior e inferior proyectadas a x0
    m_u, b_u, z_u0, se_u0 = _fit_surface_at_x0(x[upper_mask], z[upper_mask], x0)
    m_l, b_l, z_l0, se_l0 = _fit_surface_at_x0(x[lower_mask], z[lower_mask], x0)

    vertical_separation = abs(z_u0 - z_l0)
    uncertainty = float(np.sqrt(se_u0**2 + se_l0**2))

    # Altura del escarpe (H): diferencia vertical entre intersecciones de la tangente
    # del escarpe con las superficies superior e inferior
    b_s = z0 - max_gradient * x0
    if abs(max_gradient - m_u) > 1e-6 and abs(max_gradient - m_l) > 1e-6:
        x_crest = (b_u - b_s) / (max_gradient - m_u)
        x_toe = (b_l - b_s) / (max_gradient - m_l)
        scarp_height = abs((m_u * x_crest + b_u) - (m_l * x_toe + b_l))
    else:
        scarp_height = vertical_separation

    return ScarpMetrics(
        vertical_separation=float(vertical_separation),
        uncertainty=uncertainty,
        scarp_height=float(scarp_height),
        max_slope_deg=max_slope_deg,
        scarp_center=x0,
        upper_slope_deg=float(np.degrees(np.arctan(abs(m_u)))),
        lower_slope_deg=float(np.degrees(np.arctan(abs(m_l)))),
    )