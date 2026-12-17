"""Choose profiles, series and publication outputs in the QGIS workspace."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from osgeo import osr
from qgis.core import (
    QgsFeature,
    QgsField,
    QgsFields,
    QgsMemoryProviderUtils,
    QgsCoordinateReferenceSystem,
    QgsGeometry,
    QgsProject,
    QgsVectorFileWriter,
)
from qgis.PyQt.QtCore import QSignalBlocker, Qt, QUrl, QVariant
from qgis.PyQt.QtGui import QDesktopServices, QPixmap
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .figures import PrintSettings, Section, scarp_figure, write_figures
from .language import Labels
from .panel import number
from .profile_path import ProfilePath
from .raster import raster_info
from .session import encode_arrays, SWATH_STATISTICS


class OutputPanel(QWidget):
    def __init__(self, explorer):
        super().__init__()
        self.e = explorer
        self.text = explorer.text
        self.labels = Labels(self.text)
        self.layer = None
        self.preview_dir = None
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        layout.addLayout(grid)
        self.field_labels = {}

        def combo(name, options, row, col):
            box = QComboBox()
            self.field_labels[box] = self.labels.label(name)
            grid.addWidget(self.field_labels[box], row, col)
            grid.addWidget(box, row, col + 1)
            for title, key in options:
                self.labels.item(box, title, key)
            return box

        self.origin = combo(
            "Origen",
            [
                ("Perfil", "profile"),
                ("Perfil de franja (swath)", "swath"),
                ("Serie de transectos", "series"),
                ("Medir escarpe", "measure"),
            ],
            0,
            0,
        )
        self.output = combo("Salida", [("Gráfica", "chart"), ("Datos", "data")], 0, 2)
        self.format = combo("Formato", [], 0, 4)
        self.scope = combo(
            "Incluir",
            [
                ("Activo", "active"),
                ("Seleccionados", "selected"),
                ("Toda la serie", "all"),
            ],
            1,
            0,
        )
        self.layout_mode = combo(
            "Disposición",
            [
                ("Lámina con mapa · 177 mm", "plate"),
                ("Una figura por transecto", "pages"),
                ("Transectos superpuestos", "overlay"),
            ],
            1,
            2,
        )
        self.common = QCheckBox()
        self.labels.bind(self.common.setText, "Mismos ejes")
        self.common.setChecked(True)
        grid.addWidget(self.common, 1, 4, 1, 2)
        self.features = QListWidget()
        self.features.setMaximumHeight(115)
        pick_row = QHBoxLayout()
        self.check_all = self.labels.button("Todos")
        self.labels.bind(self.check_all.setToolTip, "Marca todos los transectos de la lista.")
        self.check_all.clicked.connect(lambda: self.check_every(True))
        self.check_none = self.labels.button("Ninguno")
        self.labels.bind(self.check_none.setToolTip, "Desmarca todos los transectos de la lista.")
        self.check_none.clicked.connect(lambda: self.check_every(False))
        pick_row.addWidget(self.check_all)
        pick_row.addWidget(self.check_none)
        pick_row.addStretch()
        self.list_buttons = QWidget()
        self.list_buttons.setLayout(pick_row)
        pick_row.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list_buttons)
        layout.addWidget(self.features)
        self.marker = QCheckBox()
        self.labels.bind(self.marker.setText, "Incluir posición del cursor")
        self.position = number(0, maximum=1e9)
        self.scale = combo(
            "Escala",
            [("Ajustar al tamaño", "fit"), ("Escala de impresión", "fixed")],
            2,
            0,
        )
        self.ratio = number(5000, minimum=1, maximum=1e9, decimals=0)
        self.ev = number(3, minimum=0.01, maximum=1000, decimals=2)
        self.width = number(150, minimum=40, maximum=600, decimals=1)
        self.height = number(67, minimum=25, maximum=450, decimals=1)
        self.dpi = number(300, minimum=72, maximum=600, decimals=0)
        self.swath_source = combo(
            "Franja de",
            [("Línea del mapa", "line"), ("Transecto activo", "active")],
            4,
            0,
        )
        self.swath_source.currentIndexChanged.connect(self.swath_source_changed)
        for name, box, row, col in (
            ("Horizontal 1:", self.ratio, 2, 2),
            ("Exageración vertical", self.ev, 2, 4),
            ("Ancho útil (mm)", self.width, 3, 0),
            ("Alto útil (mm)", self.height, 3, 2),
            ("Resolución (ppp)", self.dpi, 3, 4),
        ):
            self.field_labels[box] = self.labels.label(name)
            grid.addWidget(self.field_labels[box], row, col)
            grid.addWidget(box, row, col + 1)
        marker_row = QHBoxLayout()
        marker_row.addWidget(self.marker)
        self.field_labels[self.position] = self.labels.label("Distancia (m)")
        marker_row.addWidget(self.field_labels[self.position])
        marker_row.addWidget(self.position)
        marker_row.addStretch()
        layout.addLayout(marker_row)
        buttons = QHBoxLayout()
        self.preview = self.labels.button("Vista previa")
        self.preview.clicked.connect(self.show_preview)
        buttons.addWidget(self.preview)
        self.save = self.labels.button("Exportar")
        buttons.addWidget(self.save)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.thumbnail = QLabel()
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.labels.bind(self.thumbnail.setToolTip, "Vista previa de la salida actual")
        self.thumbnail.hide()
        layout.addWidget(self.thumbnail)
        layout.addStretch()
        self.save.clicked.connect(self.save_dialog)
        for box in (self.origin, self.output):
            box.currentIndexChanged.connect(self.formats)
        for box in (self.format, self.scope, self.layout_mode, self.scale):
            box.currentIndexChanged.connect(self.refresh)
        self.marker.toggled.connect(self.refresh)
        # Never advertise a previous figure after changing its layout or scale.
        for field in (self.position, self.ratio, self.ev, self.width, self.height, self.dpi):
            field.valueChanged.connect(self.thumbnail.hide)
        self.common.toggled.connect(self.thumbnail.hide)
        self.swath_source.currentIndexChanged.connect(self.thumbnail.hide)
        self.features.itemChanged.connect(self.check_features)
        self.formats()

    def formats(self):
        old = self.format.currentText()
        source = self.origin.currentData()
        options = (
            ["PDF", "SVG", "PNG"]
            if self.output.currentData() == "chart"
            else ["CSV", "TXT", "XLSX"]
        )
        if self.output.currentData() == "data":
            if source == "measure":
                options.append("JSON")
            if source == "series":
                options.append("GPKG")
        with QSignalBlocker(self.format):
            self.format.clear()
            self.format.addItems(options)
            if old in options:
                self.format.setCurrentText(old)
        self.refresh()

    def watch(self, layer):
        if self.layer is layer:
            return
        if self.layer is not None:
            self.layer.selectionChanged.disconnect(self.sync_selection)
            self.layer.willBeDeleted.disconnect(self.drop_layer)
            self.layer.featureDeleted.disconnect(self.populate)
        self.layer = layer
        if layer is not None:
            layer.selectionChanged.connect(self.sync_selection)
            layer.willBeDeleted.connect(self.drop_layer)
            layer.featureDeleted.connect(self.populate)

    def drop_layer(self):
        self.watch(None)
        self.populate()

    def enter(self, previous):
        e = self.e
        layer = e.lines.currentLayer()
        if not e.is_temporary_series(layer):
            layer = (
                QgsProject.instance().mapLayer(e.series_layer_id)
                if e.series_layer_id
                else None
            )
        self.watch(layer)
        self.populate()
        key = (
            "measure"
            if previous == 2
            else (
                "series"
                if previous == 1
                else "swath" if e.swath is not None and e.swath.width else "profile"
            )
        )
        self.origin.setCurrentIndex(self.origin.findData(key))
        self.swath_source.setCurrentIndex(
            1 if e.active_transect_layer() is not None else 0
        )
        if layer is not None:
            self.scope.setCurrentIndex(
                self.scope.findData(
                    "selected" if layer.selectedFeatureCount() else "active"
                )
            )
        if e.path is not None:
            self.position.setMaximum(e.path.length)
            self.position.setValue(
                e.last_station if e.last_station is not None else e.path.length / 2
            )
        self.status.clear()
        self.refresh()
        if key == "measure" and e.plugin.panel.metrics is not None:
            self.show_thumbnail(self.preview_path(".png"))

    def populate(self, *_):
        with QSignalBlocker(self.features):
            self.features.clear()
            if self.layer is not None:
                features = sorted(
                    self.layer.getFeatures(),
                    key=lambda f: (float(f["estacion_m"]), f.id()),
                )
                for feature in features:
                    label = f"T{feature.id():02d} · {float(feature['estacion_m']):g} m"
                    item = QListWidgetItem(label, self.features)
                    item.setData(Qt.ItemDataRole.UserRole, feature.id())
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        self.sync_selection()

    def swath_source_changed(self):
        if self.e.path is None:
            return
        layer = self.e.active_transect_layer()
        if layer is not None and self.swath_source.currentData() == "line":
            self.position.setMaximum(
                float(
                    layer.customProperty("scarpkit/guide_length_m", self.e.path.length)
                )
            )
        else:
            self.position.setMaximum(self.e.path.length)

    def sync_selection(self, *_):
        selected = (
            set(self.layer.selectedFeatureIds()) if self.layer is not None else set()
        )
        with QSignalBlocker(self.features):
            for i in range(self.features.count()):
                item = self.features.item(i)
                item.setCheckState(
                    Qt.CheckState.Checked
                    if item.data(Qt.ItemDataRole.UserRole) in selected
                    else Qt.CheckState.Unchecked
                )
        self.refresh()

    def check_features(self, *_):
        if self.layer is None:
            return
        ids = [
            self.features.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.features.count())
            if self.features.item(i).checkState() == Qt.CheckState.Checked
        ]
        self.scope.setCurrentIndex(self.scope.findData("selected"))
        self.layer.selectByIds(ids)

    def check_every(self, checked):
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        with QSignalBlocker(self.features):
            for i in range(self.features.count()):
                self.features.item(i).setCheckState(state)
        self.check_features()

    def selected_ids(self):
        if self.layer is None:
            return []
        scope = self.scope.currentData()
        if scope == "active":
            source = self.e.source
            return (
                [source.feature_id]
                if source and source.layer_id == self.layer.id()
                else []
            )
        return [
            self.features.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.features.count())
            if scope == "all"
            or self.features.item(i).checkState() == Qt.CheckState.Checked
        ]

    def refresh(self, *_):
        source = self.origin.currentData()
        chart = self.output.currentData() == "chart"
        series = source == "series"
        fmt = self.format.currentText()
        plate = chart and series and self.layout_mode.currentData() == "plate"
        if plate and fmt != "PDF":
            self.layout_mode.setCurrentIndex(self.layout_mode.findData("pages"))
            return
        self.layout_mode.model().item(0).setEnabled(fmt == "PDF")
        self.features.setVisible(series)
        self.list_buttons.setVisible(series)
        self.thumbnail.hide()
        self.scope.setEnabled(series)
        self.layout_mode.setEnabled(chart and series)
        self.common.setEnabled(
            chart and series and self.layout_mode.currentData() == "pages"
        )
        adjustable = chart and (
            source != "measure" or self.scale.currentData() == "fixed"
        )
        self.scale.setEnabled(chart)
        self.ev.setEnabled(adjustable)
        self.ratio.setEnabled(adjustable and self.scale.currentData() == "fixed")
        self.width.setEnabled(adjustable and not plate)
        self.height.setEnabled(self.width.isEnabled())
        self.dpi.setEnabled(chart and fmt == "PNG")
        swath = source == "swath" and chart
        for field, visible in (
            (self.scope, series),
            (self.layout_mode, chart and series),
            (
                self.common,
                chart and series and self.layout_mode.currentData() == "pages",
            ),
            (self.scale, chart),
            (self.ratio, chart and self.scale.currentData() == "fixed"),
            (self.ev, adjustable),
            (self.width, adjustable and not plate),
            (self.height, adjustable and not plate),
            (self.dpi, chart and fmt == "PNG"),
            (
                self.swath_source,
                source == "swath" and self.e.active_transect_layer() is not None,
            ),
            (self.marker, swath),
            (self.position, swath and self.marker.isChecked()),
        ):
            field.setVisible(visible)
            if field in self.field_labels:
                self.field_labels[field].setVisible(visible)
        self.swath_source.setEnabled(
            source == "swath" and self.e.active_transect_layer() is not None
        )
        self.marker.setEnabled(swath)
        self.position.setEnabled(swath and self.marker.isChecked())
        self.preview.setEnabled(chart)
        self.save.setText(
            self.text("Exportar {n} de {total}").format(
                n=len(self.selected_ids()), total=self.features.count()
            )
            if series
            else self.text("Exportar")
        )
        ready = (
            bool(self.selected_ids())
            if series
            else (
                self.e.plugin.panel.metrics is not None
                if source == "measure"
                else self.e.swath is not None
                and (source != "swath" or self.e.swath.width > 0)
            )
        )
        self.save.setEnabled(ready)
        self.preview.setEnabled(chart and ready)
        hint = self.text("Selecciona los datos en la pestaña de origen.")
        tip = ""
        if source == "measure" and not chart and fmt != "JSON":
            tip = self.text("Summary table. Choose JSON for a complete, editable measurement.")
        self.save.setToolTip(tip if ready else hint)
        if not ready:
            self.status.setText(hint)
        elif self.status.text() == hint:
            self.status.clear()

    def retranslate(self):
        self.labels.refresh()
        self.refresh()

    def extension(self):
        fmt = self.format.currentText().lower()
        if (
            self.origin.currentData() == "series"
            and len(self.selected_ids()) > 1
            and self.layout_mode.currentData() == "pages"
            and fmt in ("svg", "png")
        ):
            return "zip"
        return fmt

    def save_dialog(self):
        ext = self.extension()
        filename, _ = QFileDialog.getSaveFileName(
            self,
            self.text("Exportar"),
            f"scarpkit-{self.origin.currentData()}.{ext}",
            f"{ext.upper()} (*.{ext})",
        )
        if filename:
            self.run(
                Path(filename)
                if filename.lower().endswith("." + ext)
                else Path(filename + "." + ext)
            )

    def preview_path(self, suffix):
        if self.preview_dir is None:
            self.preview_dir = TemporaryDirectory(prefix="scarpkit-preview-")
        from uuid import uuid4

        return Path(self.preview_dir.name) / (uuid4().hex + suffix)

    def show_preview(self):
        path = self.preview_path(".pdf")
        if self.run(path, preview=True):
            self.show_thumbnail(self.preview_path(".png"))
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def show_thumbnail(self, path):
        """Draw a small PNG of the same output inside the panel."""
        self.thumbnail.hide()
        if self.output.currentData() != "chart":
            return
        dpi = self.dpi.value()
        try:
            with QSignalBlocker(self.dpi):
                self.dpi.setValue(72)
            self.write(path, "PNG")
        except (OSError, ValueError, RuntimeError, ImportError):
            return
        finally:
            with QSignalBlocker(self.dpi):
                self.dpi.setValue(dpi)
        image = QPixmap(str(path))
        if image.isNull():
            return
        self.thumbnail.setPixmap(image.scaledToHeight(
            min(image.height(), 220), Qt.TransformationMode.SmoothTransformation
        ))
        self.thumbnail.show()

    def run(self, path, preview=False):
        try:
            self.export_to(path, preview=preview)
        except (OSError, ValueError, RuntimeError, ImportError) as exc:
            self.status.setText(self.text("Could not export. {detail}", detail=exc))
            return False
        if preview:
            self.status.setText(self.text("Preview ready"))
        else:
            self.status.setText(self.text("Saved to {path}", path=path))
            if self.origin.currentData() == "measure":
                panel = self.e.plugin.panel
                panel.exported = True
                panel.update_steps()
        return True

    def export_to(self, destination, *, preview=False):
        target = Path(destination)
        fmt = "PDF" if preview else self.format.currentText()
        with TemporaryDirectory(dir=target.parent, prefix=".scarpkit-") as work:
            path = Path(work) / target.name
            self.write(path, fmt)
            path.replace(target)

    def write(self, path, fmt):
        e = self.e
        src = self.origin.currentData()
        panel = e.plugin.panel
        if src == "measure":
            if panel.metrics is None or panel.review is None:
                raise ValueError(
                    self.text(
                        "Choose valid fitting windows and a center before exporting."
                    )
                )
            if fmt in ("PDF", "PNG", "SVG"):
                title = Path(panel.metadata["dem_file"]).stem
                if panel.metadata.get("fault_layer"):
                    title = panel.metadata["fault_layer"]
                fixed = (
                    self.print_settings()
                    if self.scale.currentData() == "fixed"
                    else None
                )
                scarp_figure(path, panel, title, int(self.dpi.value()), fixed)
            else:
                if fmt == "JSON":
                    record = panel.measurement_record()
                    record["swath_statistics"] = encode_arrays(panel.swath, SWATH_STATISTICS)
                    path.write_text(
                        json.dumps(
                            record, ensure_ascii=False, allow_nan=False, indent=2
                        ),
                        encoding="utf-8",
                    )
                else:
                    m = panel.metrics
                    write_table(
                        path,
                        fmt,
                        (
                            "vs_m",
                            "fit_se_m",
                            "height_m",
                            "max_slope_deg",
                            "center_m",
                            "azimuth_deg",
                            "width_m",
                            "window_vs_min_m", "window_vs_max_m", "window_valid_of_9", "window_shift_m",
                            "window_signed_min_m", "window_signed_max_m", "window_flags",
                            *(("slope_scale_requested_m", "slope_scale_actual_m", "scaled_slope_deg", "slope_scale_status") if m.scaled_slope else ()),
                            *(("face_slope_deg", "face_height_m", "face_fit_status") if m.face_fit else ()),
                        ),
                        [
                            (
                                m.vertical_separation,
                                m.uncertainty,
                                m.scarp_height,
                                m.max_slope_deg,
                                m.scarp_center,
                                panel.swath.azimuth_deg,
                                panel.swath.width,
                                m.stability.minimum, m.stability.maximum,
                                m.stability.valid_combinations, m.stability.step,
                                m.stability.signed_minimum, m.stability.signed_maximum,
                                ", ".join(m.stability.reasons),
                                *((m.scaled_slope.requested_span,
                                   m.scaled_slope.segment[1][0] - m.scaled_slope.segment[0][0] if m.scaled_slope.segment else None,
                                   m.scaled_slope.angle_deg, m.scaled_slope.status) if m.scaled_slope else ()),
                                *((m.face_fit.angle_deg, m.face_fit.height, m.face_fit.status) if m.face_fit else ()),
                            )
                        ],
                    )
            return
        sections = []
        dataset = None
        guide = None
        if src == "series":
            ids = self.selected_ids()
            if not self.layer or not ids:
                raise ValueError(self.text("Selecciona al menos un transecto."))
            if fmt == "GPKG":
                self.write_geometry(path, ids)
                return
            dataset, scale, crs = raster_info(e.dem.currentLayer(), e.band.value())
            if not e.unit.currentData():
                raise ValueError(self.text("Confirma la unidad de elevación del DEM."))
            for fid in ids:
                f = self.layer.getFeature(fid)
                if not f.isValid():
                    raise ValueError(self.text("Selecciona al menos un transecto."))
                line = ProfilePath(f.geometry(), self.layer.crs(), crs, scale)
                s = line.sample(
                    dataset,
                    e.band.value(),
                    e.unit.currentData(),
                    e.width.value(),
                    e.step.value(),
                )
                sections.append(Section(f"T{fid:02d}", line, s, float(f["estacion_m"])))
            if self.layout_mode.currentData() == "plate" and fmt in ("PDF", "PNG"):
                guide = self.guide_path(self.layer, crs, scale)
        else:
            if e.swath is None or (src == "swath" and not e.swath.width):
                raise ValueError(
                    self.text("Selecciona los datos en la pestaña de origen.")
                )
            dataset, scale, crs = raster_info(e.dem.currentLayer(), e.band.value())
            line, swath, title = e.path, e.swath, e.source.title
            layer = e.active_transect_layer()
            if (
                src == "swath"
                and self.swath_source.currentData() == "line"
                and layer is not None
            ):
                line = self.guide_path(layer, crs, scale)
                title = layer.customProperty("scarpkit/guide_title")
                swath = line.sample(
                    dataset,
                    e.band.value(),
                    e.unit.currentData(),
                    e.width.value(),
                    e.step.value(),
                )
            elif src == "profile" and swath.width:
                swath = line.sample(
                    dataset, e.band.value(), e.unit.currentData(), 0, e.step.value()
                )
            sections = [Section(title, line, swath)]
        if fmt in ("CSV", "TXT", "XLSX"):

            def samples():
                for item in sections:
                    s = item.swath
                    for row in zip(
                        s.distance, s.mean, s.min, s.max, s.std, s.valid_sample_counts
                    ):
                        yield (
                            item.title,
                            item.station,
                            *row,
                            s.requested_samples_per_position,
                            s.width,
                        )

            write_table(
                path,
                fmt,
                (
                    "id",
                    "station_m",
                    "distance_m",
                    "mean_m",
                    "min_m",
                    "max_m",
                    "sd_m",
                    "valid",
                    "requested",
                    "width_m",
                ),
                samples(),
            )
            return
        mode = self.layout_mode.currentData() if src == "series" else "pages"
        if path.suffix.lower() == ".zip":
            mode = "pages." + fmt.lower()
        transform = dataset.GetGeoTransform()
        cell = np.hypot(transform[1], transform[4]) * scale
        dem = (
            f"{e.dem.currentLayer().name()} · "
            + self.text("Celda {s:.2f} m").format(s=cell)
            + " · "
            + crs.authid()
        )
        write_figures(
            path,
            sections,
            mode,
            self.print_settings(),
            self.text,
            dem=dem,
            step=e.step.value(),
            cursor=(
                self.position.value()
                if src == "swath" and self.marker.isChecked()
                else None
            ),
            guide=guide,
            dataset=dataset,
            band=e.band.value(),
            title=(
                self.layer.customProperty("scarpkit/guide_title", "") if guide else ""
            ),
        )

    def print_settings(self):
        return PrintSettings(
            self.width.value(),
            self.height.value(),
            self.ratio.value() if self.scale.currentData() == "fixed" else None,
            self.ev.value(),
            self.common.isChecked(),
            int(self.dpi.value()),
        )

    def guide_path(self, layer, crs, scale):
        wkt = layer.customProperty("scarpkit/guide_wkt", "")
        if not wkt:
            raise ValueError(
                self.text("Regenera la serie para incluir su traza en la lámina.")
            )
        guide_crs = QgsCoordinateReferenceSystem()
        guide_crs.createFromWkt(layer.customProperty("scarpkit/guide_crs"))
        return ProfilePath(QgsGeometry.fromWkt(wkt), guide_crs, crs, scale)

    def write_geometry(self, path, ids):
        # QGIS can renumber or reorder records on materialization. Use the same
        # source identifier as the table and figure, never a destination FID.
        source = self.layer
        crs = source.crs()
        ref = osr.SpatialReference()
        if ref.ImportFromWkt(crs.toWkt()) != 0 or not ref.IsProjected():
            raise ValueError(self.text("Transect export requires a projected CRS."))
        scale = ref.GetLinearUnits()
        if not np.isfinite(scale) or scale <= 0:
            raise ValueError(self.text("The DEM has no usable horizontal unit."))
        fields = QgsFields()
        computed = ("azimut_deg", "longitud_m", "ancho_m")
        if source.fields().lookupField("transect_id") != -1:
            raise ValueError(self.text("Rename the existing transect_id field before exporting."))
        # Source display precision (often 5 decimals) must not round recomputed
        # metric lengths on a feet-based grid. Use unrestricted real fields.
        for field in source.fields():
            fields.append(QgsField(field.name(), QVariant.Double) if field.name() in computed else field)
        for name in computed:
            if fields.indexFromName(name) == -1:
                fields.append(QgsField(name, QVariant.Double))
        fields.append(QgsField("transect_id", QVariant.String))
        layer = QgsMemoryProviderUtils.createMemoryLayer("transects", fields, source.wkbType(), crs)
        features = []
        for fid in ids:
            original = source.getFeature(fid)
            if not original.isValid():
                raise ValueError(self.text("The transect selection has changed. Select the lines again."))
            path_line = ProfilePath(original.geometry(), crs, crs, scale)
            record = QgsFeature(fields)
            record.setGeometry(original.geometry())
            for i, value in enumerate(original.attributes()):
                record.setAttribute(i, value)
            record["transect_id"] = f"T{fid:02d}"
            record["ancho_m"] = self.e.width.value()
            record["longitud_m"] = float(path_line.length)
            # Station and spacing belong to the original sampling design.
            # A bent line has no single grid bearing.
            delta = path_line.points[-1] - path_line.points[0]
            record["azimut_deg"] = (
                float(np.degrees(np.arctan2(*delta)) % 360) if path_line.is_straight else None
            )
            features.append(record)
        ok, written = layer.dataProvider().addFeatures(features)
        if not ok or len(written) != len(ids):
            raise ValueError(self.text("Could not copy all selected transects."))
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = "transects"
        result = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer, str(path), QgsProject.instance().transformContext(), options
        )
        if result[0] != QgsVectorFileWriter.NoError:
            raise ValueError(str(result[1]))


def write_table(path, fmt, header, rows):
    def clean(row):
        return tuple(
            (
                None
                if isinstance(v, (float, np.floating)) and not np.isfinite(v)
                else v.item() if isinstance(v, np.generic) else v
            )
            for v in row
        )

    if fmt == "XLSX":
        from openpyxl import Workbook

        book = Workbook(write_only=True)
        sheet = book.create_sheet("Scarpkit")
        sheet.append(header)
        for row in rows:
            sheet.append(clean(row))
        book.save(path)
    else:
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t" if fmt == "TXT" else ",")
            writer.writerow(header)
            writer.writerows(clean(row) for row in rows)
