"""Translatable interface text, separate from identifiers in saved measurements."""

import numbers
import string

from qgis.PyQt.QtWidgets import QLabel, QPushButton, QDoubleSpinBox

ES = {
    "Near-zero residuals after screening. Check elevation resolution.": "Residuos casi nulos tras el filtrado. Revisa la resolución vertical.",
    "Near-zero residuals after exclusions on the {side} surface.": "Residuos casi nulos tras excluir puntos en la superficie {side}.",
    "Check elevation resolution and compare with ordinary least squares.": "Comprueba la resolución vertical y compara con mínimos cuadrados ordinarios.",
    "Recalculate the measurement before exporting.": "Vuelve a calcular la medición antes de exportar.",
    "Check rows {rows}. The upper fit falls below the lower fit at the center. Vs is a magnitude.": "Revisa las filas {rows}. En el centro, el ajuste superior queda por debajo del inferior. Vs es una magnitud.",
    "Recalculated results differ from the archive ({fields}). Review the measurements before exporting. The original file is unchanged.": "Los resultados recalculados difieren del archivo ({fields}). Revisa las mediciones antes de exportar. El archivo original sigue intacto.",
    "Opened data from scarpkit {version}. Sensitivity may change when recalculated with this version.": "Datos de scarpkit {version}. La sensibilidad puede cambiar al recalcular con esta versión.",
    "The sampled profile and the transect geometry disagree.": "La geometría del transecto y el perfil muestreado no coinciden.",
    "The saved settings cannot be restored without changing their values.": "Los ajustes guardados no se pueden restaurar sin cambiar sus valores.",
    "The selected band overrides the DEM NoData settings. Save a raster with the intended NoData mask and reload it.": "La banda seleccionada modifica los valores sin datos del DEM. Guarda un ráster con la máscara deseada y vuelve a cargarlo.",
    "Transect export requires a projected CRS.": "Para exportar transectos se necesita un SRC proyectado.",
    "The DEM has no usable horizontal unit.": "El DEM carece de una unidad horizontal válida.",
    "Rename the existing transect_id field before exporting.": "Cambia el nombre del campo transect_id existente antes de exportar.",
    "The transect selection has changed. Select the lines again.": "La selección de transectos cambió. Vuelve a elegir las líneas.",
    "Could not copy all selected transects.": "No se pudieron copiar todos los transectos seleccionados.",
    "Language…": "Idioma…",
    "Measure scarp": "Medir escarpe",
    "Scarp morphometry": "Morfometría de escarpes",
    "scarpkit · Scarp morphometry": "scarpkit · Morfometría de escarpes",
    "Open session…": "Abrir sesión…",
    "Save session…": "Guardar sesión…",
    "Select a DEM": "Selecciona un DEM",
    "Select a DEM first.": "Selecciona primero un DEM.",
    "Confirm unit": "Confirma la unidad",
    "metres": "Metros",
    "international feet": "Pies internacionales",
    "US survey feet": "Pies topográficos de EE. UU.",
    "Band": "Banda",
    "Elevation unit": "Unidad vertical",
    "Width (m)": "Ancho (m)",
    "Step (m)": "Paso (m)",
    "Draw transect": "Dibujar transecto",
    "Resample transect": "Volver a muestrear",
    "Optional fault layer": "Selecciona una capa de fallas",
    "Fault layer": "Capa de fallas",
    "Station (%)": "Estación (%)",
    "Length (m)": "Longitud (m)",
    "Use or pick fault line": "Usar o elegir línea de falla",
    "Uses a single selected line. Otherwise, click a line on the map.": (
        "Usa la línea seleccionada si hay solo una. Si no, haz clic en una línea del mapa."
    ),
    "Draw a transect or choose a fault line. Then mark the upper and lower surfaces in the graph.": (
        "Dibuja un transecto o elige una línea de falla. Luego marca las superficies alta y baja en la gráfica."
    ),
    "Auto center": "Centro automático",
    "Robust fit": "Ajuste robusto",
    "Least squares": "Mínimos cuadrados",
    "Window shift (m)": "Desplazamiento de ventana (m)",
    "One sample": "Una muestra",
    "Distance to move each fitting window in the sensitivity check.": (
        "Distancia que se desplaza cada ventana de ajuste en la prueba de sensibilidad."
    ),
    "Surface review tolerance (m)": "Tolerancia por superficie (m)",
    "Flag a surface when the two half-window fits and full-window fit disagree at the chosen center by more than this distance.": (
        "Señala la superficie si los ajustes de sus mitades y de la ventana completa difieren en el centro más que esta distancia."
    ),
    "Off": "Desactivado",
    "Profile error SD (m)": "DE del error del perfil (m)",
    "Correlation length (m)": "Longitud de correlación (m)",
    "Set both spatial error parameters from the study's profile error model. Record their source in the notes.": (
        "Introduce los dos parámetros del modelo de error espacial y registra su fuente en las notas."
    ),
    "Center SD (m)": "DE del centro (m)",
    "Fixed": "Fijo",
    "Independent normal center SD. Select a center explicitly, supply the spatial error parameters and record the position uncertainty source.": (
        "DE del centro bajo un modelo normal independiente. Marca el centro, indica los parámetros del error espacial y registra la fuente de su incertidumbre."
    ),
    "Additional notes": "Notas adicionales",
    "Evidence…": "Evidencia…",
    "Keep as alternative…": "Guardar como alternativa…",
    "Compare…": "Comparar…",
    "Compare ({count})…": "Comparar ({count})…",
    "Export measurement": "Exportar medición",
    "Select a projected DEM and confirm its elevation unit.": "Selecciona un DEM proyectado y confirma su unidad vertical.",
    "Sampling changed. Resample the transect or draw a new one.": "Cambió el muestreo. Vuelve a muestrear el transecto o dibuja otro.",
    "Confirm the elevation unit before sampling.": "Confirma la unidad vertical antes de muestrear.",
    "Choose a fault layer first.": "Selecciona primero una capa de fallas.",
    "Click a fault line on the map to generate its perpendicular profile.": "Haz clic en la traza de falla para generar un perfil perpendicular.",
    "Choose a valid fault line.": "Elige una línea de falla válida.",
    "Click the first and second endpoints on the map. Right-click to cancel.": "Marca los dos extremos en el mapa. Haz clic derecho para cancelar.",
    "Click the second endpoint on the map.": "Marca el segundo extremo en el mapa.",
    "Map CRS changed. Draw the transect again.": "Cambió el SRC del mapa. Vuelve a elegir o dibujar el transecto.",
    "Transect drawing cancelled.": "Dibujo del transecto cancelado.",
    "Coordinate transformation failed. {detail}": "Falló la transformación de coordenadas. {detail}",
    "The selected fault trace is empty.": "La traza de falla está vacía.",
    "Select a fault trace with one connected path.": "Elige una traza de falla continua.",
    "The fault layer needs a valid coordinate system.": "La capa de fallas requiere un SRC válido.",
    "The fault trace could not be projected into the DEM CRS.": "No se pudo reproyectar la traza al SRC del DEM.",
    "The selected fault trace has zero length.": "La traza elegida tiene longitud cero.",
    "Could not determine the local fault orientation.": "No se pudo determinar la orientación local de la falla.",
    "Review the projected lines and the sensitivity range before exporting.": "Revisa los ajustes proyectados y el rango de sensibilidad antes de exportar.",
    "Drag across the upper surface in the profile.": "Arrastra sobre la superficie alta en el perfil.",
    "Drag across the lower surface in the profile.": "Arrastra sobre la superficie baja en el perfil.",
    "Point coverage appears when you move over the profile.": "Mueve el cursor sobre el perfil para ver la cobertura.",
    "DEM coverage · {requested}/{requested} samples at every position": "Cobertura del DEM · {requested}/{requested} muestras en cada posición",
    "Incomplete DEM coverage at {incomplete}/{positions} positions · minimum {minimum}/{requested} samples": (
        "Cobertura incompleta en {incomplete}/{positions} posiciones · mínimo de {minimum}/{requested} muestras"
    ),
    "Review {regions}": "Revisa {regions}",
    "At {distance:.3f} m · {count}/{requested} valid DEM samples": "A {distance:.3f} m · {count}/{requested} muestras válidas del DEM",
    "upper window": "ventana alta",
    "lower window": "ventana baja",
    "scarp face": "cara del escarpe",
    "{index}. {dem} · {width:g} m wide": "{index}. {dem} · {width:g} m de ancho",
    "Keep interpretation": "Guardar interpretación",
    "Name": "Nombre",
    "Enter a distinct name for the interpretation.": "Introduce un nombre distinto para la interpretación.",
    "Interpretation kept for this profile. Export to archive it.": "Se guardó la interpretación en el perfil. Expórtala para archivarla.",
    "Measurement evidence": "Evidencia de la medición",
    "Raster cells: {x:.4g} × {y:.4g} m. Requested profile step: {step:.4g} m.": (
        "Celdas del ráster de {x:.4g} × {y:.4g} m. Paso solicitado de {step:.4g} m."
    ),
    "Correlated surface": "Superficie correlacionada",
    "Terrace, deposit, or horizon chosen on both sides": "Terraza, depósito u horizonte elegido a ambos lados",
    "Evidence for correlation": "Evidencia de correlación",
    "Map, image, field observations, age or uncertainty": "Mapa, imagen, observaciones de campo, edad o incertidumbre",
    "Center and fault strand": "Centro y ramal de falla",
    "Mapped crossing, field pick, or basis for the selection": "Cruce cartografiado, punto de campo o criterio de selección",
    "Elevation model source": "Fuente del modelo de elevación",
    "Survey ID, date, product and ground or surface model": "ID del levantamiento, fecha, producto y modelo de terreno o superficie",
    "Vertical datum": "Datum vertical",
    "As reported by the supplier": "Según la documentación del proveedor",
    "Elevation quality": "Calidad de la elevación",
    "Checkpoint accuracy and source, gaps or vegetation": "Precisión y fuente de los puntos de control, huecos o vegetación",
    "Interpretations on this profile": "Interpretaciones del perfil",
    "Current": "Actual",
    "Observed Vs range: {low}–{high} m (span {span:.4g} m).": (
        "Rango observado de Vs de {low} a {high} m (amplitud de {span:.4g} m)."
    ),
    "Value unavailable": "Valor no disponible",
    "Vs range unavailable. Check the missing results.": "Rango de Vs no disponible. Revisa los resultados ausentes.",
    "Extra digits help compare calculations. They do not increase field accuracy.": (
        "Las cifras adicionales permiten comparar cálculos. La precisión de campo sigue siendo la misma."
    ),
    "Some values still coincide at eight significant digits. Hover for details.": (
        "Algunos valores coinciden incluso con ocho cifras significativas. Pasa el cursor para ver el detalle."
    ),
    "Interpretation": "Interpretación",
    "Save": "Guardar",
    "Cancel": "Cancelar",
    "Close": "Cerrar",
    "Fit SE (m)": "EE del ajuste (m)",
    "Center (m)": "Centro (m)",
    "Save scarpkit session": "Guardar sesión de scarpkit",
    "Saved session to {path}": "Sesión guardada en {path}",
    "Open session": "Abrir sesión",
    "Replace the profiles currently in this panel?": "¿Reemplazar los perfiles del panel?",
    "Open session or QGIS measurement": "Abrir sesión o medición de QGIS",
    "Could not open session. {detail}": "No se pudo abrir la sesión. {detail}",
    "Choose a folder for the measurement": "Selecciona una carpeta para la medición",
    "Could not export. {detail}": "No se pudo exportar. {detail}",
    "Saved to {path}": "Guardado en {path}",
    "Resampling differs from the saved samples. Showing the archived profile and its interpretations.": (
        "El remuestreo difiere del guardado. Se muestra el perfil archivado con sus interpretaciones."
    ),
    "Elevation (m)": "Elevación (m)",
    "Incomplete DEM coverage": "Cobertura incompleta del DEM",
    "Cross-profile distance ({unit})": "Distancia del transecto ({unit})",
    "Elevation ({unit})": "Elevación ({unit})",
    "Min–Max envelope": "Envolvente mín.–máx.",
    "Mean ± 1 SD within swath": "Media ± 1 DE en la franja",
    "Mean elevation profile": "Perfil de elevación media",
    "Upper window": "Ventana alta",
    "Lower window": "Ventana baja",
    "Excluded samples": "Muestras excluidas",
    "Fitted surfaces": "Superficies ajustadas",
    "undefined": "sin definir",
    "Azimuth": "Azimut",
    "Width": "Ancho",
    "1 SE": "1 EE",
    "Window shifts ({count}/9): {low:.2f}–{high:.2f} {unit} at ±{step:.3g} {unit}": (
        "Desplazamientos ({count}/9) · {low:.2f}–{high:.2f} {unit} con ±{step:.3g} {unit}"
    ),
    "Review: {reasons}": "Revisar {reasons}",
    "fit sensitive to exclusions": "ajuste sensible a exclusiones",
    "Moving center between windows (fixed fits): {low:.2f}–{high:.2f} {unit}": (
        "Centro variable entre ventanas (ajustes fijos) · {low:.2f}–{high:.2f} {unit}"
    ),
    "All samples: {value:.2f} {unit}": "Con todas las muestras · {value:.2f} {unit}",
    "Spatial model SD": "DE del modelo espacial",
    "Spatial + center model SD": "DE del modelo espacial y del centro",
    "center": "centro",
    "Too few samples to review the {side} surface.": "Faltan muestras para revisar la superficie {side}.",
    "Select at least three valid samples in each half.": "Selecciona al menos tres muestras válidas en cada mitad.",
    "Could not update the exported swath width.": "No se pudo actualizar el ancho de franja exportado.",
    "multiple steepest zones": "varias zonas de pendiente máxima",
    "Several zones share the peak slope. Check the windows and the tangent height.": (
        "Hay varias zonas con la misma pendiente máxima. Revisa las ventanas y la altura por tangente."
    ),
    "upper": "alta",
    "lower": "baja",
    "{label} needs ≥3 samples per half": "{label} requiere ≥3 muestras por mitad",
    "review": "revisar",
    "Surface halves (tolerance {value:.3g} {unit})": "Mitades de cada superficie (tolerancia {value:.3g} {unit})",
    "Incomplete coverage in {regions}": "Cobertura incompleta en {regions}",
    "Select a local GDAL raster layer.": "Selecciona una capa ráster local de GDAL.",
    "The DEM could not be opened.": "No se pudo abrir el DEM.",
    "The DEM needs a projected coordinate system. Reproject it in QGIS first.": (
        "El DEM requiere un SRC proyectado. Reproyéctalo primero en QGIS."
    ),
    "The transect falls outside the DEM.": "El transecto queda fuera del DEM.",
}

