"""Paired sensitivity check for an explicit preview, without editing the panel."""
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import (
    QApplication, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

import numpy as np

from .engine import sk


def _label(text="", strong=False):
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    font = label.font()
    font.setBold(strong)
    label.setFont(font)
    label.setText(text)
    return label


class StabilityDialog(QDialog):
    """Run one movement per event-loop turn. Keep results out of session state."""

    def __init__(self, comparison):
        super().__init__(comparison)
        self.source = comparison
        self.trial = comparison.trial
        t = self.t = comparison.t
        self.setObjectName("ScarpkitStabilityAssistant")
        self.setWindowTitle(t("Stability assistant"))
        self.resize(900, 600)
        self.report = self.steps = None
        self.summary = ""
        self.done = 0
        layout = QVBoxLayout(self)
        self.status = _label(t("Checking both windows…"), True)
        layout.addWidget(self.status)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll)
        self.scroll.hide()
        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.copy = QPushButton(t("Copy summary"))
        self.copy.setEnabled(False)
        self.copy.clicked.connect(self.copy_summary)
        bar.addWidget(self.copy)
        bar.addStretch()
        self.back = QPushButton(t("Back to comparison"))
        self.back.clicked.connect(self.reject)
        self.back.setDefault(True)
        bar.addWidget(self.back)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.advance)
        self.finished.connect(self.timer.stop)
        comparison.finished.connect(self.reject)

    def showEvent(self, event):
        super().showEvent(event)
        if self.steps is None and self.report is None:
            self.timer.start(0)

    def current(self):
        return (self.source.isVisible() and self.source.current()
                and self.source.trial is self.trial and not self.source.committed)

    def advance(self):
        if not self.isVisible():
            return
        if not self.current():
            self.reject()
            return
        t = self.t
        try:
            if self.steps is None:
                s = self.source
                self.steps = sk.stability_steps(
                    s.swath.distance, s.swath.mean, s.original, s.parameters, self.trial,
                    pixel_size=s.pixel, complete=s.coverage(),
                )
            next(self.steps)
        except StopIteration as stop:
            self.show_result(stop.value)
            return
        except (ValueError, TypeError, ArithmeticError, RuntimeError, np.linalg.LinAlgError) as exc:
            self.status.setText(t("Preview unavailable") + " · " + t(str(exc)))
            return
        self.done += 1
        self.status.setText(t("Checking movements · {n}/16", n=self.done))
        self.timer.start(1)

    def percent(self, value, signed=False):
        if value is None:
            return self.t("n/a")
        if abs(value) < .005 and value:
            return self.source.number(value, signed) + " %"
        return self.t("{v:+.2f} %" if signed else "{v:.2f} %", v=value)

    def effect(self, move):
        if move.delta is None:
            return "— · " + self.t(move.reason)
        return self.source.number(move.delta, True) + " m   (" + self.percent(move.percent, True) + ")"

    def changes(self, changes, *, sizes=False):
        t = self.t
        text = []
        for item in changes:
            parts = []
            if sizes:
                if item.added:
                    parts.append(t("Added samples · {n}", n=item.added))
                if item.removed:
                    parts.append(t("Removed samples · {n}", n=item.removed))
            for label, positions in (("Excluded", item.excluded), ("Reinstated", item.reinstated)):
                if positions:
                    values = ", ".join(self.source.number(x) for x in positions)
                    parts.append(t(label) + " · " + values + " m")
            if parts:
                text.append(item.side + " · " + " / ".join(parts))
        return "   ".join(text)

    def warnings(self, series):
        t = self.t
        result = []
        for key in series.warnings:
            if key in ("excluded_A", "excluded_B"):
                result.append(t("{side} excludes at least 20 %", side=key[-1]))
            elif key in ("short_A", "short_B"):
                result.append(t("{side} retains fewer than five samples", side=key[-1]))
            elif key == "unknown_coverage":
                result.append(t("Coverage unavailable"))
            elif key == "incomplete window shifts":
                result.append(t("Separate whole-window check incomplete"))
            elif key == "coverage":
                result.append(t("Gap or partial coverage in the test area"))
            elif key == "face_fit":
                result.append(t("Check the optional face fit"))
            elif key != "many excluded samples":
                result.append(t(key))
        return " · ".join(result)

    def show_result(self, report):
        self.report = report
        t = self.t
        cols = (report.original, report.alternative)
        unavailable = any(s.maximum is None for s in cols)
        flags = any(s.warnings for s in cols) or report.peak_lost
        flips = any(a.excluded or a.reinstated for a in report.changes)
        if unavailable:
            advice = t("Incomplete tests. Do not compare maxima. Inspect the missing movements.")
        elif flags or flips:
            advice = t("Review required. If the surfaces or center cannot be justified, abstain.")
        else:
            advice = t("Check the terrain. Lower sensitivity alone does not establish accuracy.")
        self.status.setText(advice)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setSpacing(8)
        self.scroll.setWidget(body)
        source = self.source
        notes = [t("Stability assistant"), advice]

        def line(text, bold=False):
            if text:
                layout.addWidget(_label(text, bold))
                notes.append(text)

        def table():
            grid = QGridLayout()
            grid.setHorizontalSpacing(16)
            grid.setVerticalSpacing(5)
            for j, width in enumerate((32, 34, 34)):
                grid.setColumnStretch(j, width)
            layout.addLayout(grid)
            return grid

        def row(grid, fields, strong=False, details=None):
            i = grid.rowCount()
            for j, text in enumerate(fields):
                label = _label(text, strong)
                if details and j and details[j-1]:
                    label.setText(text + "\n" + details[j-1])
                grid.addWidget(label, i, j)
            notes.append(" | ".join(fields))
            if details:
                for prefix, detail in zip(("Original", "Alternative"), details):
                    if detail:
                        notes.append(t(prefix) + " · " + detail)

        line(source.subtitle)
        line(source.summary.text())
        top = table()
        row(top, [t("Measurement"), t("Original"), t("Alternative")], True)
        row(top, [t("Vertical separation Vs (m)")] + [source.number(s.separation) for s in cols])
        row(top, [t("Valid movements")] + [str(s.count) + "/8" for s in cols])
        row(top, [t("Largest |ΔVs|")] + [
            source.number(s.maximum) + " m   (" + self.percent(s.percent) + ")"
            if s.maximum is not None else t("n/a") for s in cols
        ], True)
        drivers = []
        for col in cols:
            peak = col.maximum
            if peak is None or peak < 1e-12:
                drivers.append("—")
                continue
            indices = [i for i, m in enumerate(col.moves)
                       if np.isclose(abs(m.delta), peak, rtol=1e-10, atol=1e-12)]
            caption = source.probe_names[indices[0]]
            if len(indices) > 1:
                caption += t(" (+{n} tied)", n=len(indices)-1)
            drivers.append(caption)
        row(top, [t("Largest change at"), *drivers])
        line(t("Selected change") + " · " + self.changes(report.changes, sizes=True), True)
        if flips:
            line(t("The fit changed which shared samples it used. Inspect the distances above."))
        if report.peak_lost:
            line(source.peak_notice.text(), True)
        if report.face_changed:
            line(t("An inner edge moved. Recheck the face and the maximum slope."))
        texts = [self.warnings(s) for s in cols]
        if texts[0] == texts[1] and texts[0]:
            line(t("Both measurements") + " · " + texts[0])
        else:
            for key, msg in zip(("Original", "Alternative"), texts):
                if msg:
                    line(t(key) + " · " + msg)
        line(t("Each movement starts from its own column. Percentages use that column’s Vs."))
        grid = table()
        row(grid, [t("One sample"), t("Original") + " · ΔVs", t("Alternative") + " · ΔVs"], True)
        for i, pair in enumerate(zip(*(s.moves for s in cols))):
            row(grid, [source.probe_names[i]] + [self.effect(m) for m in pair],
                details=[self.changes(m.changes) for m in pair])
        line(t("Excluded and reinstated refer only to samples shared by the two fits. "
               "Distances are from the transect midpoint."))
        layout.addStretch()
        self.summary = "\n".join(notes)
        self.scroll.show()
        self.copy.setEnabled(True)
        self.back.setFocus()

    def copy_summary(self):
        if not self.current():
            self.reject()
            return
        if self.summary:
            QApplication.clipboard().setText(self.summary)
            self.copy.setText(self.t("Copied"))
