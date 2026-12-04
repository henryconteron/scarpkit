"""Exercise the packaged plugin in the QGIS desktop runtime."""

import json
import os
import sys
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from matplotlib import get_data_path
from matplotlib.backend_bases import MouseEvent
from osgeo import gdal, ogr, osr
from qgis.core import (
    QgsApplication,
    QgsFeature,
    QgsGeometry,
    QgsHillshadeRenderer,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
)
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtWidgets import QMainWindow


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


def run(work):
    root = Path(__file__).resolve().parents[1]
    with ZipFile(root / "dist/scarpkit_qgis.zip") as archive:
        archive.extractall(work)
    sys.path.insert(0, str(work))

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
    plugin.initGui()
    main_window.resize(1450, 910)
    main_window.show()
    plugin.show_panel()
    panel = plugin.panel
    main_window.resizeDocks([panel], [620], Qt.Horizontal)
    panel.dem.setLayer(dem)
    assert panel.elevation_unit.currentText() == "US survey feet", panel.status.text()
    panel.width.setValue(12)
    panel.draw()
    assert canvas.mapTool() is plugin.map_tool
    plugin.map_tool.canvasClicked.emit(QgsPointXY(500040, 4900100), Qt.LeftButton)
    plugin.map_tool.canvasClicked.emit(QgsPointXY(500160, 4900100), Qt.LeftButton)
    assert panel.swath is not None, panel.status.text()
    drag(panel, -50, -20)
    drag(panel, 20, 50)
    assert panel.export.isEnabled(), panel.status.text()
    assert np.isclose(panel.metrics.vertical_separation, 3, atol=1e-5)
    panel.window_shift.setValue(2.5)
    out = panel.export_to(work)
    assert {f.name for f in out.iterdir()} == {
        "profile.csv",
        "profile.pdf",
        "measurement.json",
        "transect.gpkg",
    }
    report = json.loads((out / "measurement.json").read_text(encoding="utf-8"))
    from scarpkit_qgis.scarpkit import measure_scarp

    replay = measure_scarp(**report["profile"], **report["parameters"])
    assert replay.vertical_separation == report["metrics"]["vertical_separation"]
    assert report["parameters"]["window_shift"] == 2.5
    assert replay.stability.step == 2.5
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
    print("Synthetic transect 3.00 m, Teton 149.80 m, all four exports verified.")

    demo_zip = os.environ.get("SCARPKIT_LOST_RIVER_DEMO")
    if demo_zip:
        verify_lost_river_demo(
            Path(demo_zip), work, project, panel, canvas, main_window
        )

    plugin.unload()
    canvas.setLayers([])
    main_window.close()
    project.clear()
    QgsApplication.processEvents()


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


if __name__ == "__main__":
    app = QgsApplication([], True)
    app.initQgis()
    font = Path(get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
    if QFontDatabase.addApplicationFont(str(font)) != -1:
        app.setFont(QFont("DejaVu Sans", 9))
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        run(Path(temp))
    print("QGIS workflow passed")
