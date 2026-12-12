# scarpkit para QGIS

Complemento de escritorio para obtener perfiles a partir de un DEM y medir separación vertical, altura y pendiente. Requiere QGIS 3.34 o posterior, con NumPy, SciPy, Matplotlib y GDAL en el Python de QGIS. Se probó en Windows con QGIS 3.34.15 (Qt 5) y QGIS 4.4.0 (Qt 6).

## Instalación y medición

En **Complementos → scarpkit → Idioma… / Language…** puedes elegir **Español** o **English**. La preferencia se conserva al volver a iniciar QGIS.

1. Descarga el ZIP de scarpkit desde GitHub. Si trabajas desde el código fuente, ejecuta `python qgis_plugin/build_zip.py` para crear `dist/scarpkit_qgis.zip`. [Descargar scarpkit para QGIS](https://github.com/henryconteron/scarpkit/releases/download/v0.2.0/scarpkit-qgis-0.2.0.zip)
2. En QGIS abre **Complementos → Administrar e instalar complementos → Instalar desde ZIP** y selecciona ese archivo. Abre **Complementos → scarpkit**.
3. Añade un GeoTIFF con CRS proyectado. En el panel elige el DEM y confirma la unidad de elevación según la fuente. El programa convierte distancias y elevaciones a metros. **Width** es el ancho total de la franja. Con ancho cero se muestrea una línea. **Step** es el espaciado máximo en ambos ejes. Estos campos están en el grupo **Perfil y muestreo**, que se pliega al cargar un perfil y muestra en su título el DEM y el ancho.
4. Pulsa **Dibujar transecto** y marca los dos extremos en el mapa. El primero corresponde a las distancias negativas del perfil. Para una sección perpendicular, elige la **Capa de fallas**, fija la **Estación (%)** y la **Longitud (m)** y pulsa **Usar o elegir línea de falla**. Si QGIS ya tiene una sola línea seleccionada en esa capa, el perfil se genera de inmediato. En los demás casos, haz clic en la traza en el mapa. El porcentaje se mide desde el inicio de la traza elegida.
5. Pulsa **Superficie alta (A)** y arrastra sobre la gráfica, luego **Superficie baja (B)** y arrastra de nuevo. Puedes volver a dibujar cualquiera de las ventanas. Para fijar el centro, pulsa **Centro (C)** y haz clic en la gráfica, o usa **Centro automático** para que el ajuste lo estime. Las teclas A, B y C cambian de modo. **Deshacer** y **Rehacer** (Ctrl+Z y Ctrl+Mayús+Z) recuperan ventanas o centros anteriores. La figura muestra las ventanas, los ajustes y la flecha de separación. Puedes elegir ajuste robusto o mínimos cuadrados.
   El recuadro de resultado muestra Vs con su error estándar, la altura, la pendiente, el centro y los avisos de revisión con una breve explicación. Los avisos en rojo cambian el resultado de forma importante y los ámbar piden una comprobación. En un panel ancho el recuadro queda a la derecha de la gráfica y en uno estrecho, encima. La línea de pasos de la parte superior indica qué falta: DEM, transecto, superficies, centro, revisión y exportación. El eje inferior mide desde el punto medio del transecto y el superior, desde su inicio.
6. Abre **Evidence…** para registrar cómo correlacionaste las superficies, qué sustenta el centro elegido, la procedencia del modelo de elevación, su datum vertical y los controles o limitaciones de calidad. El formulario muestra el tamaño de celda del ráster cargado y el espaciado solicitado para muestrear el perfil. Los campos son opcionales y se guardan en el JSON.
7. Pulsa **Export measurement**. Cada exportación crea una carpeta nueva con `transect.gpkg`, `profile.csv`, `profile.pdf` y `measurement.json`. El JSON registra el CRS, los extremos, la banda, la unidad vertical original, el tamaño de celda en metros, los parámetros y la versión del cálculo. El SHA-256 de la ventana usa celdas en orden de fila, Float64 little endian, con datos inválidos normalizados a NaN, antes de escala y conversión.

## Explorar perfiles

Desde **0.2.0rc3.dev14**, un mismo panel reúne **Perfil**, **Serie de transectos**, **Medir escarpe** y **Exportar**. [Figuras de Porotoyacu exportadas en QGIS](../README.md#porotoyacu-qgis-workflow)

1. En **Perfil** elige el DEM y su unidad vertical. Dibuja una línea o pulsa **Elegir en el mapa** y haz clic en la traza. El ancho cero genera un perfil de línea. Con un ancho positivo, la curva muestra la media de la franja y la banda abarca sus extremos.
2. En **Serie de transectos** fija orientación, longitud y separación. Si la guía es un tramo recortado, introduce su estación inicial a lo largo de la falla. Pulsa **Generar transectos**. El selector de transecto cambia el perfil activo. Con **Elegir en el mapa**, cada clic sobre un transecto de la serie alterna su selección para exportar.
3. En **Medir escarpe** marca las dos ventanas y el centro. **Ajuste e incertidumbre** permite introducir las distancias numéricamente y revisar las opciones de sensibilidad. El selector de perfiles recupera las ventanas y el centro de cada interpretación.
4. En **Exportar** elige el origen, los elementos y el formato. Para comparar tres perfiles, marca los tres en la lista y elige **Seleccionados → Gráfica → PDF → Lámina con mapa**. La lámina mide 177 mm de ancho y comparte los ejes entre los perfiles. **Una figura por transecto** permite un PDF multipágina y ofrece **Mismos ejes**. Para conservar la escala física, imprime al 100 %. **Todos** y **Ninguno** marcan o desmarcan la lista completa. Al llegar desde **Medir escarpe**, la pestaña muestra una miniatura de la figura. **Vista previa** la actualiza y abre el PDF.
5. **Datos** exporta CSV, TXT tabulado o Excel (XLSX con openpyxl). La serie también admite GeoPackage y la medición, JSON. **Exportar medición** en la pestaña de escarpes sigue generando la carpeta con el perfil, la geometría, la figura y el registro reproducible.

En la versión de desarrollo, abre **Complementos → scarpkit → Explorar perfiles**. El panel se acopla debajo del mapa. También puedes arrastrarlo a un lado o dejarlo flotante. Elige un DEM local con CRS proyectado, la banda y su unidad vertical. Selecciona una capa de líneas si quieres recorrer geometrías existentes.

- **Dibujar** añade vértices con el botón izquierdo y termina con el derecho. **Elegir en el mapa** permite cambiar de línea haciendo clic dentro de la capa elegida. **Usar línea seleccionada** abre la entidad ya seleccionada en QGIS.
- La gráfica sigue toda la polilínea. Su eje horizontal empieza en cero en el primer vértice. Mueve el puntero por la gráfica para ubicar la muestra en el mapa, o recorre la línea en el mapa para consultar la distancia, elevación y cobertura en la gráfica.
- **Limpiar perfil** quita la gráfica, el dibujo activo y las marcas de scarpkit del mapa. En **Quitar…** puedes retirar un transecto específico o una serie temporal completa. Las líneas de tus capas de origen quedan disponibles.
- **Ancho de franja (m)** en cero muestrea el eje. Un ancho mayor toma muestras a ambos lados y muestra su media y la banda entre el mínimo y el máximo. El paso limita el espaciado de las muestras longitudinales y transversales. El panel informa las posiciones con cobertura parcial. La gráfica deja huecos donde faltan todas las muestras.
- **Generar transectos** usa la línea activa como guía. Puedes dibujar la traza de una falla o elegirla de una capa. Define el ancho de franja, la longitud y la separación en metros. **Perpendicular a la traza** crea secciones ortogonales a la dirección local. **Ángulo respecto a la traza** mide el giro horario desde el sentido de avance local. **Azimut fijo** usa el mismo rumbo en toda la serie, medido desde el norte de cuadrícula del DEM. Si la traza es más corta que la separación, el único perfil se ubica en su punto medio.
- QGIS crea una capa temporal con la estación, el azimut, la longitud, el ancho y la separación de cada sección. El explorador calcula el perfil de cada transecto al seleccionarlo. El ancho y el paso pueden ajustarse durante la exploración. Para conservar las geometrías, guarda la capa como un GeoPackage desde QGIS.
- **Medir escarpe** envía el transecto recto activo al panel de medición con su DEM, banda, unidad, ancho y paso.
- **Volver a la traza** recupera la línea que dio origen a la serie, incluida una dibujada a mano. Puedes cambiar la separación o la orientación y generar otra serie desde la misma traza. Si la traza proviene de una capa, se usa su geometría actual.

Explorar y medir un transecto recto usan la misma cuadrícula de muestras. La distancia del explorador parte del primer extremo y la de la medición parte del punto medio. Si el rectángulo que abarca la medición supera seis millones de celdas, el complemento lee ventanas alrededor de las muestras. El JSON guarda la posición, el tamaño y el SHA-256 de cada ventana en `sampling.masked_raw_windows`.

El perfil incluye los vértices donde cambia la dirección, incluso con un paso de muestreo grueso. Si editas la geometría seleccionada, el perfil se recalcula. Al borrar la entidad se limpia la gráfica. En trazas cerradas, la serie usa la dirección a ambos lados del cierre y cuenta la estación de inicio una sola vez.

Activa **Solo en extensión del DEM** para conservar las secciones cuya línea o franja toca la huella del ráster. Se mantiene la distancia sobre la traza original. Dentro de esa huella puede haber celdas sin datos. Consulta los recuentos de muestras válidas en la gráfica.

## Guardar y reabrir la sesión

Pulsa **Save session…** para guardar todos los perfiles muestreados en un archivo `*.scarpkit.json`. Puedes guardar mientras eliges las ventanas. Se incluyen las muestras, la cobertura, la geometría y su CRS, las ventanas y el centro, los ajustes de medición, las notas, la evidencia y las alternativas de cada perfil. El archivo registra la versión del programa y las rutas locales de los DEM. Si compartes la sesión, esas rutas también se comparten.

Pulsa **Open session…** y selecciona el archivo. El panel recupera el perfil activo. El selector superior permite volver a los demás perfiles y seguir editándolos. Las mediciones se recalculan con la versión instalada. Puedes revisar, editar y exportar las muestras archivadas aunque el DEM ya no esté disponible. Para remuestrear, carga el DEM original en el proyecto desde su ruta y vuelve a seleccionar el perfil de la sesión.

Al volver a un transecto ya muestreado con el mismo DEM, geometría y parámetros de muestreo, el panel recupera sus propias ventanas, centro y alternativas. Si el remuestreo devuelve valores distintos pese a coincidir el origen y los metadatos, el panel avisa y muestra las muestras archivadas con sus interpretaciones.

También puedes abrir una exportación anterior de QGIS seleccionando `measurement.json` con su `profile.csv` original en la misma carpeta. El complemento verifica el contenido del CSV y recupera la medición como una sesión de un perfil. Usa **Save session…** para conservar las ediciones. El proyecto QGIS conserva por separado las capas y su simbología.

## Comparar interpretaciones en el mismo perfil

Selecciona otra combinación geológicamente plausible de ventanas, centro o ajuste y registra su justificación en **Evidence…**. Pulsa **Keep as alternative…** y asigna un nombre. El complemento guarda una copia de esa medición y su evidencia. Vuelve a las selecciones y a la evidencia que quieres presentar como principales. **Compare…** muestra la separación, el error estándar del ajuste y el centro de cada interpretación. La amplitud de la tabla describe los escenarios escogidos.

Las alternativas se conservan durante la sesión del complemento para cada perfil muestreado. Cambiar el ancho, el paso o las cotas del DEM produce un perfil distinto. **Export measurement** archiva las alternativas en `measurement.json` junto con su evidencia, cobertura y parámetros. La figura y la geometría exportadas muestran la medición activa. Puedes repetir cada alternativa usando `measure_scarp(**report["profile"], **alternative["parameters"])`, donde `alternative` es una entrada de `report["interpretations"]["alternatives"]`.

Las notas y la evidencia se conservan por perfil. La sesión también registra la ruta del DEM para distinguir levantamientos con el mismo nombre. Al cambiar las ventanas o el centro, la exportación y la opción de guardar una alternativa se desactivan mientras se recalcula la medición. Puedes seguir guardando la sesión con las selecciones pendientes.

## Alcance actual

La lectura usa archivos ráster locales GDAL con CRS proyectado. El muestreo exige las celdas vecinas válidas para interpolar. Las marcas rojas bajo el perfil indican posiciones con cobertura incompleta. Mueve el cursor sobre la gráfica para ver cuántas muestras válidas hay de las solicitadas en cada posición. El panel y el PDF avisan si una ventana de ajuste o la cara del escarpe pierde cobertura. El CSV conserva ambos recuentos, el JSON resume la cobertura por zona y el GeoPackage identifica las zonas afectadas.

Cada recuento describe puntos de muestreo interpolados. Varias muestras pueden compartir píxeles del DEM. Una pérdida asimétrica de cobertura puede cambiar el promedio de la franja. La herramienta conserva los huecos sin muestras y requiere una cara sin huecos para calcular la medición.

**Window shift (m)** permite cambiar la distancia que se desplaza cada ventana al revisar la sensibilidad. **One sample** usa el espaciado del perfil. El desplazamiento de revisión afecta el rango y los avisos. La separación nominal conserva las ventanas originales y el centro elegido.

En la versión de desarrollo, **Profile error SD (m)** y **Correlation length (m)** activan un modelo exponencial de errores de elevación correlacionados. Configura ambos a partir del modelo de error del perfil y registra su fuente en las notas. El PDF muestra la desviación espacial, el JSON conserva los parámetros y el GeoPackage incorpora sus valores. Ambos en **Off** desactivan el modelo. La propagación considera las superficies y el centro fijos. [Matemáticas y pruebas](../docs/spatial-uncertainty.md)

Para comparar transectos distintos en el mapa, añade los GeoPackage exportados a un proyecto de QGIS.

**Surface review tolerance (m)** activa una comparación entre las proyecciones de las dos mitades y el ajuste completo de cada ventana. El complemento indica el flanco sensible y las mitades con muestras insuficientes. La tolerancia se guarda en JSON y GeoPackage. [Método y uso](../docs/surface-review.md)

## Prueba con QGIS

La versión de desarrollo también ofrece **Center SD (m)**. Requiere un centro elegido explícitamente y los parámetros del modelo espacial. La posición se modela como normal e independiente de los errores de elevación. El PDF y el JSON informan la desviación combinada y los avisos geométricos. **Fixed** mantiene la posición fija. Registra la procedencia de la desviación en las notas. [Ecuaciones, hipótesis y simulación](../docs/center-uncertainty.md)

Puedes practicar con el [DEM real de Lost River y su referencia archivada](../examples/data/lost_river_demo/README.md). La guía identifica el depósito, la licencia, los parámetros y el valor esperado de aproximadamente 0,45 m. Si reconstruyes `dist/lost_river_demo.zip`, pasa su ruta mediante la variable `SCARPKIT_LOST_RIVER_DEMO` para comprobar también el caso publicado en QGIS.

Para el piloto de Nura, usa el ZIP para participantes. Incluye los casos codificados, el complemento y las plantillas de entrega. [Guía para participantes y descargas](../examples/validation_operators/GU%C3%8DA.md)

Prepara el recorte original con `python examples/prepare_pyosp.py`. Tras construir el ZIP, ejecuta `qgis_plugin/smoke_qgis.py` con el Python de QGIS. La prueba levanta QGIS en modo offscreen. Comprueba la selección interactiva y los cuatro archivos exportados en un DEM sintético de 3 m de separación con elevaciones en pies topográficos estadounidenses. También compara las 401 muestras del perfil de Teton con el CSV de referencia de scarpkit y recupera 149,80 m con las ventanas del ejemplo. Esa cifra comprueba la concordancia entre el complemento y la biblioteca sobre el mismo DEM y los mismos parámetros.
