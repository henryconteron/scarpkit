from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.special import ndtr
from scipy.stats import siegelslopes

from .face import FaceFit, ScaledSlope, fit_face, scaled_slope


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
    signed_minimum: float | None = None
    signed_maximum: float | None = None


@dataclass
class SpatialUncertainty:
    """Conditional SD under a supplied stationary exponential error covariance."""

    standard_error: float
    elevation_sigma: float
    correlation_length: float
    model: str = "exponential"


@dataclass(frozen=True)
class CenterUncertainty:
    """Moments for an independent normal projection center and uncertain fits."""

    standard_error: float
    center_sigma: float
    position_standard_error: float
    interaction_standard_error: float
    gap_probability: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class SurfaceSplit:
    """Change at the center when one surface is fitted on either half-window."""

    near_samples: int
    far_samples: int
    near_delta: float | None
    far_delta: float | None
    projection_span: float | None
    status: str


@dataclass(frozen=True)
class SurfaceReview:
    tolerance: float
    upper: SurfaceSplit
    lower: SurfaceSplit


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
    spatial_uncertainty: SpatialUncertainty | None = None
    center_uncertainty: CenterUncertainty | None = None
    surface_review: SurfaceReview | None = None
    scaled_slope: ScaledSlope | None = None
    face_fit: FaceFit | None = None
    multiple_peaks: bool = False


def _profile_array(values):
    """Keep masked DEM samples missing, including integer rasters with sentinels."""
    if np.ma.isMaskedArray(values):
        return np.ma.asarray(values, dtype=float).filled(np.nan)
    return np.asarray(values, dtype=float)


def _coverage_array(values):
    """A masked coverage flag cannot establish that a sample is complete."""
    if np.ma.isMaskedArray(values):
        return np.ma.asarray(values, dtype=bool).filled(False)
    return np.asarray(values, dtype=bool)


def _shift_window(x, interval, shift, nominal):
    """Move a test window, allowing for roundoff at exact sample boundaries."""
    if not shift:
        return interval

    # The median step can inherit roundoff from either end of the profile.
    # Limit the tolerance on irregular grids and for deliberate tiny shifts.
    rounding = 16 * np.spacing(max(1.0, abs(x[0]), abs(x[-1])))

    def move(bound):
        target = float(bound) + shift
        i = min(int(x.searchsorted(target)), len(x) - 1)
        if i and abs(x[i - 1] - target) < abs(x[i] - target):
            i -= 1
        local = min(nominal, abs(shift))
        if i:
            local = min(local, x[i] - x[i - 1])
        if i + 1 < x.size:
            local = min(local, x[i + 1] - x[i])
        if abs(target - x[i]) <= min(rounding, local * 1e-7):
            return float(x[i])
        return target

    return move(interval[0]), move(interval[1])


def _reverse_metrics(metrics):
    """Map an upper-to-lower fit back to the original increasing distance axis."""
    def line(fit):
        return replace(
            fit, slope=-fit.slope, x_mean=-fit.x_mean,
            x_min=-fit.x_max, x_max=-fit.x_min,
            excluded_distances=tuple(-d for d in reversed(fit.excluded_distances)),
        )

    def endpoints(pair):
        return None if pair is None else tuple((-d, h) for d, h in reversed(pair))

    slope, face = metrics.scaled_slope, metrics.face_fit
    return replace(
        metrics,
        scarp_center=-metrics.scarp_center,
        upper_fit=line(metrics.upper_fit),
        lower_fit=line(metrics.lower_fit),
        scaled_slope=replace(slope, segment=endpoints(slope.segment)) if slope else None,
        face_fit=replace(
            face, segment=endpoints(face.segment), intersections=endpoints(face.intersections)
        ) if face else None,
    )


def _retained_mask(x, z, interval, fit):
    return (
        (x >= interval[0]) & (x <= interval[1]) & np.isfinite(z)
        & ~np.isin(x, fit.excluded_distances)
    )


