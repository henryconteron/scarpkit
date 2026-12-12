"""Translatable interface text, separate from identifiers in saved measurements."""

import numbers
import string

from qgis.PyQt.QtWidgets import QLabel, QPushButton

ES = {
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
    "Drag upper window": "Marcar superficie alta",
    "Drag lower window": "Marcar superficie baja",
    "Click measurement center": "Marcar centro de medición",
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
    "Observed Vs range: {low:.4g}–{high:.4g} m (span {span:.4g} m).": (
        "Rango observado de Vs de {low:.4g} a {high:.4g} m (amplitud de {span:.4g} m)."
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
    "Saved to {path}": "Medición guardada en {path}",
    "Resampling differs from the saved samples. Showing the archived profile and its interpretations.": (
        "El remuestreo difiere del guardado. Se muestra el perfil archivado con sus interpretaciones."
    ),
    "Distance across transect (m)": "Distancia a lo largo del transecto (m)",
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
    "Steps": "Pasos", "Transect": "Transecto", "Surfaces": "Superficies", "Center": "Centro",
    "Review": "Revisar", "Export": "Exportar", "auto": "auto",
    "{count} to check": "{count} por revisar",
    "Distance from transect midpoint ({unit})": "Distancia desde el centro del transecto ({unit})",
    "Distance from start ({unit})": "Distancia desde el inicio ({unit})",
    "Result": "Resultado",
    "Mark both surfaces to see the result.": "Marca las dos superficies para ver el resultado.",
    "Vs = {value:.2f} ± {se:.2f} {unit}": "Vs = {value:.2f} ± {se:.2f} {unit}",
    "1 standard error of the fits, conditional on the windows and center": (
        "1 error estándar de los ajustes, condicionado a las ventanas y al centro"
    ),
    "Height H {height} · Max. slope {slope:.1f}° · Center {center:.2f} {unit}": (
        "Altura H {height} · Pendiente máx. {slope:.1f}° · Centro {center:.2f} {unit}"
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
