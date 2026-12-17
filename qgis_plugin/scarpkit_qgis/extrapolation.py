"""One-shot extrapolation preview. Does not edit a panel, session or export."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QScrollArea, QVBoxLayout, QWidget,
)


REASONS = {
    "count": "One window needs 5–9 valid samples and the other at least 10. Check the original windows.",
    "distance": "The distance from the mean position of all valid samples to the center does not exceed the sampled window length.",
    "space": "Insufficient room to extend the window while keeping half the gap to the center.",
    "sampling": "Sampling does not permit a matching span with at least 10 points.",
    "gap": "The extension crosses missing elevations or a gap in sampling.",
    "invalid": "The extension leaves insufficient data for a valid fit.",
}


class ExtrapolationDialog(QDialog):
    def __init__(self, parent, review):
        super().__init__(parent)
        self.setObjectName("ScarpkitExtrapolation")
        self.review = review
        t = parent.text
        self.setWindowTitle(t("Review extrapolation"))
        self.resize(740, 620)
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        block = QVBoxLayout(body)
        scroll.setWidget(body)
        layout.addWidget(scroll)

        def line(message, bold=False):
            label = QLabel(message)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if bold:
                font = label.font()
                font.setBold(True)
                label.setFont(font)
            block.addWidget(label)
            return label

        def length(value):
            return t("{value:.3f} m", value=value)

        summary = t("Original Vs {value} · Fixed center {center}",
                    value=length(review.nominal), center=length(review.center))
        if review.extension:
            if review.delta is None:
                summary += " · " + t("Trial Vs {value} · Check surface order", value=length(review.contrast))
            else:
                summary += " · " + t("Trial Vs {value} · ΔVs {delta:+.3f} m",
                                     value=length(review.contrast), delta=review.delta)
        line(summary, True)
        line(t("Read-only comparison · {method}", method=parent.method.currentText()))
        if not review.extension:
            line(t("No comparison available") + " · " + t(REASONS[review.status]), True)

        figure = Figure(figsize=(6.4, 2.4), dpi=100, layout="constrained")
        canvas = FigureCanvasQTAgg(figure)
        canvas.setMinimumHeight(180)
        block.addWidget(canvas, 1)
        ax = figure.subplots()
        ax.plot(parent.swath.distance, parent.swath.mean, color="#263f58", lw=1.4)
        ax.axvline(review.center, color="#69747b", ls=":", lw=1)
        rows = []
        projections = [(t("Upper surface (A)"), review.upper, "#087e83"),
                       (t("Lower surface (B)"), review.lower, "#a45c19")]
        if review.extension:
            title = t("Extended upper") if review.side == "upper" else t("Extended lower")
            projections.append((title, review.extension, "#7740a2"))
        for name, projection, color in projections:
            fit = projection.fit
            start, end = projection.window
            trial = projection is review.extension
            if trial:
                a, b = getattr(review, review.side).window
                left, right = (start, a) if start < a else (b, end)
                ax.axvspan(left, right, color=color, alpha=.17)
            else:
                ax.axvspan(start, end, color=color, alpha=.1)
            pos = [fit.x_min, fit.x_max]
            edge = min(pos, key=lambda x: abs(review.center - x))
            ax.plot(pos, [fit.elevation_at(x) for x in pos], color=color,
                    lw=2, label=name, ls="-." if trial else "-")
            ax.plot([edge, review.center], [fit.elevation_at(edge), fit.elevation_at(review.center)],
                    color=color, ls="--", lw=1.2, marker="o", markevery=[1], ms=4)
            span = projection.split.projection_span
            rows.append((name, t("{a:.3f} to {b:.3f}", a=start, b=end),
                         f"{fit.retained}/{fit.available}", length(projection.extrapolation),
                         length(span) if span is not None else t("Too few points")))
        ax.set_xlabel(t("Distance from transect midpoint ({unit})", unit="m"), fontsize=9)
        ax.set_ylabel(t("Elevation (m)"), fontsize=9)
        ax.tick_params(labelsize=8)
        ax.legend(fontsize=8, loc="best", ncol=len(rows))
        ax.grid(alpha=.15)
        headers = [t(k) for k in ("Surface", "Window (m)", "Used/total", "Extrapolation", "Half-fit spread")]
        table = "<table width='100%' cellpadding='3'><tr>" + "".join(
            f"<th align='left'>{h}</th>" for h in headers) + "</tr>"
        for row in rows:
            table += "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
        line(table + "</table>")
        line(t("Extrapolation is measured from the nearest retained sample. Spread compares both half-fits and the full fit at the center."))

        if not review.original_ordered:
            line(t("Original surfaces are reversed or coincide at the center."), True)
        if review.extension:
            if not review.ordered:
                line(t("Trial surfaces are reversed or coincide. Check the windows."), True)
            if (parent.swath.valid_sample_counts is not None and
                    parent.swath.requested_samples_per_position is not None):
                x = parent.swath.distance
                a, b = review.extension.window
                counts = parent.swath.valid_sample_counts[(x >= a) & (x <= b)]
                if (counts < parent.swath.requested_samples_per_position).any():
                    line(t("Incomplete DEM coverage in the proposed window."), True)
        if review.tolerance is None:
            line(t("No threshold set. Set Surface review tolerance under Fit and uncertainty to flag sensitive projections."))
        else:
            line(t("Surface tolerance {value}", value=length(review.tolerance)))
        for status, message in (
            ("insufficient_samples", "Too few retained points to check both halves."),
            ("sensitive", "Half-fit spread exceeds the surface tolerance."),
        ):
            names = [name for name, proj, _ in projections if proj.split.status == status]
            if names:
                line(", ".join(names) + " · " + t(message), True)
        line(t("Check that the added segment follows the same surface. Stability does not establish accuracy. The measurement and exports are unchanged.")
             if review.extension else t("The measurement and exports are unchanged."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(t("Close"))
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
