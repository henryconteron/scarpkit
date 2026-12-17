"""QGIS entry point and map interaction."""

from qgis.core import (
    Qgis,
    QgsCoordinateTransform,
    QgsCsException,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsSettings,
)
from qgis.gui import QgsMapToolEmitPoint, QgsMapToolIdentifyFeature, QgsRubberBand
from qgis.PyQt.QtCore import QLocale, Qt
from qgis.PyQt.QtGui import QAction, QColor
from qgis.PyQt.QtWidgets import QInputDialog, QWidget

from .explorer import ProfileExplorer
from .language import translate
from .panel import ScarpPanel
from .raster import Transect, raster_info


class ScarpPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.canvas = iface.mapCanvas()
        self.previous_tool = None
        self.points = []
        self.panel = None
        self.explorer = None
        suggestion = QLocale.system().name().split("_")[0]
        self.set_language(QgsSettings().value("scarpkit/language", suggestion), persist=False)

    def initGui(self):
        self.action = QAction(self.text("Measure scarp"), self.iface.mainWindow())
        self.action.triggered.connect(self.show_panel)
        self.iface.addPluginToMenu("scarpkit", self.action)
        self.explore_action = QAction(self.text("Explorar perfiles"), self.iface.mainWindow())
        self.explore_action.triggered.connect(self.show_explorer)
        self.iface.addPluginToMenu("scarpkit", self.explore_action)
        self.language_action = QAction(self.text("Language…"), self.iface.mainWindow())
        self.language_action.triggered.connect(self.choose_language)
        self.iface.addPluginToMenu("scarpkit", self.language_action)
        self.map_tool = QgsMapToolEmitPoint(self.canvas)
        self.map_tool.canvasClicked.connect(self.map_clicked)
        self.map_tool.deactivated.connect(self.clear_capture)
        self.fault_tool = QgsMapToolIdentifyFeature(self.canvas)
        self.fault_tool.featureIdentified[QgsFeature].connect(self.fault_identified)
        self.canvas.destinationCrsChanged.connect(self.map_crs_changed)
        self.line_band = QgsRubberBand(self.canvas, Qgis.GeometryType.Line)
        self.line_band.setColor(QColor("#2d7d83"))
        self.line_band.setWidth(3)
        self.swath_band = QgsRubberBand(self.canvas, Qgis.GeometryType.Polygon)
        self.swath_band.setColor(QColor(45, 125, 131, 60))
        self.swath_band.setStrokeColor(QColor("#2d7d83"))

    def unload(self):
        self.canvas.destinationCrsChanged.disconnect(self.map_crs_changed)
        if self.explorer is not None:
            self.iface.removeDockWidget(self.explorer)
            self.explorer.dispose()
            self.explorer.deleteLater()
        if self.panel is not None:
            self.cancel_capture()
        self.iface.removePluginMenu("scarpkit", self.action)
        self.iface.removePluginMenu("scarpkit", self.explore_action)
        self.iface.removePluginMenu("scarpkit", self.language_action)
        for band in (self.line_band, self.swath_band):
            self.canvas.scene().removeItem(band)

    def text(self, source, /, **values):
        return translate(self.language, source, **values)

    def set_language(self, language, *, persist=True):
        self.language = "es" if language == "es" else "en"
        if persist:
            QgsSettings().setValue("scarpkit/language", self.language)
        if hasattr(self, "language_action"):
            self.action.setText(self.text("Measure scarp"))
            self.explore_action.setText(self.text("Explorar perfiles"))
            self.language_action.setText(self.text("Language…"))
        for dock in (self.panel, self.explorer):
            if dock is not None:
                dock.retranslate()

    def choose_language(self):
        languages = {"Español": "es", "English": "en"}
        selected = 0 if self.language == "es" else 1
        label, accepted = QInputDialog.getItem(
            self.iface.mainWindow(), "Idioma / Language", "Idioma / Language",
            list(languages), selected, False,
        )
        if accepted:
            self.set_language(languages[label])

    def show_panel(self):
        self.show_workspace(2)

    def show_explorer(self):
        self.show_workspace(0)

    def show_workspace(self, task):
        if self.explorer is None:
            self.panel = ScarpPanel(self)
            self.panel.setTitleBarWidget(QWidget())
            self.explorer = ProfileExplorer(self)
            self.iface.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.explorer)
        self.explorer.tasks.setCurrentIndex(task)
        self.explorer.show()
        self.explorer.raise_()

    def clear_map(self):
        self.line_band.reset(Qgis.GeometryType.Line)
        self.swath_band.reset(Qgis.GeometryType.Polygon)

    def draw_transect(self, transect, crs, xy_to_m):
        self.clear_map()
        points = [QgsPointXY(*transect.start), QgsPointXY(*transect.end)]
        self.line_band.setToGeometry(QgsGeometry.fromPolylineXY(points), crs)
        if transect.width_m:
            vertices = [QgsPointXY(*corner) for corner in transect.footprint(xy_to_m)]
            self.swath_band.setToGeometry(
                QgsGeometry.fromPolygonXY([vertices + vertices[:1]]), crs
            )

    def start_capture(self):
        self.activate_capture(self.map_tool)
        self.panel.set_status(
            "Click the first and second endpoints on the map. Right-click to cancel."
        )

    def start_fault_pick(self, layer):
        self.fault_tool.setLayer(layer)
        self.activate_capture(self.fault_tool)
        self.panel.set_status("Click a fault line on the map to generate its perpendicular profile.")

    def fault_identified(self, feature):
        self.cancel_capture()
        self.panel.use_fault(feature)

    def activate_capture(self, tool):
        if self.explorer is not None:
            self.explorer.restore_map_tool()
        if self.canvas.mapTool() not in (self.map_tool, self.fault_tool):
            self.previous_tool = self.canvas.mapTool()
        self.clear_capture()
        self.canvas.setMapTool(tool)

    def clear_capture(self):
        self.points.clear()

    def map_crs_changed(self):
        if self.canvas.mapTool() in (self.map_tool, self.fault_tool):
            self.cancel_capture()
            self.panel.set_status("Map CRS changed. Draw the transect again.")
        if self.panel is not None and self.panel.swath is not None and self.line_band.numberOfVertices():
            sampling = self.panel.metadata
            transect = Transect(
                sampling["start"], sampling["end"], sampling["width_m"], sampling["requested_step_m"]
            )
            self.draw_transect(transect, self.panel.crs, sampling["horizontal_unit_to_m"])

    def cancel_capture(self):
        tool = self.canvas.mapTool()
        if tool in (self.map_tool, self.fault_tool):
            if self.previous_tool is None:
                self.canvas.unsetMapTool(tool)
            else:
                self.canvas.setMapTool(self.previous_tool)
        self.clear_capture()
        self.previous_tool = None

    def map_clicked(self, point, button):
        if button == Qt.MouseButton.RightButton:
            self.cancel_capture()
            self.panel.set_status("Transect drawing cancelled.")
            return
        if button != Qt.MouseButton.LeftButton:
            return
        self.points.append(point)
        if len(self.points) == 1:
            self.panel.set_status("Click the second endpoint on the map.")
            return
        points = tuple(self.points)
        self.cancel_capture()
        layer = self.panel.dem.currentLayer()
        if layer is None:
            self.panel.set_status("Select a DEM first.", error=True)
            return
        transform = QgsCoordinateTransform(
            self.canvas.mapSettings().destinationCrs(),
            layer.crs(),
            QgsProject.instance(),
        )
        try:
            start, end = [transform.transform(p) for p in points]
        except (QgsCsException, RuntimeError) as exc:
            self.panel.set_status(
                "Coordinate transformation failed. {detail}", detail=exc, error=True
            )
            return
        self.panel.load_profile(
            (start.x(), start.y()), (end.x(), end.y()), {"placement": "map endpoints"}
        )

    def from_fault_station(self, feature):
        layer = self.panel.fault.currentLayer()
        if layer is None or not feature.isValid():
            raise ValueError("Choose a valid fault line.")
        raster = self.panel.dem.currentLayer()
        _, xy_to_m, crs = raster_info(raster)
        line = feature.geometry()
        if line.isEmpty():
            raise ValueError("The selected fault trace is empty.")
        if line.isMultipart():
            merged = line.mergeLines()
            parts = merged.asGeometryCollection() if merged.isMultipart() else [merged]
            if len(parts) != 1 or parts[0].isEmpty():
                raise ValueError("Select a fault trace with one connected path.")
            line = parts[0]
        if not layer.crs().isValid():
            raise ValueError("The fault layer needs a valid coordinate system.")
        transform = QgsCoordinateTransform(layer.crs(), crs, QgsProject.instance())
        if line.transform(transform) != 0:
            raise ValueError("The fault trace could not be projected into the DEM CRS.")
        line_length = line.length()
        if line_length <= 0:
            raise ValueError("The selected fault trace has zero length.")
        fraction = self.panel.station.value() / 100
        chainage = line_length * fraction
        delta = min(5 / xy_to_m, 0.05 * line_length)
        a = line.interpolate(max(0.0, chainage - delta)).asPoint()
        b = line.interpolate(min(line_length, chainage + delta)).asPoint()
        center = line.interpolate(chainage).asPoint()
        dx, dy = b.x() - a.x(), b.y() - a.y()
        normal = (dx * dx + dy * dy) ** 0.5
        if not normal:
            raise ValueError("Could not determine the local fault orientation.")
        scale = self.panel.length.value() / (2 * xy_to_m * normal)
        start = (center.x() - dy * scale, center.y() + dx * scale)
        end = (center.x() + dy * scale, center.y() - dx * scale)
        provenance = {
            "placement": "normal to fault at station",
            "fault_layer": layer.name(),
            "fault_feature_id": feature.id(),
            "station_fraction": fraction,
            "station_chainage_m": chainage * xy_to_m,
        }
        self.panel.load_profile(start, end, provenance)

    def transect(self, start, end):
        return Transect(start, end, self.panel.width.value(), self.panel.step.value())