EN = {
    "Explorar perfiles": "Explore profiles",
    "Selecciona un DEM": "Select a DEM",
    "Selecciona una capa": "Select a layer",
    "Banda": "Band",
    "Unidad Z": "Elevation unit",
    "Capa de líneas": "Line layer",
    "Confirmar unidad": "Confirm unit",
    "Metros": "Metres",
    "Pies internacionales": "International feet",
    "Pies topográficos EE. UU.": "US survey feet",
    "Dibujar": "Draw",
    "Elegir en el mapa": "Pick on map",
    "Usar línea seleccionada": "Use selected line",
    "Limpiar perfil": "Clear profile",
    "Ancho de franja (m)": "Swath width (m)",
    "Paso máx. (m)": "Max step (m)",
    "Medir escarpe": "Measure scarp",
    "Serie": "Series",
    "Perpendicular a la traza": "Perpendicular to trace",
    "Azimut fijo": "Fixed azimuth",
    "Ángulo respecto a la traza": "Angle to trace",
    "Azimut (°)": "Azimuth (°)",
    "Giro local (°)": "Local angle (°)",
    "Separación (m)": "Spacing (m)",
    "Longitud (m)": "Length (m)",
    "Solo en extensión del DEM": "Within DEM extent",
    "Generar transectos": "Generate transects",
    "Volver a la traza": "Return to trace",
    "Quitar…": "Remove…",
    "Quitar transecto activo": "Remove active transect",
    "Quitar una serie temporal…": "Remove a temporary series…",
    "Quitar serie temporal": "Remove temporary series",
    "Serie que se retirará del proyecto": "Series to remove from the project",
    "Abrir un perfil recto en el panel de medición.": "Open a straight profile in the measurement panel.",
    "Usa la línea seleccionada como perfil activo y como guía de la serie.": "Use the selected line as the active profile and as the series guide.",
    "Quita el dibujo activo, la gráfica y las marcas de scarpkit del mapa.": "Clear the active drawing, plot and Scarpkit map highlights.",
    "Ancho total de muestreo del perfil y de la serie. Cero muestrea solo el eje.": "Total sampling width for the profile and series. Zero samples the centerline.",
    "Conserva los transectos cuya línea o franja toca el ráster. Puede haber celdas sin datos.": (
        "Keep transects whose centerline or swath intersects the raster. Some cells may have no data."
    ),
    "Grados en sentido horario desde el norte de cuadrícula del DEM.": "Degrees clockwise from DEM grid north.",
    "Ángulo horario desde el sentido de avance de la traza en cada estación.": "Clockwise from the local trace direction at each station.",
    "Haz clic en una línea de la capa elegida para ver su perfil.": "Click a line in the chosen layer to view its profile.",
    "Añade vértices con clic izquierdo. Termina con clic derecho.": "Left-click to add vertices. Right-click to finish.",
    "Elige un DEM y dibuja o selecciona una línea.": "Choose a DEM, then draw or select a line.",
    "Confirma la unidad de elevación del DEM.": "Confirm the DEM elevation unit.",
    "No se pudieron crear todos los transectos.": "Some transects could not be created.",
    "Ningún transecto intersecta la extensión del DEM. La traza sigue activa.": "No transects intersect the DEM extent. The trace is still active.",
    "La traza original ya no está en el proyecto. Elige o dibuja otra.": "The original trace is no longer in the project. Choose or draw another one.",
    "Cambió el CRS del mapa. Pulsa Dibujar para iniciar una línea nueva.": "The map CRS changed. Click Draw to start a new line.",
    "Dibujo cancelado. Usa al menos dos vértices.": "Drawing cancelled. Use at least two vertices.",
    "Selecciona una sola línea de esta capa o elígela en el mapa.": "Select one line from this layer or pick one on the map.",
    "QGIS no pudo quitar el transecto.": "QGIS could not remove the transect.",
    "Transecto retirado. Puedes elegir otro en el mapa.": "Transect removed. Pick another on the map.",
    "Serie temporal retirada del proyecto.": "Temporary series removed from the project.",
    "Línea dibujada": "Drawn line",
    "estación": "station",
    "Distancia desde el inicio (m)": "Distance from start (m)",
    "Elevación (m)": "Elevation (m)",
    "Media": "Mean",
    "Mín.–máx.": "Min–max",
    "{height:,.2f} m de elevación": "{height:,.2f} m elevation",
    "sin elevación válida": "no valid elevation",
    "{distance:,.2f} m desde el inicio · {elevation} · {count}/{requested} muestras válidas": (
        "{distance:,.2f} m from start · {elevation} · {count}/{requested} valid samples"
    ),
    "{gaps} posiciones con cobertura incompleta": "{gaps} positions with incomplete coverage",
    "{added} de {total} transectos en la capa temporal": "{added} of {total} transects in the temporary layer",
}


