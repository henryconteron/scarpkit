"""Window-modal sensitivity preview. Only an explicit save appends an interpretation."""
from copy import deepcopy
from hashlib import sha256

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import (
    QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from .engine import sk
from .language import TrimmedSpinBox
from .review import Interpretation, interpretation_name_taken
from .scale_review import scale_text
from .stability import StabilityDialog


def _label(text="", bold=False):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if bold:
        font = label.font()
        font.setBold(True)
        label.setFont(font)
    return label


def _signature(swath):
    digest = sha256()
    for values in (swath.distance, swath.mean, swath.valid_sample_counts, swath.requested_samples_per_position):
        if values is not None:
            array = np.ascontiguousarray(values)
            digest.update(repr((array.dtype.str, array.shape)).encode())
            digest.update(array.view(np.uint8))
    return digest.digest()


def _draw(ax, swath, params, metrics, t, initial=None):
    x, z = swath.distance, swath.mean
    center = metrics.scarp_center
    ax.grid(alpha=.14)
    ax.plot(x, z, color="#194e74", lw=1.4)
    ax.axvline(center, color="#68747b", ls=":", lw=1)
    for key, fit, color in (("upper_range", metrics.upper_fit, "#007d79"),
                            ("lower_range", metrics.lower_fit, "#bd751e")):
        start, end = params[key]
        a, b = initial[key] if initial else (start, end)
        ax.axvspan(max(a, start), min(b, end), color=color, alpha=.12)
        for old, new, added in ((a, start, start < a), (b, end, end > b)):
            if old != new:
                ax.axvspan(min(old, new), max(old, new), facecolor=color if added else "none",
                           edgecolor=color, hatch="///" if added else "xx", alpha=.45, linewidth=0)
        pos = np.asarray([fit.x_min, fit.x_max])
        ax.plot(pos, fit.elevation_at(pos), color="#c3470f", lw=2)
        edge = min(pos, key=lambda v: abs(center - v))
        ax.plot([edge, center], [fit.elevation_at(edge), fit.elevation_at(center)],
                color="#c3470f", ls="--", lw=1.25)
        if len(fit.excluded_distances):
            omitted = np.isin(x, fit.excluded_distances)
            ax.plot(x[omitted], z[omitted], "o", ms=4, mfc="white", mec="#194e74")
    ax.plot([center, center], [s.elevation_at(center) for s in (metrics.upper_fit, metrics.lower_fit)],
            color="#a41540", lw=2, marker="_", markersize=9)
    ax.set_xlabel(t("Distance from transect midpoint ({unit})", unit="m"), fontsize=9)
    ax.tick_params(labelsize=8)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(FuncFormatter(lambda v, pos: t("{v:g}", v=v)))


class ExtensionField(TrimmedSpinBox):
    """Type metres or advance to actual samples, including on irregular axes."""

    def __init__(self, x, window, center, inward):
        super().__init__()
        lo, hi = window
        left = hi <= center
        if left == inward:
            distances = x[(x > hi) & (x <= center if inward else True)] - hi
        else:
            distances = lo - x[(x < lo) & (x >= center if inward else True)][::-1]
        self.setDecimals(8)
        self.setRange(0., 1.e9)
        self.setKeyboardTracking(False)
        self.targets = np.r_[0., distances]

    def stepBy(self, steps):
        pos = self.targets.searchsorted(self.metres(), side="right" if steps > 0 else "left")
        idx = int(pos) + steps - int(steps > 0)
        self.setValue(float(self.targets[max(0, min(idx, len(self.targets) - 1))]))

    def metres(self):
        # QDoubleSpinBox rounds to 'decimals'. Recover the physical sample
        # distance on the grid instead of accumulating a rounded step.
        v = self.value()
        pos = int(self.targets.searchsorted(v))
        for q in self.targets[max(0, pos - 1):pos + 1]:
            if abs(q - v) <= .501 * 10.**(-self.decimals()):
                return float(q)
        return v


class ExpansionDialog(QDialog):
    def __init__(self, panel):
        super().__init__(panel)
        self.setObjectName("ScarpkitWindowExpansion")
        self.panel = panel
        self.swath = panel.swath
        self.original = panel.metrics
        self.original_check = panel.scale_review
        self.parameters = deepcopy(panel.measurement_parameters())
        self.review = panel.review
        self.pixel = max((panel.metadata or {}).get("pixel_size_m") or (), default=None)
        self.trial = None
        self.committed = False
        t = self.t = panel.text
        self.setWindowTitle(t("Compare fitting windows"))
        self.resize(966, 780)
        self.signature = _signature(self.swath)
        self.probes = []
        self.probe_iter = None
        self.probe_error = None
        self.probe_index = None
        self.probe_timer = QTimer(self)
        self.probe_timer.setSingleShot(True)
        self.probe_timer.timeout.connect(self.next_probe)
        self.finished.connect(self.probe_timer.stop)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        body = QVBoxLayout(content)
        auto = self.parameters["scarp_center"] is None
        self.origin = t("Automatic center held fixed") if auto else t("Manual center held fixed")
        self.subtitle = t("{origin} · C = {c:.3f} m · {method}", origin=self.origin,
                          c=self.original.scarp_center, method=panel.method.currentText())
        header = QHBoxLayout()
        header.addWidget(_label(self.subtitle, True), 1)
        self.assistant = QPushButton(t("Stability assistant…"))
        self.assistant.setObjectName("stability_assistant")
        self.assistant.setAutoDefault(False)
        self.assistant.setToolTip(t("Choose a valid alternative to review both sets of eight edge movements."))
        self.assistant.clicked.connect(self.open_assistant)
        header.addWidget(self.assistant)
        body.addLayout(header)
        self.tabs = QTabWidget()
        body.addWidget(self.tabs)
        manual = QWidget()
        manual_layout = QVBoxLayout(manual)
        self.tabs.addTab(manual, t("Expand in metres"))
        manual_layout.addWidget(_label(t("Add metres at either edge. Leave zero to keep an edge. "
                                "Stop before the scarp face or another surface.")))
        controls = QGridLayout()
        manual_layout.addLayout(controls)
        for i, head in enumerate(("Surface", "Toward C (m)", "Outward (m)", "Original (m)", "Expanded (m)")):
            controls.addWidget(_label(t(head), True), 0, i)
        self.inputs, self.bounds = {}, {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        for row, (key, title) in enumerate((("upper", "Upper surface (A)"), ("lower", "Lower surface (B)")), 1):
            controls.addWidget(QLabel(t(title)), row, 0)
            cur = self.parameters[key + "_range"]
            self.inputs[key] = []
            for col, direction in enumerate(("inner", "outer"), 1):
                field = ExtensionField(self.swath.distance, cur, self.original.scarp_center, col == 1)
                field.setToolTip(t("Use the arrows to move one sample at a time, or enter metres."))
                field.setObjectName(key + "_" + direction)
                field.setAccessibleName(t(title) + " · " + t("Toward C (m)" if col == 1 else "Outward (m)"))
                if col == 2:
                    field.stepBy(1)
                field.valueChanged.connect(self.schedule)
                self.inputs[key].append(field)
                controls.addWidget(field, row, col)
            controls.addWidget(QLabel(self.interval(cur)), row, 3)
            self.bounds[key] = QLabel("—")
            controls.addWidget(self.bounds[key], row, 4)
        self.init_edges()
        self.summary = _label("", True)
        body.addWidget(self.summary)
        self.figure = Figure(figsize=(8, 2.55), dpi=100, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(210)
        body.addWidget(self.canvas, 1)
        body.addWidget(_label(t("Stripes show additions, crosshatching shows removals. "
                                "Open circles are excluded samples. The red segment is Vs at C.")))
        results = QHBoxLayout()
        self.before, self.after = _label(), _label()
        results.addWidget(self.before, 1)
        results.addWidget(self.after, 1)
        body.addLayout(results)
        self.before.setText(self.details(self.original, self.original_check))
        self.init_values(outer)
        self.peak_notice = _label("", True)
        self.peak_notice.setVisible(False)
        outer.addWidget(self.peak_notice)
        self.message = _label()
        outer.addWidget(self.message)
        self.confirm = QCheckBox(t("I checked both surfaces and the limits of the scarp face."))
        self.confirm.toggled.connect(self.enable_save)
        outer.addWidget(self.confirm)
        bar = QHBoxLayout()
        outer.addLayout(bar)
        bar.addWidget(QLabel(t("Name")))
        self.name = QLineEdit()
        bar.addWidget(self.name, 1)
        index = 1
        while self.taken(t("Window comparison {n}", n=index)):
            index += 1
        self.name.setText(t("Window comparison {n}", n=index))
        self.name.textChanged.connect(self.enable_save)
        self.save_button = QPushButton(t("Save as alternative"))
        self.save_button.setAutoDefault(False)
        self.save_button.clicked.connect(self.save)
        bar.addWidget(self.save_button)
        close = QPushButton(t("Close"))
        close.setAutoDefault(False)
        close.clicked.connect(self.reject)
        bar.addWidget(close)
        self.tabs.currentChanged.connect(self.mode_changed)
        self.finished.connect(self.timer.stop)
        self.refresh()

    def init_edges(self):
        t = self.t
        page = QWidget()
        self.tabs.addTab(page, t("Edge sensitivity · ±1 sample"))
        grid = QGridLayout(page)
        grid.addWidget(_label(t("Select a change in Vs to inspect one edge. "
                                "Each test starts from the original. Select a dash to see why it is unavailable.")),
                       0, 0, 1, 5)
        grid.addWidget(_label(t("ΔVs (m)"), True), 1, 0)
        self.probe_buttons = []
        self.probe_names = []
        for col, title in enumerate(("A · Inner", "A · Outer", "B · Inner", "B · Outer"), 1):
            grid.addWidget(_label(t(title), True), 1, col)
            grid.setColumnStretch(col, 1)
            for row, action in enumerate(("Add one", "Remove one"), 2):
                if col == 1:
                    grid.addWidget(QLabel(t(action)), row, 0)
                btn = QPushButton("…")
                btn.setAutoDefault(False)
                btn.setCheckable(True)
                btn.setAutoExclusive(True)
                btn.setEnabled(False)
                label = t(title) + " · " + t(action)
                btn.setAccessibleName(label)
                index = len(self.probe_buttons)
                btn.setObjectName("edge_" + str(index))
                btn.clicked.connect(lambda _checked, i=index: self.pick(i))
                grid.addWidget(btn, row, col)
                self.probe_buttons.append(btn)
                self.probe_names.append(label)

    def coverage(self):
        sw = self.swath
        if sw.valid_sample_counts is not None and sw.requested_samples_per_position is not None:
            return sw.valid_sample_counts == sw.requested_samples_per_position
        return None

    def mode_changed(self, mode):
        self.probe_timer.stop()
        self.refresh()
        if mode == 1 and self.probe_error:
            self.message.setText(self.probe_error)
            return
        if mode == 1 and len(self.probes) < 8 and self.current():
            if self.probe_iter is None:
                self.probe_iter = sk.edge_sensitivity(
                    self.swath.distance, self.swath.mean, self.original, self.parameters,
                    pixel_size=self.pixel, complete=self.coverage(),
                )
            self.probe_timer.start(0)

    def next_probe(self):
        # One comparison per event-loop turn. Never pump nested QGIS events.
        if self.tabs.currentIndex() != 1 or len(self.probes) >= 8:
            return
        if not self.current():
            self.refresh()
            return
        try:
            probe = next(self.probe_iter)
        except (ValueError, TypeError, ArithmeticError, np.linalg.LinAlgError, StopIteration) as exc:
            # Never restart at edge zero with a partially filled grid.
            self.probe_iter = None
            self.probe_error = self.t(str(exc) or "Preview unavailable")
            for button in self.probe_buttons[len(self.probes):]:
                button.setText("—")
                button.setToolTip(self.probe_error)
            self.message.setText(self.probe_error)
            return
        index = len(self.probes)
        self.probes.append(probe)
        button = self.probe_buttons[index]
        preview = probe.comparison
        text = self.number(preview.delta, True) if preview and preview.ordered else "—"
        button.setText(text)
        hint = self.t(probe.reason) if probe.reason else text + " m"
        button.setToolTip(self.probe_names[index] + " · " + hint)
        button.setAccessibleDescription(hint)
        button.setEnabled(True)
        if len(self.probes) < 8:
            self.probe_timer.start(1)

    def pick(self, index):
        self.probe_index = index
        self.refresh()

    def init_values(self, outer):
        t = self.t
        grid = QGridLayout()
        outer.addLayout(grid)
        grid.setVerticalSpacing(2)
        titles = ("Measurement", "Original", "Alternative", "Δ vs original")
        for col, key in enumerate(titles):
            grid.addWidget(_label(t(key), True), 0, col)
            grid.setColumnStretch(col, 2 if col == 0 else 1)
        self.values = {}
        for row, (key, title) in enumerate((
                ("vertical_separation", "Vertical separation Vs (m)"),
                ("scarp_height", "Tangent height H (m)"),
                ("max_slope_deg", "Raw maximum slope (°)")), 1):
            grid.addWidget(QLabel(t(title)), row, 0)
            self.values[key] = [QLabel() for _ in range(3)]
            for col, field in enumerate(self.values[key], 1):
                field.setAccessibleName(t(title) + " · " + t(titles[col]))
                field.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                grid.addWidget(field, row, col)
        self.update_values(None)

    def number(self, value, signed=False):
        if not np.isfinite(value):
            return self.t("n/a")
        if abs(value) < 1e-12:
            value = 0.
        if 0 < abs(value) < .0005:
            return self.t("{v:+.3g}" if signed else "{v:.3g}", v=value)
        return self.t("{v:+.3f}" if signed else "{v:.3f}", v=value)

    def update_values(self, metrics):
        for key, labels in self.values.items():
            first = getattr(self.original, key)
            last = getattr(metrics, key) if metrics else None
            labels[0].setText(self.number(first))
            labels[1].setText(self.number(last) if metrics else "—")
            labels[2].setText(self.number(last - first, True) if metrics else "—")

    def show_peak(self, review, ax):
        self.peaks = review
        if not review.outside:
            return
        count = len(review.outside)
        text = ("Original maximum outside the new face. Check the inner edges."
                if count == len(review.locations) else
                "Some tied maxima are outside the new face. At least one remains inside.")
        self.peak_notice.setText(self.t(text) + " " + self.t(
            "Outside {lost}/{total} · × on the profile", lost=count, total=len(review.locations)))
        self.peak_notice.setVisible(True)
        x, z = self.swath.distance, self.swath.mean
        ids = np.searchsorted(x, review.outside)
        ax.plot(x[ids], z[ids], "x", ms=7, mew=1.8, color="#a41540", zorder=8)

    def interval(self, pair):
        return self.t("{a:.3f} to {b:.3f}", a=pair[0], b=pair[1])

    def taken(self, name):
        return interpretation_name_taken(name, self.review.alternatives)

    def current(self):
        p = self.panel
        return (p.swath is self.swath and p.metrics is self.original and p.review is self.review
                and p.measurement_parameters() == self.parameters
                and _signature(p.swath) == self.signature
                and max((p.metadata or {}).get("pixel_size_m") or (), default=None) == self.pixel)

    def details(self, metrics, scales):
        t = self.t
        a, b = metrics.upper_fit, metrics.lower_fit
        lines = [t("Fit SE {se:.3f} m · Used A {a}/{na} · B {b}/{nb}",
                   se=metrics.uncertainty, a=a.retained, na=a.available, b=b.retained, nb=b.available)]
        summary, notice = scale_text(t, scales)
        if not scales or scales.status != "ok":
            lines.append(summary)
        elif not scales.evaluable:
            lines.append(t("Insufficient support for the scale check."))
        else:
            if notice:
                lines.append(notice)
            if scales.marginal:
                sides = " + ".join(k for k, side in (("A", scales.upper), ("B", scales.lower))
                                   if side.gradient_marginal)
                lines.append(t("Marginal slope contrast ({side}) · Check surface continuity on the map.",
                               side=sides))
            if not scales.all_checks_available:
                lines.append(t("Only part of the scale check is available."))
            elif not notice and not scales.marginal:
                lines.append(t("No scale alert. Confirm both surfaces independently."))
        if metrics.stability and metrics.stability.reasons:
            lines.append(t("Review") + " · " + ", ".join(t(r) for r in metrics.stability.reasons))
        if metrics.surface_review is not None:
            statuses = (metrics.surface_review.upper.status, metrics.surface_review.lower.status)
            if "sensitive" in statuses:
                lines.append(t("Half-fit spread exceeds the surface tolerance."))
            if "insufficient_samples" in statuses:
                lines.append(t("Too few retained points to check both halves."))
        return "\n".join(lines)

    def open_assistant(self):
        if not self.current():
            self.refresh()
            return
        if self.trial is None or not self.trial.ordered or self.committed:
            return
        dialog = StabilityDialog(self)
        dialog.open()

    def reset_assistant(self):
        self.assistant.setEnabled(False)
        for dialog in self.findChildren(StabilityDialog):
            if dialog.isVisible():
                dialog.reject()

    def schedule(self):
        self.reset_assistant()
        self.trial = None
        self.update_values(None)
        self.peak_notice.hide()
        self.message.clear()
        self.after.clear()
        self.confirm.setEnabled(False)
        self.summary.setText(self.t("Updating preview…"))
        self.confirm.setChecked(False)
        self.save_button.setEnabled(False)
        self.timer.start(130)

    def refresh(self):
        self.timer.stop()
        self.reset_assistant()
        self.trial = None
        self.confirm.setChecked(False)
        self.confirm.setEnabled(False)
        self.save_button.setEnabled(False)
        self.message.clear()
        self.update_values(None)
        self.peaks = None
        self.peak_notice.clear()
        self.peak_notice.hide()
        self.after.clear()
        for label in self.bounds.values():
            label.setText("—")
        t = self.t
        self.figure.clear()
        left, right = self.figure.subplots(1, 2, sharex=True, sharey=True)
        left.set_ylabel(t("Elevation (m)"), fontsize=9)
        _draw(left, self.swath, self.parameters, self.original, t)
        left.set_title(t("Original · Vs {value:.3f} m", value=self.original.vertical_separation), fontsize=10)
        right.set_axis_off()

        def placeholder(message):
            from textwrap import fill
            right.text(.5, .5, fill(message, width=36), transform=right.transAxes,
                       ha="center", va="center", fontsize=9, color="#475766")
            self.canvas.draw_idle()

        self.summary.setText(t("Preview unavailable"))
        try:
            if not self.current():
                raise ValueError("The measurement changed. Reopen the comparison.")
            sw = self.swath
            if self.tabs.currentIndex() == 1:
                index = self.probe_index
                if index is None:
                    self.summary.setText(t("Choose an edge to compare with the original."))
                    placeholder(t("Choose an edge to compare with the original."))
                    return
                probe = self.probes[index]
                trial = probe.comparison
                if trial is None:
                    self.summary.setText(self.probe_names[index] + " · " + t("Preview unavailable"))
                    self.message.setText(t(probe.reason))
                    placeholder(t(probe.reason))
                    return
            else:
                trial = sk.compare_windows(
                    sw.distance, sw.mean, self.original, self.parameters, pixel_size=self.pixel,
                    complete=self.coverage(), **{k: tuple(f.metres() for f in fields) for k, fields in self.inputs.items()}
                )
            peaks = sk.peak_review(sw.distance, sw.mean, self.parameters, trial.parameters)
        except (ValueError, TypeError, ArithmeticError, np.linalg.LinAlgError) as exc:
            self.message.setText(t(str(exc)))
            placeholder(t(str(exc)))
            return
        self.trial = trial
        if self.tabs.currentIndex() == 0:
            for key in self.bounds:
                self.bounds[key].setText(self.interval(trial.parameters[key + "_range"]))
        right.set_axis_on()
        _draw(right, self.swath, trial.parameters, trial.expanded, t, self.parameters)
        right.set_title(t("Alternative · Vs {value:.3f} m", value=trial.expanded.vertical_separation), fontsize=10)
        self.update_values(trial.expanded)
        self.show_peak(peaks, right)
        self.canvas.draw_idle()
        if self.tabs.currentIndex() == 1:
            self.summary.setText(self.probe_names[index] + " · A " + self.interval(trial.parameters["upper_range"])
                                 + " m · B " + self.interval(trial.parameters["lower_range"]) + " m")
        else:
            self.summary.setText(t("Unsaved preview · ΔVs {delta:+.3f} m · Added samples A +{a}, B +{b}",
                                   delta=trial.delta, a=trial.added[0], b=trial.added[1]))
        self.after.setText(self.details(trial.expanded, trial.scales))
        self.assistant.setEnabled(trial.ordered)
        self.confirm.setEnabled(trial.ordered)
        self.enable_save()

    def enable_save(self):
        ready = self.trial is not None and self.trial.ordered and not self.committed
        if ready:
            unique = not self.taken(self.name.text())
            self.message.setText(self.t("The original remains active. Save the session or export to keep both.")
                                 if unique else self.t("Enter a distinct name for the interpretation."))
            ready = unique and self.confirm.isChecked()
        elif self.trial is not None and not self.trial.ordered:
            self.message.setText(self.t("Check surface order at C in both fits before saving."))
        self.save_button.setEnabled(ready)

    def save(self):
        for fields in (self.inputs.values() if not self.tabs.currentIndex() else ()):
            for field in fields:
                field.interpretText()
        if self.committed or not self.current():
            self.save_button.setEnabled(False)
            self.message.setText(self.t("The measurement changed. Reopen the comparison."))
            return
        self.enable_save()
        if not self.save_button.isEnabled():
            return
        p, trial = self.panel, self.trial
        mode = (self.probe_names[self.probe_index] if self.tabs.currentIndex()
                else self.t("Expand in metres"))
        source = self.t("Original A {a} · B {b} · ΔVs {delta:+.3f} m",
                        a=self.interval(self.parameters["upper_range"]),
                        b=self.interval(self.parameters["lower_range"]), delta=trial.delta)
        notes = "\n".join(filter(None, (p.notes.text(), self.subtitle, mode, source,
                                         self.peak_notice.text(), self.after.text())))
        self.review.alternatives.append(Interpretation(
            self.name.text().strip(), deepcopy(trial.parameters), deepcopy(trial.expanded),
            deepcopy(self.review.evidence), notes,
        ))
        self.committed = True
        p.mark_unexported()
        p.update_review_controls()
        p.set_status("Interpretation kept for this profile. Export to archive it.")
        self.accept()
