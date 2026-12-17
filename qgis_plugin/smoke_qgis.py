"""Exercise the packaged plugin in the QGIS desktop runtime."""

import hashlib
import json
import os
import sys
from configparser import ConfigParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from matplotlib import get_data_path
from matplotlib.backend_bases import MouseEvent
from osgeo import gdal, ogr, osr
from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsHillshadeRenderer,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import QPoint, Qt, QTimer
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import (
    QApplication,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QTableWidget,
)


def write_dem(path, *, partial_coverage=False):
    raster = gdal.GetDriverByName("GTiff").Create(
        str(path), 200, 200, 1, gdal.GDT_Float32
    )
    raster.SetGeoTransform((500000, 1, 0, 4900200, 0, -1))
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(32612)
    raster.SetProjection(crs.ExportToWkt())
    x = np.arange(200) + 0.5 - 100
    z = np.tile(np.clip(1.5 - x / 4, 0, 3) * 3937 / 1200, (200, 1))
    band = raster.GetRasterBand(1)
    band.SetUnitType("us survey feet")
    if partial_coverage:
        band.SetNoDataValue(-9999)
        z[:100, 95:] = -9999
    band.WriteArray(z)
    raster.FlushCache()


def drag(panel, first, last):
    panel.graph.draw()
    y = np.mean(panel.ax.get_ylim())
    for x, name in (
        (first, "button_press_event"),
        (last, "motion_notify_event"),
        (last, "button_release_event"),
    ):
        px, py = panel.ax.transData.transform((x, y))
        event = MouseEvent(name, panel.graph, px, py, button=1)
        panel.graph.callbacks.process(name, event)
    QgsApplication.processEvents()


def use_dialog(button, interact):
    errors = []

    def interact_now():
        dialog = QApplication.activeModalWidget()
        try:
            interact(dialog)
        except (AssertionError, AttributeError, RuntimeError, ValueError) as exc:
            errors.append(exc)
            dialog.reject()
        else:
            dialog.accept()

    QTimer.singleShot(0, interact_now)
    button.click()
    if errors:
        raise errors[0]


def verify_profile_sampling(dem):
    from scarpkit_qgis.profile_path import ProfilePath
    from scarpkit_qgis.raster import sample_profile_grid

    points = [(500020, 4900020), (500060, 4900020), (500060, 4900060),
              (500020, 4900060), (500020, 4900020)]
    path = ProfilePath(ProfilePath.line_geometry(points), dem.crs(), dem.crs(), 1)
    stations, _, _ = path.transects(40, 20)
    np.testing.assert_equal(stations, [0, 40, 80, 120])
    np.testing.assert_allclose(path.tangents(np.array([0, 160])), [[2**-0.5, -2**-0.5]] * 2)
    swath = path.sample(gdal.Open(dem.source()), 1, "US survey feet", 0, 100)
    np.testing.assert_equal(swath.distance, [0, 40, 80, 120, 160])
    for middle, expected in ((500080, True), (500200, False)):
        line = ProfilePath.line_geometry([(500040, 4900160), (middle, 4900160), (500160, 4900160)])
        assert ProfilePath(line, dem.crs(), dem.crs(), 1).is_straight == expected
    shallow_bend = ProfilePath.line_geometry([(500040, 4900160), (500100, 4900160.001), (500160, 4900160)])
    assert not ProfilePath(shallow_bend, dem.crs(), dem.crs(), 1).is_straight

    # A centre on the first row must survive UTM rounding and an invalid
    # neighbour. A true subpixel displacement must still require support.
    edge = gdal.GetDriverByName("MEM").Create("", 3, 3, 1, gdal.GDT_Int16)
    edge_band = edge.GetRasterBand(1)
    edge_band.Fill(-999)
    edge_band.SetNoDataValue(-999)
    edge_band.WriteArray(np.array([[7]], dtype=np.int16), 1, 0)
    for size_m in (0.1, 0.197, 12.474):
        edge.SetGeoTransform((190000, size_m, 0, 9890000, 0, -size_m))
        east = np.full((1, 3), 190000 + 1.5 * size_m)
        north = 9890000 - np.array([[.5, .5001, .4999]]) * size_m
        samples = sample_profile_grid(edge, 1, east, north, "metres")
        np.testing.assert_equal(samples, [[7., np.nan, np.nan]])

    # The diagonal spans more than six million pixels but involves few samples.
    # Check cell centres, interpolation across a tile seam, masked neighbours,
    # affine rotation, band conversion, and both outside edges on the same grid.
    size = 2600
    ds = gdal.GetDriverByName("MEM").Create("", size, size, 2, gdal.GDT_Int16)
    gt = (1000, 2, 1, 2000, 1, -2)
    ds.SetGeoTransform(gt)
    band = ds.GetRasterBand(2)
    band.Fill(20)
    band.SetScale(2)
    band.SetOffset(4)
    band.SetNoDataValue(-999)
    band.WriteArray(np.array([[40]], dtype=np.int16), 512, 512)
    band.WriteArray(np.array([[-999]], dtype=np.int16), 1024, 1024)
    p = np.array([[-1, 0.5, 512.0, 512.5, 1024.0, 2599.5, 2600.0]])
    east, north = gt[0] + 3 * p, gt[3] - p
    values = sample_profile_grid(ds, 2, east, north, "international feet")
    np.testing.assert_allclose(values, np.array([[np.nan, 44, 54, 84, np.nan, 44, np.nan]]) * 0.3048)


def verify_long_measurement(explorer, dem):
    work = Path(dem.source()).parent
    path = work / "long.tif"
    dataset = gdal.GetDriverByName("GTiff").Create(
        str(path), 2600, 2600, 1, gdal.GDT_Byte, options=["TILED=YES", "COMPRESS=DEFLATE"]
    )
    dataset.SetProjection(dem.crs().toWkt())
    dataset.SetGeoTransform((500000, 1, 0, 4903000, 0, -1))
    band = dataset.GetRasterBand(1)
    band.SetUnitType("m")
    band.WriteArray(np.full((2600, 1300), 3, dtype=np.uint8))
    band = dataset = None
    layer = QgsRasterLayer(str(path), "Diagonal DEM")
    project = QgsProject.instance()
    project.addMapLayer(layer)
    explorer.dem.setLayer(layer)
    explorer.step.setValue(10)
    explorer.width.setValue(30)
    explorer.draw_button.click()
    start, end = QgsPointXY(500025.5, 4902974.5), QgsPointXY(502574.5, 4900425.5)
    for point in (start, end):
        explorer.draw_tool.canvasClicked.emit(point, Qt.MouseButton.LeftButton)
    explorer.draw_tool.canvasClicked.emit(end, Qt.MouseButton.RightButton)
    assert explorer.measure_button.isEnabled()
    explorer.measure_button.click()
    panel = explorer.plugin.panel
    assert panel.swath is not None, panel.status.text()
    for field in ("mean", "median", "std", "min", "max", "valid_sample_counts"):
        np.testing.assert_array_equal(getattr(panel.swath, field), getattr(explorer.swath, field))
    np.testing.assert_equal(panel.swath.distance - panel.swath.distance[0], explorer.swath.distance)
    drag(panel, -1300, -300)
    drag(panel, 300, 1300)
    out = panel.export_to(work)
    report = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    np.testing.assert_allclose(report["metrics"]["vertical_separation"], 3)
    samples = np.genfromtxt(out / "profile.csv", names=True, delimiter=",")
    np.testing.assert_array_equal(samples["elevation"], explorer.swath.mean)
    windows = report["sampling"]["masked_raw_windows"]
    assert 1 < len(windows) < 30
    dataset = gdal.Open(str(path))
    for window in windows:
        raw = dataset.GetRasterBand(1).ReadAsArray(*window["col_row_width_height"])
        assert hashlib.sha256(raw.astype("<f8").tobytes()).hexdigest() == window["sha256"]
    dataset = None
    panel.close()
    assert explorer.plugin.line_band.numberOfVertices() == 0
    assert explorer.plugin.swath_band.numberOfVertices() == 0
    explorer.dem.setLayer(dem)
    explorer.width.setValue(0)
    explorer.step.setValue(1)
    project.removeMapLayer(layer.id())