EN.update({
    "Terminar dibujo": "Finish drawing",
    "Aplicar distancias": "Apply distances", "Ventana alta (m)": "Upper window (m)",
    "Ventana baja (m)": "Lower window (m)", "Centro de medición (m)": "Measurement center (m)",
    "Franja de": "Swath along", "Línea del mapa": "Map line", "Transecto activo": "Active transect",
    "{n} posiciones": "{n} positions", "Celda {s:.2f} m": "Cell {s:.2f} m",
    "Distancia desde el inicio (km)": "Distance from start (km)",
    "Cobertura completa en {n}/{total} posiciones · {count} muestras transversales": "Full coverage at {n}/{total} positions · {count} cross-track samples",
    "Horizontal 1:": "Horizontal 1:",
    "Perfil": "Profile", "Serie de transectos": "Transect series", "Exportar": "Export",
    "Estación inicial (m)": "Starting station (m)", "Ajuste e incertidumbre": "Fit and uncertainty",
    "Origen": "Source", "Perfil de franja (swath)": "Swath profile", "Salida": "Output",
    "Gráfica": "Figure", "Datos": "Data", "Formato": "Format", "Incluir": "Include",
    "Activo": "Active", "Seleccionados": "Selected", "Toda la serie": "Entire series",
    "Disposición": "Layout", "Lámina con mapa · 177 mm": "Map and profiles · 177 mm",
    "Una figura por transecto": "One figure per transect", "Transectos superpuestos": "Overlaid transects",
    "Mismos ejes": "Shared axes", "Incluir posición del cursor": "Include cursor position",
    "Escala": "Scale", "Ajustar al tamaño": "Fit to size", "Escala de impresión": "Print scale",
    "Exageración vertical": "Vertical exaggeration", "Ancho útil (mm)": "Plot width (mm)",
    "Alto útil (mm)": "Plot height (mm)", "Resolución (ppp)": "Resolution (dpi)",
    "Distancia (m)": "Distance (m)", "Vista previa": "Preview", "Exportar {n} de {total}": "Export {n} of {total}",
    "Selecciona al menos un transecto.": "Select at least one transect.",
    "Selecciona los datos en la pestaña de origen.": "Select the data in the source tab.",
    "Regenera la serie para incluir su traza en la lámina.": "Regenerate the series to include its guide in the map.",
    "Estación {s:g} m": "Station {s:g} m", "Ancho {w:g} m · Paso máx. {s:g} m": "Width {w:g} m · Max. step {s:g} m",
    "Cruce con la traza": "Mapped trace crossing", "Traza": "Trace", "Transecto · inicio": "Transect · start",
    "Perfil de línea central": "Centerline profile", "No se pudo leer el relieve del DEM.": "Could not read the DEM relief.",
    "Marca {d:g} m · Media {z:.2f} m · {n}/{total} muestras válidas": "Marker {d:g} m · Mean {z:.2f} m · {n}/{total} valid samples",
})
ES.update({
    "window sensitivity": "sensibilidad a las ventanas", "incomplete window shifts": "desplazamientos de ventana incompletos",
    "long extrapolation": "extrapolación larga", "fit sensitive to exclusions": "ajuste sensible a la exclusión de muestras",
    "many excluded samples": "numerosas muestras excluidas", "surface order reversed": "orden de superficies invertido",
    "too few samples for screening": "pocas muestras para detectar atípicos", "center at face boundary": "centro en el límite de la cara",
    "Profile error SD (m)": "DE del error de elevación (m)", "Correlation length (m)": "Longitud de correlación (m)",
    "Choose valid fitting windows and a center before exporting.": "Elige ventanas válidas y un centro antes de exportar.",
})


