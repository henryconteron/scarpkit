"""Optional preview of two candidate fitting windows. Edits require an explicit click."""

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

from .scale_review import check_scales, scale_text

REASONS = {
    "short": "Extend the transect on both sides. There is too little support at this resolution.",
    "gap": "Insufficient continuous DEM coverage near the center. Check gaps and swath width.",
    "center": "Mark the center inside the profile using C.",
    "shape": "The profile lacks a distinct central face with two consistent outer slopes. Check C or mark A and B manually.",
    "unstable": "The fitted surfaces are sensitive to the selected interval. Inspect slope breaks and mark A and B manually.",
    "tolerance": "The half-window projections exceed your surface tolerance. Review both flanks manually.",
    "order": "Surface order is inconsistent. Check A, B and C manually.",
    "ambiguous": "Several scales give conflicting solutions. Inspect the profile for multiple scarps or terraces.",
}


class SuggestionDialog(QDialog):
    def __init__(self, parent, suggestion, source, *, retried=False):
        super().__init__(parent)
        self.setObjectName("ScarpkitWindowSuggestion")
        self.suggestion = suggestion
        self.apply_button = None
        self.confirm = None
        self.guide_button = None
        t = parent.text
        title = t("Suggested surfaces · Experimental")
        self.setWindowTitle(title)
        self.resize(780, 540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)

        def line(message, bold=False):
            label = QLabel(message)
            label.setWordWrap(True)
            if bold:
                font = label.font()
                font.setBold(True)
                label.setFont(font)
            layout.addWidget(label)

        ok = suggestion.status == "ok"
        line(
            t(
                "{source} · C = {center:.3f} m",
                source=t(source),
                center=suggestion.center,
            ),
            True,
        )
        if ok:
            line(
                t(
                    "Preview only. Confirm the same geomorphic surface on both sides and keep the scarp face out of A and B."
                )
            )
        else:
            line(
                t("No reliable pair of windows")
                + " · "
                + t(REASONS[suggestion.status]),
                True,
            )

        figure = Figure(figsize=(6.8, 2.6), layout="constrained")
        canvas = FigureCanvasQTAgg(figure)
        canvas.setMinimumHeight(185)
        layout.addWidget(canvas, 1)
        ax = figure.subplots()
        x, z = parent.swath.distance, parent.swath.mean
        ax.plot(x, z, color="#27435a", lw=1.4)
        ax.set_xlabel(t("Distance along profile (m)"))
        ax.set_ylabel(t("Elevation (m)"))
        ax.ticklabel_format(axis="both", style="plain", useOffset=False)
        ax.axvline(suggestion.center, color="#233544", lw=1.1, ls=":")
        ax.grid(alpha=0.18)
        if ok:
            lo, hi = (
                min(suggestion.upper[0], suggestion.lower[0]),
                max(suggestion.upper[1], suggestion.lower[1]),
            )
            pad = (hi - lo) * 0.12
            if hi - lo < 0.65 * np.ptp(x):
                ax.set_xlim(lo - pad, hi + pad)
                visible = z[(x >= lo - pad) & (x <= hi + pad) & np.isfinite(z)]
                dy = max(0.10 * np.ptp(visible), 1e-6)
                ax.set_ylim(visible.min() - dy, visible.max() + dy)
                inset = ax.inset_axes(
                    [
                        0.025 if suggestion.upper[0] > suggestion.lower[0] else 0.73,
                        0.76,
                        0.245,
                        0.20,
                    ]
                )
                inset.plot(x, z, color="#27435a", lw=0.8)
                inset.axvspan(lo, hi, color="#187e87", alpha=0.28)
                inset.set_xticks([])
                inset.set_yticks([])
            for v in suggestion.breaks:
                ax.axvline(v, color="#788895", lw=1, ls="--")
            items = []
            for letter, label, bounds, color in (
                ("A", "Upper surface (A)", suggestion.upper, "#087e83"),
                ("B", "Lower surface (B)", suggestion.lower, "#ae5d0c"),
            ):
                a, b = bounds
                ax.axvspan(a, b, color=color, alpha=0.15)
                inside = (x >= a) & (x <= b)
                ax.plot(x[inside], z[inside], color=color, lw=2.1)
                ax.text(
                    (a + b) / 2,
                    0.055,
                    letter,
                    color=color,
                    weight="bold",
                    ha="center",
                    transform=ax.get_xaxis_transform(),
                    bbox={"boxstyle": "round,pad=.2", "fc": "white", "ec": color},
                )
                items.append(
                    t("{label}    {a:.2f} to {b:.2f} m", label=t(label), a=a, b=b)
                )
            line("     ·     ".join(items), True)
            self.scale_review = check_scales(parent, suggestion.upper, suggestion.lower, suggestion.center)
            summary, notice = scale_text(t, self.scale_review)
            line(summary)
            if notice:
                line(notice, True)
            line(
                t(
                    "Matching scale pairs {count} · Half-fit spread at C    A {u:.3f} m    B {l:.3f} m",
                    count=suggestion.support,
                    u=suggestion.upper_spread,
                    l=suggestion.lower_spread,
                )
            )
            if suggestion.disagreement:
                line(
                    t(
                        "Other adjacent scales disagree. Check the limits before marking."
                    ),
                    True,
                )
            if suggestion.support == 1:
                line(
                    t("Only two adjacent scales agree. Review both limits carefully."),
                    True,
                )
            line(
                t(
                    "Dashed lines mark possible slope breaks. Check for channels, terraces, grabens and antithetic scarps."
                )
            )
            if suggestion.adaptive:

                def effect(probes):
                    values = [p.inner for p in probes if p.inner is not None]
                    if not values:
                        return t("no valid shifts (0/{n})", n=len(probes))
                    # Show the largest single change, never a combined uncertainty.
                    if len(probes) == 1:
                        return t("{value:.3f} m (single shift)", value=abs(values[0]))
                    text = t(
                        "{value:.3f} m ({valid}/{total})",
                        value=max(map(abs, values)),
                        valid=len(values),
                        total=len(probes),
                    )
                    return (
                        t("{result} · partial", result=text)
                        if len(values) < len(probes)
                        else text
                    )

                line(
                    t(
                        "Move the inner edge away · Largest valid change in Vs    A {high}    B {low}",
                        high=effect(suggestion.upper_probe),
                        low=effect(suggestion.lower_probe),
                    )
                )
                line(
                    t(
                        "Valid shifts / tested on each side. A small change does not guarantee accuracy or measure total uncertainty."
                    )
                )
                if any(
                    probe.inner is None
                    for side in (suggestion.upper_probe, suggestion.lower_probe)
                    for probe in side
                ):
                    line(
                        t(
                            "Some shifts failed. Check sample coverage, surface order and stability before marking."
                        )
                    )
                line(
                    t(
                        "Independent lengths · Visual guide only. Check both outer limits and draw A and B manually."
                    ),
                    True,
                )
            elif suggestion.support < 2:
                line(
                    t(
                        "Preview only. Use A and B to mark your own windows on the profile."
                    ),
                    True,
                )
            elif parent.center is not None:
                line(
                    t(
                        "Applying replaces both windows and fixes C at the displayed position. Undo with Ctrl+Z."
                    )
                )
            else:
                line(
                    t(
                        "Preview only. Mark C on the graph, then request a new suggestion to apply it."
                    ),
                    True,
                )
        else:
            if retried:
                line(
                    t(
                        "Independent lengths did not yield a consistent pair. Check the transect or leave the measurement open."
                    ),
                    True,
                )
            elif suggestion.status == "unstable" and parent.center is not None:
                line(
                    t(
                        "You can request an experimental guide. It cannot be applied directly."
                    )
                )
            else:
                line(t("Use C on the graph to change the center before trying again."))
        buttons = QDialogButtonBox()
        keep = buttons.addButton(
            t("Keep current selection"), QDialogButtonBox.ButtonRole.RejectRole
        )
        keep.setDefault(True)
        keep.setFocus()
        buttons.rejected.connect(self.reject)
        if parent.center is None:
            mark = buttons.addButton(
                t("Mark center (C)"), QDialogButtonBox.ButtonRole.ActionRole
            )

            def select_center():
                self.reject()
                parent.selection.setCurrentIndex(parent.selection.findData("center"))

            mark.clicked.connect(select_center)
        if (
            not retried
            and suggestion.status in ("short", "unstable")
            and parent.center is not None
            and len(x) >= 35
        ):
            self.guide_button = buttons.addButton(
                t("Try independent lengths"), QDialogButtonBox.ButtonRole.ActionRole
            )
            self.guide_button.setAutoDefault(False)
        if suggestion.can_apply and parent.center is not None:
            self.confirm = QCheckBox(
                t("I checked both surfaces and the center on the map and profile.")
            )
            layout.addWidget(self.confirm)
            self.apply_button = buttons.addButton(
                t("Apply windows"), QDialogButtonBox.ButtonRole.AcceptRole
            )
            self.apply_button.setAutoDefault(False)
            self.apply_button.setEnabled(False)
            self.confirm.toggled.connect(self.apply_button.setEnabled)
            buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
