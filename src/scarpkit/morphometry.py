from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import siegelslopes


@dataclass(frozen=True)
class SurfaceFit:
    """Far-field line expressed around the centroid of the retained samples."""

    slope: float
    x_mean: float
    z_mean: float
    retained: int
    available: int
    x_min: float
    x_max: float
    excluded_distances: tuple[float, ...] = ()

    def elevation_at(self, distance):
        return self.z_mean + self.slope * (distance - self.x_mean)


@dataclass(frozen=True)
class WindowStability:
    """Range of Vs over admissible shifts, including the nominal measurement."""

    minimum: float
    maximum: float
    step: float
    valid_combinations: int
    reasons: tuple[str, ...]
    all_sample_separation: float
    center_range_minimum: float | None = None
    center_range_maximum: float | None = None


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
    upper_fit: SurfaceFit | None = None
    lower_fit: SurfaceFit | None = None
    stability: WindowStability | None = None
    method: str = "ols"


def _fit_surface_at_x0(
    x: np.ndarray, z: np.ndarray, x0: float, method: str
) -> tuple[SurfaceFit, float]:
    """Screen residuals, then fit by least squares on the retained observations."""
    available = x.size
    excluded_distances = ()
    if available < 3:
        raise ValueError(
            "Se requieren al menos 3 puntos en cada segmento de superficie."
        )
    if method == "robust" and available >= 5:
        # Bound the quadratic cost of the repeated-median pilot. Screen all data.
        pilot = np.linspace(0, available - 1, min(available, 129), dtype=int)
        dx, dz = x - x[0], z - z[0]
        slope, intercept = siegelslopes(dz[pilot], dx[pilot])
        residual = dz - (slope * dx + intercept)
        deviation = np.abs(residual - np.median(residual))
        rounding = 64 * np.finfo(float).eps * max(1.0, np.max(np.abs(z)))
        keep = deviation <= max(3.5 * 1.4826 * np.median(deviation), rounding)
        if np.count_nonzero(keep) >= 3:
            excluded_distances = tuple(x[~keep].tolist())
            x, z = x[keep], z[keep]

    n = x.size
    x_mean, z_mean = np.mean(x), np.mean(z)
    centered = x - x_mean
    ss_x = np.dot(centered, centered)
    m = np.dot(centered, z - z_mean) / ss_x
    fit = SurfaceFit(
        float(m),
        float(x_mean),
        float(z_mean),
        n,
        available,
        float(x[0]),
        float(x[-1]),
        excluded_distances,
    )
    residuals = z - fit.elevation_at(x)

    # Varianza residual y error estándar de la línea de regresión evaluada en x0
    s_err = np.sqrt(np.sum(residuals**2) / (n - 2))
    se_at_x0 = s_err * np.sqrt((1.0 / n) + ((x0 - x_mean) ** 2) / ss_x)

    return fit, float(se_at_x0)