ES.update({
    "Peak slope at scale (m)": "Pendiente máxima a escala (m)",
    "Minimum horizontal span of the slope fit. Requires five samples.": "Distancia horizontal mínima del ajuste. Requiere cinco muestras.",
    "Experimental measurements active": "Mediciones experimentales activas",
    "Summary table. Choose JSON for a complete, editable measurement.": "Tabla resumen. Elige JSON para guardar la medición completa y editable.",
    "Slope scale must be positive and finite.": "La escala de la pendiente debe ser positiva y finita.",
    "Experimental measurements": "Mediciones experimentales",
    "Fit scarp face": "Ajustar cara del escarpe",
    "Slope at scale": "Pendiente a escala",
    "Fitted face": "Cara ajustada",
    "Face indistinguishable from a flank": "La pendiente de la cara no se distingue de un flanco",
    "Face {angle:.2f}° · {used}/{total} samples · RMSE {rmse:.3g} m": (
        "Cara {angle:.2f}° · {used}/{total} muestras · RMSE {rmse:.3g} m"
    ),
    "Surface fits miss the face endpoints": "Las superficies no coinciden con los extremos de la cara",
    "Face height below noise threshold": "La altura no supera el umbral de ruido",
    "Profile consistent with a single slope": "Perfil compatible con una sola pendiente",
    "Fitted-face height unavailable · {reason}": "Altura de la cara sin estimación · {reason}",
    "Fitted-face height {height:.2f} m": "Altura de la cara ajustada {height:.2f} m",
    "Fewer than three positions between the windows": "Hay menos de tres posiciones entre las ventanas",
    "Sample spacing is too coarse between the windows": "El espaciado entre muestras es demasiado grande para el tramo entre ventanas",
    "No elevation change across the fitted profile": "La elevación es constante en el tramo de ajuste",
    "The face fit did not converge": "El ajuste de la cara no convergió",
    "Fewer than three positions on the fitted face": "Hay menos de tres posiciones sobre la cara ajustada",
    "Face parallel to a fitted surface": "La cara es paralela a una de las superficies ajustadas",
    "This older JSON lacks swath statistics. Open the original session or the archived measurement.json with its profile.csv.": "Este JSON antiguo carece de estadísticas de franja. Abre la sesión original o el archivo measurement.json del paquete junto con su profile.csv.",
    "Place the original profile.csv beside measurement.json and open it again.": "Coloca el profile.csv original junto a measurement.json y vuelve a abrir la medición.",
    "Choose a QGIS measurement or a scarpkit session.": "Elige una medición de QGIS o una sesión de scarpkit.",
    "Expected a QGIS measurement in metres.": "Se esperaba una medición de QGIS en metros.",
    "Invalid swath statistics.": "Las estadísticas de la franja son inconsistentes.",
    "The profile.csv checksum differs from the archived measurement.": "La suma de verificación de profile.csv difiere de la registrada para esta medición.",
    "Save all profiles, including unfinished measurements, to resume later.": "Guarda todos los perfiles, incluidas las mediciones en curso, para continuar después.",
    "Insufficient support at this scale": "Muestras insuficientes a esta escala",
    "No supported face intersections": "Sin dos intersecciones válidas entre las ventanas",
})
ES.update({
    "surface order changes with window shifts": "se invierte el orden de las superficies al mover las ventanas",
    "The signed gap changes sign. Verify the two surfaces and their projection.": "La diferencia cambia de signo. Verifica las dos superficies y su proyección.",
    "Scaled slope {angle:.2f}° · requested {requested:.2f} m · fitted {actual:.2f} m": "Pendiente a escala {angle:.2f}° · solicitada {requested:.2f} m · ajustada {actual:.2f} m",
    "Preview ready": "Vista previa lista",
    "Upper surface (A)": "Superficie alta (A)", "Lower surface (B)": "Superficie baja (B)",
    "Center (C)": "Centro (C)",
    "Drag across the upper surface in the graph. Shortcut: A": (
        "Arrastra sobre la superficie alta en la gráfica. Atajo: A"
    ),
    "Drag across the lower surface in the graph. Shortcut: B": (
        "Arrastra sobre la superficie baja en la gráfica. Atajo: B"
    ),
    "Click in the graph where the fitted lines are compared. Shortcut: C": (
        "Haz clic en la gráfica donde se comparan las rectas ajustadas. Atajo: C"
    ),
    "Undo": "Deshacer", "Redo": "Rehacer",
    "Undo the last change to the windows or center (Ctrl+Z)": (
        "Deshace el último cambio de ventanas o centro (Ctrl+Z)"
    ),
    "Redo the last undone change (Ctrl+Shift+Z)": "Rehace el último cambio deshecho (Ctrl+Shift+Z)",
    "Profile and sampling": "Perfil y muestreo",
    "Transect": "Transecto", "Surfaces": "Superficies", "Center": "Centro",
    "Review": "Revisar", "Export": "Exportar", "auto": "auto",
    "{count} to check": "{count} por revisar",
    "Distance from transect midpoint ({unit})": "Distancia desde el centro del transecto ({unit})",
    "Distance from start ({unit})": "Distancia desde el inicio ({unit})",
    "Mark both surfaces to see the result.": "Marca las dos superficies para ver el resultado.",
    "Vs = {value:.2f} ± {se:.2f} {unit}": "Vs = {value:.2f} ± {se:.2f} {unit}",
    "1 standard error of the fits, conditional on the windows and center": (
        "1 error estándar de los ajustes, condicionado a las ventanas y al centro"
    ),
    "Tangent height H {height} · Max. slope {slope:.1f}° · Center {center:.2f} {unit}": (
        "Altura por tangente H {height} · Pendiente máx. {slope:.1f}° · Centro {center:.2f} {unit}"
    ),
    "No review warnings": "Sin avisos de revisión",
    "Review before exporting": "Revisa antes de exportar",
    "Moving a window by one step changes Vs by more than the tolerance. Check that each window lies on one surface.": (
        "Mover una ventana un paso cambia Vs más que la tolerancia. Comprueba que cada ventana quede sobre una sola superficie."
    ),
    "Some window shifts leave the profile or have too few samples, so the sensitivity range is partial.": (
        "Algunos desplazamientos de ventana salen del perfil o tienen pocas muestras, así que el rango de sensibilidad es parcial."
    ),
    "The fitted lines are projected far beyond their windows. Small slope errors grow at the center.": (
        "Las rectas se proyectan lejos de sus ventanas. Un error pequeño de pendiente crece en el centro."
    ),
    "The robust fit excluded at least 20% of a window. Look for vegetation, blocks or DEM artefacts.": (
        "El ajuste robusto excluyó al menos el 20 % de una ventana. Busca vegetación, bloques o artefactos del DEM."
    ),
    "A window has only three or four samples, too few to screen outliers.": (
        "Una ventana tiene solo tres o cuatro muestras, muy pocas para detectar valores atípicos."
    ),
    "Including the excluded samples changes Vs by more than two standard errors.": (
        "Incluir las muestras excluidas cambia Vs en más de dos errores estándar."
    ),
    "At the center the upper fit lies below the lower fit. Check which surface is which.": (
        "En el centro la recta alta queda por debajo de la baja. Revisa cuál superficie es cuál."
    ),
    "The automatic center lies at the edge of the scarp face. Set the center yourself.": (
        "El centro automático cae en el borde de la cara del escarpe. Fija tú el centro."
    ),
    "The 95% range of the center position reaches a fitting window.": (
        "El rango del 95 % de la posición del centro alcanza una ventana de ajuste."
    ),
    "The {side} surface: fits from its two halves disagree beyond the tolerance.": (
        "Superficie {side}: los ajustes de sus dos mitades difieren más que la tolerancia."
    ),
    "Incomplete DEM coverage in {regions}.": "Cobertura incompleta del DEM en {regions}.",
    "{source} · {length:,.1f} m · {dem}": "{source} · {length:,.1f} m · {dem}",
})
EN.update({
    "Genera la serie a lo largo de la traza activa.": "Generate the series along the active trace.",
    "Elige primero una traza: dibuja una línea, elígela en el mapa o usa la seleccionada.": (
        "Choose a trace first: draw a line, pick it on the map or use the selected one."
    ),
    "Estás viendo una serie generada. Pulsa «Volver a la traza» para generar otra.": (
        "You are browsing a generated series. Click “Return to trace” to generate another."
    ),
    "Todos": "All", "Ninguno": "None",
    "Marca todos los transectos de la lista.": "Check every transect in the list.",
    "Desmarca todos los transectos de la lista.": "Uncheck every transect in the list.",
    "Vista previa de la salida actual": "Preview of the current output",
})