def _spatial_uncertainty(x, z, ranges, metrics, sigma, length, center_sigma):
    """Propagate OLS prediction weights through Cij = sigma² exp(-|xi-xj|/L).

    The weights include slope/intercept covariance and covariance across windows.
    An innovation recursion evaluates w.T @ C @ w with O(n) work and storage.
    Retained robust samples are held fixed, as in the conditional OLS SE.
    """
    positions, weights = [], []
    for interval, fit, sign in zip(
        ranges, (metrics.upper_fit, metrics.lower_fit), (1, -1)
    ):
        selected = x[_retained_mask(x, z, interval, fit)]
        centered = selected - fit.x_mean
        slope_weights = centered / np.dot(centered, centered)
        prediction = 1 / selected.size + (metrics.scarp_center - fit.x_mean) * slope_weights
        positions.append(selected)
        weights.append(sign * np.column_stack((prediction, slope_weights)))
    positions, weights = np.concatenate(positions), np.concatenate(weights)
    order = np.argsort(positions)
    positions, weights = positions[order], weights[order]
    # For normalized errors e_i = rho_i e_(i-1) + eta_i, independent eta_i
    # have variance 1-rho_i**2. Accumulate their weighted contributions backward.
    # All variance terms are nonnegative; expm1 preserves almost-shared errors.
    running, variance = weights[-1].copy(), np.zeros(2)
    for i in range(positions.size - 1, 0, -1):
        decay = (positions[i] - positions[i - 1]) / length
        variance += -np.expm1(-2 * decay) * running**2
        running = weights[i - 1] + np.exp(-decay) * running
    variance += running**2
    deviations = sigma * np.sqrt(variance)
    spatial = SpatialUncertainty(float(deviations[0]), sigma, length)
    center = None
    if center_sigma is not None:
        position_sd = center_sigma * abs(metrics.upper_fit.slope - metrics.lower_fit.slope)
        interaction_sd = center_sigma * deviations[1]
        left, right = sorted(ranges, key=lambda interval: interval[0])
        low, high = left[1], right[0]
        probability, reasons = 1.0, ()
        if center_sigma > 0:
            probability = float(
                ndtr((high - metrics.scarp_center) / center_sigma)
                - ndtr((low - metrics.scarp_center) / center_sigma)
            )
            if (metrics.scarp_center - 1.96 * center_sigma < low
                    or metrics.scarp_center + 1.96 * center_sigma > high):
                reasons = ("95% center range crosses fit windows",)
        center = CenterUncertainty(
            float(np.hypot(spatial.standard_error, np.hypot(position_sd, interaction_sd))),
            float(center_sigma), float(position_sd), float(interaction_sd), probability, reasons,
        )
    return spatial, center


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
        # Coordinate roundoff also becomes elevation roundoff through the slope.
        rounding = 64 * np.finfo(float).eps * max(
            1.0, np.max(np.abs(z)), abs(slope) * np.max(np.abs(x))
        )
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