def _measure_once(
    distance: np.ndarray,
    elevation: np.ndarray,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    scarp_center: float | None,
    method: str,
) -> ScarpMetrics:
    """Calcula los parámetros morfométricos principales de un escarpe de falla.

    Parameters
    ----------
    distance : np.ndarray
        Distancia estrictamente creciente. Todas las longitudes deben utilizar
        la misma unidad lineal para que las pendientes sean ángulos físicos.
    elevation : np.ndarray
        Elevación correspondiente a cada punto de distancia.
    upper_range : tuple[float, float]
        Intervalo (min, max) para ajustar la superficie del bloque superior.
    lower_range : tuple[float, float]
        Intervalo (min, max) para ajustar la superficie del bloque inferior.
    scarp_center : float | None, optional
        Posición x0 del centro del escarpe. Si es None, se detecta automáticamente
        en el punto de máxima pendiente entre ambos bloques.

    Returns
    -------
    ScarpMetrics
        La incertidumbre es un error estándar condicional del ajuste OLS con
        residuos independientes, rangos fijos y centro fijo. H usa la tangente
        de máxima pendiente y es NaN si no tiene dos intersecciones definidas.
    """
    x = np.asarray(distance, dtype=float)
    z = np.asarray(elevation, dtype=float)

    if x.shape != z.shape or x.ndim != 1:
        raise ValueError(
            "distance y elevation deben ser arreglos 1D de igual longitud."
        )
    if not np.all(np.isfinite(x)) or np.any(np.diff(x) <= 0):
        raise ValueError("distance debe ser finita y estrictamente creciente.")
    for interval in (upper_range, lower_range):
        if (
            len(interval) != 2
            or not np.all(np.isfinite(interval))
            or interval[0] >= interval[1]
        ):
            raise ValueError(
                "Cada intervalo de ajuste necesita dos límites finitos crecientes."
            )
    left, right = sorted((upper_range, lower_range), key=lambda interval: interval[0])
    if left[1] >= right[0]:
        raise ValueError("Los intervalos de ajuste deben estar separados.")

    # Máscaras para las superficies de campo lejano (far-field)
    upper_mask = (x >= upper_range[0]) & (x <= upper_range[1]) & np.isfinite(z)
    lower_mask = (x >= lower_range[0]) & (x <= lower_range[1]) & np.isfinite(z)

    # Zona del escarpe comprendida entre ambos intervalos
    scarp_min, scarp_max = left[1], right[0]
    scarp_mask = (x >= scarp_min) & (x <= scarp_max)

    if np.sum(scarp_mask) < 3:
        raise ValueError(
            "No hay suficientes puntos en la zona del escarpe entre los rangos dados."
        )

    x_scarp = x[scarp_mask]
    z_scarp = z[scarp_mask]
    if not np.all(np.isfinite(z_scarp)):
        raise ValueError("Hay huecos de elevación en la cara del escarpe.")

    # Gradiente topográfico en la zona del escarpe
    dz_dx = np.gradient(z_scarp, x_scarp)
    max_idx = int(np.argmax(np.abs(dz_dx)))
    max_gradient = float(dz_dx[max_idx])
    max_slope_deg = float(np.degrees(np.arctan(np.abs(max_gradient))))

    if scarp_center is None:
        # A planar face has many equally steep samples. Its midpoint is invariant
        # to scan direction and roundoff within that contiguous face.
        tied = np.isclose(dz_dx, max_gradient, rtol=1e-10, atol=1e-12)
        first = last = max_idx
        while first > 0 and tied[first - 1]:
            first -= 1
        while last + 1 < tied.size and tied[last + 1]:
            last += 1
        x0 = float((x_scarp[first] + x_scarp[last]) / 2)
    else:
        x0 = float(scarp_center)
    if not scarp_min <= x0 <= scarp_max:
        raise ValueError("scarp_center debe estar entre los intervalos de ajuste.")

    # Ajuste lineal de superficies superior e inferior proyectadas a x0
    upper, se_u0 = _fit_surface_at_x0(x[upper_mask], z[upper_mask], x0, method)
    lower, se_l0 = _fit_surface_at_x0(x[lower_mask], z[lower_mask], x0, method)
    z_u0, z_l0 = upper.elevation_at(x0), lower.elevation_at(x0)
    m_u, m_l = upper.slope, lower.slope

    vertical_separation = abs(z_u0 - z_l0)
    uncertainty = float(np.sqrt(se_u0**2 + se_l0**2))

    # Altura del escarpe (H): diferencia vertical entre intersecciones de la tangente
    # del escarpe con las superficies superior e inferior
    x_face, z_face = x_scarp[max_idx], z_scarp[max_idx]
    if not np.isclose(max_gradient, m_u) and not np.isclose(max_gradient, m_l):
        crest_offset = (upper.elevation_at(x_face) - z_face) / (max_gradient - m_u)
        toe_offset = (lower.elevation_at(x_face) - z_face) / (max_gradient - m_l)
        scarp_height = abs(max_gradient * (crest_offset - toe_offset))
    else:
        scarp_height = np.nan

    return ScarpMetrics(
        vertical_separation=float(vertical_separation),
        uncertainty=uncertainty,
        scarp_height=float(scarp_height),
        max_slope_deg=max_slope_deg,
        scarp_center=x0,
        upper_slope_deg=float(np.degrees(np.arctan(abs(m_u)))),
        lower_slope_deg=float(np.degrees(np.arctan(abs(m_l)))),
        upper_fit=upper,
        lower_fit=lower,
        method=method,
    )