EN.update({
    "Los intervalos de ajuste deben estar separados.": "Separate the fitting windows so they do not touch or overlap.",
    "Cada intervalo de ajuste necesita dos límites finitos crecientes.": "Enter a start and a larger end distance for each window.",
    "Se requieren al menos 3 puntos en cada segmento de superficie.": "Select at least three valid samples on each surface.",
    "No hay suficientes puntos en la zona del escarpe entre los rangos dados.": "Leave at least three samples between the fitting windows.",
    "Hay huecos de elevación en la cara del escarpe.": "Elevation data are missing between the fitting windows.",
    "scarp_center debe estar entre los intervalos de ajuste.": "Place the center between the fitting windows.",
    "Indica elevation_sigma y correlation_length juntos.": "Set both profile error SD and correlation length, or disable both.",
    "center_sigma requiere scarp_center explícito, elevation_sigma y correlation_length. Usa un centro independiente del ruido del perfil.": (
        "Center SD requires a manual center, profile error SD and correlation length. Choose a center independently of profile noise."
    ),
})
ES.update({
    "scarp_center debe estar entre los intervalos de ajuste.": "Coloca el centro entre las ventanas de ajuste.",
    "Indica elevation_sigma y correlation_length juntos.": "Indica la DE del error del perfil y la longitud de correlación o desactiva ambas.",
    "center_sigma requiere scarp_center explícito, elevation_sigma y correlation_length. Usa un centro independiente del ruido del perfil.": (
        "La DE del centro requiere un centro manual, la DE del error del perfil y la longitud de correlación. Elige el centro independientemente del ruido del perfil."
    ),
})


ES.update({
    "Trial Vs {value} · Check surface order": "Vs de contraste {value} · Revisa el orden de las superficies",
    "Review extrapolation": "Revisar extrapolación",
    "Compare windows at the same center without changing the measurement.": "Compara ventanas en el mismo centro sin cambiar la medición.",
    "One window needs 5–9 valid samples and the other at least 10. Check the original windows.": "Una ventana debe tener de 5 a 9 muestras válidas y la otra al menos 10. Revisa las ventanas originales.",
    "The distance from the mean position of all valid samples to the center does not exceed the sampled window length.": "La distancia desde la posición media de todas las muestras válidas al centro no supera la longitud muestreada de la ventana corta.",
    "Insufficient room to extend the window while keeping half the gap to the center.": "Falta espacio para ampliar la ventana y conservar la mitad de la distancia al centro.",
    "Sampling does not permit a matching span with at least 10 points.": "El muestreo impide igualar la longitud con al menos 10 puntos.",
    "The extension crosses missing elevations or a gap in sampling.": "La ampliación cruza un tramo sin elevaciones o un hueco del muestreo.",
    "The extension leaves insufficient data for a valid fit.": "La ampliación deja muy pocos datos para un ajuste válido.",
    "Original Vs {value} · Fixed center {center}": "Vs original {value} · Centro fijo {center}",
    "Trial Vs {value} · ΔVs {delta:+.3f} m": "Vs de contraste {value} · ΔVs {delta:+.3f} m",
    "Read-only comparison · {method}": "Comparación de solo lectura · {method}",
    "No comparison available": "Sin contraste disponible",
    "Extended upper": "Alta ampliada",
    "Extended lower": "Baja ampliada",
    "{a:.3f} to {b:.3f}": "{a:.3f} a {b:.3f}",
    "Too few points": "Pocos puntos",
    "Surface": "Superficie",
    "Window (m)": "Ventana (m)",
    "Used/total": "Usados/total",
    "Extrapolation": "Extrapolación",
    "Half-fit spread": "Rango por mitades",
    "Extrapolation is measured from the nearest retained sample. Spread compares both half-fits and the full fit at the center.": "La extrapolación parte de la muestra retenida más cercana al centro. El rango compara en el centro los ajustes de ambas mitades y la ventana completa.",
    "Original surfaces are reversed or coincide at the center.": "Las superficies originales se invierten o coinciden en el centro.",
    "Trial surfaces are reversed or coincide. Check the windows.": "Las superficies de contraste se invierten o coinciden. Revisa las ventanas.",
    "Incomplete DEM coverage in the proposed window.": "Cobertura incompleta del DEM en la ventana propuesta.",
    "Too few retained points to check both halves.": "Faltan puntos retenidos para revisar ambas mitades.",
    "No threshold set. Set Surface review tolerance under Fit and uncertainty to flag sensitive projections.": "Sin umbral. Para detectar proyecciones sensibles, define la tolerancia por superficie en Ajuste e incertidumbre.",
    "Surface tolerance {value}": "Tolerancia por superficie {value}",
    "Half-fit spread exceeds the surface tolerance.": "El rango por mitades supera la tolerancia por superficie.",
    "Check that the added segment follows the same surface. Stability does not establish accuracy. The measurement and exports are unchanged.": "Verifica que el tramo añadido siga la misma superficie. La estabilidad no garantiza exactitud. La medición y las exportaciones se conservan.",
    "The measurement and exports are unchanged.": "La medición y las exportaciones se conservan."
})


