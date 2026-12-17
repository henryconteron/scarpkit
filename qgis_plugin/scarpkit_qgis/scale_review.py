"""Present the read-only check in the suggestion dialog and measurement panel."""

import numpy as np

from .engine import sk


def check_scales(panel, upper, lower, center):
    sw = panel.swath
    params = panel.measurement_parameters()
    try:
        return sk.review_window_scales(
            sw.distance,
            sw.mean,
            upper,
            lower,
            center,
            method=params["method"],
            window_shift=params["window_shift"],
            pixel_size=max(
                (panel.metadata or {}).get("pixel_size_m") or (), default=None
            ),
            complete=sw.valid_sample_counts == sw.requested_samples_per_position,
        )
    except (ValueError, TypeError, ArithmeticError, np.linalg.LinAlgError):
        # An invalid check must never invalidate a valid measurement.
        return None


_REASONS = {
    "order": "A does not project above B at C. Check the selected sides.",
    "weak": "Weak signal · The fitted separation is small relative to surface noise. Check C and both surfaces.",
    "short": "Too little support · Use longer windows on continuous terrain.",
    "retention": "The fit rejected over 20% of a window. Inspect the excluded samples.",
    "coverage": "Check gaps and incomplete swath coverage between and within the windows.",
    "fit": "The fit could not be checked. Inspect the profile and C.",
}


def scale_text(t, review):
    """Return a status and a separate warning. Never equate missing trials to zero."""
    if review is None:
        return t(
            "Multiple scales · Check the center, window limits and sampling parameters."
        ), ""
    if review.status != "ok":
        return t("Multiple scales") + " · " + t(_REASONS[review.status]), ""
    sides = (("A", review.upper), ("B", review.lower))

    def labels(condition):
        return " + ".join(label for label, side in sides if condition(side))

    step = review.step
    title = t(
        "Outward shifts · {a:.3g} / {b:.3g} / {c:.3g} m · C fixed",
        a=step,
        b=2 * step,
        c=3 * step,
    )

    def series(side):
        return " / ".join(
            "—" if v is None else ("0" if abs(v) < 1.0e-9 else t("{v:+.3g}", v=v))
            for v in side.changes
        )

    summary = [
        title if review.all_checks_available else t("{result} · partial", result=title)
    ]
    if any(v is not None for _, side in sides for v in side.changes):
        summary.append(
            t(
                "ΔVs (m) · A {high} · B {low}",
                high=series(review.upper),
                low=series(review.lower),
            )
        )
    dropped = labels(lambda s: "retention" in s.omissions)
    if dropped:
        summary.append(
            t("Shift omitted on {side} · More than 20% excluded.", side=dropped)
        )
    missing = labels(lambda s: not s.supported and not s.gradient_supported)
    if missing:
        summary.append(
            t(
                "Insufficient data on {side}. Check gaps and extend the profile if possible.",
                side=missing,
            )
        )
    if any(s.gradient_reason == "spacing" for _, s in sides):
        summary.append(t("Local slopes need uniform samples at whole-step offsets."))
    elif any(s.gradient_reason and s.supported for _, s in sides):
        summary.append(t("Limited support for local slopes. Check the outer margins."))
    if any("coverage" in s.omissions for _, s in sides):
        summary.append(t("Incomplete coverage beyond the windows."))
    if review.marginal:
        summary.append(
            t(
                "Marginal slope contrast ({side}) · Check surface continuity on the map.",
                side=labels(lambda s: s.gradient_marginal),
            )
        )
    elif review.complete and not review.alert and review.all_checks_available:
        summary.append(
            t("No scale alert. Confirm both surfaces independently.")
        )
    if not review.alert:
        return "\n".join(summary), ""
    affected = labels(lambda s: s.alert)
    drift = labels(lambda s: s.shift_alert)
    gradient = labels(lambda s: s.gradient_alert)
    details = []
    if drift:
        details.append(t("Vs changes with window shifts ({side})", side=drift))
    if gradient:
        details.append(t("Local slopes disagree with the fit ({side})", side=gradient))
    if review.joint:
        details.append(t("Both slope effects reinforce each other"))
    return "\n".join(summary), t("Review {side}", side=affected) + " · " + " · ".join(
        details
    )
