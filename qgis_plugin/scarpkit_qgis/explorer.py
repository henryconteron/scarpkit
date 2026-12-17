"""Browse elevation profiles and generate a series of transects in QGIS."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsMapLayerProxyModel,
    QgsMemoryProviderUtils,
    QgsPointXY,
    QgsProject,
)
from qgis.gui import (
    QgsMapLayerComboBox,
    QgsMapTool,
    QgsMapToolEmitPoint,
    QgsMapToolIdentifyFeature,
    QgsRubberBand,
)
from qgis.PyQt.QtCore import QSignalBlocker, Qt, QVariant
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDockWidget,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QSpinBox,
    QTabBar,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .language import Labels
from .output_panel import OutputPanel
from .panel import number
from .profile_path import ProfilePath
from .raster import Transect, check_sample_count, elevation_unit_for_band, raster_info


@dataclass(frozen=True)
class ProfileSource:
    geometry: QgsGeometry
    crs: QgsCoordinateReferenceSystem
    title: str
    layer_id: str | None = None
    feature_id: int | None = None
    label: str | None = None

    @property
    def display(self):
        return self.label or self.title


class DrawProfileTool(QgsMapToolEmitPoint):
    def __init__(self, explorer):
        super().__init__(explorer.canvas)
        self.explorer = explorer

    def keyPressEvent(self, event):
        e = self.explorer
        if event.key() == Qt.Key.Key_Escape:
            e.restore_map_tool()
        elif event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
            if len(e.draw_points) >= 2:
                e.finish_drawing()
        elif event.key() == Qt.Key.Key_Backspace and e.draw_points:
            e.draw_points.pop()
            e.draft_band.removeLastPoint()
            e.finish_button.setEnabled(len(e.draw_points) >= 2)
        else:
            return super().keyPressEvent(event)
        event.accept()


class ProfileExplorer(QDockWidget):
    SERIES_PROPERTY = "scarpkit/profile_series"

    def __init__(self, plugin):
        super().__init__(plugin.iface.mainWindow())
        self.text = plugin.text
        self.labels = Labels(self.text)
        self.status_message = ("", {})
        self.series_summary = None
        self.update_title()
        self.setObjectName("ScarpkitProfileExplorer")
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)
        self.plugin = plugin
        self.canvas = plugin.canvas
        self.source = None
        self.path = self.swath = None
        self.draw_points = []
        self.previous_tool = None
        self.watched_layer = None
        self.guide = None
        self.guide_layer_id = None
        self.series_layer_id = None

        self.line_band = QgsRubberBand(self.canvas, Qgis.GeometryType.Line)
        self.line_band.setColor(QColor("#047b75"))
        self.line_band.setWidth(3)
        self.draft_band = QgsRubberBand(self.canvas, Qgis.GeometryType.Line)
        self.draft_band.setColor(QColor("#047b75"))
        self.draft_band.setLineStyle(Qt.PenStyle.DashLine)
        self.marker = QgsRubberBand(self.canvas, Qgis.GeometryType.Point)
        self.marker.setColor(QColor("#ec730c"))
        self.marker.setSecondaryStrokeColor(QColor("white"))
        self.marker.setIcon(QgsRubberBand.IconType.ICON_CIRCLE)
        self.marker.setIconSize(11)
        self.marker.setZValue(self.line_band.zValue() + 1)

        self.draw_tool = DrawProfileTool(self)
        self.draw_tool.canvasClicked.connect(self.draw_clicked)
        self.draw_tool.deactivated.connect(self.clear_draft)
        self.canvas.destinationCrsChanged.connect(self.map_crs_changed)
        self.pick_tool = QgsMapToolIdentifyFeature(self.canvas)
        self.pick_tool.featureIdentified[QgsFeature].connect(self.picked_feature)

        content = QWidget(self)
        self.setWidget(content)
        shell = QVBoxLayout(content)
        self.tasks = QTabBar()
        for name in ("Perfil", "Serie de transectos", "Medir escarpe", "Exportar"):
            index = self.tasks.addTab("")
            self.labels.bind(self.tasks.setTabText, name, index)
        shell.addWidget(self.tasks)
        self.pages = QStackedWidget()
        shell.addWidget(self.pages)
        browse = QWidget()
        layout = QVBoxLayout(browse)
        self.pages.addWidget(browse)
        self.pages.addWidget(plugin.panel)
        self.last_task = 0
        self.last_station = None

        self.dem = QgsMapLayerComboBox()
        self.dem.setFilters(QgsMapLayerProxyModel.Filter.RasterLayer)
        self.labels.bind(self.dem.setAllowEmptyLayer, "Selecciona un DEM", True)
        self.dem.setLayer(None)
        self.lines = QgsMapLayerComboBox()
        self.lines.setFilters(QgsMapLayerProxyModel.Filter.LineLayer)
        self.labels.bind(self.lines.setAllowEmptyLayer, "Selecciona una capa", True)
        self.lines.setLayer(None)
        self.band = QSpinBox()
        self.band.setRange(1, 1)
        self.unit = QComboBox()
        self.labels.item(self.unit, "Confirmar unidad")
        for title, unit in (
            ("Metros", "metres"),
            ("Pies internacionales", "international feet"),
            ("Pies topográficos EE. UU.", "US survey feet"),
        ):
            self.labels.item(self.unit, title, unit)
        row = QHBoxLayout()
        for label, widget in (
            ("DEM", self.dem), ("Banda", self.band),
            ("Unidad Z", self.unit), ("Capa de líneas", self.lines),
        ):
            row.addWidget(self.labels.label(label))
            row.addWidget(widget, int(widget in (self.dem, self.lines)))
        layout.addLayout(row)

        self.width = number(0, maximum=100000)
        self.step = number(1, minimum=0.001)
        self.measure_button = self.labels.button("Medir escarpe")
        self.labels.bind(self.measure_button.setToolTip, "Abrir un perfil recto en el panel de medición.")
        row = QHBoxLayout()
        self.draw_button = self.add_button(row, "Dibujar", self.start_drawing)
        self.finish_button = self.add_button(row, "Terminar dibujo", self.finish_drawing)
        self.finish_button.hide()
        self.pick_button = self.add_button(row, "Elegir en el mapa", self.start_picking)
        self.selected_button = self.add_button(row, "Usar línea seleccionada", self.use_selection)
        self.labels.bind(self.selected_button.setToolTip, "Usa la línea seleccionada como perfil activo y como guía de la serie.")
        self.clear_button = self.add_button(row, "Limpiar perfil", self.clear_profile)
        self.labels.bind(self.clear_button.setToolTip, "Quita el dibujo activo, la gráfica y las marcas de scarpkit del mapa.")
        self.labels.bind(self.width.setToolTip, "Ancho total de muestreo del perfil y de la serie. Cero muestrea solo el eje.")
        for label, widget in (("Ancho de franja (m)", self.width), ("Paso máx. (m)", self.step)):
            row.addWidget(self.labels.label(label))
            row.addWidget(widget)
        row.addStretch()
        row.addWidget(self.measure_button)
        layout.addLayout(row)

        self.orientation = QComboBox()
        self.labels.item(self.orientation, "Perpendicular a la traza", "normal")
        self.labels.item(self.orientation, "Azimut fijo", "azimuth")
        self.labels.item(self.orientation, "Ángulo respecto a la traza", "relative")
        self.spacing = number(50, minimum=0.001)
        self.length = number(100, minimum=0.001)
        self.azimuth = number(90, maximum=359.999)
        self.angle_label = QLabel()
        self.series_controls = QWidget()
        series_layout = QVBoxLayout(self.series_controls)
        series_layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        series_layout.addLayout(row)
        row.addWidget(self.labels.label("Serie"))
        row.addWidget(self.orientation)
        for label, widget in (
            (self.angle_label, self.azimuth),
            ("Separación (m)", self.spacing),
            ("Longitud (m)", self.length),
        ):
            row.addWidget(label if isinstance(label, QLabel) else self.labels.label(label))
            row.addWidget(widget)
        row.addStretch()
        row = QHBoxLayout()
        series_layout.addLayout(row)
        self.station_origin = number(0, maximum=1e8)
        row.addWidget(self.labels.label("Estación inicial (m)"))
        row.addWidget(self.station_origin)
        self.limit_extent = QCheckBox()
        self.labels.bind(self.limit_extent.setText, "Solo en extensión del DEM")
        self.labels.bind(self.limit_extent.setToolTip, "Conserva los transectos cuya línea o franja toca el ráster. Puede haber celdas sin datos.")
        row.addWidget(self.limit_extent)
        self.generate_button = self.add_button(row, "Generar transectos", self.generate)
        self.generate_hint = "Elige primero una traza: dibuja una línea, elígela en el mapa o usa la seleccionada."
        self.guide_button = self.add_button(row, "Volver a la traza", self.restore_guide)
        self.guide_button.hide()
        self.active_transect = QComboBox()
        self.active_transect.setMinimumContentsLength(15)
        self.active_transect.setPlaceholderText(self.text("Transecto activo"))
        self.active_transect.activated.connect(self.choose_transect)
        row.addWidget(self.active_transect)
        remove = self.labels.button("Quitar…")
        menu = QMenu(remove)
        self.remove_transect_action = menu.addAction("", self.remove_transect)
        self.labels.bind(self.remove_transect_action.setText, "Quitar transecto activo")
        self.remove_series_action = menu.addAction("", self.choose_series_to_remove)
        self.labels.bind(self.remove_series_action.setText, "Quitar una serie temporal…")
        menu.aboutToShow.connect(self.update_removal_menu)
        remove.setMenu(menu)
        row.addWidget(remove)
        layout.addWidget(self.series_controls)
        self.series_controls.hide()

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.figure = Figure(dpi=100, layout="constrained")
        self.graph = FigureCanvasQTAgg(self.figure)
        self.graph.setMinimumHeight(180)
        self.ax = self.figure.subplots()
        layout.addWidget(self.graph, 1)
        self.cursor_info = QLabel(" ")
        layout.addWidget(self.cursor_info)
        self.graph.mpl_connect("motion_notify_event", self.hover)
        self.graph.mpl_connect("axes_leave_event", self.clear_hover)
        self.canvas.xyCoordinates.connect(self.map_hover)

        self.dem.layerChanged.connect(self.dem_changed)
        self.lines.layerChanged.connect(self.line_layer_changed)
        self.unit.currentIndexChanged.connect(self.update_profile)
        self.band.valueChanged.connect(self.band_changed)
        for box in (self.width, self.step):
            box.editingFinished.connect(self.update_profile)
        self.orientation.currentIndexChanged.connect(self.orientation_changed)
        self.orientation_changed()
        self.measure_button.clicked.connect(self.open_measurement)
        self.visibilityChanged.connect(self.visibility_changed)
        self.dem_changed(None)
        self.line_layer_changed(None)
        self.output = OutputPanel(self)
        self.pages.addWidget(self.output)
        self.tasks.currentChanged.connect(self.change_task)
        self.tasks.tabBarClicked.connect(self.tab_clicked)

    def tab_clicked(self, task):
        if task == 2 and self.last_task in (0, 1) and self.measure_button.isEnabled():
            self.open_measurement()

    def choose_transect(self, index):
        layer = self.lines.currentLayer()
        if index >= 0 and self.is_temporary_series(layer):
            self.use_feature(layer.getFeature(self.active_transect.itemData(index)))

    def refresh_transects(self):
        layer = self.lines.currentLayer()
        self.active_transect.clear()
        self.active_transect.setVisible(self.is_temporary_series(layer))
        if self.is_temporary_series(layer):
            for f in sorted(layer.getFeatures(), key=lambda f: f["estacion_m"]):
                self.active_transect.addItem(f"T{f.id():02d} · {f['estacion_m']:g} m", f.id())
            self.active_transect.setCurrentIndex(-1)

    def change_task(self, task):
        previous = self.last_task
        self.last_task = task
        self.restore_map_tool()
        self.plugin.cancel_capture()
        self.series_controls.setVisible(task == 1)
        self.pages.setCurrentIndex(0 if task < 2 else task - 1)
        if task == 3:
            self.output.enter(previous)
        elif task == 1 and self.is_temporary_series(self.lines.currentLayer()):
            self.activate_tool(self.pick_tool)
        self.plugin.clear_map()
        if task == 2 and self.plugin.panel.swath is not None:
            panel = self.plugin.panel
            a, b, _ = panel.geometry
            self.plugin.draw_transect(Transect(a,b,panel.swath.width,panel.metadata["requested_step_m"]),
                                      panel.crs,panel.metadata["horizontal_unit_to_m"])
        self.clear_hover()
        self.draw_line()

    def add_button(self, row, label, callback):
        button = self.labels.button(label)
        button.clicked.connect(callback)
        row.addWidget(button)
        return button

    def update_title(self):
        self.setWindowTitle("scarpkit · " + self.text("Explorar perfiles"))

    def retranslate(self):
        self.labels.refresh()
        self.update_title()
        self.generate_button.setToolTip(self.text(self.generate_hint))
        self.orientation_changed()
        self.render_status()
        self.draw_profile()
        self.output.retranslate()

    def set_status(self, message, **values):
        self.status_message = (message, values)
        self.series_summary = None
        self.render_status()

    def render_status(self):
        message, values = self.status_message
        values = values.copy()
        if "source_title" in values:
            name, sep, station = values.pop("source_title").rpartition(" · estación ")
            values["source"] = (
                f"{self.text(name)} · {self.text('estación')} {station}" if sep else self.text(station)
            )
        if "detail" in values:
            values["detail"] = self.text(values["detail"])
        gaps = values.pop("gaps", 0)
        status = self.text(message, **values)
        if gaps:
            status += " · " + self.text("{gaps} posiciones con cobertura incompleta", gaps=gaps)
        if self.series_summary:
            added, total = self.series_summary
            status += " · " + self.text("{added} de {total} transectos en la capa temporal", added=added, total=total)
        self.status.setText(status)

    def dem_changed(self, layer):
        if self.canvas.mapTool() is self.draw_tool:
            self.restore_map_tool()
        with QSignalBlocker(self.band):
            self.band.setMaximum(max(1, layer.bandCount()) if layer else 1)
        self.draw_button.setEnabled(layer is not None)
        self.line_layer_changed(self.lines.currentLayer())
        self.band_changed()

    def band_changed(self):
        unit = elevation_unit_for_band(self.dem.currentLayer(), self.band.value())
        with QSignalBlocker(self.unit):
            self.unit.setCurrentIndex(self.unit.findData(unit) if unit else 0)
        self.update_profile()

    def line_layer_changed(self, layer):
        self.refresh_transects()
        if layer is not self.watched_layer:
            self.watch_layer(layer)
        self.pick_tool.setLayer(layer)
        enabled = layer is not None and self.dem.currentLayer() is not None
        self.pick_button.setEnabled(enabled)
        self.selected_button.setEnabled(enabled)
        if not enabled and self.canvas.mapTool() is self.pick_tool:
            self.restore_map_tool()
        layer_id = layer.id() if layer else None
        if self.source is not None and self.source.layer_id not in (None, layer_id):
            self.source = None
            self.update_profile()

    def watch_layer(self, layer):
        for target, connect in ((self.watched_layer, False), (layer, True)):
            if target is None:
                continue
            for signal, slot in (
                (target.geometryChanged, self.feature_changed),
                (target.featureDeleted, self.feature_removed),
                (target.afterRollBack, self.refresh_source),
                (target.editingStopped, self.refresh_source),
                (target.crsChanged, self.refresh_source),
                (target.willBeDeleted, self.layer_removed),
            ):
                if connect:
                    signal.connect(slot)
                else:
                    signal.disconnect(slot)
        self.watched_layer = layer

    def layer_removed(self):
        self.watch_layer(None)
        if self.source is not None and self.source.layer_id is not None:
            self.source = None
            self.update_profile()

    def feature_changed(self, fid, geometry):
        if self.source is not None and self.source.feature_id == fid:
            src = self.source
            self.source = ProfileSource(QgsGeometry(geometry), src.crs, src.title, src.layer_id, fid, src.label)
            self.update_profile()

    def feature_removed(self, fid):
        self.active_transect.removeItem(self.active_transect.findData(fid))
        if self.source is not None and self.source.feature_id == fid:
            self.source = None
            self.update_profile()

    def refresh_source(self):
        self.refresh_transects()
        if self.source is not None and self.source.feature_id is not None:
            feature = self.watched_layer.getFeature(self.source.feature_id)
            if feature.isValid():
                self.use_feature(feature)
            else:
                self.feature_removed(self.source.feature_id)

    def activate_tool(self, tool):
        if self.canvas.mapTool() in (self.plugin.map_tool, self.plugin.fault_tool):
            self.plugin.cancel_capture()
        active = self.canvas.mapTool()
        if active not in (self.draw_tool, self.pick_tool):
            self.previous_tool = active
        self.canvas.setMapTool(tool)

    def restore_map_tool(self):
        active = self.canvas.mapTool()
        if active in (self.draw_tool, self.pick_tool):
            if self.previous_tool is None:
                self.canvas.unsetMapTool(active)
            else:
                self.canvas.setMapTool(self.previous_tool)
        self.previous_tool = None

    def start_picking(self):
        self.activate_tool(self.pick_tool)
        self.set_status("Haz clic en una línea de la capa elegida para ver su perfil.")

    def start_drawing(self):
        self.clear_hover()
        self.clear_draft()
        self.activate_tool(self.draw_tool)
        self.finish_button.show()
        self.finish_button.setEnabled(False)
        self.set_status("Añade vértices con clic izquierdo. Termina con clic derecho.")

    def clear_draft(self):
        self.finish_button.hide()
        self.draw_points.clear()
        self.draft_band.reset(Qgis.GeometryType.Line)

    def clear_profile(self):
        self.restore_map_tool()
        self.clear_draft()
        self.source = None
        self.plugin.clear_map()
        self.update_profile()

    def orientation_changed(self):
        mode = self.orientation.currentData()
        self.azimuth.setEnabled(mode != "normal")
        self.angle_label.setEnabled(mode != "normal")
        if mode == "relative":
            self.angle_label.setText(self.text("Giro local (°)"))
            self.azimuth.setToolTip(self.text("Ángulo horario desde el sentido de avance de la traza en cada estación."))
        else:
            self.angle_label.setText(self.text("Azimut (°)"))
            self.azimuth.setToolTip(self.text("Grados en sentido horario desde el norte de cuadrícula del DEM."))

    @classmethod
    def is_temporary_series(cls, layer):
        if layer is None or layer.providerType() != "memory":
            return False
        if layer.geometryType() != Qgis.GeometryType.Line:
            return False
        # Earlier Scarpkit versions left unmarked memory layers in the project.
        return bool(layer.customProperty(cls.SERIES_PROPERTY) or (
            layer.name().startswith("Transectos de ")
            and layer.fields().names() == ["estacion_m", "azimut_deg"]
        ))

    def temporary_series(self):
        return [(layer.id(), layer.name()) for layer in QgsProject.instance().mapLayers().values()
                if self.is_temporary_series(layer)]

    def active_transect_layer(self):
        layer = self.lines.currentLayer()
        if (self.is_temporary_series(layer) and self.source is not None
                and self.source.layer_id == layer.id()):
            return layer
        return None

    def update_removal_menu(self):
        self.remove_transect_action.setEnabled(self.active_transect_layer() is not None)
        self.remove_series_action.setEnabled(bool(self.temporary_series()))

    def remove_transect(self):
        layer = self.active_transect_layer()
        if layer is None:
            return
        fid = self.source.feature_id
        if layer.isEditable():
            removed = layer.deleteFeature(fid)
        else:
            removed = layer.dataProvider().deleteFeatures([fid])
        if not removed:
            self.set_status("QGIS no pudo quitar el transecto.")
            return
        layer.updateExtents()
        layer.triggerRepaint()
        self.feature_removed(fid)
        self.plugin.clear_map()
        self.set_status("Transecto retirado. Puedes elegir otro en el mapa.")

    def choose_series_to_remove(self):
        series = self.temporary_series()
        if not series:
            return
        layer = self.lines.currentLayer()
        active = layer.id() if layer is not None else None
        selected = next((i for i, (layer_id, _) in enumerate(series) if layer_id == active), 0)
        names = [f"{i}. {name}" for i, (_, name) in enumerate(series, 1)]
        choice, ok = QInputDialog.getItem(
            self, self.text("Quitar serie temporal"), self.text("Serie que se retirará del proyecto"), names, selected, False
        )
        if ok:
            self.remove_series(series[names.index(choice)][0])

    def remove_series(self, layer_id):
        project = QgsProject.instance()
        layer = project.mapLayer(layer_id)
        if not self.is_temporary_series(layer):
            return
        selected = self.lines.currentLayer() is layer
        restore = selected and layer_id == self.series_layer_id and self.guide is not None
        if restore:
            self.restore_guide()
        elif selected:
            self.clear_profile()
            self.lines.setLayer(None)
        elif layer_id == self.series_layer_id:
            self.reset_guide()
        project.removeMapLayer(layer_id)
        if selected:
            self.plugin.clear_map()
        self.set_status("Serie temporal retirada del proyecto.")

    def map_crs_changed(self):
        if self.canvas.mapTool() is self.draw_tool:
            self.restore_map_tool()
            self.set_status("Cambió el CRS del mapa. Pulsa Dibujar para iniciar una línea nueva.")
        self.clear_hover()
        self.draw_line()

    def draw_clicked(self, point, button):
        if button == Qt.MouseButton.LeftButton:
            self.draw_points.append(QgsPointXY(point))
            self.draft_band.addPoint(point)
            self.finish_button.setEnabled(len(self.draw_points) >= 2)
        if button == Qt.MouseButton.RightButton:
            self.finish_drawing()

    def finish_drawing(self):
        points = tuple(self.draw_points)
        crs = self.canvas.mapSettings().destinationCrs()
        self.restore_map_tool()
        if len(points) < 2:
            self.set_status("Dibujo cancelado. Usa al menos dos vértices.")
            return
        self.source = ProfileSource(QgsGeometry.fromPolylineXY(points), crs, "Línea dibujada")
        self.update_profile()

    def use_selection(self):
        layer = self.lines.currentLayer()
        selected = layer.selectedFeatureIds()
        if len(selected) != 1:
            self.set_status("Selecciona una sola línea de esta capa o elígela en el mapa.")
            return
        self.use_feature(layer.getFeature(selected[0]))

    def picked_feature(self, feature):
        layer = self.lines.currentLayer()
        if self.last_task == 1 and self.is_temporary_series(layer):
            selected = set(layer.selectedFeatureIds())
            selected.symmetric_difference_update([feature.id()])
            layer.selectByIds(list(selected))
        self.use_feature(feature)

    def use_feature(self, feature):
        layer = self.lines.currentLayer()
        if layer is None or not feature.isValid():
            return
        if self.canvas.mapTool() is self.draw_tool:
            self.restore_map_tool()
        title = f"{layer.name()} · {feature.id()}"
        label = None
        if "estacion_m" in feature.fields().names():
            station = feature["estacion_m"]
            if isinstance(station, (int, float)):
                title += f" · estación {station:g} m"
                if self.is_temporary_series(layer):
                    # Show the short transect label; exports keep the full title.
                    label = f"T{feature.id():02d} · estación {station:g} m"
        self.source = ProfileSource(feature.geometry(), layer.crs(), title, layer.id(), feature.id(), label)
        self.active_transect.setCurrentIndex(self.active_transect.findData(feature.id()))
        self.update_profile()

    def update_profile(self):
        self.path = self.swath = None
        self.last_station = None
        dem = self.dem.currentLayer()
        self.set_status("Elige un DEM y dibuja o selecciona una línea.")
        if dem is not None and self.source is not None:
            source = self.source
            try:
                dataset, scale, crs = raster_info(dem, self.band.value())
                self.path = ProfilePath(source.geometry, source.crs, crs, scale)
                if self.unit.currentIndex() == 0:
                    raise ValueError("Confirma la unidad de elevación del DEM.")
                self.swath = self.path.sample(
                    dataset, self.band.value(), self.unit.currentData(),
                    self.width.value(), self.step.value(),
                )
            except (ValueError, RuntimeError, QgsCsException) as exc:
                self.set_status("{source} · {detail}", source_title=source.display, detail=str(exc))
            else:
                gaps = np.count_nonzero(
                    self.swath.valid_sample_counts < self.swath.requested_samples_per_position
                )
                name = dem.name()
                self.set_status(
                    "{source} · {length:,.1f} m · {dem}", source_title=source.display,
                    length=self.path.length, gaps=gaps,
                    dem=name if "dem" in name.casefold() else f"DEM {name}",
                )
        browsing_series = self.active_transect_layer() is not None
        self.generate_button.setEnabled(self.path is not None and not browsing_series)
        self.generate_hint = (
            "Estás viendo una serie generada. Pulsa «Volver a la traza» para generar otra."
            if browsing_series
            else "Elige primero una traza: dibuja una línea, elígela en el mapa o usa la seleccionada."
            if self.path is None
            else "Genera la serie a lo largo de la traza activa."
        )
        self.generate_button.setToolTip(self.text(self.generate_hint))
        self.measure_button.setEnabled(self.swath is not None and self.path.is_straight)
        self.draw_profile()
        self.draw_line()

    def draw_line(self):
        self.line_band.reset(Qgis.GeometryType.Line)
        if self.isVisible() and self.last_task < 2 and self.path is not None:
            self.line_band.setToGeometry(self.path.geometry, self.path.crs)

    def draw_profile(self):
        self.ax.clear()
        self.ax.set(xlabel=self.text("Distancia desde el inicio (m)"), ylabel=self.text("Elevación (m)"))
        self.ax.grid(alpha=0.18)
        if self.swath is not None:
            s = self.swath
            self.ax.set_xlim(0, self.path.length)
            self.ax.plot(s.distance, s.mean, color="#047b75", label=self.text("Media"))
            if s.width:
                self.ax.fill_between(s.distance, s.min, s.max, color="#047b75", alpha=0.2, label=self.text("Mín.–máx."))
                self.ax.legend(loc="best", frameon=False)
        self.cursor_line = self.ax.axvline(0, color="#ec730c", visible=False)
        self.cursor_point, = self.ax.plot([], [], "o", color="#ec730c", visible=False)
        self.clear_hover()
        self.graph.draw_idle()

    def hover(self, event):
        if self.swath is None or event.inaxes is not self.ax or event.xdata is None:
            self.clear_hover()
            return
        self.show_station(event.xdata)

    def map_hover(self, point):
        if not self.isVisible() or self.last_task >= 2 or self.swath is None or self.canvas.mapTool() is self.draw_tool:
            return
        # Pick in the DEM CRS so chainage follows the sampled line. Apply
        # the screen tolerance in the map CRS, which may have different units.
        transform = QgsCoordinateTransform(
            self.canvas.mapSettings().destinationCrs(), self.path.crs, QgsProject.instance()
        )
        try:
            query = transform.transform(point)
            squared, nearest, after, _ = self.path.geometry.closestSegmentWithContext(query)
            if squared < 0 or not 0 < after < len(self.path.points):
                self.clear_hover()
                return
            on_map = transform.transform(nearest, Qgis.TransformDirection.Reverse)
        except QgsCsException:
            self.clear_hover()
            return
        if point.distance(on_map) > QgsMapTool.searchRadiusMU(self.canvas):
            self.clear_hover()
            return
        start = self.path.points[after - 1]
        offset = np.hypot(nearest.x() - start[0], nearest.y() - start[1])
        self.show_station(self.path.stations[after - 1] + offset * self.path.xy_to_m)

    def show_station(self, position_m):
        distances = self.swath.distance
        index = min(int(np.searchsorted(distances, position_m)), len(distances) - 1)
        if index and abs(position_m - distances[index - 1]) < abs(position_m - distances[index]):
            index -= 1
        if self.cursor_index == index:
            return
        self.cursor_index = index
        self.last_station = float(distances[index])
        distance = distances[index]
        position = QgsPointXY(*self.path.coordinates(distance))
        self.marker.setToGeometry(QgsGeometry.fromPointXY(position), self.path.crs)
        self.cursor_line.set_xdata([distance, distance])
        self.cursor_line.set_visible(True)
        count = self.swath.valid_sample_counts[index]
        self.cursor_point.set_data([distance], [self.swath.mean[index]])
        self.cursor_point.set_visible(bool(count))
        elevation = self.text("{height:,.2f} m de elevación", height=self.swath.mean[index]) \
            if count else self.text("sin elevación válida")
        self.cursor_info.setText(self.text(
            "{distance:,.2f} m desde el inicio · {elevation} · {count}/{requested} muestras válidas",
            distance=distance, elevation=elevation, count=count,
            requested=self.swath.requested_samples_per_position,
        ))
        self.graph.draw_idle()

    def clear_hover(self, *_):
        self.cursor_index = None
        self.marker.reset(Qgis.GeometryType.Point)
        if self.cursor_line.get_visible():
            self.cursor_line.set_visible(False)
            self.cursor_point.set_visible(False)
            self.graph.draw_idle()
        self.cursor_info.setText(" ")

    def generate(self):
        if self.path is None or self.active_transect_layer() is not None:
            return
        length = self.length.value()
        width = self.width.value()
        spacing = self.spacing.value()
        step = self.step.value()
        mode = self.orientation.currentData()
        azimuth = self.azimuth.value() if mode == "azimuth" else None
        relative_angle = self.azimuth.value() if mode == "relative" else 90.0
        try:
            check_sample_count(length, width, step)
            stations, starts, ends = self.path.transects(
                spacing, length, azimuth, relative_angle=relative_angle
            )
            dataset, scale, _ = raster_info(self.dem.currentLayer())
            transform = dataset.GetGeoTransform(can_return_null=True)
            if transform is None:
                raise ValueError("El DEM necesita una geotransformación.")
            w, h = dataset.RasterXSize, dataset.RasterYSize
            corners = [
                QgsPointXY(transform[0] + x * transform[1] + y * transform[2],
                           transform[3] + x * transform[4] + y * transform[5])
                for x, y in ((0, 0), (w, 0), (w, h), (0, h), (0, 0))
            ]
            extent = QgsGeometry.fromPolygonXY([corners])
        except (ValueError, RuntimeError) as exc:
            self.set_status(str(exc))
            return

        fields = QgsFields()
        for name in ("estacion_m", "azimut_deg", "longitud_m", "ancho_m", "separacion_m"):
            fields.append(QgsField(name, QVariant.Double))
        layer = QgsMemoryProviderUtils.createMemoryLayer(
            "Transectos de " + self.source.title, fields, Qgis.WkbType.LineString, self.path.crs
        )
        features = []
        layer.setCustomProperty(self.SERIES_PROPERTY, True)
        first_overlap = None
        for station, start, end in zip(stations, starts, ends):
            feature = QgsFeature(fields)
            feature.setGeometry(ProfilePath.line_geometry((start, end)))
            footprint = feature.geometry()
            if width:
                transect = Transect(start, end, width, step)
                ring = [QgsPointXY(*point) for point in transect.footprint(scale)]
                footprint = QgsGeometry.fromPolygonXY([ring + ring[:1]])
            if extent.intersects(footprint):
                if first_overlap is None:
                    first_overlap = len(features)
            elif self.limit_extent.isChecked():
                continue
            bearing = np.degrees(np.arctan2(*(end - start))) % 360
            feature.setAttributes([self.station_origin.value() + float(station), float(bearing), length, width, spacing])
            features.append(feature)
        if not features:
            self.set_status("Ningún transecto intersecta la extensión del DEM. La traza sigue activa.")
            return
        ok, added = layer.dataProvider().addFeatures(features)
        if not ok or len(added) != len(features):
            self.set_status("No se pudieron crear todos los transectos.")
            return
        layer.updateExtents()
        self.guide = self.source
        guide_layer = self.lines.currentLayer()
        self.guide_layer_id = guide_layer.id() if guide_layer else None
        self.series_layer_id = layer.id()
        layer.setCustomProperty("scarpkit/guide_wkt", self.path.geometry.asWkt(16))
        layer.setCustomProperty("scarpkit/guide_length_m", float(self.path.length))
        layer.setCustomProperty("scarpkit/guide_crs", self.path.crs.toWkt())
        layer.setCustomProperty("scarpkit/guide_title", self.source.title)
        self.guide_button.show()
        QgsProject.instance().addMapLayer(layer)
        self.lines.setLayer(layer)
        self.activate_tool(self.pick_tool)
        self.use_feature(added[first_overlap or 0])
        self.series_summary = (len(added), len(stations))
        self.render_status()

    def restore_guide(self):
        guide = self.guide
        if guide is None:
            return
        layer = QgsProject.instance().mapLayer(self.guide_layer_id) if self.guide_layer_id else None
        self.reset_guide()
        if guide.layer_id:
            feature = layer.getFeature(guide.feature_id) if layer is not None else None
            if feature is None or not feature.isValid():
                self.set_status("La traza original ya no está en el proyecto. Elige o dibuja otra.")
                return
            self.lines.setLayer(layer)
            self.use_feature(feature)
        else:
            self.restore_map_tool()
            self.lines.setLayer(layer)
            self.source = guide
            self.update_profile()

    def reset_guide(self):
        self.guide = self.series_layer_id = self.guide_layer_id = None
        self.guide_button.hide()

    def open_measurement(self):
        self.restore_map_tool()
        self.plugin.cancel_capture()
        self.plugin.show_panel()
        panel = self.plugin.panel
        panel.dem.setLayer(self.dem.currentLayer())
        panel.band.setValue(self.band.value())
        panel.elevation_unit.setCurrentIndex(panel.elevation_unit.findData(self.unit.currentData()))
        panel.width.setValue(self.width.value())
        panel.step.setValue(self.step.value())
        panel.load_profile(
            tuple(self.path.points[0]), tuple(self.path.points[-1]),
            {"placement": "profile explorer", "source": self.source.title},
        )

    def visibility_changed(self, visible):
        if not visible:
            self.restore_map_tool()
            self.plugin.cancel_capture()
            self.plugin.clear_map()
            self.clear_hover()
        self.draw_line()

    def dispose(self):
        self.restore_map_tool()
        self.watch_layer(None)
        self.canvas.destinationCrsChanged.disconnect(self.map_crs_changed)
        self.canvas.xyCoordinates.disconnect(self.map_hover)
        self.visibilityChanged.disconnect(self.visibility_changed)
        for item in (self.line_band, self.draft_band, self.marker):
            self.canvas.scene().removeItem(item)