ES.update({
    "Suggest windows…": "Sugerir ventanas…",
    "Preview two fitting windows around the center. Use C to mark the center first.": "Previsualiza dos ventanas de ajuste. Puedes marcar primero el centro con C.",
    "Suggested surfaces · Experimental": "Superficies sugeridas · Experimental",
    "No reliable pair of windows": "Sin un par de ventanas fiable",
    "Extend the transect on both sides. There is too little support at this resolution.": "Alarga el transecto a ambos lados. Faltan datos a esta resolución.",
    "Insufficient continuous DEM coverage near the center. Check gaps and swath width.": "Falta cobertura continua del DEM cerca del centro. Revisa los huecos y el ancho de la franja.",
    "Mark the center inside the profile using C.": "Marca el centro dentro del perfil con C.",
    "The profile lacks a distinct central face with two consistent outer slopes. Check C or mark A and B manually.": "No se distingue una cara central con dos pendientes exteriores coherentes. Revisa C o marca A y B a mano.",
    "The fitted surfaces are sensitive to the selected interval. Inspect slope breaks and mark A and B manually.": "Los ajustes cambian demasiado según el tramo. Revisa los quiebres y marca A y B a mano.",
    "The half-window projections exceed your surface tolerance. Review both flanks manually.": "Las proyecciones por mitades exceden tu tolerancia por superficie. Revisa los dos flancos a mano.",
    "Surface order is inconsistent. Check A, B and C manually.": "El orden de las superficies es inconsistente. Revisa A, B y C a mano.",
    "Several scales give conflicting solutions. Inspect the profile for multiple scarps or terraces.": "Las escalas dan soluciones incompatibles. Revisa si hay varios escarpes o terrazas.",
    "Provisional midpoint": "Punto medio provisional",
    "Current automatic center": "Centro automático actual",
    "Marked center": "Centro marcado",
    "{source} · C = {center:.3f} m": "{source} · C = {center:.3f} m",
    "Preview only. Confirm the same geomorphic surface on both sides and keep the scarp face out of A and B.": "Vista previa. Verifica que ambos lados correspondan a la misma superficie geomorfológica y que A y B excluyan la cara del escarpe.",
    "Applying replaces both windows and fixes C at the displayed position. Undo with Ctrl+Z.": "Al aplicar se sustituyen ambas ventanas y se fija C en la posición indicada. Puedes deshacer con Ctrl+Z.",
    "Apply windows": "Aplicar ventanas",
    "Keep current selection": "Conservar selección",
    "Use C on the graph to change the center before trying again.": "Usa C en la gráfica para cambiar el centro antes de repetir la búsqueda.",
    "{label}    {a:.2f} to {b:.2f} m": "{label}    {a:.2f} a {b:.2f} m",
    "Distance along profile (m)": "Distancia en el perfil (m)",
    "Profile changed. Request a new suggestion.": "El perfil cambió. Solicita otra sugerencia.",
    "Check the measurement settings before applying the windows.": "Revisa los parámetros de medición antes de aplicar las ventanas.",
    "Dashed lines mark possible slope breaks. Check for channels, terraces, grabens and antithetic scarps.": "Las líneas discontinuas indican posibles quiebres. Revisa cauces, terrazas, graben y escarpes antitéticos."
})


ES.update({
    "Matching scale pairs {count} · Half-fit spread at C    A {u:.3f} m    B {l:.3f} m": "Pares de escalas concordantes {count} · Rango por mitades en C    A {u:.3f} m    B {l:.3f} m",
    "Only two adjacent scales agree. Review both limits carefully.": "Solo coinciden dos escalas contiguas. Revisa con atención ambos límites.",
    "Preview only. Mark C on the graph, then request a new suggestion to apply it.": "Vista previa. Marca C en la gráfica y vuelve a solicitar la sugerencia para aplicarla.",
    "Mark center (C)": "Marcar centro (C)",
})


ES.update({
    "Preview only. Use A and B to mark your own windows on the profile.": "Solo vista previa. Marca tus propias ventanas en el perfil con A y B.",
    "I checked both surfaces and the center on the map and profile.": "Revisé ambas superficies y el centro en el mapa y en el perfil.",
})


ES["Other adjacent scales disagree. Check the limits before marking."] = (
    "Otras escalas contiguas discrepan. Comprueba los límites antes de marcar."
)


ES["Independent lengths · Visual guide only. Check both outer limits and draw A and B manually."] = (
    "Longitudes independientes · Solo guía visual. Revisa los límites exteriores y marca A y B a mano."
)


ES.update({
    "Try independent lengths": "Probar longitudes distintas",
    "You can request an experimental guide. It cannot be applied directly.": "Puedes consultar una guía experimental. Los límites se marcan a mano.",
    "Independent lengths did not yield a consistent pair. Check the transect or leave the measurement open.": "Con longitudes distintas tampoco se encontró un par coherente. Revisa el transecto o deja la medición pendiente.",
})



ES.update({
    "no valid shifts (0/{n})": "sin pruebas válidas (0/{n})",
    "{value:.3f} m (single shift)": "{value:.3f} m (una sola prueba)",
    "{result} · partial": "{result} · parcial",
    "{value:.3f} m ({valid}/{total})": "{value:.3f} m ({valid}/{total})",
    "Move the inner edge away · Largest valid change in Vs    A {high}    B {low}": "Al alejar el borde interior · Cambio máximo válido en Vs    A {high}    B {low}",
    "Valid shifts / tested on each side. A small change does not guarantee accuracy or measure total uncertainty.": "Pruebas válidas / ensayadas por lado. Un cambio pequeño no garantiza exactitud ni mide la incertidumbre total.",
    "Some shifts failed. Check sample coverage, surface order and stability before marking.": "Se descartaron desplazamientos. Revisa la cobertura, el orden y la estabilidad de las superficies antes de marcar.",
})


