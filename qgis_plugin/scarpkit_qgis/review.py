"""Dialogs for documenting the evidence and comparing picks on a single profile."""

from dataclasses import dataclass, field
from math import isfinite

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


def interpretation_name_taken(name, alternatives):
    """Reserve the active row in both languages, including after a language switch."""
    key = name.strip().casefold()
    return key in {"", "current", "actual"} or any(
        alt.name.strip().casefold() == key for alt in alternatives
    )


def _comparison_entries(current, alternatives, text):
    active = text("Current")
    entries = [(active, current)] if current is not None else []
    names = {alt.name.strip().casefold() for alt in alternatives}
    for alt in alternatives:
        name = alt.name
        if current is not None and name.strip().casefold() == active.casefold():
            # Keep legacy names and notes unchanged in the archive.
            label = text("Alternative") + " · " + name
            name = label
            suffix = 2
            while name.strip().casefold() in names:
                name = f"{label} ({suffix})"
                suffix += 1
        entries.append((name, alt.metrics))
    return entries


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


def _has_value(value):
    """A missing measurement is distinct from a valid zero."""
    try:
        return isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def _comparison_column(values, text):
    """Use one precision per column, increasing it only to separate rounded ties."""
    valid = [i for i, v in enumerate(values) if _has_value(v)]
    unique = len({values[i] for i in valid})
    for digits in range(4, 9):
        template = "{value:." + str(digits) + "g}"
        labels = ["—"] * len(values)
        for i in valid:
            labels[i] = text(template, value=values[i] or 0.0)
        if len({labels[i] for i in valid}) == unique:
            return labels, digits, False
    return labels, digits, True


def compare_interpretations(parent, current, alternatives, *, text):
    dialog = QDialog(parent)
    dialog.setWindowTitle(text("Interpretations on this profile"))
    layout = QVBoxLayout(dialog)
    entries = _comparison_entries(current, alternatives, text)
    columns = [
        [metrics.vertical_separation for _, metrics in entries],
        [metrics.uncertainty for _, metrics in entries],
        [metrics.scarp_center for _, metrics in entries],
    ]
    formatted = [_comparison_column(column, text) for column in columns]
    separations = columns[0]
    vs = formatted[0][0]
    if separations and all(map(_has_value, separations)):
        low, high = min(separations), max(separations)
        summary = QLabel(text(
            "Observed Vs range: {low}–{high} m (span {span:.4g} m).",
            low=vs[separations.index(low)], high=vs[separations.index(high)], span=high - low,
        ))
    else:
        summary = QLabel(text("Vs range unavailable. Check the missing results."))
    inverted = [
        str(i) for i, (_, metric) in enumerate(entries, 1)
        if "surface order reversed" in getattr(getattr(metric, "stability", None), "reasons", ())
    ]
    if inverted:
        summary.setText(summary.text() + " " + text(
            "Check rows {rows}. The upper fit falls below the lower fit at the center. Vs is a magnitude.",
            rows=", ".join(inverted),
        ))
    summary.setWordWrap(True)
    layout.addWidget(summary)
    table = QTableWidget(len(entries), 4)
    table.setHorizontalHeaderLabels(list(map(text, ("Interpretation", "Vs (m)", "Fit SE (m)", "Center (m)"))))
    header = table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for col in range(1, 4):
        header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    for row, (name, _) in enumerate(entries):
        label = QTableWidgetItem(name)
        label.setToolTip(name)
        table.setItem(row, 0, label)
        for index, (labels, _, _) in enumerate(formatted):
            item = QTableWidgetItem(labels[row])
            value = columns[index][row]
            detail = text("{value}", value=float(value)) if _has_value(value) else text("Value unavailable")
            item.setToolTip(detail)
            table.setItem(row, index + 1, item)
    layout.addWidget(table)
    if any(digits > 4 for _, digits, _ in formatted):
        note = text("Extra digits help compare calculations. They do not increase field accuracy.")
        if any(tied for _, _, tied in formatted):
            note += " " + text("Some values still coincide at eight significant digits. Hover for details.")
        hint = QLabel(note)
        hint.setWordWrap(True)
        layout.addWidget(hint)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.button(QDialogButtonBox.StandardButton.Close).setText(text("Close"))
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.resize(600, 310)
    dialog.exec()