def verify_explorer(iface, dem):
    from scarpkit_qgis import classFactory

    canvas = iface.mapCanvas()
    window = iface.mainWindow()
    project = QgsProject.instance()
    guides = QgsVectorLayer(f"LineString?crs={dem.crs().authid()}", "Test guides", "memory")
    bent = [(500040, 4900080), (500100, 4900080), (500100, 4900140)]
    straight = [(500040, 4900160), (500160, 4900160)]
    features = []
    for points in (bent, straight):
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in points]))
        features.append(feature)
    assert guides.dataProvider().addFeatures(features)[0]
    guides.updateExtents()
    project.addMapLayer(guides)
    canvas.setLayers([guides, dem])
    explorer_plugin = classFactory(iface)
    explorer_plugin.set_language("es", persist=False)
    explorer_plugin.initGui()
    explorer_plugin.explore_action.trigger()
    explorer = explorer_plugin.explorer
    window.resizeDocks([explorer], [310], Qt.Orientation.Vertical)
    QgsApplication.processEvents()
    assert window.dockWidgetArea(explorer) == Qt.DockWidgetArea.BottomDockWidgetArea
    explorer.dem.setLayer(dem)
    verify_profile_sampling(dem)
    assert explorer.unit.currentData() == "US survey feet"
    explorer.lines.setLayer(guides)
    explorer.pick_button.click()

    def map_click(x, y):
        point = canvas.getCoordinateTransform().transform(x, y)
        QTest.mouseClick(
            canvas.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
            QPoint(round(point.x()), round(point.y())),
        )
        QgsApplication.processEvents()

    map_click(500070, 4900080)
    assert explorer.swath is not None and np.isclose(explorer.path.length, 120)
    np.testing.assert_allclose(explorer.path.coordinates(75), [500100, 4900095], rtol=0, atol=1e-8)
    assert not explorer.measure_button.isEnabled()
    np.testing.assert_allclose(explorer.swath.mean[75], 1.5, atol=1e-6)
    explorer.graph.draw()
    x, y = explorer.ax.transData.transform((75, 1.5))
    hover = MouseEvent("motion_notify_event", explorer.graph, x, y)
    explorer.graph.callbacks.process(hover.name, hover)
    marker = explorer.marker.asGeometry().asPoint()
    np.testing.assert_allclose([marker.x(), marker.y()], [500100, 4900095], rtol=0, atol=1e-8)
    assert explorer.cursor_point.get_visible()

    canvas.xyCoordinates.emit(QgsPointXY(500100, 4900117))
    assert explorer.cursor_line.get_xdata()[0] == 97
    assert explorer.cursor_point.get_visible()
    canvas.xyCoordinates.emit(QgsPointXY(500170, 4900020))
    assert not explorer.cursor_line.get_visible()
    geographic = QgsCoordinateReferenceSystem("EPSG:4326")
    to_map = QgsCoordinateTransform(dem.crs(), geographic, project)
    canvas.setDestinationCrs(geographic)
    canvas.xyCoordinates.emit(to_map.transform(QgsPointXY(500100, 4900117)))
    assert explorer.cursor_line.get_xdata()[0] == 97 and explorer.cursor_point.get_visible()
    marker = explorer.marker.asGeometry().asPoint()
    assert marker.distance(to_map.transform(QgsPointXY(500100, 4900117))) < 1e-8
    canvas.setDestinationCrs(dem.crs())
    canvas.setExtent(dem.extent())

    map_click(500070, 4900160)
    assert explorer.lines.currentLayer() is guides and explorer.dem.currentLayer() is dem
    assert explorer.measure_button.isEnabled()
    assert not explorer.cursor_point.get_visible()
    explorer.measure_button.click()
    panel = explorer_plugin.panel
    assert panel.swath is not None and len(panel.swath.distance) == 121
    np.testing.assert_allclose(panel.swath.mean, explorer.swath.mean, atol=1e-9)
    key = panel.profile_key
    panel.restore_profile(list(panel.profiles).index(key))
    panel.resample_profile()
    assert panel.profile_key == key and panel.metadata["source"] == explorer.source.title
    panel.draw()
    explorer_plugin.map_tool.canvasClicked.emit(QgsPointXY(500040, 4900160), Qt.MouseButton.LeftButton)
    explorer.draw_button.click()
    assert not explorer_plugin.points and canvas.mapTool() is explorer.draw_tool
    explorer.draw_tool.canvasClicked.emit(QgsPointXY(500040, 4900160), Qt.MouseButton.LeftButton)
    panel.draw()
    assert not explorer.draw_points and canvas.mapTool() is explorer_plugin.map_tool
    explorer_plugin.map_tool.canvasClicked.emit(QgsPointXY(500040, 4900160), Qt.MouseButton.LeftButton)
    canvas.setDestinationCrs(geographic)
    assert not explorer_plugin.points and canvas.mapTool() is not explorer_plugin.map_tool
    canvas.setDestinationCrs(dem.crs())
    canvas.setExtent(dem.extent())
    explorer_plugin.show_explorer()

    fid = explorer.source.feature_id
    assert guides.startEditing()
    assert guides.changeGeometry(fid, QgsGeometry.fromWkt("LINESTRING(500040 4900160,500090 4900160)"))
    assert np.isclose(explorer.path.length, 50)
    assert guides.rollBack()
    assert np.isclose(explorer.path.length, 120)
    assert guides.startEditing()
    assert guides.deleteFeature(fid)
    assert explorer.swath is None and not explorer.measure_button.isEnabled()
    assert guides.rollBack()

    masked_path = Path(dem.source()).with_name("explorer_partial.tif")
    write_dem(masked_path, partial_coverage=True)
    masked = QgsRasterLayer(str(masked_path), "Partial DEM")
    project.addMapLayer(masked)
    explorer.use_feature(guides.getFeature(fid))
    explorer.dem.setLayer(masked)
    assert np.isnan(explorer.swath.mean[-1]) and np.isfinite(explorer.swath.mean[0])
    explorer.hover(SimpleNamespace(inaxes=explorer.ax, xdata=explorer.path.length))
    assert not explorer.cursor_point.get_visible() and "0/1" in explorer.cursor_info.text()
    explorer.dem.setLayer(dem)
    assert np.isfinite(explorer.swath.mean).all()
    project.removeMapLayer(masked.id())

    explorer.draw_button.click()
    for point in bent:
        explorer.draw_tool.canvasClicked.emit(QgsPointXY(*point), Qt.MouseButton.LeftButton)
    explorer.draw_tool.canvasClicked.emit(QgsPointXY(*bent[-1]), Qt.MouseButton.RightButton)
    assert len(explorer.path.points) == 3
    explorer.hover(SimpleNamespace(inaxes=explorer.ax, xdata=75))
    assert explorer.marker.numberOfVertices() and explorer.line_band.numberOfVertices()
    explorer.draw_button.click()
    explorer.draw_tool.canvasClicked.emit(QgsPointXY(*bent[0]), Qt.MouseButton.LeftButton)
    assert explorer.draft_band.numberOfVertices()
    explorer.clear_button.click()
    assert explorer.source is explorer.path is explorer.swath is None
    assert not explorer.draw_points and not explorer.generate_button.isEnabled()
    assert all(not band.numberOfVertices() for band in
               (explorer.marker, explorer.line_band, explorer.draft_band))
    assert guides.featureCount() == 2 and explorer.lines.currentLayer() is guides
    explorer.draw_button.click()
    for point in bent:
        explorer.draw_tool.canvasClicked.emit(QgsPointXY(*point), Qt.MouseButton.LeftButton)
    explorer.draw_tool.canvasClicked.emit(QgsPointXY(*bent[-1]), Qt.MouseButton.RightButton)
    explorer.width.setValue(10)
    explorer.width.editingFinished.emit()
    assert explorer.swath.requested_samples_per_position == 11
    assert explorer.swath.max[90] > explorer.swath.min[90]
    explorer.spacing.setValue(30)
    explorer.length.setValue(40)
    explorer.tasks.setCurrentIndex(1)
    explorer.generate_button.click()
    series = explorer.lines.currentLayer()
    stations = sorted(series.getFeatures(), key=lambda f: f["estacion_m"])
    assert [f["estacion_m"] for f in stations] == [0, 30, 60, 90, 120]
    assert all(f["ancho_m"] == 10 and f["separacion_m"] == 30 for f in stations)
    assert all(np.isclose(f.geometry().length(), 40) for f in stations)
    np.testing.assert_allclose([stations[0]["azimut_deg"], stations[-1]["azimut_deg"]], [180, 90])
    assert explorer.swath is not None and explorer.swath.requested_samples_per_position == 11

    canvas.setLayers([series, guides, dem])
    map_click(500070, 4900070)
    assert "estación 30 m" in explorer.status.text()
    assert series.selectedFeatureIds() == [stations[1].id()]
    explorer.tasks.setCurrentIndex(3)
    output = explorer.output
    assert output.origin.currentData() == "series"
    assert output.selected_ids() == [stations[1].id()]
    assert not output.list_buttons.isHidden()
    def verify_preview():
        with patch("scarpkit_qgis.output_panel.QDesktopServices.openUrl") as launch:
            output.show_preview()
            launch.assert_called_once()
            pdf = Path(launch.call_args[0][0].toLocalFile())
            assert pdf.read_bytes().startswith(b"%PDF")
            assert not output.thumbnail.isHidden() and not output.thumbnail.pixmap().isNull()

    assert output.layout_mode.currentData() == "plate"
    verify_preview()
    output.check_all.click()
    assert output.selected_ids() == [f.id() for f in stations]
    output.check_none.click()
    assert output.selected_ids() == [] and series.selectedFeatureIds() == []
    for i in (1, 2, 3):
        output.features.item(i).setCheckState(Qt.CheckState.Checked)
    verify_preview()
    output.layout_mode.setCurrentIndex(output.layout_mode.findData("pages"))
    verify_preview()
    output.layout_mode.setCurrentIndex(output.layout_mode.findData("plate"))
    with TemporaryDirectory() as directory:
        pdf = Path(directory) / "sections.pdf"
        output.export_to(pdf)
        assert pdf.read_bytes().startswith(b"%PDF")
    assert sorted(series.selectedFeatureIds()) == [f.id() for f in stations[1:4]]
    with TemporaryDirectory() as folder:
        import csv
        explorer.width.setValue(12)
        csv_path = Path(folder) / "series.csv"
        output.write(csv_path, "CSV")
        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
            samples = list(csv.DictReader(handle))
            assert {float(r["width_m"]) for r in samples} == {12.}
            sample_ids = {r["id"] for r in samples}
        gpkg = Path(folder) / "series.gpkg"
        output.write(gpkg, "GPKG")
        ds = ogr.Open(str(gpkg))
        assert [f.GetField("ancho_m") for f in ds.GetLayer()] == [12.] * 3
        assert {f.GetField("transect_id") for f in ds.GetLayer()} == sample_ids
        ds = None
        assert all(f["ancho_m"] == 10 for f in series.getFeatures())
        explorer.width.setValue(10)
    explorer.tasks.setCurrentIndex(1)
    assert not explorer.generate_button.isEnabled()
    explorer.update_removal_menu()
    assert explorer.remove_transect_action.isEnabled() and explorer.remove_series_action.isEnabled()
    explorer.remove_transect_action.trigger()
    assert series.featureCount() == 4 and explorer.swath is None
    map_click(500040, 4900070)
    assert explorer.swath is not None and "estación 0 m" in explorer.status.text()
    explorer.guide_button.click()
    assert explorer.lines.currentLayer() is guides and explorer.source.layer_id is None
    np.testing.assert_array_equal(explorer.path.points, bent)
    explorer.pick_button.click()
    map_click(500070, 4900080)
    explorer.orientation.setCurrentIndex(1)
    explorer.azimuth.setValue(45)
    explorer.generate_button.click()
    fixed = explorer.lines.currentLayer()
    np.testing.assert_allclose([f["azimut_deg"] for f in fixed.getFeatures()], 45)

    screenshot = os.environ.get("SCARPKIT_EXPLORER_SCREENSHOT")
    if screenshot:
        canvas.setLayers([fixed, guides, dem])
        middle = next(f for f in fixed.getFeatures() if f["estacion_m"] == 60.0)
        explorer.use_feature(middle)
        explorer.graph.draw()
        distance = explorer.swath.distance[len(explorer.swath.distance) // 2]
        elevation = explorer.swath.mean[len(explorer.swath.mean) // 2]
        x, y = explorer.ax.transData.transform((distance, elevation))
        hover = MouseEvent("motion_notify_event", explorer.graph, x, y)
        explorer.graph.callbacks.process(hover.name, hover)
        canvas.refresh()
        canvas.waitWhileRendering()
        QgsApplication.processEvents()
        assert window.grab().save(screenshot)

    explorer.guide_button.click()
    assert explorer.source.layer_id == guides.id() and explorer.generate_button.isEnabled()
    explorer.orientation.setCurrentIndex(explorer.orientation.findData("relative"))
    explorer.azimuth.setValue(30)
    explorer.generate_button.click()
    relative = explorer.lines.currentLayer()
    ordered = sorted(relative.getFeatures(), key=lambda f: f["estacion_m"])
    np.testing.assert_allclose([ordered[0]["azimut_deg"], ordered[-1]["azimut_deg"]], [120, 30])
    relative_id = relative.id()
    with patch.object(QInputDialog, "getItem", side_effect=lambda *args: (args[3][args[4]], True)):
        explorer.remove_series_action.trigger()
    assert project.mapLayer(relative_id) is None
    assert explorer.lines.currentLayer() is guides and explorer.source.layer_id == guides.id()
    assert project.mapLayer(fixed.id()) is fixed and project.mapLayer(series.id()) is series
    verify_long_measurement(explorer, dem)
    explorer.draw_button.click()
    for x in (499880, 500080):
        explorer.draw_tool.canvasClicked.emit(QgsPointXY(x, 4900100), Qt.MouseButton.LeftButton)
    explorer.draw_tool.canvasClicked.emit(QgsPointXY(500080, 4900100), Qt.MouseButton.RightButton)
    explorer.orientation.setCurrentIndex(0)
    explorer.spacing.setValue(50)
    explorer.limit_extent.setChecked(True)
    explorer.generate_button.click()
    clipped = explorer.lines.currentLayer()
    assert sorted(f["estacion_m"] for f in clipped.getFeatures()) == [150, 200]
    assert explorer.swath is not None
    project.removeMapLayer(clipped.id())
    assert explorer.swath is None
    explorer_plugin.unload()
    QgsApplication.processEvents()
    canvas.setLayers([dem])
    for layer in (fixed, series, guides):
        project.removeMapLayer(layer.id())
    print("Explorer: selection, edits, rollback, DEM switch, cursor, closed traces, tiled swaths and series verified.")


def verify_fault_pick(plugin, dem):
    canvas = plugin.canvas
    project = QgsProject.instance()
    layer = QgsVectorLayer(f"LineString?crs={dem.crs().authid()}", "Fault trace", "memory")
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(500100 4900040,500100 4900160)"))
    ok, added = layer.dataProvider().addFeatures([feature])
    assert ok
    layer.updateExtents()
    project.addMapLayer(layer)
    canvas.setLayers([layer, dem])
    canvas.setExtent(dem.extent())
    plugin.show_panel()
    plugin.show_explorer()
    panel, explorer = plugin.panel, plugin.explorer
    panel.dem.setLayer(dem)
    panel.fault.setLayer(layer)
    panel.length.setValue(120)
    panel.step.setValue(1)
    explorer.dem.setLayer(dem)
    explorer.lines.setLayer(layer)
    explorer.use_feature(added[0])
    assert layer.selectedFeatureCount() == 0
    plugin.set_language("es", persist=False)
    assert panel.dem.currentLayer() is dem and panel.elevation_unit.currentData() == "US survey feet"
    assert panel.fault.currentLayer() is layer and explorer.lines.currentLayer() is layer
    assert panel.export.text() == "Exportar medición"
    assert plugin.explore_action.text() == "Explorar perfiles"
    panel.use_fault()
    assert canvas.mapTool() is plugin.fault_tool and "Haz clic en la traza" in panel.status.text()
    QgsApplication.processEvents()
    point = canvas.getCoordinateTransform().transform(500100, 4900100)
    QTest.mouseClick(canvas.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(round(point.x()), round(point.y())))
    QgsApplication.processEvents()
    assert panel.swath is not None and canvas.mapTool() is not plugin.fault_tool
    assert panel.metadata["placement"] == "normal to fault at station"
    assert panel.metadata["fault_feature_id"] == added[0].id()
    assert panel.metadata["station_chainage_m"] == 60
    assert layer.selectedFeatureCount() == 0 and panel.ax.get_ylabel() == "Elevación (m)"
    drag(panel, -50, -20)
    drag(panel, 20, 50)
    assert panel.metrics is not None, panel.status.text()
    samples = panel.swath
    windows = dict(panel.windows)
    explorer_samples = explorer.swath
    with patch.object(QInputDialog, "getItem", return_value=("English", True)):
        plugin.language_action.trigger()
    assert plugin.explore_action.text() == "Explore profiles" and panel.export.text() == "Export measurement"
    assert panel.swath is samples and panel.windows == windows and panel.export.isEnabled()
    assert panel.elevation_unit.currentData() == "US survey feet" and explorer.swath is explorer_samples
    assert panel.ax.get_ylabel() == explorer.ax.get_ylabel() == "Elevation (m)"
    layer.selectByIds([added[0].id()])
    panel.use_fault()
    assert panel.metadata["fault_feature_id"] == added[0].id() and canvas.mapTool() is not plugin.fault_tool
    explorer.close()
    canvas.setLayers([dem])
    project.removeMapLayer(layer.id())
    print("Fault pick and language switch preserve the DEM, swaths and fitting windows.")


def verify_comparison_display():
    """Exercise the installed comparison formatter without changing any profile."""
    from scarpkit_qgis.language import translate
    from scarpkit_qgis.review import _comparison_column, compare_interpretations

    for language, point in (("es", ","), ("en", ".")):
        def text(message, **values):
            return translate(language, message, **values)

        labels, digits, tied = _comparison_column([1.99939841588548, 1.9991082092394663], text)
        assert labels == ["1" + point + "9994", "1" + point + "9991"]
        assert digits == 5 and not tied
        assert _comparison_column([1.2, 1.20000000001], text)[1:] == (8, True)
        assert _comparison_column([0.0, -0.0, None, np.nan, np.inf, -np.inf], text) == (
            ["0", "0", "—", "—", "—", "—"], 4, False
        )

        active = SimpleNamespace(vertical_separation=0.0, uncertainty=None, scarp_center=-2.5)
        candidate = SimpleNamespace(vertical_separation=None, uncertainty=0.0, scarp_center=np.nan)
        alternative = SimpleNamespace(name="B", metrics=candidate)

        def show():
            compare_interpretations(None, active, [alternative], text=text)

        def inspect(dialog):
            table = dialog.findChild(QTableWidget)
            assert table.item(0, 1).text() == table.item(1, 2).text() == "0"
            assert table.item(1, 1).toolTip() == text("Value unavailable")
            assert table.item(0, 2).text() == table.item(1, 1).text() == "—"
            assert table.item(0, 3).toolTip() == "-2" + point + "5"

        use_dialog(SimpleNamespace(click=show), inspect)


        from scarpkit_qgis.export import interpretation_comparison
        from scarpkit_qgis.engine import sk
        from qgis.PyQt.QtWidgets import QLabel

        x = np.arange(21.)
        z = 10 - np.clip((x - 8) / 4, 0, 1)
        params = dict(upper_range=(0, 5), lower_range=(15, 20), scarp_center=10)
        original, active = sk.measurement_record_and_metrics(x, z, unit="m", source="test", **params)
        params.update(upper_range=(15, 20), lower_range=(0, 5))
        alternative = SimpleNamespace(
            name="B", parameters=params, notes="", evidence={}, metrics=sk.measure_scarp(x, z, **params),
        )
        swath = SimpleNamespace(distance=x, mean=z, coverage_summary=lambda *args: {})
        info = interpretation_comparison(original, swath, [alternative])
        assert info["span"] == 0 and info["order_conflict"] and info["signed_span"] == 2

        def check_order(dialog):
            assert any(("filas 2" if language == "es" else "rows 2") in label.text()
                       for label in dialog.findChildren(QLabel))

        use_dialog(SimpleNamespace(click=show), check_order)


def verify_exported_transects(work):
    """Preserve CSV IDs across provider renumbering, edits and horizontal units."""
    from scarpkit_qgis.output_panel import OutputPanel

    for epsg, unit in ((32618, 1.0), (3089, 1200 / 3937)):
        uri = (f"LineString?crs=EPSG:{epsg}&field=estacion_m:double&field=azimut_deg:double"
               "&field=longitud_m:double&field=ancho_m:double&field=separacion_m:double")
        series = QgsVectorLayer(uri, "Transectos de prueba", "memory")
        original = []
        for i in range(5):
            f = QgsFeature(series.fields())
            f.setGeometry(QgsGeometry.fromWkt(f"LineString (0 {i}, 100 {i})"))
            f.setAttributes([10.0*i, 90.0, 100.0, 5.0, 10.0])
            original.append(f)
        ok, added = series.dataProvider().addFeatures(original)
        assert ok
        ids = [added[i].id() for i in (1, 3, 4)]
        assert series.startEditing()
        assert series.changeGeometry(ids[0], QgsGeometry.fromWkt("LineString (0 1, 0 21)"))
        assert series.changeGeometry(ids[1], QgsGeometry.fromWkt("LineString (0 3, 3 3, 3 7)"))
        panel = SimpleNamespace(layer=series, e=SimpleNamespace(width=SimpleNamespace(value=lambda: 6.0)))
        target = work / f"edited_{epsg}.gpkg"
        OutputPanel.write_geometry(panel, target, ids)
        ds = ogr.Open(str(target))
        rows = {r["transect_id"]: (r["longitud_m"], r["azimut_deg"], r["ancho_m"], r["estacion_m"])
                for r in ds.GetLayer()}
        assert len(rows) == 3
        for fid, length, bearing, station in zip(ids, [20, 7, 100], [0, None, 90], [10, 30, 40]):
            size, direction, width, chainage = rows[f"T{fid:02d}"]
            assert np.isclose(size, length * unit, rtol=1e-10)
            assert (direction, width, chainage) == (bearing, 6.0, station)
        ds = None
        assert series.getFeature(ids[0])["longitud_m"] == 100.0
        assert series.rollBack()
    print("GeoPackage identifiers, geometry edits, bent lines and US feet verified.")


def run(work):
    root = Path(__file__).resolve().parents[1]
    with ZipFile(root / "dist/scarpkit_qgis.zip") as archive:
        archive.extractall(work)
    sys.path.insert(0, str(work))
    verify_comparison_display()
    verify_exported_transects(work)

    from scarpkit_qgis import classFactory

    path = work / "synthetic.tif"
    write_dem(path)
    dem = QgsRasterLayer(str(path), "Synthetic profile")
    assert dem.isValid()
    project = QgsProject.instance()
    project.addMapLayer(dem)
    project.setCrs(dem.crs())
    main_window = QMainWindow()
    canvas = QgsMapCanvas()
    main_window.setCentralWidget(canvas)
    canvas.setDestinationCrs(dem.crs())
    canvas.setLayers([dem])
    canvas.setExtent(dem.extent())
    iface = SimpleNamespace(
        mainWindow=lambda: main_window,
        mapCanvas=lambda: canvas,
        addDockWidget=main_window.addDockWidget,
        removeDockWidget=main_window.removeDockWidget,
        addPluginToMenu=lambda name, action: None,
        removePluginMenu=lambda name, action: None,
    )
    plugin = classFactory(iface)
    plugin.set_language("en", persist=False)
    plugin.initGui()
    main_window.resize(1450, 910)
    main_window.show()
    verify_explorer(iface, dem)
    verify_fault_pick(plugin, dem)
    plugin.unload()
    QgsApplication.processEvents()
    plugin = classFactory(iface)
    plugin.set_language("en", persist=False)
    plugin.initGui()
    plugin.show_panel()
    panel = plugin.panel
    main_window.resizeDocks([plugin.explorer], [430], Qt.Orientation.Vertical)
    panel.dem.setLayer(dem)
    assert panel.elevation_unit.currentText() == "US survey feet", panel.status.text()
    panel.width.setValue(12)
    panel.draw()
    assert canvas.mapTool() is plugin.map_tool
    plugin.map_tool.canvasClicked.emit(QgsPointXY(500040, 4900100), Qt.MouseButton.LeftButton)
    plugin.map_tool.canvasClicked.emit(QgsPointXY(500160, 4900100), Qt.MouseButton.LeftButton)
    assert panel.swath is not None, panel.status.text()
    drag(panel, -50, -20)
    drag(panel, 20, 50)
    assert panel.export.isEnabled(), panel.status.text()
    assert np.isclose(panel.metrics.vertical_separation, 3, atol=1e-5)
    panel.window_shift.setValue(2.5)
    panel.elevation_sigma.setValue(0.1)
    assert not panel.export.isEnabled()
    panel.correlation_length.setValue(5)
    assert panel.export.isEnabled(), panel.status.text()
    assert panel.metrics.spatial_uncertainty.standard_error > 0
    panel.center_sigma.setValue(0.5)
    assert not panel.export.isEnabled()
    panel.center = 0.0
    panel.refresh()
    assert panel.export.isEnabled(), panel.status.text()
    panel.surface_tolerance.setValue(0.2)
    assert panel.metrics.surface_review.upper.status == "within_tolerance"
    saved_windows = panel.windows.copy()
    step = float(np.median(np.diff(panel.swath.distance)))
    first = panel.swath.distance[np.searchsorted(panel.swath.distance, -45)]
    panel.windows["upper"] = (first - step / 4, first + 4.25 * step)
    panel.refresh()
    assert panel.metrics.surface_review.upper.status == "insufficient_samples"
    assert "Too few samples" in panel.results.text() and panel.warning_count > 0
    assert "No review warnings" not in panel.results.text()
    panel.windows = saved_windows
    panel.refresh()
    assert "Too few samples" not in panel.results.text()
    out = panel.export_to(work)
    assert {f.name for f in out.iterdir()} == {
        "profile.csv",
        "profile.pdf",
        "measurement.json",
        "transect.gpkg",
    }
    report = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    plugin_metadata = ConfigParser()
    plugin_metadata.read(work / "scarpkit_qgis/metadata.txt", encoding="utf-8")
    assert report["software"]["scarpkit"] == plugin_metadata["general"]["version"]
    from scarpkit_qgis.scarpkit import measure_scarp

    replay = measure_scarp(**report["profile"], **report["parameters"])
    assert replay.vertical_separation == report["metrics"]["vertical_separation"]
    assert report["parameters"]["window_shift"] == 2.5
    assert replay.stability.step == 2.5
    assert replay.spatial_uncertainty.standard_error == report["metrics"]["spatial_uncertainty"]["standard_error"]
    assert report["parameters"]["elevation_sigma"] == 0.1
    assert report["parameters"]["correlation_length"] == 5
    assert report["parameters"]["center_sigma"] == 0.5
    assert report["parameters"]["surface_tolerance"] == 0.2
    assert replay.surface_review.upper.projection_span == report["metrics"]["surface_review"]["upper"]["projection_span"]
    panel.surface_tolerance.setValue(0)
    assert replay.center_uncertainty.standard_error == report["metrics"]["center_uncertainty"]["standard_error"]
    panel.center_sigma.setValue(0)
    panel.elevation_sigma.setValue(0)
    panel.correlation_length.setValue(0)
    panel.window_shift.setValue(0)
    assert report["coverage"]["valid_samples_per_position"] == [13] * 121
    assert len(report["sampling"]["masked_raw_window_sha256"]) == 64
    assert len(report["sampling"]["raster_window_col_row_width_height"]) == 4
    saved = ogr.Open(str(out / "transect.gpkg"))
    vector = saved.GetLayer()
    assert vector.GetFeatureCount() == 1
    assert vector.GetSpatialRef().GetAuthorityCode(None) == "32612"
    first = vector.GetNextFeature()
    assert np.isclose(first.GetField("vs_m"), 3)
    assert np.isclose(first.GetField("spatial_sd_m"), replay.spatial_uncertainty.standard_error)
    assert np.isclose(first.GetField("combined_sd_m"), replay.center_uncertainty.standard_error)
    assert np.isclose(first.GetField("upper_half_span_m"), replay.surface_review.upper.projection_span)
    assert first.GetField("lower_surface_review") == "within_tolerance"
    assert first.GetGeometryRef().GetPoints() == [
        (500040, 4900100),
        (500160, 4900100),
    ]
    assert (out / "profile.pdf").read_bytes().startswith(b"%PDF")
    first = vector = saved = None

    fault = QgsVectorLayer("LineString?crs=EPSG:32612", "Fault", "memory")
    feature = QgsFeature()
    feature.setGeometry(
        QgsGeometry.fromPolylineXY(
            [QgsPointXY(500100, 4900020), QgsPointXY(500100, 4900180)]
        )
    )
    assert fault.dataProvider().addFeatures([feature])[0]
    fault.selectAll()
    project.addMapLayer(fault)
    panel.fault.setLayer(fault)
    panel.length.setValue(120)
    panel.use_fault()
    assert panel.swath is not None, panel.status.text()
    assert panel.metadata["station_fraction"] == 0.5
    assert np.isclose(panel.swath.mean[10], 3)
    # Editing the sampling settings invalidates exports until a new sample is computed.
    panel.width.setValue(20)
    assert panel.swath is None and not panel.export.isEnabled()
    panel.resample_profile()
    assert panel.swath.width == 20, panel.status.text()

    partial_path = work / "partial.tif"
    write_dem(partial_path, partial_coverage=True)
    partial = QgsRasterLayer(str(partial_path), "Partial DEM", "gdal")
    project.addMapLayer(partial)
    panel.dem.setLayer(partial)
    panel.width.setValue(12)
    panel.use_fault()
    drag(panel, -50, -20)
    drag(panel, 20, 50)
    assert panel.export.isEnabled(), panel.status.text()
    assert "Review lower window, scarp face" in panel.coverage.text()
    panel.graph.draw()
    px, py = panel.ax.transData.transform((30, 1.5))
    hover = MouseEvent("motion_notify_event", panel.graph, px, py)
    panel.graph.callbacks.process(hover.name, hover)
    assert "6/13 valid DEM samples" in panel.cursor_coverage.text()
    out = panel.export_to(work)
    report = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    summary = report["coverage"]["regions"]
    assert summary["upper_window"]["incomplete_positions"] == 0
    assert summary["lower_window"]["minimum_valid_samples"] == 6
    table = np.genfromtxt(out / "profile.csv", delimiter=",", names=True)
    assert np.array_equal(
        table["valid_samples"], report["coverage"]["valid_samples_per_position"]
    )
    assert np.all(table["requested_samples"] == 13)
    saved = ogr.Open(str(out / "transect.gpkg"))
    vector = saved.GetLayer()
    first = vector.GetNextFeature()
    assert first.GetField("coverage_review") == "lower_window, scarp_face"
    first = vector = saved = None

    dataset = root / "dist/pyosp/teton_pyosp"
    teton_path = work / "teton_dem_sample.tif"
    copyfile(dataset / teton_path.name, teton_path)
    teton = QgsRasterLayer(str(teton_path), "Teton DEM", "gdal")
    baseline = QgsVectorLayer(str(dataset / "baseline.shp"), "Teton baseline", "ogr")
    assert teton.isValid() and baseline.isValid()
    teton.setRenderer(QgsHillshadeRenderer(teton.dataProvider(), 1, 315, 45))
    project.addMapLayers([teton, baseline])
    canvas.setLayers([baseline, teton])
    canvas.setExtent(teton.extent())
    panel.dem.setLayer(teton)
    panel.fault.setLayer(baseline)
    baseline.selectAll()
    panel.elevation_unit.setCurrentText("metres")
    panel.width.setValue(400)
    panel.length.setValue(4000)
    panel.step.setValue(10)
    panel.use_fault()
    assert panel.swath is not None, panel.status.text()
    expected = np.loadtxt(root / "docs/benchmark_teton.csv", delimiter=",", skiprows=1)
    assert panel.swath.mean.size == expected.shape[0]
    assert np.allclose(panel.swath.mean, expected[:, 2], atol=1e-6, rtol=0)
    panel.windows = {"upper": (-1050, -700), "lower": (500, 1800)}
    panel.refresh()
    assert np.isclose(panel.metrics.vertical_separation, 149.80, atol=0.01, rtol=0)
    canvas.refresh()
    QgsApplication.processEvents()
    canvas.waitWhileRendering()
    QgsApplication.processEvents()
    screenshot = os.environ.get("SCARPKIT_QGIS_SCREENSHOT")
    if screenshot:
        assert main_window.grab().save(screenshot)
    verify_interface(plugin, panel)
    print("Synthetic transect 3.00 m, Teton 149.80 m, all four exports verified.")

    demo_zip = os.environ.get("SCARPKIT_LOST_RIVER_DEMO")
    if demo_zip:
        verify_lost_river_demo(
            Path(demo_zip), work, project, panel, canvas, main_window
        )

    import runpy
    runpy.run_path(str(root / "qgis_plugin/test_session_guards.py"))["verify_session_guards"](panel, work)
    verify_sessions(plugin, panel, iface, work)
    canvas.setLayers([])
    main_window.close()
    project.clear()
    QgsApplication.processEvents()


def verify_interface(plugin, panel):
    """Mode keys, undo/redo, the result box, the step line and Spanish numbers."""
    from scarpkit_qgis.language import translate
    from scarpkit_qgis.panel import number

    assert translate("es", "{value:.2f} {unit}", value=1234.5, unit="m") == "1234,50 m"
    assert translate("es", "{source} · {length:,.1f} m · {dem}",
                     source="Línea", length=1400, dem="DEM x") == "Línea · 1.400,0 m · DEM x"
    assert translate("en", "{value:.2f} {unit}", value=1234.5, unit="m") == "1234.50 m"
    assert number(1.5).text() == "1.5" and number(1200).text() == "1200"
    assert not panel.expand_review.isChecked()
    assert panel.slope_scale.value() == 0 and not panel.fit_scarp_face.isChecked()
    assert not panel.slope_scale.isVisibleTo(panel)
    panel.expand_review.click()
    assert panel.slope_scale.isVisibleTo(panel) and panel.fit_scarp_face.isVisibleTo(panel)
    panel.expand_review.click()
    original = dict(panel.windows), panel.center
    value = panel.metrics.vertical_separation
    assert "149.80" in panel.results.text() and "Review before exporting" in panel.results.text()
    assert panel.warning_count >= 1 and "5 Review" in panel.steps.text()
    assert "Profile and sampling · Teton DEM · 400 m" in panel.setup_box.title()
    assert panel.ax.get_xlabel() == "Distance from transect midpoint (m)"
    graph = panel.graph
    for key, mode in ((Qt.Key.Key_B, "lower"), (Qt.Key.Key_C, "center"), (Qt.Key.Key_A, "upper")):
        QTest.keyClick(graph, key)
        assert panel.selection.currentData() == mode
    QTest.keyClick(panel.notes, Qt.Key.Key_B)
    assert panel.selection.currentData() == "upper" and panel.notes.text().endswith("b")
    panel.notes.backspace()
    assert not panel.undo_button.isEnabled()
    panel.select_window(-1100, -700)
    QgsApplication.processEvents()
    assert panel.windows["upper"] == (-1100, -700) and panel.undo_button.isEnabled()
    changed = panel.metrics.vertical_separation
    assert not np.isclose(changed, value)
    QTest.keyClick(graph, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert panel.windows == original[0] and panel.center == original[1]
    assert np.isclose(panel.metrics.vertical_separation, value) and panel.redo_button.isEnabled()
    panel.redo()
    assert panel.windows["upper"] == (-1100, -700)
    assert np.isclose(panel.metrics.vertical_separation, changed)
    panel.undo()
    assert np.isclose(panel.metrics.vertical_separation, value)
    assert panel.center is None
    panel.window_fields["upper"][0].setValue(-1100)
    panel.apply_distances()
    assert panel.center is None and np.isclose(panel.metrics.vertical_separation, changed)
    panel.undo()
    manual = panel.metrics.scarp_center + 1.123456
    panel.center_field.setValue(manual)
    panel.apply_distances()
    assert panel.center == round(manual, 3)
    panel.undo()
    panel.center = manual
    panel.refresh()
    panel.window_fields["upper"][0].setValue(-1100)
    panel.apply_distances()
    assert panel.center == manual
    panel.undo()
    panel.use_auto_center()
    assert panel.windows == original[0] and panel.center is None
    plugin.set_language("es", persist=False)
    assert "Vs = 149,80 ± " in panel.results.text() and "Revisar" in panel.steps.text()
    assert panel.ax.get_xlabel() == "Distancia desde el centro del transecto (m)"
    plugin.set_language("en", persist=False)
    print("Interface verified: mode keys, undo/redo, result box, steps and Spanish numbers.")


def verify_sessions(plugin, panel, iface, work):
    from unittest.mock import patch

    from scarpkit_qgis import classFactory

    path = work / "restart.scarpkit.json"
    value = panel.metrics.vertical_separation
    previous_notes = panel.notes.text()
    panel.notes.setText("Independent surface review · réplica")
    panel.surface_tolerance.setValue(0.125)
    use_dialog(panel.keep_button, lambda dialog: dialog.setTextValue("Surface review"))
    panel.surface_tolerance.setValue(0)
    panel.notes.setText(previous_notes)
    saved = panel.export_to(work)
    before = json.loads((saved / "measurement.json").read_text(encoding="utf-8"))
    # Export a single portable result via the same format selector as the desktop.
    output = plugin.explorer.output
    output.origin.setCurrentIndex(output.origin.findData("measure"))
    output.output.setCurrentIndex(output.output.findData("data"))
    output.format.setCurrentText("JSON")
    standalone = work / "shared" / "field-measurement.json"
    standalone.parent.mkdir()
    assert output.run(standalone)
    assert panel.exported
    plugin.set_language("es", persist=False)
    assert panel.exported and "✓ 6" in panel.steps.text()
    assert "Revisa los ajustes proyectados" in panel.status.text()
    plugin.set_language("en", persist=False)
    assert panel.exported and "✓ 6 Export" in panel.steps.text()
    panel.notes.setText("Edited after export")
    assert not panel.exported
    panel.notes.setText(previous_notes)
    assert output.run(work / "preview-only.pdf", preview=True)
    assert not panel.exported and "preview-only" not in output.status.text()
    damaged = json.loads(standalone.read_text(encoding="utf-8"))
    i = next(i for i, v in enumerate(damaged["profile"]["elevation"]) if v is not None)
    damaged["profile"]["elevation"][i] = damaged["swath_statistics"]["max"][i] + 1
    bad = work / "outside-envelope.json"
    bad.write_text(json.dumps(damaged), encoding="utf-8")
    try:
        panel.open_session_from(bad)
    except ValueError as exc:
        assert "Invalid swath statistics" in str(exc)
    else:
        raise AssertionError("Accepted a swath mean outside the saved limits")
    assert panel.metrics.vertical_separation == value
    assert list(standalone.parent.iterdir()) == [standalone]
    # Include a half-finished interpretation alongside the completed one.
    width = panel.width.value()
    panel.width.setValue(width + 2 * panel.step.value())
    panel.resample_profile()
    panel.notes.setText("Alternative kept before revising lower window")
    use_dialog(panel.keep_button, lambda dialog: dialog.setTextValue("Wider transect"))
    wider_value = panel.metrics.vertical_separation
    panel.windows.pop("lower")
    panel.notes.setText("Draft after field review")
    panel.refresh()
    assert panel.metrics is None
    with patch("scarpkit_qgis.panel.QFileDialog.getSaveFileName", return_value=(str(path), "")):
        panel.save_session_button.click()
    assert path.exists(), panel.status.text()
    original = json.loads(path.read_text(encoding="utf-8"))
    previous_states = len(panel.profiles)
    panel.open_session_from(path)
    assert panel.resample.isEnabled() and panel.dem.currentLayer() is not None
    assert panel.notes.text() == "Draft after field review"
    # An explicit resample must not silently replace the samples under saved picks.
    altered_path = work / "altered.scarpkit.json"
    altered = json.loads(path.read_text(encoding="utf-8"))
    samples = altered["profiles"][altered["active"]]["samples"]["mean"]
    pos = next(i for i, z in enumerate(samples) if z is not None)
    samples[pos] += 0.01
    altered_path.write_text(json.dumps(altered), encoding="utf-8")
    panel.open_session_from(altered_path)
    panel.resample_profile()
    assert "differs from the saved samples" in panel.status.text()
    assert panel.swath.mean[pos] == samples[pos]
    plugin.unload()
    # Use a new plugin instance, with no source layers in the project.
    QgsProject.instance().removeAllMapLayers()
    reopened = classFactory(iface)
    reopened.set_language("en", persist=False)
    reopened.initGui()
    reopened.show_panel()
    view = reopened.panel
    with patch("scarpkit_qgis.panel.QFileDialog.getOpenFileName", return_value=(str(path), "")):
        view.open_session_button.click()
    assert len(view.profiles) == previous_states, view.status.text()
    assert view.metrics is None and list(view.windows) == ["upper"]
    assert view.notes.text() == "Draft after field review"
    assert not view.resample.isEnabled()
    assert [a.name for a in view.review.alternatives] == ["Wider transect"]
    assert view.compare_button.isEnabled()

    def check_draft_comparison(dialog):
        table = dialog.findChild(QTableWidget)
        assert table.rowCount() == 1 and table.item(0, 0).text() == "Wider transect"
        assert table.item(0, 1).text() == f"{wider_value:.4g}"

    use_dialog(view.compare_button, check_draft_comparison)
    # Every visited profile must survive a second save, even without its layers.
    for i in range(previous_states):
        view.profile_list.activated[int].emit(i)
    view.profile_list.activated[int].emit(original["active"])
    second = work / "second.scarpkit.json"
    view.save_session_to(second)
    repeated = json.loads(second.read_text(encoding="utf-8"))
    assert repeated["active"] == original["active"]
    for i, (first, again) in enumerate(zip(original["profiles"], repeated["profiles"])):
        assert first.keys() == again.keys()
        for field in first:
            assert again[field] == first[field], (i, field)
    view.open_session_from(second)
    index = next(i for i, st in enumerate(view.profiles.values())
                 if st["sampling"]["dem_file"] == before["sampling"]["dem_file"]
                 and st["sampling"]["width_m"] == width
                 and st["review"].notes == before["notes"])
    view.profile_list.activated[int].emit(index)
    assert view.metrics.vertical_separation == value
    out = view.export_to(work)
    after = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    for field in ("profile", "coverage", "parameters", "metrics", "sampling", "notes",
                  "evidence", "interpretations"):
        assert after.get(field) == before.get(field), field
    # A bad alternative in an inactive profile must leave the entire session editable.
    malformed = json.loads(second.read_text(encoding="utf-8"))
    inactive = next(i for i in range(previous_states) if i not in (index, malformed["active"]))
    malformed["profiles"][inactive]["alternatives"] = {}
    altered_path.write_text(json.dumps(malformed), encoding="utf-8")
    with patch("scarpkit_qgis.panel.QFileDialog.getOpenFileName", return_value=(str(altered_path), "")):
        view.open_session_button.click()
    assert "list of saved alternatives" in view.status.text()
    assert len(view.profiles) == previous_states and view.metrics.vertical_separation == value
    # Import an earlier measurement using the separate CSV and continue editing.
    view.open_session_from(saved / "measurement.json")
    assert view.metrics.vertical_separation == value
    from scarpkit_qgis.session import ARRAYS
    original_swath = view.swath
    view.open_session_from(standalone)
    assert view.metrics.vertical_separation == value
    assert view.measurement_parameters()["scarp_center"] == before["parameters"]["scarp_center"]
    for name in ARRAYS:
        np.testing.assert_equal(getattr(view.swath, name), getattr(original_swath, name))
    assert [a.name for a in view.review.alternatives] == [
        a["name"] for a in before["interpretations"]["alternatives"]
    ]
    assert "Window shifts" in view.results.text()
    view.notes.setText("Reopened and edited")
    view.save_session_to(path)
    view.open_session_from(path)
    assert view.notes.text() == "Reopened and edited"
    before["coverage"]["requested_samples_per_position"] += 1
    altered_report = saved / "wrong-coverage.json"
    altered_report.write_text(json.dumps(before), encoding="utf-8")
    with patch("scarpkit_qgis.panel.QFileDialog.getOpenFileName", return_value=(str(altered_report), "")):
        view.open_session_button.click()
    assert "measurement coverage differ" in view.status.text()
    (saved / "profile.csv").write_text("mismatched file", encoding="utf-8")
    try:
        view.open_session_from(saved / "measurement.json")
    except ValueError as exc:
        assert "checksum" in str(exc)
    else:
        raise AssertionError("Mismatched profile accepted")
    assert view.notes.text() == "Reopened and edited" and view.metrics.vertical_separation == value
    bad = json.loads(path.read_text(encoding="utf-8"))
    bad["profiles"][0]["samples"]["distance"] = [1, 0]
    path.write_text(json.dumps(bad), encoding="utf-8")
    with patch("scarpkit_qgis.panel.QFileDialog.getOpenFileName", return_value=(str(path), "")):
        view.open_session_button.click()
    assert "Could not open session" in view.status.text()
    assert view.metrics.vertical_separation == value and view.notes.text() == "Reopened and edited"
    reopened.unload()
    print(f"Restored {previous_states} profiles offline, including draft and editable measurement.")


def verify_lost_river_demo(archive_path, work, project, panel, canvas, main_window):
    demo = work / "lost_river"
    with ZipFile(archive_path) as archive:
        archive.extractall(demo)
    case = json.loads((demo / "case.json").read_text(encoding="utf-8"))
    params = case["parameters"]
    dem = QgsRasterLayer(str(demo / "lost_river_dem.tif"), "Lost River DEM", "gdal")
    vectors = str(demo / "lost_river_lines.gpkg")
    guide = QgsVectorLayer(vectors + "|layername=station_guide", "Station guide", "ogr")
    assert dem.isValid() and guide.isValid()
    dem.setRenderer(QgsHillshadeRenderer(dem.dataProvider(), 1, 315, 45))
    project.addMapLayers([dem, guide])
    canvas.setLayers([guide, dem])
    canvas.setExtent(dem.extent())
    panel.dem.setLayer(dem)
    panel.fault.setLayer(guide)
    guide.selectAll()
    panel.elevation_unit.setCurrentText(params["elevation_unit"])
    panel.width.setValue(params["width_m"])
    panel.length.setValue(params["length_m"])
    panel.step.setValue(params["step_m"])
    panel.station.setValue(100 * params["station_fraction"])
    panel.use_fault()
    assert panel.swath is not None, panel.status.text()
    expected_profile = np.genfromtxt(demo / "profile.csv", delimiter=",", names=True)
    assert np.allclose(
        panel.swath.mean, expected_profile["elevation"], atol=1e-7, rtol=0
    )
    assert np.array_equal(
        panel.swath.valid_sample_counts, expected_profile["valid_samples"]
    )
    panel.windows = {"upper": params["upper_range_m"], "lower": params["lower_range_m"]}
    panel.center = params["fixed_center_m"]
    panel.method.setCurrentIndex(panel.method.findData("ols"))
    assert panel.metrics is not None, panel.status.text()
    assert np.isclose(
        panel.metrics.vertical_separation,
        case["expected"]["ols_vs_m"],
        atol=1e-7,
        rtol=0,
    )
    verify_interpretations(panel, work)
    out = panel.export_to(work)
    exported = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    assert exported["coverage"]["requested_samples_per_position"] == 11
    assert exported["coverage"]["regions"]["profile"]["incomplete_positions"] == 0
    canvas.refresh()
    QgsApplication.processEvents()
    canvas.waitWhileRendering()
    QgsApplication.processEvents()
    screenshot = os.environ.get("SCARPKIT_LOST_RIVER_SCREENSHOT")
    if screenshot:
        assert main_window.grab().save(screenshot)
    print(
        f"Lost River DEM demo passed: {panel.metrics.vertical_separation:.5f} m and 11/11 samples."
    )


def verify_interpretations(panel, work):
    from scarpkit_qgis.scarpkit import measure_scarp

    def document(dialog):
        dialog.findChild(QLineEdit, "surface_marker").setText("Archived profile surfaces")
        dialog.findChild(QLineEdit, "dem_source").setText("Lost River SfM archive")
        dialog.findChild(QLineEdit, "center_evidence").setText("Center sensitivity trial")

    main_center = panel.center
    main_value = panel.metrics.vertical_separation
    panel.notes.setText("Notes for the original profile")
    use_dialog(panel.evidence_button, document)
    _, right = sorted(panel.windows.values())
    panel.center = (main_center + right[0]) / 2
    panel.refresh()
    assert panel.metrics is not None, panel.status.text()
    alternative_value = panel.metrics.vertical_separation
    assert not np.isclose(alternative_value, main_value, atol=1e-3)
    use_dialog(panel.keep_button, lambda dialog: dialog.setTextValue("Shifted center"))
    panel.center = main_center
    panel.refresh()

    def document_main(dialog):
        dialog.findChild(QLineEdit, "center_evidence").setText("Archived fault crossing")

    use_dialog(panel.evidence_button, document_main)
    panel.resample_profile()
    assert panel.compare_button.isEnabled()

    def see_comparison(dialog):
        table = dialog.findChild(QTableWidget)
        assert table.rowCount() == 2
        assert table.item(1, 0).text() == "Shifted center"
        assert float(table.item(1, 1).text()) == float(f"{alternative_value:.4g}")
        screenshot = os.environ.get("SCARPKIT_REVIEW_SCREENSHOT")
        if screenshot:
            assert dialog.grab().save(screenshot)

    use_dialog(panel.compare_button, see_comparison)
    out = panel.export_to(work)
    report = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    assert np.allclose(report["sampling"]["pixel_size_m"], [0.135391446, 0.135379])
    assert report["sampling"]["requested_step_m"] == 0.2
    assert report["evidence"]["center_evidence"] == "Archived fault crossing"
    comparison = report["interpretations"]
    assert np.isclose(comparison["span"], abs(main_value - alternative_value), atol=1e-12)
    alternative = comparison["alternatives"][0]
    assert alternative["evidence"]["center_evidence"] == "Center sensitivity trial"
    replay = measure_scarp(**report["profile"], **alternative["parameters"])
    assert replay.vertical_separation == alternative["metrics"]["vertical_separation"]

    # A pending plot redraw must already invalidate the old measurement.
    panel.selection.setCurrentIndex(panel.selection.findData("upper"))
    original_upper = panel.windows["upper"]
    panel.select_window(*panel.windows["lower"])
    assert not panel.export.isEnabled() and not panel.keep_button.isEnabled()
    try:
        panel.export_to(work)
    except ValueError:
        pass
    else:
        raise AssertionError("A changed selection exported a stale measurement")
    QgsApplication.processEvents()
    assert panel.metrics is None
    panel.select_window(*original_upper)
    QgsApplication.processEvents()
    assert panel.metrics is not None

    # A different swath cannot inherit alternatives saved on this set of elevations.
    width = panel.width.value()
    panel.width.setValue(width + panel.step.value())
    panel.resample_profile()
    assert not panel.compare_button.isEnabled() and not panel.review.evidence
    assert panel.notes.text() == ""
    panel.notes.setText("Notes for the wider swath")
    panel.windows.pop("upper")
    panel.center = None
    panel.selection.setCurrentIndex(panel.selection.findData("center"))
    panel.surface_tolerance.setValue(0.123)
    assert panel.metrics is None
    panel.width.setValue(width)
    panel.resample_profile()
    assert panel.windows["upper"] == original_upper and panel.center == main_center
    assert panel.surface_tolerance.value() == 0 and panel.selection.currentData() == "upper"
    assert panel.metrics.vertical_separation == main_value
    assert panel.compare_button.isEnabled()
    assert panel.notes.text() == "Notes for the original profile"

    # Distinct surveys may have identical filenames and sampled cells.
    original_dem = panel.dem.currentLayer()
    geometry = panel.geometry
    duplicate = work / "another_survey" / Path(original_dem.source()).name
    duplicate.parent.mkdir()
    copyfile(original_dem.source(), duplicate)
    other_dem = QgsRasterLayer(str(duplicate), "Another survey", "gdal")
    QgsProject.instance().addMapLayer(other_dem)
    panel.dem.setLayer(other_dem)
    panel.elevation_unit.setCurrentText("metres")
    panel.step.setValue(0.2)
    panel.load_profile(*geometry)
    assert not panel.review.alternatives and not panel.review.evidence
    assert panel.notes.text() == ""
    panel.dem.setLayer(original_dem)
    panel.elevation_unit.setCurrentText("metres")
    panel.step.setValue(0.2)
    panel.load_profile(*geometry)
    assert panel.windows["upper"] == original_upper and panel.center == main_center
    assert panel.metrics.vertical_separation == main_value
    assert panel.compare_button.isEnabled()
    assert panel.notes.text() == "Notes for the original profile"
    print(f"Lost River alternative {alternative_value:.5f} m; evidence and replay verified.")


if __name__ == "__main__":
    app = QgsApplication([], True)
    app.initQgis()
    font = Path(get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
    if QFontDatabase.addApplicationFont(str(font)) != -1:
        app.setFont(QFont("DejaVu Sans", 9))
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        run(Path(temp))
    print("QGIS workflow passed")