ES.update({
    "Multiple scales · Check the center, window limits and sampling parameters.":
        "Varias escalas · Comprueba el centro, los límites de las ventanas y el muestreo.",
    "Multiple scales · A does not project above B at C.":
        "Varias escalas · La proyección de A en C queda a la altura de B o por debajo.",
    "Multiple scales · Insufficient support. Check coverage and window limits.":
        "Varias escalas · Datos insuficientes. Revisa la cobertura y los límites de las ventanas.",
    "Outward shifts · {a:.3g} / {b:.3g} / {c:.3g} m · C fixed":
        "Desplazamientos hacia fuera · {a:.3g} / {b:.3g} / {c:.3g} m · C fijo",
    "Review {side} · Two consecutive shifts change Vs in the same direction.":
        "Revisa {side} · Dos desplazamientos consecutivos cambian Vs en el mismo sentido.",
    "Check the terrain before changing the window.":
        "Comprueba el relieve antes de cambiar la ventana.",
})


ES.update({
    "Multiple scales": "Varias escalas",
    "A does not project above B at C. Check the selected sides.": "La proyección de A en C no supera la de B. Comprueba los lados.",
    "Weak signal · The fitted separation is small relative to surface noise. Check C and both surfaces.": "Señal débil · La separación es pequeña frente al ruido de las superficies. Revisa C y ambas ventanas.",
    "Too little support · Use longer windows on continuous terrain.": "Pocas muestras · Amplía las ventanas si el terreno es continuo.",
    "The fit rejected over 20% of a window. Inspect the excluded samples.": "Se descartó más del 20 % de una ventana. Revisa las muestras excluidas.",
    "Check gaps and incomplete swath coverage between and within the windows.": "Comprueba si hay huecos o cobertura incompleta en las ventanas y entre ellas.",
    "The fit could not be checked. Inspect the profile and C.": "No se pudo comprobar el ajuste. Revisa el perfil y C.",
    "Shift omitted on {side} · More than 20% excluded.": "Desplazamiento omitido en {side} · Se excluyó más del 20 %.",
    "Insufficient data on {side}. Check gaps and extend the profile if possible.": "Datos insuficientes en {side}. Revisa los huecos y amplía el perfil si es posible.",
    "Local slopes need uniform samples at whole-step offsets.": "Las pendientes locales requieren muestreo uniforme y desplazamientos múltiplos del paso.",
    "Limited support for local slopes. Check the outer margins.": "Faltan muestras para las pendientes locales. Revisa los márgenes.",
    "Incomplete coverage beyond the windows.": "Cobertura incompleta fuera de las ventanas.",
    "Marginal slope contrast ({side}) · Check surface continuity on the map.": "Contraste marginal de pendientes ({side}) · Comprueba la continuidad en el mapa.",
    "No scale alert. Confirm both surfaces independently.": "Sin alerta de escala. Confirma ambas superficies de forma independiente.",
    "Vs changes with window shifts ({side})": "Vs cambia al desplazar la ventana ({side})",
    "Local slopes disagree with the fit ({side})": "Las pendientes locales discrepan del ajuste ({side})",
    "Both slope effects reinforce each other": "Los efectos de ambas pendientes se suman",
    "Review {side}": "Revisa {side}"
})


ES.update({
    'Compare windows…': 'Comparar ventanas…',
    'Preview wider windows at the original center. Keep the measurement intact.': 'Compara ventanas más amplias sin alterar la medición original ni el centro.',
    'Compare fitting windows': 'Comparar ventanas de ajuste',
    'Automatic center held fixed': 'Centro automático fijado',
    'Manual center held fixed': 'Centro manual fijado',
    '{origin} · C = {c:.3f} m · {method}': '{origin} · C = {c:.3f} m · {method}',
    'Add metres at either edge. Leave zero to keep an edge. Stop before the scarp face or another surface.': 'Añade metros a cada extremo. El cero conserva el límite original. Detente antes de la cara del escarpe o de otra superficie.',
    'Toward C (m)': 'Hacia C (m)',
    'Outward (m)': 'Hacia fuera (m)',
    'Original (m)': 'Original (m)',
    'Expanded (m)': 'Ampliada (m)',
    'Hatching marks added ground. Open circles show excluded samples. The red segment is Vs at C.': 'El rayado indica la ampliación y los círculos huecos las muestras excluidas. El segmento rojo representa Vs en C.',
    'I checked that the added segments belong to the same surfaces.': 'Verifiqué que los tramos añadidos pertenecen a las mismas superficies.',
    'Expanded windows {n}': 'Ventanas ampliadas {n}',
    'Save as alternative': 'Guardar como alternativa',
    'Fit SE {se:.3f} m · Used A {a}/{na} · B {b}/{nb}': 'EE del ajuste {se:.3f} m · Usadas A {a}/{na} · B {b}/{nb}',
    'Insufficient support for the scale check.': 'Faltan datos para la revisión de escala.',
    'Only part of the scale check is available.': 'La revisión de escala es parcial.',
    'Review': 'Revisar',
    'Original · Vs {value:.3f} m': 'Original · Vs {value:.3f} m',
    'Expanded · Vs {value:.3f} m': 'Ampliada · Vs {value:.3f} m',
    'Preview unavailable': 'Vista previa no disponible',
    'Unsaved preview · ΔVs {delta:+.3f} m · Added samples A +{a}, B +{b}': 'Vista previa sin guardar · ΔVs {delta:+.3f} m · Muestras añadidas A +{a}, B +{b}',
    'The original remains active. Save the session or export to keep both.': 'La original sigue activa. Guarda la sesión o exporta la medición para conservar ambas.',
    'Check surface order at C in both fits before saving.': 'Revisa el orden de las superficies en C en ambos ajustes antes de guardar.',
    'Expanded from A {a} · B {b} · ΔVs {delta:+.3f} m': 'Ampliación desde A {a} · B {b} · ΔVs {delta:+.3f} m',
    'Each original window must stay on its side of C.': 'Las ventanas originales deben quedar a lados opuestos de C.',
    'The requested window extends beyond the profile.': 'La ventana solicitada sobrepasa el perfil.',
    'Reduce the inward extension to keep C between the windows.': 'Reduce la ampliación hacia el centro para mantener C entre las ventanas.',
    'An extended window adds no samples. Increase the distance or set both values to zero.': 'Una ventana no incorpora muestras. Aumenta la distancia o deja ambos valores de ese lado en cero.',
    'A window crosses missing elevations or a sampling gap.': 'Una ventana cruza datos ausentes o un hueco de muestreo.',
    'The profile needs a finite increasing axis and a valid center.': 'El perfil requiere distancias crecientes finitas y un centro válido.',
    'The measurement changed. Reopen the comparison.': 'La medición cambió. Abre la comparación de nuevo.',
    'Use finite, nonnegative extension distances.': 'Usa ampliaciones finitas mayores o iguales a cero.',
    'Add samples to at least one window.': 'Añade muestras a una ventana como mínimo.',
    'Leave at least three samples between the inner edges, including the edges.': 'Deja al menos tres muestras entre los límites interiores, incluidos los extremos.',
})


ES.update({
    "Use the arrows to move one sample at a time, or enter metres.": "Usa las flechas para avanzar muestra a muestra o escribe una distancia en metros.",
    "Invalid fitting window.": "Ventana de ajuste no válida.",
    "The extension crosses missing elevations or a sampling gap.": "La ampliación cruza datos ausentes o un hueco de muestreo.",
})


