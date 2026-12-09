"""Interactive map-to-profile workflow for QGIS."""

import json

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.widgets import SpanSelector
from qgis.core import QgsCsException, QgsMapLayerProxyModel, QgsPointXY, QgsProject
from qgis.gui import QgsMapLayerComboBox
from qgis.PyQt.QtCore import QSignalBlocker, Qt, QTimer
from qgis.PyQt.QtWidgets import (
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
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
from .export import export_measurement
from .language import Labels
from .raster import ELEVATION_UNITS, elevation_unit_for_band, raster_info, sample_raster
from .review import (
    Interpretation,
    ProfileReview,
    compare_interpretations,
    edit_evidence,
)
from .session import ARRAYS, OPTIONS, read_session, save_session


def number(value, minimum=0.0, maximum=100000.0, decimals=3):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(minimum, maximum)
    box.setValue(value)
    return box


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
        self.swath = self.metrics = self.geometry = None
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
        scroll.setWidget(content)
        self.setWidget(scroll)
        layout = QVBoxLayout(content)
        session_row = QHBoxLayout()
        self.open_session_button = self.labels.button("Open session…")
        self.save_session_button = self.labels.button("Save session…")
        self.open_session_button.clicked.connect(self.open_session_dialog)
        self.save_session_button.clicked.connect(self.save_session_dialog)
        self.save_session_button.setEnabled(False)
        session_row.addWidget(self.open_session_button)
        session_row.addWidget(self.save_session_button)
        layout.addLayout(session_row)
        self.profile_list = QComboBox()
        self.profile_list.activated[int].connect(self.activate_profile)
        layout.addWidget(self.profile_list)
        form = QFormLayout()
        layout.addLayout(form)

        self.dem = QgsMapLayerComboBox()
        self.dem.setFilters(QgsMapLayerProxyModel.Filter.RasterLayer)
        self.labels.bind(self.dem.setAllowEmptyLayer, "Select a DEM", True)
        self.dem.setLayer(None)
        self.band = QSpinBox()
        self.band.setRange(1, 1)
        form.addRow(self.labels.label("DEM"), self.dem)
        dem_units = QHBoxLayout()
        sampling = QHBoxLayout()
        self.elevation_unit = QComboBox()
        self.labels.item(self.elevation_unit, "Confirm unit")
        for unit in ELEVATION_UNITS:
            self.labels.item(self.elevation_unit, unit, unit)
        self.width = number(0)
        self.step = number(1, minimum=0.001)
        for row, label, field in (
            (dem_units, "Band", self.band),
            (dem_units, "Elevation unit", self.elevation_unit),
            (sampling, "Width (m)", self.width),
            (sampling, "Step (m)", self.step),
        ):
            row.addWidget(self.labels.label(label))
            row.addWidget(field)
        layout.addLayout(dem_units)
        layout.addLayout(sampling)

        draw_row = QHBoxLayout()
        draw = self.labels.button("Draw transect")
        draw.clicked.connect(self.draw)
        self.resample = self.labels.button("Resample transect")
        self.resample.setEnabled(False)
        self.resample.clicked.connect(self.resample_profile)
        draw_row.addWidget(draw)
        draw_row.addWidget(self.resample)
        layout.addLayout(draw_row)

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
        station_button = self.labels.button("Use or pick fault line")
        self.labels.bind(station_button.setToolTip, "Uses a single selected line. Otherwise, click a line on the map.")
        station_button.clicked.connect(lambda: self.use_fault())
        for label, field in (
            ("Station (%)", self.station),
            ("Length (m)", self.length),
        ):
            station_row.addWidget(self.labels.label(label))
            station_row.addWidget(field)
        station_form.addRow(station_row)
        station_form.addRow(station_button)
        layout.addLayout(station_form)

        choices = QHBoxLayout()
        self.selection = QComboBox()
        for label, value in (
            ("Drag upper window", "upper"),
            ("Drag lower window", "lower"),
            ("Click measurement center", "center"),
        ):
            self.labels.item(self.selection, label, value)
        self.auto_center = self.labels.button("Auto center")
        self.auto_center.clicked.connect(self.use_auto_center)
        self.method = QComboBox()
        self.labels.item(self.method, "Robust fit", "robust")
        self.labels.item(self.method, "Least squares", "ols")
        choices.addWidget(self.selection)
        choices.addWidget(self.auto_center)
        choices.addWidget(self.method)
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
        review_options = QWidget()
        review_options.setLayout(review_form)
        review_options.hide()
        expand_review = self.labels.button("Ajuste e incertidumbre")
        expand_review.setCheckable(True)
        expand_review.toggled.connect(review_options.setVisible)
        layout.addWidget(expand_review)
        layout.addWidget(review_options)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.figure = Figure(figsize=(6.5, 4.5), layout="constrained")
        self.graph = FigureCanvasQTAgg(self.figure)
        self.graph.setMinimumHeight(300)
        self.graph.mpl_connect("button_press_event", self.graph_clicked)
        self.graph.mpl_connect("motion_notify_event", self.show_cursor_coverage)
        self.graph.mpl_connect("axes_leave_event", self.show_cursor_coverage)
        layout.addWidget(self.graph, stretch=1)
        self.coverage = QLabel()
        self.coverage.setWordWrap(True)
        self.cursor_coverage = QLabel()
        layout.addWidget(self.coverage)
        layout.addWidget(self.cursor_coverage)
        self.notes = QLineEdit()
        self.notes.textChanged.connect(self.save_notes)
        self.labels.bind(self.notes.setPlaceholderText, "Additional notes")
        layout.addWidget(self.notes)
        evidence_row = QHBoxLayout()
        self.evidence_button = self.labels.button("Evidence…")
        self.evidence_button.clicked.connect(self.document_evidence)
        self.keep_button = self.labels.button("Keep as alternative…")
        self.keep_button.clicked.connect(self.keep_alternative)
        self.compare_button = self.labels.button("Compare…")
        self.compare_button.clicked.connect(self.show_comparison)
        for button in (self.evidence_button, self.keep_button, self.compare_button):
            evidence_row.addWidget(button)
        layout.addLayout(evidence_row)
        self.update_review_controls()
        self.export = self.labels.button("Export measurement")
        self.export.setEnabled(False)
        self.export.clicked.connect(self.save)
        layout.addWidget(self.export)

        self.dem.layerChanged.connect(self.dem_changed)
        self.band.valueChanged.connect(self.band_changed)
        self.elevation_unit.currentIndexChanged.connect(self.settings_changed)
        self.width.valueChanged.connect(self.settings_changed)
        self.step.valueChanged.connect(self.settings_changed)
        self.method.currentIndexChanged.connect(self.refresh)
        self.window_shift.valueChanged.connect(self.refresh)
        self.surface_tolerance.valueChanged.connect(self.refresh)
        self.elevation_sigma.valueChanged.connect(self.refresh)
        self.correlation_length.valueChanged.connect(self.refresh)
        self.center_sigma.valueChanged.connect(self.refresh)
        self.selection.currentIndexChanged.connect(self.update_selection)
        self.set_status("Select a projected DEM and confirm its elevation unit.")
        self.draw_graph()

    def closeEvent(self, event):
        self.plugin.cancel_capture()
        self.plugin.clear_map()
        super().closeEvent(event)

    def retranslate(self):
        self.labels.refresh()
        self.update_profile_list()
        self.update_review_controls()
        message, error, values = self.status_message
        self.set_status(message, error=error, **values)
        self.draw_graph()

    def set_status(self, message, error=False, **values):
        self.status_message = (message, error, values)
        self.status.setStyleSheet("color:#9f3028;" if error else "")
        self.status.setText(self.text(message, **values))

    def fault_changed(self):
        if self.plugin.canvas.mapTool() is self.plugin.fault_tool:
            self.plugin.cancel_capture()
        self._missing_fault_id = ""

    def invalidate(self):
        self.remember_profile()
        self.profile_key = None
        self.swath = self.metrics = None
        self.review = None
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
        self.metrics = self.swath = None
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
            self.ax.set(xlabel=self.text("Distance across transect (m)"), ylabel=self.text("Elevation (m)"))
            self.ax.grid(alpha=0.2)
        if self.swath is not None:
            self.selector = SpanSelector(
                self.ax,
                self.select_window,
                "horizontal",
                useblit=False,
                button=1,
                props={"facecolor": "#387c81", "alpha": 0.25},
            )
            self.update_selection()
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
                self.text("DEM coverage  {requested}/{requested} samples at every position", requested=requested)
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
            self.center = event.xdata
            self.schedule_refresh()

    def schedule_refresh(self):
        # Invalidate results before yielding to Qt for the plot redraw.
        self.metrics = None
        self.export.setEnabled(False)
        self.update_review_controls()
        QTimer.singleShot(0, self.refresh)

    def use_auto_center(self):
        self.center = None
        self.refresh()

    def apply_distances(self):
        if self.swath is None:
            return
        windows = {side: tuple(box.value() for box in boxes)
                   for side, boxes in self.window_fields.items()}
        center = self.center_field.value()
        try:
            params = self.measurement_parameters()
            params.update(upper_range=windows["upper"], lower_range=windows["lower"], scarp_center=center)
            sk.measure_scarp(self.swath.distance, self.swath.mean, **params)
        except ValueError as exc:
            self.set_status(str(exc), error=True)
            return
        self.windows = windows
        self.center = center
        self.refresh()

    def refresh(self):
        for side, fields in self.window_fields.items():
            for field, value in zip(fields, self.windows.get(side, (0., 0.))):
                field.setValue(value)
        self.center_field.setValue(self.center if self.center is not None else 0.)
        self.metrics = None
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
                self.export.setEnabled(True)
                self.center_field.setValue(self.metrics.scarp_center)
                self.set_status(
                    "Review the projected lines and the sensitivity range before exporting."
                )
        self.update_review_controls()
        self.draw_graph()

    def measurement_parameters(self):
        return {
            "upper_range": self.windows.get("upper"),
            "lower_range": self.windows.get("lower"),
            "scarp_center": self.center,
            "method": self.method.currentData(),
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
        self.compare_button.setEnabled(count > 0)
        self.compare_button.setText(self.text("Compare ({count})…", count=count) if count else self.text("Compare…"))

    def document_evidence(self):
        evidence = edit_evidence(self, self.review.evidence, self.metadata, text=self.text)
        if evidence is not None:
            self.review.evidence = evidence

    def save_notes(self, text):
        if self.review is not None:
            self.review.notes = text

    def keep_alternative(self):
        name, accepted = QInputDialog.getText(self, self.text("Keep interpretation"), self.text("Name"))
        name = name.strip()
        if not accepted:
            return
        taken = {alternative.name.casefold() for alternative in self.review.alternatives}
        if not name or name.casefold() in taken | {"current", self.text("Current").casefold()}:
            self.set_status("Enter a distinct name for the interpretation.", error=True)
            return
        self.review.alternatives.append(Interpretation(
            name, self.measurement_parameters(), self.metrics,
            self.review.evidence.copy(), self.notes.text(),
        ))
        self.update_review_controls()
        self.set_status("Interpretation kept for this profile. Export to archive it.")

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
                   self.selection, self.station, self.length, self.fault, self.notes,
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
        for name in OPTIONS:
            getattr(self, name).setValue(params.get(name) or 0)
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
        states, active = read_session(path)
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
            self.set_status("Saved to {path}", path=destination)

    def export_to(self, parent):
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
        return export_measurement(
            parent,
            self.swath,
            metadata,
            self.crs,
            self.metrics,
            self.windows["upper"],
            self.windows["lower"],
            center=self.center,
            notes=self.notes.text(),
            window_shift=self.window_shift.value() or None,
            evidence=self.review.evidence,
            alternatives=self.review.alternatives,
            text=self.text,
        )
