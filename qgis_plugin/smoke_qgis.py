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
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QFont, QFontDatabase
from qgis.PyQt.QtWidgets import QApplication, QLineEdit, QMainWindow, QTableWidget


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
    print("Synthetic transect 3.00 m, Teton 149.80 m, all four exports verified.")

    demo_zip = os.environ.get("SCARPKIT_LOST_RIVER_DEMO")
    if demo_zip:
        verify_lost_river_demo(
            Path(demo_zip), work, project, panel, canvas, main_window
        )

    verify_sessions(plugin, panel, iface, work)
    canvas.setLayers([])
    main_window.close()
    project.clear()
    QgsApplication.processEvents()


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
