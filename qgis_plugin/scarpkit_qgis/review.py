"""Dialogs for documenting the evidence and comparing picks on a single profile."""

from dataclasses import dataclass, field

from qgis.PyQt.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


@dataclass(frozen=True)
class Interpretation:
    name: str
    parameters: dict
    metrics: object
    evidence: dict
    notes: str


@dataclass
class ProfileReview:
    evidence: dict = field(default_factory=dict)
    alternatives: list[Interpretation] = field(default_factory=list)
    notes: str = ""


def edit_evidence(parent, evidence, sampling, *, text):
    dialog = QDialog(parent)
    dialog.setWindowTitle(text("Measurement evidence"))
    layout = QVBoxLayout(dialog)
    pixel_x, pixel_y = sampling["pixel_size_m"]
    label = QLabel(text(
        "Raster cells: {x:.4g} × {y:.4g} m. Requested profile step: {step:.4g} m.",
        x=pixel_x, y=pixel_y, step=sampling["requested_step_m"],
    ))
    label.setWordWrap(True)
    layout.addWidget(label)
    form = QFormLayout()
    layout.addLayout(form)
    fields = {}
    for key, title, hint in (
        ("surface_marker", "Correlated surface", "Terrace, deposit, or horizon chosen on both sides"),
        ("correlation_evidence", "Evidence for correlation", "Map, image, field observations, age or uncertainty"),
        ("center_evidence", "Center and fault strand", "Mapped crossing, field pick, or basis for the selection"),
        ("dem_source", "Elevation model source", "Survey ID, date, product and ground or surface model"),
        ("vertical_datum", "Vertical datum", "As reported by the supplier"),
        ("dem_quality", "Elevation quality", "Checkpoint accuracy and source, gaps or vegetation"),
    ):
        field = QLineEdit(evidence.get(key, ""))
        field.setObjectName(key)
        field.setPlaceholderText(text(hint))
        form.addRow(text(title), field)
        fields[key] = field
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Save).setText(text("Save"))
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(text("Cancel"))
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.resize(650, 240)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return {key: field.text().strip() for key, field in fields.items() if field.text().strip()}


def compare_interpretations(parent, current, alternatives, *, text):
    dialog = QDialog(parent)
    dialog.setWindowTitle(text("Interpretations on this profile"))
    layout = QVBoxLayout(dialog)
    entries = [(text("Current"), current)] if current is not None else []
    entries.extend((alternative.name, alternative.metrics) for alternative in alternatives)
    separations = [metrics.vertical_separation for _, metrics in entries]
    span = max(separations) - min(separations)
    summary = QLabel(text(
        "Observed Vs range: {low:.4g}–{high:.4g} m (span {span:.4g} m).",
        low=min(separations), high=max(separations), span=span,
    ))
    summary.setWordWrap(True)
    layout.addWidget(summary)
    table = QTableWidget(len(entries), 4)
    table.setHorizontalHeaderLabels(list(map(text, ("Interpretation", "Vs (m)", "Fit SE (m)", "Center (m)"))))
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    for row, (name, metrics) in enumerate(entries):
        for col, value in enumerate((name, f"{metrics.vertical_separation:.4g}",
                                     f"{metrics.uncertainty:.4g}", f"{metrics.scarp_center:.4g}")):
            table.setItem(row, col, QTableWidgetItem(value))
    layout.addWidget(table)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.button(QDialogButtonBox.StandardButton.Close).setText(text("Close"))
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.resize(600, 310)
    dialog.exec()