def measure_scarp(
    distance: np.ndarray,
    elevation: np.ndarray,
    upper_range: tuple[float, float],
    lower_range: tuple[float, float],
    scarp_center: float | None = None,
    *,
    method: str = "robust",
    assess_stability: bool = True,
    stability_tolerance: float = 0.20,
    window_shift: float | None = None,
) -> ScarpMetrics:
    """Mide Vs y H en unidades lineales comunes de distancia y elevación.

    Por defecto se filtran valores atípicos en cada superficie antes del ajuste
    lineal. method='ols' reproduce el ajuste con todos los puntos finitos.
    El error estándar es condicional al centro, las ventanas y la selección de
    puntos. El centro automático usa la máxima pendiente absoluta entre ventanas.
    Un centro explícito se conserva en todas las perturbaciones.

    stability evalúa hasta nueve combinaciones desplazando cada ventana un
    paso (mediana de los incrementos en distancia) o la distancia positiva
    window_shift indicada por el usuario. El aviso de sensibilidad
    usa la amplitud del rango dividida entre Vs y el umbral stability_tolerance.
    assess_stability=False omite esas evaluaciones.
    """
    if method not in ("robust", "ols"):
        raise ValueError("method debe ser 'robust' u 'ols'.")
    if not np.isfinite(stability_tolerance) or stability_tolerance < 0:
        raise ValueError("stability_tolerance debe ser finita y no negativa.")
    if window_shift is not None and (not np.isfinite(window_shift) or window_shift <= 0):
        raise ValueError("window_shift debe ser finita y positiva.")
    x, z = np.asarray(distance, dtype=float), np.asarray(elevation, dtype=float)
    base = _measure_once(x, z, upper_range, lower_range, scarp_center, method)
    if not assess_stability:
        return base
    step = float(np.median(np.diff(x)) if window_shift is None else window_shift)
    values = [base.vertical_separation]
    for du in (-step, 0.0, step):
        for dl in (-step, 0.0, step):
            if du == dl == 0:
                continue
            upper = np.asarray(upper_range) + du
            lower = np.asarray(lower_range) + dl
            if any(
                shift and (interval[0] < x[0] or interval[1] > x[-1])
                for shift, interval in ((du, upper), (dl, lower))
            ):
                continue
            try:
                variant = _measure_once(x, z, upper, lower, scarp_center, method)
            except ValueError:
                continue  # Invalid perturbed geometry or insufficient finite samples.
            values.append(variant.vertical_separation)
    low, high = min(values), max(values)
    reasons = []
    rounding = 64 * np.finfo(float).eps * max(1.0, np.max(np.abs(z[np.isfinite(z)])))
    if high - low > max(base.vertical_separation * stability_tolerance, rounding):
        reasons.append("window sensitivity")
    if len(values) < 9:
        reasons.append("incomplete window shifts")
    fits = (base.upper_fit, base.lower_fit)
    if any(
        max(f.x_min - base.scarp_center, base.scarp_center - f.x_max)
        > f.x_max - f.x_min
        for f in fits
    ):
        reasons.append("long extrapolation")
    if any(f.retained <= 0.8 * f.available for f in fits):
        reasons.append("many excluded samples")
    if method == "robust" and any(f.available < 5 for f in fits):
        reasons.append("too few samples for screening")
    all_sample = base.vertical_separation
    if any(f.retained < f.available for f in fits):
        all_sample = _measure_once(
            x, z, upper_range, lower_range, base.scarp_center, "ols"
        ).vertical_separation
        if abs(all_sample - base.vertical_separation) > max(
            2 * base.uncertainty, rounding
        ):
            reasons.append("fit sensitive to exclusions")
    if (
        base.lower_fit.elevation_at(base.scarp_center)
        - base.upper_fit.elevation_at(base.scarp_center)
        > rounding
    ):
        reasons.append("surface order reversed")
    left, right = sorted((upper_range, lower_range), key=lambda interval: interval[0])
    face = x[(x >= left[1]) & (x <= right[0])]
    if scarp_center is None and base.scarp_center in (face[0], face[-1]):
        reasons.append("center at face boundary")
    # With both fitted lines fixed, signed separation is affine in the center.
    # Its magnitude reaches zero if the lines cross inside the admissible interval.
    ends = np.array([left[1], right[0]])
    gaps = base.upper_fit.elevation_at(ends) - base.lower_fit.elevation_at(ends)
    center_min = 0.0 if min(gaps) <= 0 <= max(gaps) else float(min(abs(gaps)))
    base.stability = WindowStability(
        low,
        high,
        step,
        len(values),
        tuple(reasons),
        all_sample,
        center_min,
        float(max(abs(gaps))),
    )
    return base