def _review_surface(x, z, interval, fit, center, tolerance):
    """Refit retained samples in two disjoint halves at a common center."""
    keep = _retained_mask(x, z, interval, fit)
    x, z = x[keep], z[keep]
    midpoint = interval[0] + (interval[1] - interval[0]) / 2
    # Exclude the midpoint from both halves, including rounding at a large origin.
    rounding = 4 * np.spacing(max(abs(interval[0]), abs(interval[1])))
    left, right = x - midpoint < -rounding, x - midpoint > rounding
    near, far = (right, left) if center > midpoint else (left, right)
    near_count, far_count = int(near.sum()), int(far.sum())
    if min(near_count, far_count) < 3:
        return SurfaceSplit(near_count, far_count, None, None, None, "insufficient_samples")

    # A linear fit of residuals gives the exact change from the nominal projection.
    residuals = z - fit.elevation_at(x)
    near_fit, _ = _fit_surface_at_x0(x[near], residuals[near], center, "ols")
    far_fit, _ = _fit_surface_at_x0(x[far], residuals[far], center, "ols")
    near_delta = float(near_fit.elevation_at(center))
    far_delta = float(far_fit.elevation_at(center))
    span = max(0.0, near_delta, far_delta) - min(0.0, near_delta, far_delta)
    status = "sensitive" if span > tolerance else "within_tolerance"
    return SurfaceSplit(near_count, far_count, near_delta, far_delta, span, status)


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
    x = _profile_array(distance)
    z = _profile_array(elevation)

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

    peaks = np.flatnonzero(np.isclose(abs(dz_dx), abs(max_gradient), rtol=1e-10, atol=1e-12))
    multiple = bool(
        abs(max_gradient) > 1e-12
        and (np.any(np.diff(peaks) > 1) or np.any(np.signbit(dz_dx[peaks]) != np.signbit(max_gradient)))
    )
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
        multiple_peaks=multiple,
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
    elevation_sigma: float | None = None,
    correlation_length: float | None = None,
    center_sigma: float | None = None,
    surface_tolerance: float | None = None,
    slope_scale: float | None = None,
    fit_scarp_face: bool = False,
) -> ScarpMetrics:
    """Mide Vs y H en unidades lineales comunes de distancia y elevación.

    Las elevaciones enmascaradas por NumPy se tratan como NaN. Una distancia
    enmascarada invalida el eje. Los límites de los desplazamientos de prueba
    admiten redondeo numérico en las muestras sin mover la selección original.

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

    elevation_sigma y correlation_length, juntos, añaden una desviación estándar
    condicional con covarianza exponencial de errores de elevación. Se expresan
    en la unidad del perfil y describen el perfil muestreado, incluido el promedio
    de franja cuando corresponda. Deben proceder de un modelo de error del estudio.
    El centro, las superficies y las exclusiones se mantienen fijos en ese modelo.

    center_sigma añade un centro normal independiente, de media scarp_center y
    desviación en la unidad del perfil. Requiere centro explícito y el modelo
    espacial. Propaga también la interacción entre centro y pendientes inciertas.
    Las ventanas y exclusiones permanecen fijas. La SD corresponde a la separación
    firmada, cuya magnitud puede tener una distribución asimétrica cerca de cero.

    surface_tolerance activa una revisión de proyección por mitades en cada
    ventana. El umbral absoluto usa la unidad del perfil. Compara las dos
    proyecciones parciales y la nominal en el centro elegido.
    """
    if method not in ("robust", "ols"):
        raise ValueError("method debe ser 'robust' u 'ols'.")
    if not np.isfinite(stability_tolerance) or stability_tolerance < 0:
        raise ValueError("stability_tolerance debe ser finita y no negativa.")
    if window_shift is not None and (not np.isfinite(window_shift) or window_shift <= 0):
        raise ValueError("window_shift debe ser finita y positiva.")
    if surface_tolerance is not None and (not np.isfinite(surface_tolerance) or surface_tolerance <= 0):
        raise ValueError("surface_tolerance debe ser finita y positiva.")
    if (elevation_sigma is None) != (correlation_length is None):
        raise ValueError("Indica elevation_sigma y correlation_length juntos.")
    if elevation_sigma is not None:
        if not np.isfinite(elevation_sigma) or elevation_sigma < 0:
            raise ValueError("elevation_sigma debe ser finita y no negativa.")
        if not np.isfinite(correlation_length) or correlation_length <= 0:
            raise ValueError("correlation_length debe ser finita y positiva.")
    if center_sigma is not None:
        if not np.isfinite(center_sigma) or center_sigma < 0:
            raise ValueError("center_sigma debe ser finita y no negativa.")
        if scarp_center is None or elevation_sigma is None:
            raise ValueError(
                "center_sigma requiere scarp_center explícito, elevation_sigma "
                "y correlation_length. Usa un centro independiente del ruido del perfil."
            )
    x, z = _profile_array(distance), _profile_array(elevation)
    # Use the same physical order for the robust pilot, tied gradients and
    # the nonlinear face solver, regardless of the digitising direction.
    reverse = (
        x.ndim == z.ndim == 1
        and np.shape(upper_range) == np.shape(lower_range) == (2,)
        and upper_range[0] > lower_range[0]
    )
    if reverse:
        x, z = -x[::-1], z[::-1]
        upper_range = (-float(upper_range[1]), -float(upper_range[0]))
        lower_range = (-float(lower_range[1]), -float(lower_range[0]))
        if scarp_center is not None:
            scarp_center = -float(scarp_center)
    base = _measure_once(x, z, upper_range, lower_range, scarp_center, method)
    if surface_tolerance is not None:
        tolerance = float(surface_tolerance)
        base.surface_review = SurfaceReview(
            tolerance,
            _review_surface(x, z, upper_range, base.upper_fit, base.scarp_center, tolerance),
            _review_surface(x, z, lower_range, base.lower_fit, base.scarp_center, tolerance),
        )
    if elevation_sigma is not None:
        base.spatial_uncertainty, base.center_uncertainty = _spatial_uncertainty(
            x, z, (upper_range, lower_range), base,
            float(elevation_sigma), float(correlation_length), center_sigma,
        )
    if slope_scale is not None or fit_scarp_face:
        left, right = sorted((upper_range, lower_range), key=lambda interval: interval[0])
        if slope_scale is not None:
            if not np.isfinite(slope_scale) or slope_scale <= 0:
                raise ValueError("Slope scale must be positive and finite.")
            face = (x >= left[1]) & (x <= right[0])
            base.scaled_slope = scaled_slope(x[face], z[face], slope_scale)
        if fit_scarp_face:
            fits = sorted((base.upper_fit, base.lower_fit), key=lambda fit: fit.x_mean)
            base.face_fit = fit_face(x, z, left, right, *fits)
    if not assess_stability:
        return _reverse_metrics(base) if reverse else base
    nominal = float(np.median(np.diff(x)))
    step = nominal if window_shift is None else float(window_shift)

    def signed_gap(m):
        return float(m.upper_fit.elevation_at(m.scarp_center)
                     - m.lower_fit.elevation_at(m.scarp_center))

    values = [base.vertical_separation]
    signed = [signed_gap(base)]
    shifts = (-step, 0.0, step)
    uppers = [_shift_window(x, upper_range, du, nominal) for du in shifts]
    lowers = [_shift_window(x, lower_range, dl, nominal) for dl in shifts]
    for du, upper in zip(shifts, uppers):
        for dl, lower in zip(shifts, lowers):
            if du == dl == 0:
                continue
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
            signed.append(signed_gap(variant))
    low, high = min(values), max(values)
    reasons = []
    rounding = 64 * np.finfo(float).eps * max(1.0, np.max(np.abs(z[np.isfinite(z)])))
    if min(signed) < -rounding and max(signed) > rounding:
        reasons.append("surface order changes with window shifts")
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
    if base.multiple_peaks:
        reasons.append("multiple steepest zones")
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
        min(signed),
        max(signed),
    )
    return _reverse_metrics(base) if reverse else base