ES.update({
    'Expand in metres': 'Ampliar en metros',
    'Edge sensitivity · ±1 sample': 'Sensibilidad por extremo · ±1 muestra',
    'Stripes show additions, crosshatching shows removals. Open circles are excluded samples. The red segment is Vs at C.': 'Rayado simple al añadir y cruzado al retirar. Los círculos huecos indican exclusiones y el segmento rojo marca Vs en C.',
    'I checked both surfaces and the limits of the scarp face.': 'Revisé ambas superficies y los límites de la cara del escarpe.',
    'Window comparison {n}': 'Comparación de ventanas {n}',
    'Select a change in Vs to inspect one edge. Each test starts from the original. Select a dash to see why it is unavailable.': 'Elige un cambio de Vs para ver su efecto sobre la medición original. Pulsa un guion para consultar por qué no hay resultado.',
    'ΔVs (m)': 'ΔVs (m)',
    'A · Inner': 'A alta · interior',
    'A · Outer': 'A alta · exterior',
    'B · Inner': 'B baja · interior',
    'B · Outer': 'B baja · exterior',
    'Add one': 'Sumar una',
    'Remove one': 'Quitar una',
    'Measurement': 'Medida',
    'Original': 'Original',
    'Alternative': 'Alternativa',
    'Δ vs original': 'Δ respecto a la original',
    'Vertical separation Vs (m)': 'Separación vertical Vs (m)',
    'Tangent height H (m)': 'Altura por tangente H (m)',
    'Raw maximum slope (°)': 'Pendiente máxima sin suavizar (°)',
    'n/a': 'n/d',
    'Original maximum outside the new face. Check the inner edges.': 'El máximo original quedó fuera de la nueva cara del escarpe. Revisa los límites interiores.',
    'Some tied maxima are outside the new face. At least one remains inside.': 'Algunos máximos empatados quedaron fuera de la nueva cara. Al menos uno sigue dentro.',
    'Outside {lost}/{total} · × on the profile': 'Fuera {lost}/{total} · × en el perfil',
    'Updating preview…': 'Actualizando la vista previa…',
    'Choose an edge to compare with the original.': 'Elige un extremo para comparar con la medición original.',
    'Alternative · Vs {value:.3f} m': 'Alternativa · Vs {value:.3f} m',
    'Original A {a} · B {b} · ΔVs {delta:+.3f} m': 'Original A {a} · B {b} · ΔVs {delta:+.3f} m',
    'No adjacent sample at this end of the profile.': 'No hay otra muestra en este extremo del perfil.',
    'Cannot locate the original slope maximum.': 'No se puede localizar el máximo original de pendiente.',
    'Preview wider windows at the original center. Keep the measurement intact.': 'Compara ampliaciones o cambia una muestra por extremo sin alterar la medición original.',
})


ES.update({
    'Stability assistant…': 'Asistente de estabilidad…',
    'Choose a valid alternative to review both sets of eight edge movements.': 'Elige una alternativa válida para revisar los ocho movimientos de cada opción.',
    'Stability assistant': 'Asistente de estabilidad',
    'Checking both windows…': 'Revisando ambas ventanas…',
    'Copy summary': 'Copiar resumen',
    'Back to comparison': 'Volver a comparar',
    'Copied': 'Copiado',
    'Checking movements · {n}/16': 'Revisando movimientos · {n}/16',
    '{v:+.2f} %': '{v:+.2f} %',
    '{v:.2f} %': '{v:.2f} %',
    'Added samples · {n}': 'Muestras añadidas · {n}',
    'Removed samples · {n}': 'Muestras retiradas · {n}',
    'Coverage unavailable': 'Cobertura no disponible',
    'Separate whole-window check incomplete': 'Prueba de ventanas completas con resultados parciales',
    'Largest change at': 'Movimiento de mayor efecto',
    ' (+{n} tied)': ' (+{n} en empate)',
    'The fit changed which shared samples it used. Inspect the distances above.': 'El ajuste cambió las muestras comunes que utiliza. Revisa las distancias indicadas arriba.',
    'Excluded': 'Excluidas',
    'Reinstated': 'Reincorporadas',
    '{side} excludes at least 20 %': '{side} excluye al menos el 20 %',
    '{side} retains fewer than five samples': '{side} conserva menos de cinco muestras',
    'Gap or partial coverage in the test area': 'Hay huecos o cobertura parcial en la zona de prueba',
    'Check the optional face fit': 'Revisa el ajuste opcional de la cara',
    'Incomplete tests. Do not compare maxima. Inspect the missing movements.': 'Pruebas incompletas. Evita comparar máximos y revisa los movimientos sin resultado.',
    'Review required. If the surfaces or center cannot be justified, abstain.': 'Revisión necesaria. Si no puedes justificar las superficies o el centro, abstente de medir.',
    'Check the terrain. Lower sensitivity alone does not establish accuracy.': 'Verifica el terreno. Una menor sensibilidad por sí sola no demuestra mayor exactitud.',
    'Valid movements': 'Movimientos válidos',
    'Largest |ΔVs|': 'Mayor |ΔVs|',
    'Selected change': 'Cambio seleccionado',
    'An inner edge moved. Recheck the face and the maximum slope.': 'Se movió un extremo interior. Revisa la cara y la pendiente máxima.',
    'Both measurements': 'Ambas mediciones',
    'Each movement starts from its own column. Percentages use that column’s Vs.': 'Cada columna parte de sus propias ventanas y usa su propia Vs para calcular los porcentajes.',
    'One sample': 'Una muestra',
    'Excluded and reinstated refer only to samples shared by the two fits. Distances are from the transect midpoint.': 'Las exclusiones y reincorporaciones se refieren a muestras comunes a ambos ajustes. Las distancias se miden desde el punto medio del transecto.',
})


def _swap_separators(formatted):
    # Spanish uses a decimal comma and a dot for thousands.
    return formatted.translate(str.maketrans({",": ".", ".": ","}))


class _SpanishNumbers(string.Formatter):
    def format_field(self, value, format_spec):
        formatted = super().format_field(value, format_spec)
        if isinstance(value, numbers.Real) and not isinstance(value, bool):
            return _swap_separators(formatted)
        return formatted


_SPANISH = _SpanishNumbers()


def translate(language, source, /, **values):
    message = (ES if language == "es" else EN).get(source, source)
    if not values:
        return message
    return _SPANISH.format(message, **values) if language == "es" else message.format(**values)


class TrimmedSpinBox(QDoubleSpinBox):
    """Show 900 instead of 900.000 while keeping the configured precision."""

    def textFromValue(self, value):
        locale = self.locale()
        text = locale.toString(float(value), "f", self.decimals())
        text = text.replace(locale.groupSeparator(), "")
        point = locale.decimalPoint()
        if point in text:
            text = text.rstrip("0").rstrip(point)
        return text


class Labels:
    """Update widget labels in place when a user changes language."""

    def __init__(self, text):
        self.text = text
        self.entries = []

    def bind(self, setter, source, *args):
        self.entries.append((setter, source, args))
        setter(*args, self.text(source))

    def refresh(self):
        for setter, source, args in self.entries:
            setter(*args, self.text(source))

    def label(self, source):
        label = QLabel()
        self.bind(label.setText, source)
        return label

    def button(self, source):
        button = QPushButton()
        self.bind(button.setText, source)
        return button

    def item(self, combo, source, data=None):
        combo.addItem("", data)
        self.bind(combo.setItemText, source, combo.count() - 1)
