"""Interactive map-to-profile workflow for QGIS."""

import json

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.widgets import SpanSelector
from qgis.core import QgsCsException, QgsMapLayerProxyModel, QgsPointXY, QgsProject
from qgis.gui import QgsCollapsibleGroupBox, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QEvent, QSignalBlocker, QSize, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QKeySequence, QPalette
from qgis.PyQt.QtWidgets import (
    QAbstractSpinBox,
    QBoxLayout,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .engine import mark_incomplete_coverage, sk
from .export import export_measurement, qgis_measurement_record
from .expansion import ExpansionDialog
from .extrapolation import ExtrapolationDialog
from .language import Labels, TrimmedSpinBox
from .raster import ELEVATION_UNITS, elevation_unit_for_band, raster_info, sample_raster
from .review import (
    Interpretation,
    ProfileReview,
    compare_interpretations,
    edit_evidence,
    interpretation_name_taken,
)
from .session import ARRAYS, OPTIONS, archived_differences, read_session, save_session
from .scale_review import check_scales, scale_text
from .suggestions import SuggestionDialog

UPPER_COLOR, LOWER_COLOR, CENTER_COLOR = "#387c81", "#b47a24", "#686868"
# Status colours for light and dark QGIS themes.
TONES = {
    False: {"ok": "#2e7d32", "warn": "#b9770e", "severe": "#c0392b", "todo": "#8a8a8a"},
    True: {"ok": "#81c784", "warn": "#f0b429", "severe": "#ef5350", "todo": "#9e9e9e"},
}
SEVERE = {"surface order changes with window shifts", "surface order reversed", "fit sensitive to exclusions", "window sensitivity"}
EXPLANATIONS = {
    "multiple steepest zones": "Several zones share the peak slope. Check the windows and the tangent height.",
    "surface order changes with window shifts": "The signed gap changes sign. Verify the two surfaces and their projection.",
    "window sensitivity": "Moving a window by one step changes Vs by more than the tolerance. "
                          "Check that each window lies on one surface.",
    "incomplete window shifts": "Some window shifts leave the profile or have too few samples, "
                                "so the sensitivity range is partial.",
    "long extrapolation": "The fitted lines are projected far beyond their windows. "
                          "Small slope errors grow at the center.",
    "many excluded samples": "The robust fit excluded at least 20% of a window. "
                             "Look for vegetation, blocks or DEM artefacts.",
    "too few samples for screening": "A window has only three or four samples, too few to screen outliers.",
    "fit sensitive to exclusions": "Including the excluded samples changes Vs by more than two standard errors.",
    "surface order reversed": "At the center the upper fit lies below the lower fit. Check which surface is which.",
    "center at face boundary": "The automatic center lies at the edge of the scarp face. Set the center yourself.",
    "95% center range crosses fit windows": "The 95% range of the center position reaches a fitting window.",
}


class ModeButtons(QWidget):
    """Exclusive buttons with the combo box API the rest of the panel uses."""

    currentIndexChanged = pyqtSignal(int)

    def __init__(self, labels, items):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.values = []
        for index, (label, value, color, tip) in enumerate(items):
            button = labels.button(label)
            button.setCheckable(True)
            labels.bind(button.setToolTip, tip)
            red, green, blue = (int(color[i:i + 2], 16) for i in (1, 3, 5))
            button.setStyleSheet(
                f"QPushButton:checked {{ background-color: rgba({red}, {green}, {blue}, 90);"
                f" border: 2px solid {color}; border-radius: 3px; font-weight: bold; padding: 3px 8px; }}"
            )
            button.toggled.connect(lambda checked, i=index: checked and self.currentIndexChanged.emit(i))
            self.group.addButton(button, index)
            self.values.append(value)
            layout.addWidget(button)
        self.group.button(0).setChecked(True)

    def buttons(self):
        return self.group.buttons()

    def count(self):
        return len(self.values)

    def currentIndex(self):
        return self.group.checkedId()

    def currentData(self):
        index = self.group.checkedId()
        return self.values[index] if index >= 0 else None

    def findData(self, value):
        return self.values.index(value) if value in self.values else -1

    def setCurrentIndex(self, index):
        if 0 <= index < len(self.values):
            self.group.button(index).setChecked(True)


def number(value, minimum=0.0, maximum=100000.0, decimals=3):
    box = TrimmedSpinBox()
    box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setValue(value)
    return box


def _option_decimals(value, minimum):
    """Allow extra decimals from a saved measurement without rounding its inputs."""
    if value is None:
        return minimum
    for places in range(minimum, 18):
        if round(value, places) == value:
            return places
    raise ValueError("The saved settings cannot be restored without changing their values.")


class GraphCanvas(FigureCanvasQTAgg):
    """Canvas with a fixed preferred size.

    Matplotlib's canvas reports its current pixel size as its size hint, so
    inside a scroll area it keeps the height it once had and pushes the
    result and the notes out of view. A fixed hint lets it fill the free space.
    """

    def sizeHint(self):
        return QSize(560, 340)

    def minimumSizeHint(self):
        return QSize(320, 300)


class GraphArea(QWidget):
    """Graph and result box: side by side when wide, result on top when narrow."""

    WIDE = 980
    RESULT_WIDTH = 330

    def __init__(self, graph, results):
        super().__init__()
        self.results = results
        self.box = QBoxLayout(QBoxLayout.Direction.BottomToTop, self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.addWidget(graph, 1)
        self.box.addWidget(results, 0)

    def resizeEvent(self, event):
        wide = event.size().width() >= self.WIDE
        direction = (
            QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.BottomToTop
        )
        if self.box.direction() != direction:
            self.box.setDirection(direction)
        self.results.setMinimumWidth(self.RESULT_WIDTH if wide else 0)
        self.results.setMaximumWidth(self.RESULT_WIDTH if wide else 16777215)
        super().resizeEvent(event)


class ScarpPanel(QDockWidget):
    def __init__(self, plugin):
        super().__init__(plugin.iface.mainWindow())
        self.text = plugin.text
        self.labels = Labels(self.text)
        self.labels.bind(self.setWindowTitle, "scarpkit · Scarp morphometry")
        self.setObjectName("ScarpkitMorphometry")
        self.setMinimumWidth(480)
        self.plugin = plugin
        self.selector = None
        self.swath = self.metrics = self.scale_review = self.geometry = None
        self.windows = {}
        self.center = None
        self._missing_fault_id = ""
        self.profiles = {}
        self.profile_key = None
        self.review = None

        content = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        # The scroll area holds the setup and the graph. The action bar stays visible below it.
        shell = QWidget()
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.addWidget(scroll, 1)
        self.setWidget(shell)
        layout = QVBoxLayout(content)
        self.steps = QLabel()
        self.steps.setTextFormat(Qt.TextFormat.RichText)
        self.steps.setWordWrap(True)
        layout.addWidget(self.steps)
        session_row = QHBoxLayout()
        self.open_session_button = self.labels.button("Open session…")
        self.save_session_button = self.labels.button("Save session…")
        self.labels.bind(self.save_session_button.setToolTip, "Save all profiles, including unfinished measurements, to resume later.")
        self.open_session_button.clicked.connect(self.open_session_dialog)
        self.save_session_button.clicked.connect(self.save_session_dialog)
        self.save_session_button.setEnabled(False)
        self.profile_list = QComboBox()
        self.profile_list.activated[int].connect(self.activate_profile)
        session_row.addWidget(self.profile_list, 1)
        session_row.addWidget(self.open_session_button)
        session_row.addWidget(self.save_session_button)
        layout.addLayout(session_row)

        self.setup_box = QgsCollapsibleGroupBox()
        self.setup_box.setSaveCollapsedState(False)
        setup = QVBoxLayout(self.setup_box)
        layout.addWidget(self.setup_box)
        form = QFormLayout()
        setup.addLayout(form)

        self.dem = QgsMapLayerComboBox()
        self.dem.setFilters(QgsMapLayerProxyModel.Filter.RasterLayer)
        self.labels.bind(self.dem.setAllowEmptyLayer, "Select a DEM", True)
        self.dem.setLayer(None)
        self.band = QSpinBox()
        self.band.setRange(1, 1)
        form.addRow(self.labels.label("DEM"), self.dem)
        sampling = QHBoxLayout()
        self.elevation_unit = QComboBox()
        self.labels.item(self.elevation_unit, "Confirm unit")
        for unit in ELEVATION_UNITS:
            self.labels.item(self.elevation_unit, unit, unit)
        self.width = number(0)
        self.step = number(1, minimum=0.001)
        for label, field in (
            ("Band", self.band),
            ("Elevation unit", self.elevation_unit),
            ("Width (m)", self.width),
            ("Step (m)", self.step),
        ):
            sampling.addWidget(self.labels.label(label))
            sampling.addWidget(field, 1)
        setup.addLayout(sampling)

        self.fault = QgsMapLayerComboBox()
        self.fault.setFilters(QgsMapLayerProxyModel.Filter.LineLayer)
        self.labels.bind(self.fault.setAllowEmptyLayer, "Optional fault layer", True)
        self.fault.setLayer(None)
        self.fault.layerChanged.connect(self.fault_changed)
        station_form = QFormLayout()
        station_form.addRow(self.labels.label("Fault layer"), self.fault)
        station_row = QHBoxLayout()
        self.station = number(50, maximum=100, decimals=2)
        self.length = number(200, minimum=0.001)
        for label, field in (
            ("Station (%)", self.station),
            ("Length (m)", self.length),
        ):
            station_row.addWidget(self.labels.label(label))
            station_row.addWidget(field, 1)
        station_form.addRow(station_row)
        setup.addLayout(station_form)

        draw_row = QHBoxLayout()
        draw = self.labels.button("Draw transect")
        draw.clicked.connect(self.draw)
        self.resample = self.labels.button("Resample transect")
        self.resample.setEnabled(False)
        self.resample.clicked.connect(self.resample_profile)
        station_button = self.labels.button("Use or pick fault line")
        self.labels.bind(station_button.setToolTip, "Uses a single selected line. Otherwise, click a line on the map.")
        station_button.clicked.connect(lambda: self.use_fault())
        draw_row.addWidget(station_button)
        draw_row.addWidget(draw)
        draw_row.addWidget(self.resample)
        setup.addLayout(draw_row)

        choices = QHBoxLayout()
        self.selection = ModeButtons(self.labels, (
            ("Upper surface (A)", "upper", UPPER_COLOR,
             "Drag across the upper surface in the graph. Shortcut: A"),
            ("Lower surface (B)", "lower", LOWER_COLOR,
             "Drag across the lower surface in the graph. Shortcut: B"),
            ("Center (C)", "center", CENTER_COLOR,
             "Click in the graph where the fitted lines are compared. Shortcut: C"),
        ))
        self.auto_center = self.labels.button("Auto center")
        self.auto_center.clicked.connect(self.use_auto_center)
        self.method = QComboBox()
        self.labels.item(self.method, "Robust fit", "robust")
        self.labels.item(self.method, "Least squares", "ols")
        choices.addWidget(self.selection, 3)
        choices.addWidget(self.auto_center, 1)
        choices.addWidget(self.method, 1)
        layout.addLayout(choices)

        review_form = QFormLayout()
        self.window_fields = {}
        for key, label in (("upper", "Ventana alta (m)"), ("lower", "Ventana baja (m)")):
            interval = QHBoxLayout()
            self.window_fields[key] = [number(0, minimum=-1e9, maximum=1e9) for _ in range(2)]
            for field in self.window_fields[key]:
                interval.addWidget(field)
            review_form.addRow(self.labels.label(label), interval)
        self.center_field = number(0, minimum=-1e9, maximum=1e9)
        review_form.addRow(self.labels.label("Centro de medición (m)"), self.center_field)
        apply_windows = self.labels.button("Aplicar distancias")
        apply_windows.clicked.connect(self.apply_distances)
        review_form.addRow(apply_windows)
        self.window_shift = number(0)
        self.labels.bind(self.window_shift.setSpecialValueText, "One sample")
        self.labels.bind(self.window_shift.setToolTip, "Distance to move each fitting window in the sensitivity check.")
        review_form.addRow(self.labels.label("Window shift (m)"), self.window_shift)
        self.surface_tolerance = number(0, decimals=6)
        self.labels.bind(self.surface_tolerance.setSpecialValueText, "Off")
        self.labels.bind(
            self.surface_tolerance.setToolTip,
            "Flag a surface when the two half-window fits and full-window fit "
            "disagree at the chosen center by more than this distance."
        )
        review_form.addRow(self.labels.label("Surface review tolerance (m)"), self.surface_tolerance)
        self.elevation_sigma = number(0, decimals=6)
        self.correlation_length = number(0, decimals=6)
        for label, field in (
            ("Profile error SD (m)", self.elevation_sigma),
            ("Correlation length (m)", self.correlation_length),
        ):
            self.labels.bind(field.setSpecialValueText, "Off")
            self.labels.bind(
                field.setToolTip,
                "Set both spatial error parameters from the study's profile error model. "
                "Record their source in the notes."
            )
            review_form.addRow(self.labels.label(label), field)
        self.center_sigma = number(0, decimals=6)
        self.labels.bind(self.center_sigma.setSpecialValueText, "Fixed")
        self.labels.bind(
            self.center_sigma.setToolTip,
            "Independent normal center SD. Select a center explicitly, supply the "
            "spatial error parameters and record the position uncertainty source."
        )
        review_form.addRow(self.labels.label("Center SD (m)"), self.center_sigma)
        review_form.addRow(self.labels.label("Experimental measurements"))
        self.slope_scale = number(0)
        self._option_precision = {name: getattr(self, name).decimals() for name in OPTIONS}
        self.slope_scale.setKeyboardTracking(False)
        self.labels.bind(self.slope_scale.setSpecialValueText, "Off")
        self.labels.bind(self.slope_scale.setToolTip, "Minimum horizontal span of the slope fit. Requires five samples.")
        review_form.addRow(self.labels.label("Peak slope at scale (m)"), self.slope_scale)
        self.fit_scarp_face = QCheckBox()
        self.labels.bind(self.fit_scarp_face.setText, "Fit scarp face")
        review_form.addRow(self.fit_scarp_face)
        review_options = QWidget()
        review_options.setLayout(review_form)
        review_options.hide()
        self.expand_review = self.labels.button("Ajuste e incertidumbre")
        self.expand_review.setCheckable(True)
        self.expand_review.toggled.connect(review_options.setVisible)
        self.extrapolation_button = self.labels.button("Review extrapolation")
        self.labels.bind(self.extrapolation_button.setToolTip,
                         "Compare windows at the same center without changing the measurement.")
        self.extrapolation_button.clicked.connect(self.show_extrapolation)
        tools = QHBoxLayout()
        self.suggest_button = self.labels.button("Suggest windows…")
        self.labels.bind(self.suggest_button.setToolTip,
                         "Preview two fitting windows around the center. Use C to mark the center first.")
        self.suggest_button.clicked.connect(self.show_suggestion)
        tools.addWidget(self.suggest_button)
        tools.addWidget(self.expand_review, 1)
        layout.addLayout(tools)
        self.expansion_button = self.labels.button("Compare windows…")
        self.expansion_button.setObjectName("ScarpkitCompareWindows")
        self.labels.bind(self.expansion_button.setToolTip,
                         "Preview wider windows at the original center. Keep the measurement intact.")
        self.expansion_button.clicked.connect(self.show_expansion)
        checks = QHBoxLayout()
        checks.addWidget(self.expansion_button)
        checks.addWidget(self.extrapolation_button)
        layout.addLayout(checks)
        layout.addWidget(review_options)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.figure = Figure(figsize=(6.5, 4.5), dpi=100, layout="constrained")
        self.graph = GraphCanvas(self.figure)
        self.graph.setMinimumHeight(300)
        self.graph.mpl_connect("button_press_event", self.graph_clicked)
        self.graph.mpl_connect("motion_notify_event", self.show_cursor_coverage)
        self.graph.mpl_connect("axes_leave_event", self.show_cursor_coverage)
        self.results = QLabel()
        self.results.setTextFormat(Qt.TextFormat.RichText)
        self.results.setWordWrap(True)
        self.results.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.results.setFrameShape(QFrame.Shape.StyledPanel)
        self.results.setMargin(6)
        self.labels.bind(self.results.setToolTip,
                         "1 standard error of the fits, conditional on the windows and center")
        self.graph_area = GraphArea(self.graph, self.results)
        layout.addWidget(self.graph_area, stretch=1)
        self.coverage = QLabel()
        self.coverage.setWordWrap(True)
        self.cursor_coverage = QLabel()
        layout.addWidget(self.coverage)
        layout.addWidget(self.cursor_coverage)
        self.notes = QLineEdit()
        self.notes.textChanged.connect(self.save_notes)
        self.labels.bind(self.notes.setPlaceholderText, "Additional notes")
        layout.addWidget(self.notes)

        actions = QHBoxLayout()
        actions.setContentsMargins(9, 4, 9, 6)
        self.undo_button = self.labels.button("Undo")
        self.labels.bind(self.undo_button.setToolTip, "Undo the last change to the windows or center (Ctrl+Z)")
        self.undo_button.clicked.connect(self.undo)
        self.redo_button = self.labels.button("Redo")
        self.labels.bind(self.redo_button.setToolTip, "Redo the last undone change (Ctrl+Shift+Z)")
        self.redo_button.clicked.connect(self.redo)
        self.evidence_button = self.labels.button("Evidence…")
        self.evidence_button.clicked.connect(self.document_evidence)
        self.keep_button = self.labels.button("Keep as alternative…")
        self.keep_button.clicked.connect(self.keep_alternative)
        self.compare_button = self.labels.button("Compare…")
        self.compare_button.clicked.connect(self.show_comparison)
        self.export = self.labels.button("Export measurement")
        self.export.setEnabled(False)
        self.export.setDefault(True)
        font = self.export.font()
        font.setBold(True)
        self.export.setFont(font)
        self.export.clicked.connect(self.save)
        for button in (self.undo_button, self.redo_button):
            actions.addWidget(button)
        actions.addStretch()
        for button in (self.evidence_button, self.keep_button, self.compare_button, self.export):
            actions.addWidget(button)
        shell_layout.addLayout(actions)
        self.history, self.future = [], []
        self.exported = False
        self.warning_count = 0
        self.update_review_controls()
        for widget in (shell, *shell.findChildren(QWidget)):
            widget.installEventFilter(self)

        self.dem.layerChanged.connect(self.dem_changed)
        self.band.valueChanged.connect(self.band_changed)
        self.elevation_unit.currentIndexChanged.connect(self.settings_changed)
        self.width.valueChanged.connect(self.settings_changed)
        self.step.valueChanged.connect(self.settings_changed)
        self.slope_scale.valueChanged.connect(self.refresh)
        self.fit_scarp_face.toggled.connect(self.refresh)
        self.method.currentIndexChanged.connect(self.refresh)
        self.window_shift.valueChanged.connect(self.refresh)
        self.surface_tolerance.valueChanged.connect(self.refresh)
        self.elevation_sigma.valueChanged.connect(self.refresh)
        self.correlation_length.valueChanged.connect(self.refresh)
        self.center_sigma.valueChanged.connect(self.refresh)
        self.selection.currentIndexChanged.connect(self.update_selection)
        self.set_status("Select a projected DEM and confirm its elevation unit.")
        self.draw_graph()

    KEYS = {  # noqa: RUF012  (shared read-only shortcut map)
        Qt.Key.Key_A: ("mode", "upper"),
        Qt.Key.Key_B: ("mode", "lower"),
        Qt.Key.Key_C: ("mode", "center"),
    }

    def key_action(self, obj, event):
        """Return the panel action for a key press, leaving text fields their own keys."""
        if isinstance(obj, (QLineEdit, QAbstractSpinBox)) or (
            isinstance(obj, QComboBox) and obj.isEditable()
        ):
            return None
        if event.matches(QKeySequence.StandardKey.Undo):
            return self.undo
        if event.matches(QKeySequence.StandardKey.Redo) or (
            event.key() == Qt.Key.Key_Z
            and event.modifiers() == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        ):
            return self.redo
        if event.modifiers() in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier):
            entry = self.KEYS.get(event.key())
            if entry and self.swath is not None:
                return lambda: self.selection.setCurrentIndex(self.selection.findData(entry[1]))
        return None

    def eventFilter(self, obj, event):
        # Claim the panel keys before QGIS shortcuts such as Ctrl+Z for layer edits.
        if event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            action = self.key_action(obj, event)
            if action is not None:
                event.accept()
                if event.type() == QEvent.Type.KeyPress:
                    action()
                return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        self.plugin.cancel_capture()
        self.plugin.clear_map()
        super().closeEvent(event)

    def retranslate(self):
        self.labels.refresh()
        self.update_profile_list()
        self.update_review_controls()
        self.update_setup_title()
        message, error, values = self.status_message
        self.set_status(message, error=error, **values)
        self.draw_graph()

    def set_status(self, message, error=False, **values):
        self.status_message = (message, error, values)
        if "detail" in values:
            values = {**values, "detail": self.text(str(values["detail"]))}
        self.status.setStyleSheet("color:#9f3028;" if error else "")
        self.status.setText(self.text(message, **values))
        self.status.setVisible(bool(message))

    def fault_changed(self):
        if self.plugin.canvas.mapTool() is self.plugin.fault_tool:
            self.plugin.cancel_capture()
        self._missing_fault_id = ""

    def invalidate(self):
        self.remember_profile()
        self.profile_key = None
        self.swath = self.metrics = self.scale_review = None
        self.review = None
        self.reset_history()
        self.notes.clear()
        self.update_review_controls()
        self.export.setEnabled(False)
        self.draw_graph()

    def dem_changed(self, layer):
        self.plugin.cancel_capture()
        self.plugin.clear_map()
        self.geometry = None
        self.resample.setEnabled(False)
        self.band.setMaximum(max(1, layer.bandCount()) if layer else 1)
        self.band_changed()
        if layer is not None:
            try:
                # Cell spacing is a property of the dataset. It still applies
                # if the user switches away from a band with an edited mask.
                _, xy_to_m, _ = raster_info(layer)
                self.step.setValue(
                    min(layer.rasterUnitsPerPixelX(), layer.rasterUnitsPerPixelY())
                    * xy_to_m
                )
            except (ValueError, RuntimeError) as exc:
                self.set_status(str(exc), error=True)

    def band_changed(self):
        unit = elevation_unit_for_band(self.dem.currentLayer(), self.band.value())
        self.elevation_unit.setCurrentIndex(self.elevation_unit.findData(unit) if unit else 0)
        self.settings_changed()

    def settings_changed(self):
        self.invalidate()
        self.set_status(
            "Sampling changed. Resample the transect or draw a new one."
            if self.geometry
            else "Select a projected DEM and confirm its elevation unit."
        )

    def validate_inputs(self):
        if self.dem.currentLayer() is None:
            raise ValueError("Select a DEM first.")
        if self.elevation_unit.currentIndex() == 0:
            raise ValueError("Confirm the elevation unit before sampling.")

    def draw(self):
        try:
            self.validate_inputs()
        except ValueError as exc:
            self.set_status(str(exc), error=True)
        else:
            self.plugin.start_capture()

    def use_fault(self, feature=None):
        try:
            self.validate_inputs()
            layer = self.fault.currentLayer()
            if layer is None:
                raise ValueError("Choose a fault layer first.")
            if feature is None and layer.selectedFeatureCount() != 1:
                self.plugin.start_fault_pick(layer)
                return
            self.plugin.cancel_capture()
            if feature is None:
                feature = next(layer.getSelectedFeatures())
            self.plugin.from_fault_station(feature)
        except (ValueError, RuntimeError, QgsCsException) as exc:
            self.set_status(str(exc), error=True)

    def resample_profile(self):
        if self.geometry is not None:
            self.load_profile(*self.geometry, preserve_picks=True)

    def load_profile(self, start, end, placement, preserve_picks=False):
        self.remember_profile()
        self.profile_key = None
        self.metrics = self.scale_review = self.swath = None
        self.review = None
        self.notes.clear()
        self.update_review_controls()
        self.export.setEnabled(False)
        layer = self.dem.currentLayer()
        self.plugin.clear_map()
        self.geometry = (start, end, placement)
        self.resample.setEnabled(True)
        if not preserve_picks:
            self.windows.clear()
            self.center = None
            self.reset_history()
        try:
            self.validate_inputs()
            transect = self.plugin.transect(start, end)
            self.swath, self.metadata, self.crs = sample_raster(
                layer,
                transect,
                self.elevation_unit.currentData(),
                self.band.value(),
            )
            self.metadata.update(placement)
            self.plugin.draw_transect(
                transect, self.crs, self.metadata["horizontal_unit_to_m"]
            )
        except (ValueError, RuntimeError) as exc:
            self.swath = None
            self.draw_graph()
            self.set_status(str(exc), error=True)
            return
        # Restore the interpretation paired with these raster bytes and sampling geometry.
        profile_key = (layer.source(), json.dumps(self.metadata, sort_keys=True))
        if profile_key in self.profiles:
            archived = self.profiles[profile_key]["swath"]
            same_samples = (
                archived.requested_samples_per_position == self.swath.requested_samples_per_position
                and all(
                    np.array_equal(getattr(archived, field), getattr(self.swath, field), equal_nan=True)
                    for field in ARRAYS
                )
            )
            self.restore_profile(list(self.profiles).index(profile_key))
            if not same_samples:
                self.set_status(
                    "Resampling differs from the saved samples. Showing the archived profile and its interpretations.",
                    error=True,
                )
            return
        if not preserve_picks:
            self._missing_fault_id = ""
        self.setup_box.setCollapsed(True)
        self.profile_key = profile_key
        self.review = ProfileReview()
        self.notes.setText(self.review.notes)
        target = (
            "lower"
            if "upper" in self.windows and "lower" not in self.windows
            else "upper"
        )
        self.selection.setCurrentIndex(self.selection.findData(target))
        self.refresh()
        self.remember_profile()
        self.update_profile_list()

    def draw_graph(self):
        if self.selector is not None:
            self.selector.disconnect_events()
            self.selector = None
        self.figure.clear()
        self.ax = self.figure.subplots()
        self.update_coverage()
        if self.swath is None:
            self.ax.set_axis_off()
            self.ax.text(
                0.5,
                0.5,
                self.text("Draw a transect or choose a fault line. Then mark the upper and lower surfaces in the graph."),
                wrap=True,
                ha="center",
                transform=self.ax.transAxes,
                color="#596870",
            )
        elif self.metrics is not None:
            sk.plot_scarp(
                self.swath,
                self.metrics,
                self.windows["upper"],
                self.windows["lower"],
                ax=self.ax,
                show_windows=True,
                text=self.text,
                stats_box=False,
            )
        else:
            self.ax.plot(self.swath.distance, self.swath.mean, color="#045a8d")
            mark_incomplete_coverage(self.ax, self.swath, text=self.text)
            if self.ax.collections:
                self.ax.legend(loc="upper right", fontsize=8)
            for side, limits in self.windows.items():
                self.ax.axvspan(
                    *limits,
                    color="#387c81" if side == "upper" else "#b47a24",
                    alpha=0.2,
                )
            if self.center is not None:
                self.ax.axvline(self.center, color="#686868", ls=":")
            self.ax.set(ylabel=self.text("Elevation (m)"))
            self.ax.grid(alpha=0.2)
        if self.swath is not None:
            self.label_distance_axes()
            self.selector = SpanSelector(
                self.ax,
                self.select_window,
                "horizontal",
                useblit=False,
                button=1,
                props={"facecolor": "#387c81", "alpha": 0.25},
            )
            self.update_selection()
        self.update_results()
        self.update_steps()
        self.graph.draw_idle()

    def update_coverage(self):
        self.show_cursor_coverage()
        self.coverage.setVisible(self.swath is not None)
        if self.swath is None:
            return
        summary = self.swath.coverage_summary(
            self.windows.get("upper"), self.windows.get("lower")
        )
        profile = summary["regions"]["profile"]
        requested = summary["requested_samples_per_position"]
        if not profile["incomplete_positions"]:
            self.coverage.setStyleSheet("")
            self.coverage.setText(
                self.text("DEM coverage · {requested}/{requested} samples at every position", requested=requested)
            )
            return
        text = self.text(
            "Incomplete DEM coverage at {incomplete}/{positions} positions · minimum {minimum}/{requested} samples",
            incomplete=profile["incomplete_positions"], positions=profile["positions"],
            minimum=profile["minimum_valid_samples"], requested=requested,
        )
        affected = [
            self.text(name.replace("_", " "))
            for name, region in summary["regions"].items()
            if name != "profile" and region["incomplete_positions"]
        ]
        if affected:
            text += "\n" + self.text("Review {regions}", regions=", ".join(affected))
        self.coverage.setStyleSheet("color:#9f3028;")
        self.coverage.setText(text)

    def show_cursor_coverage(self, event=None):
        self.cursor_coverage.setVisible(self.swath is not None)
        if self.swath is None:
            return
        if (
            event is None
            or event.inaxes is not self.ax
            or event.xdata is None
            or event.name == "axes_leave_event"
        ):
            self.cursor_coverage.setText(
                self.text("Point coverage appears when you move over the profile.")
            )
            return
        x = self.swath.distance
        index = min(int(np.searchsorted(x, event.xdata)), x.size - 1)
        if index > 0 and abs(x[index - 1] - event.xdata) < abs(x[index] - event.xdata):
            index -= 1
        count = self.swath.valid_sample_counts[index]
        requested = self.swath.requested_samples_per_position
        self.cursor_coverage.setText(
            self.text("At {distance:.3f} m · {count}/{requested} valid DEM samples",
                      distance=x[index], count=count, requested=requested)
        )

    def update_selection(self):
        if self.selector is not None:
            self.selector.set_active(self.selection.currentData() != "center")

    def select_window(self, first, last):
        side = self.selection.currentData()
        if side == "center" or first == last:
            return
        self.push_history()
        self.windows[side] = (first, last)
        if side == "upper" and "lower" not in self.windows:
            self.selection.setCurrentIndex(self.selection.findData("lower"))
        self.schedule_refresh()

    def graph_clicked(self, event):
        if (
            self.swath is not None
            and event.inaxes is self.ax
            and event.button == 1
            and self.selection.currentData() == "center"
        ):
            self.push_history()
            self.center = event.xdata
            self.schedule_refresh()

    def schedule_refresh(self):
        # Invalidate results before yielding to Qt for the plot redraw.
        self.metrics = self.scale_review = None
        self.exported = False
        self.update_results()
        self.update_steps()
        self.export.setEnabled(False)
        self.update_review_controls()
        QTimer.singleShot(0, self.refresh)

    def use_auto_center(self):
        if self.center is not None:
            self.push_history()
        self.center = None
        self.refresh()

    def apply_distances(self):
        if self.swath is None:
            return
        # Preserve the original picks at full precision for unchanged controls.
        # In particular, displaying an automatic center does not make it manual.
        windows = {}
        for side, boxes in self.window_fields.items():
            original = self.windows.get(side, (0., 0.))
            windows[side] = tuple(
                old if field.value() == displayed else field.value()
                for field, old, displayed in zip(boxes, original, self._shown_windows[side])
            )
        center = self.center_field.value()
        if center == self._shown_center:
            center = self.center
        if self.windows == windows and center == self.center:
            return
        try:
            params = self.measurement_parameters()
            params.update(upper_range=windows["upper"], lower_range=windows["lower"], scarp_center=center)
            sk.measure_scarp(self.swath.distance, self.swath.mean, **params)
        except ValueError as exc:
            self.set_status(str(exc), error=True)
            return
        self.push_history()
        self.windows = windows
        self.center = center
        self.refresh()

    def refresh(self):
        self.exported = False
        for side, fields in self.window_fields.items():
            for field, value in zip(fields, self.windows.get(side, (0., 0.))):
                field.setValue(value)
        self._shown_windows = {
            side: tuple(box.value() for box in boxes)
            for side, boxes in self.window_fields.items()
        }
        self.center_field.setValue(self.center if self.center is not None else 0.)
        self._shown_center = self.center_field.value()
        self.metrics = self.scale_review = None
        self.export.setEnabled(False)
        if self.swath is None:
            return
        if len(self.windows) < 2:
            self.set_status(
                "Drag across the lower surface in the profile." if "upper" in self.windows
                else "Drag across the upper surface in the profile."
            )
        else:
            try:
                self.metrics = sk.measure_scarp(
                    self.swath.distance, self.swath.mean, **self.measurement_parameters()
                )
            except ValueError as exc:
                self.set_status(str(exc), error=True)
            else:
                self.scale_review = check_scales(
                    self, self.windows["upper"], self.windows["lower"], self.metrics.scarp_center
                )
                self.export.setEnabled(True)
                self.center_field.setValue(self.metrics.scarp_center)
                self._shown_center = self.center_field.value()
                self.set_status("Review the projected lines and the sensitivity range before exporting.")
        self.update_review_controls()
        self.draw_graph()

    def reset_history(self):
        self.history.clear()
        self.future.clear()
        self.exported = False
        if hasattr(self, "undo_button"):
            self.update_review_controls()

    def snapshot(self):
        return dict(self.windows), self.center, self.selection.currentData()

    def push_history(self):
        self.history.append(self.snapshot())
        del self.history[:-50]
        self.future.clear()
        self.update_review_controls()

    def restore_snapshot(self, state):
        self.windows, self.center = dict(state[0]), state[1]
        self.selection.setCurrentIndex(self.selection.findData(state[2]))
        self.refresh()

    def undo(self):
        if self.history and self.swath is not None:
            self.future.append(self.snapshot())
            self.restore_snapshot(self.history.pop())

    def redo(self):
        if self.future and self.swath is not None:
            self.history.append(self.snapshot())
            self.restore_snapshot(self.future.pop())

    def label_distance_axes(self):
        """Name the midpoint-based axis and show distance from the start of the line on top."""
        unit = self.swath.unit or "m"
        self.ax.set_xlabel(self.text("Distance from transect midpoint ({unit})", unit=unit))
        offset = -float(self.swath.distance[0])
        top = self.ax.secondary_xaxis(
            "top", functions=(lambda x: x + offset, lambda x: x - offset)
        )
        top.set_xlabel(self.text("Distance from start ({unit})", unit=unit), fontsize=9, color="#596870")
        top.tick_params(labelsize=8, colors="#596870")

    def update_setup_title(self):
        title = self.text("Ajuste e incertidumbre")
        if self.slope_scale.value() or self.fit_scarp_face.isChecked():
            title += " · " + self.text("Experimental measurements active")
        self.expand_review.setText(title)
        layer = self.dem.currentLayer()
        title = self.text("Profile and sampling")
        if layer is not None:
            title += f" · {layer.name()}"
            if self.swath is not None:
                title += " · " + self.text("{value:g} {unit}", value=self.swath.width, unit=self.swath.unit or "m")
        self.setup_box.setTitle(title)

    def tones(self):
        return TONES[self.palette().color(QPalette.ColorRole.Window).lightness() < 128]

    def update_steps(self):
        unit_ok = self.dem.currentLayer() is not None and self.elevation_unit.currentIndex() > 0
        has_profile = self.swath is not None
        surfaces = len(self.windows)
        measured = self.metrics is not None
        center = (
            self.text("auto") if measured and self.center is None
            else None
        )
        steps = [
            ("DEM", unit_ok, None),
            ("Transect", has_profile, None),
            ("Surfaces", surfaces == 2, f"{surfaces}/2" if has_profile and surfaces < 2 else None),
            ("Center", measured, center),
            (
                "Review",
                measured and not self.warning_count and bool(
                    self.scale_review and self.scale_review.all_checks_available
                    and not self.scale_review.marginal
                ),
                self.text("{count} to check", count=self.warning_count)
                if measured and self.warning_count else None,
            ),
            ("Export", self.exported, None),
        ]
        current = next((i for i, (_, done, _) in enumerate(steps) if not done), len(steps))
        tone = self.tones()
        parts = []
        for i, (name, done, extra) in enumerate(steps, 1):
            label = f"{i} {self.text(name)}" + (f" ({extra})" if extra else "")
            if done:
                parts.append(f"<span style='color:{tone['ok']};'>✓ {label}</span>")
            elif i - 1 == current and name == "Review" and self.warning_count:
                parts.append(f"<b style='color:{tone['warn']};'>▸ {label}</b>")
            elif i - 1 == current:
                parts.append(f"<b>▸ {label}</b>")
            else:
                parts.append(f"<span style='color:{tone['todo']};'>{label}</span>")
        self.steps.setText(" &nbsp;·&nbsp; ".join(parts))
        self.update_setup_title()

    def update_results(self):
        self.warning_count = 0
        if self.swath is None:
            self.results.hide()
            return
        self.results.show()
        if self.metrics is None:
            self.results.setText(self.text("Mark both surfaces to see the result."))
            return
        m = self.metrics
        unit = self.swath.unit or "m"
        height = (
            self.text("{value:.2f} {unit}", value=m.scarp_height, unit=unit)
            if np.isfinite(m.scarp_height) else self.text("undefined")
        )
        lines = [
            "<span style='font-size:13pt;'><b>"
            + self.text("Vs = {value:.2f} ± {se:.2f} {unit}", value=m.vertical_separation,
                        se=m.uncertainty, unit=unit)
            + f"</b></span> ({self.text('1 SE')})",
            self.text("Tangent height H {height} · Max. slope {slope:.1f}° · Center {center:.2f} {unit}",
                      height=height, slope=m.max_slope_deg, center=m.scarp_center, unit=unit),
        ]
        if m.scaled_slope is not None:
            slope = m.scaled_slope
            if slope.segment is None:
                lines.append(self.text("Slope at scale") + " · " + self.text(slope.status))
            else:
                lines.append(self.text(
                    "Scaled slope {angle:.2f}° · requested {requested:.2f} m · fitted {actual:.2f} m",
                    angle=slope.angle_deg, requested=slope.requested_span,
                    actual=slope.segment[1][0] - slope.segment[0][0],
                ))
        if m.face_fit is not None:
            face = m.face_fit
            if face.height is not None:
                lines.append(self.text("Fitted-face height {height:.2f} m", height=face.height))
            if face.angle_deg is not None:
                lines.append(self.text(
                    "Face {angle:.2f}° · {used}/{total} samples · RMSE {rmse:.3g} m",
                    angle=face.angle_deg, used=face.sample_count, total=face.available_count,
                    rmse=face.residual_rmse,
                ))
        stability = m.stability
        if stability is not None:
            lines.append(self.text(
                "Window shifts ({count}/9): {low:.2f}–{high:.2f} {unit} at ±{step:.3g} {unit}",
                count=stability.valid_combinations, low=stability.minimum,
                high=stability.maximum, unit=unit, step=stability.step,
            ))
            if stability.center_range_minimum is not None:
                lines.append(self.text(
                    "Moving center between windows (fixed fits): {low:.2f}–{high:.2f} {unit}",
                    low=stability.center_range_minimum, high=stability.center_range_maximum, unit=unit,
                ))
        if m.spatial_uncertainty is not None:
            lines.append(f"{self.text('Spatial model SD')}: "
                         + self.text("{value:.3g} {unit}", value=m.spatial_uncertainty.standard_error, unit=unit))
        if m.center_uncertainty is not None:
            lines.append(f"{self.text('Spatial + center model SD')}: "
                         + self.text("{value:.3g} {unit}", value=m.center_uncertainty.standard_error, unit=unit))
        warnings = []
        tone = self.tones()
        for name, fit in (("upper", m.upper_fit), ("lower", m.lower_fit)):
            if fit and fit.excluded_distances:
                check = sk.reporting._fit_diagnostics(
                    self.swath.distance, self.swath.mean, self.windows[name], fit,
                )
                if "near-zero residuals after exclusions" in check["reasons"]:
                    warnings.append((
                        tone["warn"], self.text("Near-zero residuals after exclusions on the {side} surface.",
                                                side=self.text(name)),
                        self.text("Check elevation resolution and compare with ordinary least squares."),
                    ))
        summary, notice = scale_text(self.text, self.scale_review)
        lines.append(summary.replace("\n", "<br>"))
        if notice:
            warnings.append((tone["warn"], notice, self.text("Check the terrain before changing the window.")))
        if m.face_fit is not None and m.face_fit.height is None:
            warnings.append((tone["warn"], self.text(
                "Fitted-face height unavailable · {reason}", reason=self.text(m.face_fit.status)
            ), ""))
        reasons = list(stability.reasons) if stability is not None else []
        if m.center_uncertainty is not None:
            reasons += list(m.center_uncertainty.reasons)
        for reason in reasons:
            color = tone["severe"] if reason in SEVERE else tone["warn"]
            detail = self.text(EXPLANATIONS[reason]) if reason in EXPLANATIONS else ""
            warnings.append((color, self.text(reason), detail))
        if m.surface_review is not None:
            for side_name, side in (("upper", m.surface_review.upper), ("lower", m.surface_review.lower)):
                if side.status == "insufficient_samples":
                    warnings.append((
                        tone["warn"],
                        self.text("Too few samples to review the {side} surface.", side=self.text(side_name)),
                        self.text("Select at least three valid samples in each half."),
                    ))
                elif side.status == "sensitive":
                    warnings.append((tone["warn"], self.text("Surface halves (tolerance {value:.3g} {unit})",
                                                          value=m.surface_review.tolerance, unit=unit),
                                     self.text("The {side} surface: fits from its two halves disagree beyond the tolerance.",
                                               side=self.text(side_name))))
        coverage = self.swath.coverage_summary(self.windows.get("upper"), self.windows.get("lower"))
        affected = [
            self.text(name.replace("_", " "))
            for name, region in coverage["regions"].items()
            if name != "profile" and region["incomplete_positions"]
        ]
        if affected:
            warnings.append((tone["warn"], self.text("Incomplete DEM coverage in {regions}.",
                                                  regions=", ".join(affected)), ""))
        self.warning_count = len(warnings)
        if warnings:
            lines.append(f"<b>{self.text('Review before exporting')}</b>")
            for color, title, detail in warnings:
                lines.append(f"<span style='color:{color};'>●</span> <b>{title}</b>"
                             + (f" · {detail}" if detail else ""))
        self.results.setText("<br>".join(lines))

    def measurement_parameters(self):
        return {
            "upper_range": self.windows.get("upper"),
            "lower_range": self.windows.get("lower"),
            "scarp_center": self.center,
            "method": self.method.currentData(),
            "slope_scale": self.slope_scale.value() or None,
            "fit_scarp_face": self.fit_scarp_face.isChecked(),
            "window_shift": self.window_shift.value() or None,
            "elevation_sigma": self.elevation_sigma.value() or None,
            "correlation_length": self.correlation_length.value() or None,
            "center_sigma": self.center_sigma.value() or None,
            "surface_tolerance": self.surface_tolerance.value() or None,
        }

    def update_review_controls(self):
        count = len(self.review.alternatives) if self.review is not None else 0
        self.evidence_button.setEnabled(self.review is not None)
        self.keep_button.setEnabled(self.metrics is not None)
        self.suggest_button.setEnabled(self.swath is not None)
        self.extrapolation_button.setEnabled(self.metrics is not None and self.swath is not None)
        self.expansion_button.setEnabled(
            self.metrics is not None and self.swath is not None and self.review is not None
        )
        self.compare_button.setEnabled(count > 0)
        self.compare_button.setText(self.text("Compare ({count})…", count=count) if count else self.text("Compare…"))
        self.undo_button.setEnabled(bool(self.history) and self.swath is not None)
        self.redo_button.setEnabled(bool(self.future) and self.swath is not None)

    def mark_unexported(self):
        if self.exported:
            self.exported = False
            self.update_steps()

    def document_evidence(self):
        evidence = edit_evidence(self, self.review.evidence, self.metadata, text=self.text)
        if evidence is not None:
            self.review.evidence = evidence
            self.mark_unexported()

    def save_notes(self, text):
        if self.review is not None:
            self.review.notes = text
            self.mark_unexported()

    def keep_alternative(self):
        name, accepted = QInputDialog.getText(self, self.text("Keep interpretation"), self.text("Name"))
        name = name.strip()
        if not accepted:
            return
        if interpretation_name_taken(name, self.review.alternatives):
            self.set_status("Enter a distinct name for the interpretation.", error=True)
            return
        self.mark_unexported()
        self.review.alternatives.append(Interpretation(
            name, self.measurement_parameters(), self.metrics,
            self.review.evidence.copy(), self.notes.text(),
        ))
        self.update_review_controls()
        self.set_status("Interpretation kept for this profile. Export to archive it.")

    def show_suggestion(self, checked=False, *, independent=False):
        swath = self.swath
        if swath is None:
            return
        params = self.measurement_parameters()
        center = self.center
        source = "Marked center"
        if center is None and self.metrics is not None:
            center = self.metrics.scarp_center
            source = "Current automatic center"
        if center is None:
            center = float((swath.distance[0] + swath.distance[-1]) / 2)
            source = "Provisional midpoint"
        try:
            trial = sk.suggest_windows(
                swath.distance, swath.mean, center, method=params["method"],
                pixel_size=max(self.metadata.get("pixel_size_m") or (), default=None),
                complete=swath.valid_sample_counts == swath.requested_samples_per_position,
                surface_tolerance=params["surface_tolerance"],
                independent_lengths=independent,
            )
        except (ValueError, TypeError, np.linalg.LinAlgError) as exc:
            self.set_status(str(exc), error=True)
            return
        dialog = SuggestionDialog(self, trial, source, retried=independent)

        def retry():
            dialog.reject()
            if self.swath is not swath or self.measurement_parameters() != params:
                self.set_status("Profile changed. Request a new suggestion.", error=True)
                return
            self.show_suggestion(independent=True)

        if dialog.guide_button is not None:
            dialog.guide_button.clicked.connect(retry)

        def apply():
            if (not trial.can_apply or params["scarp_center"] is None
                    or dialog.confirm is None or not dialog.confirm.isChecked()):
                return
            if self.swath is not swath or self.measurement_parameters() != params:
                self.set_status("Profile changed. Request a new suggestion.", error=True)
                return
            if (self.windows == {"upper": trial.upper, "lower": trial.lower}
                    and self.center == trial.center):
                return
            updated = dict(params, upper_range=trial.upper, lower_range=trial.lower, scarp_center=trial.center)
            try:
                sk.measure_scarp(swath.distance, swath.mean, **updated)
            except (ValueError, np.linalg.LinAlgError) as exc:
                self.set_status(str(exc), error=True)
                return
            self.push_history()
            self.windows = {"upper": trial.upper, "lower": trial.lower}
            self.center = trial.center
            self.refresh()

        dialog.accepted.connect(apply)
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def show_expansion(self):
        if self.metrics is None or self.swath is None or self.review is None:
            return
        dialog = ExpansionDialog(self)
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def show_extrapolation(self):
        if self.metrics is None or self.swath is None:
            return
        review = sk.review_extrapolation(
            self.swath.distance, self.swath.mean, self.windows["upper"], self.windows["lower"],
            self.metrics.scarp_center, method=self.metrics.method,
            surface_tolerance=self.surface_tolerance.value() or None,
        )
        dialog = ExtrapolationDialog(self, review)
        # Keep the dialog window-modal without a nested Qt event loop.
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def show_comparison(self):
        compare_interpretations(self, self.metrics, self.review.alternatives, text=self.text)

    def remember_profile(self):
        if self.profile_key is None or self.swath is None:
            return
        self.profiles[self.profile_key] = {
            "source": self.profile_key[0], "sampling": self.metadata, "swath": self.swath,
            "crs": self.crs, "parameters": self.measurement_parameters(), "review": self.review,
            "selection": self.selection.currentData(), "station_percent": self.station.value(),
            "setup_length": self.length.value(),
            "fault_id": self.fault.currentLayer().id() if self.fault.currentLayer() else self._missing_fault_id,
        }

    def update_profile_list(self):
        blocker = QSignalBlocker(self.profile_list)
        self.profile_list.clear()
        for i, state in enumerate(self.profiles.values(), 1):
            meta = state["sampling"]
            self.profile_list.addItem(self.text("{index}. {dem} · {width:g} m wide",
                                                index=i, dem=meta["dem_file"], width=meta["width_m"]))
        if self.profile_key in self.profiles:
            self.profile_list.setCurrentIndex(list(self.profiles).index(self.profile_key))
        self.save_session_button.setEnabled(bool(self.profiles))
        del blocker

    def activate_profile(self, index):
        self.remember_profile()
        self.restore_profile(index)

    def restore_profile(self, index):
        key = list(self.profiles)[index]
        state = self.profiles[key]
        meta, params = state["sampling"], state["parameters"]
        layer = next((layer for layer in QgsProject.instance().mapLayers().values()
                      if layer.isValid() and layer.source() == state["source"]
                      and layer.crs() == state["crs"] and hasattr(layer, "bandCount")
                      and layer.bandCount() >= meta["elevation_band"]), None)
        self.plugin.cancel_capture()
        widgets = [self.dem, self.band, self.elevation_unit, self.width, self.step, self.method,
                   self.selection, self.station, self.length, self.fault, self.notes, self.fit_scarp_face,
                   *(getattr(self, name) for name in OPTIONS)]
        blockers = [QSignalBlocker(widget) for widget in widgets]
        self.dem.setLayer(layer)
        fault = QgsProject.instance().mapLayer(state["fault_id"])
        self.fault.setLayer(fault)
        self._missing_fault_id = state["fault_id"] if fault is None else ""
        self.band.setMaximum(layer.bandCount() if layer else meta["elevation_band"])
        self.band.setValue(meta["elevation_band"])
        self.elevation_unit.setCurrentIndex(self.elevation_unit.findData(meta["vertical_input_unit"]))
        self.width.setValue(meta["width_m"])
        self.step.setValue(meta["requested_step_m"])
        self.station.setValue(state["station_percent"])
        self.length.setValue(state["setup_length"])
        self.method.setCurrentIndex(self.method.findData(params["method"]))
        self.fit_scarp_face.setChecked(params.get('fit_scarp_face', False))
        for name in OPTIONS:
            field = getattr(self, name)
            field.setDecimals(_option_decimals(params.get(name), self._option_precision[name]))
            field.setValue(params.get(name) or 0)
        self.selection.setCurrentIndex(self.selection.findData(state["selection"]))
        self.windows = {side: tuple(params[side + "_range"]) for side in ("upper", "lower")
                        if params.get(side + "_range") is not None}
        self.center = params.get("scarp_center")
        self.profile_key, self.metadata = key, meta
        self.review, self.swath, self.crs = state["review"], state["swath"], state["crs"]
        self.notes.setText(self.review.notes)
        del blockers
        placement = {k: meta[k] for k in ("placement", "source", "fault_layer", "fault_feature_id",
                     "station_fraction", "station_chainage_m") if k in meta}
        self.geometry = (meta["start"], meta["end"], placement)
        self.resample.setEnabled(layer is not None)
        self.plugin.draw_transect(self.plugin.transect(*self.geometry[:2]), self.crs, meta["horizontal_unit_to_m"])
        self.reset_history()
        self.setup_box.setCollapsed(True)
        self.refresh()
        self.update_profile_list()

    def save_session_to(self, path):
        self.remember_profile()
        keys = list(self.profiles)
        if not keys:
            raise ValueError("Sample a profile first.")
        active = keys.index(self.profile_key) if self.profile_key in keys else max(0, self.profile_list.currentIndex())
        save_session(path, self.profiles.values(), active)

    def save_session_dialog(self):
        path, _ = QFileDialog.getSaveFileName(self, self.text("Save scarpkit session"), "session.scarpkit.json", "JSON (*.json)")
        if path:
            try:
                self.save_session_to(path)
                self.set_status("Saved session to {path}", path=path)
            except (OSError, ValueError) as exc:
                self.set_status(str(exc), error=True)

    def open_session_from(self, path, confirm=False):
        audit = {}
        states, active = read_session(path, audit=audit)
        # Check each profile before replacing the current session. A spin box
        # would otherwise silently clip or round a saved scientific setting.
        for state in states:
            for name in OPTIONS:
                value = state["parameters"].get(name)
                if value is None:
                    continue
                field = getattr(self, name)
                _option_decimals(value, self._option_precision[name])
                if not field.minimum() < value <= field.maximum():
                    raise ValueError("The saved settings cannot be restored without changing their values.")
        profiles = {(s["source"], json.dumps(s["sampling"], sort_keys=True)): s for s in states}
        if len(profiles) != len(states):
            raise ValueError("Duplicate profile identifiers in session.")
        if confirm and self.profiles and QMessageBox.question(
            self, self.text("Open session"), self.text("Replace the profiles currently in this panel?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel,
        ) != QMessageBox.StandardButton.Yes:
            return
        self.profiles = profiles
        self.restore_profile(active)
        changes = archived_differences(audit["metrics"], self.metrics, self.review.alternatives)
        if changes:
            self.set_status(
                "Recalculated results differ from the archive ({fields}). Review the measurements before exporting. The original file is unchanged.",
                error=True, fields=", ".join(changes),
            )
        elif confirm and self.metrics is not None and audit["version"] and audit["version"] != sk.__version__:
            self.set_status(
                "Opened data from scarpkit {version}. Sensitivity may change when recalculated with this version.",
                version=audit["version"],
            )

    def open_session_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, self.text("Open session or QGIS measurement"), "", "JSON (*.json)")
        if path:
            try:
                self.open_session_from(path, confirm=True)
            except (OSError, KeyError, ValueError, TypeError, IndexError, OverflowError) as exc:
                self.set_status("Could not open session. {detail}", detail=exc, error=True)

    def save(self):
        if self.metrics is None:
            return
        parent = QFileDialog.getExistingDirectory(
            self, self.text("Choose a folder for the measurement")
        )
        if not parent:
            return
        try:
            destination = self.export_to(parent)
        except (OSError, ValueError, RuntimeError) as exc:
            self.set_status("Could not export. {detail}", detail=exc, error=True)
        else:
            self.exported = True
            self.update_steps()
            self.set_status("Saved to {path}", path=destination)

    def export_to(self, parent):
        record = self.measurement_record()
        return export_measurement(parent, self.swath, self.crs, self.metrics, record, text=self.text)

    def measurement_record(self):
        if self.metrics is None or self.review is None:
            raise ValueError("Choose valid fitting windows and a center before exporting.")
        metadata = self.metadata.copy()
        # x=0 is the midpoint of the exported line. Store the chosen center in map units too.
        start, end, _ = self.geometry
        point = (QgsPointXY(*start), QgsPointXY(*end))
        station = 0.5 + self.metrics.scarp_center / metadata["length_m"]
        metadata["projection_center"] = [
            point[0].x() + station * (point[1].x() - point[0].x()),
            point[0].y() + station * (point[1].y() - point[0].y()),
        ]
        return qgis_measurement_record(
            self.swath,
            metadata,
            self.metrics,
            self.windows["upper"],
            self.windows["lower"],
            center=self.center,
            notes=self.notes.text(),
            window_shift=self.window_shift.value() or None,
            evidence=self.review.evidence,
            alternatives=self.review.alternatives,
        )
