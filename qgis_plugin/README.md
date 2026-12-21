# scarpkit para QGIS

Complemento de escritorio para obtener perfiles a partir de un DEM y medir separación vertical, altura y pendiente. Requiere QGIS 3.34 o posterior, con NumPy, SciPy, Matplotlib y GDAL en el Python de QGIS. Se probó en Windows con QGIS 3.34.15 (Qt 5) y QGIS 4.4.0 (Qt 6).

**[Descargar el ZIP de rc17](https://github.com/henryconteron/scarpkit/releases/download/v0.2.1rc17/scarpkit-qgis-0.2.1rc17.zip)** · [Ejemplo y resultado](../README.es.md) · [Ajustes avanzados](#versión-de-prueba-021rc17) · [English](../README.md)

## Instalación y medición

Para obtener tu primer perfil, instala el ZIP sin descomprimirlo, abre **Explorar perfiles** y elige el DEM. Dibuja o selecciona una línea. Para medir un escarpe, usa un transecto recto y revisa las dos superficies y el centro de proyección.


En **Complementos → scarpkit → Idioma… / Language…** puedes elegir **Español** o **English**. La preferencia se conserva al volver a iniciar QGIS.

1. Descarga `scarpkit-qgis-0.2.1rc17.zip` con el enlace de arriba y mantenlo comprimido.
2. En QGIS abre **Complementos → Administrar e instalar complementos → Instalar desde ZIP** y selecciona ese archivo. Abre **Complementos → scarpkit**.
3. Añade un GeoTIFF con CRS proyectado. En el panel elige el DEM y confirma la unidad de elevación según la fuente. El programa convierte distancias y elevaciones a metros. **Width** es el ancho total de la franja. Con ancho cero se muestrea una línea. **Step** es el espaciado máximo en ambos ejes. Estos campos están en el grupo **Perfil y muestreo**, que se pliega al cargar un perfil y muestra en su título el DEM y el ancho.
4. Pulsa **Dibujar transecto** y marca los dos extremos en el mapa. El primero corresponde a las distancias negativas del perfil. Para una sección perpendicular, elige la **Capa de fallas**, fija la **Estación (%)** y la **Longitud (m)** y pulsa **Usar o elegir línea de falla**. Si QGIS ya tiene una sola línea seleccionada en esa capa, el perfil se genera de inmediato. En los demás casos, haz clic en la traza en el mapa. El porcentaje se mide desde el inicio de la traza elegida.
5. Pulsa **Superficie alta (A)** y arrastra sobre la gráfica, luego **Superficie baja (B)** y arrastra de nuevo. Puedes volver a dibujar cualquiera de las ventanas. Para fijar el centro, pulsa **Centro (C)** y haz clic en la gráfica, o usa **Centro automático** para que el ajuste lo estime. Las teclas A, B y C cambian de modo. **Deshacer** y **Rehacer** (Ctrl+Z y Ctrl+Mayús+Z) recuperan ventanas o centros anteriores. La figura muestra las ventanas, los ajustes y la flecha de separación. Puedes elegir ajuste robusto o mínimos cuadrados.
   El recuadro de resultado muestra Vs con su error estándar, la altura, la pendiente, el centro y los avisos de revisión con una breve explicación. Los avisos en rojo cambian el resultado de forma importante y los ámbar piden una comprobación. En un panel ancho el recuadro queda a la derecha de la gráfica y en uno estrecho, encima. La línea de pasos de la parte superior indica qué falta: DEM, transecto, superficies, centro, revisión y exportación. El eje inferior mide desde el punto medio del transecto y el superior, desde su inicio.
6. Abre **Evidencia…** para registrar cómo correlacionaste las superficies, qué sustenta el centro elegido, la procedencia del modelo de elevación, su datum vertical y los controles o limitaciones de calidad. El formulario muestra el tamaño de celda del ráster cargado y el espaciado solicitado para muestrear el perfil. Los campos son opcionales y se guardan en el JSON.
7. Pulsa **Exportar medición**. Cada exportación crea una carpeta nueva con `transect.gpkg`, `profile.csv`, `profile.pdf` y `measurement.json`. El JSON registra el CRS, los extremos, la banda, la unidad vertical original, el tamaño de celda en metros, los parámetros y la versión del cálculo. El SHA-256 de la ventana usa celdas en orden de fila, Float64 little endian, con datos inválidos normalizados a NaN, antes de escala y conversión.

## Explorar perfiles

El panel reúne **Perfil**, **Serie de transectos**, **Medir escarpe** y **Exportar**. [Ejemplo sintético reproducible](../README.es.md)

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

Selecciona otra combinación geológicamente plausible de ventanas, centro o ajuste y registra su justificación en **Evidencia…**. Pulsa **Keep as alternative…** y asigna un nombre. El complemento guarda una copia de esa medición y su evidencia. Vuelve a las selecciones y a la evidencia que quieres presentar como principales. **Compare…** muestra la separación, el error estándar del ajuste y el centro de cada interpretación. La amplitud de la tabla describe los escenarios escogidos.

Las alternativas se conservan durante la sesión del complemento para cada perfil muestreado. Cambiar el ancho, el paso o las cotas del DEM produce un perfil distinto. **Exportar medición** archiva las alternativas en `measurement.json` junto con su evidencia, cobertura y parámetros. La figura y la geometría exportadas muestran la medición activa. Puedes repetir cada alternativa usando `measure_scarp(**report["profile"], **alternative["parameters"])`, donde `alternative` es una entrada de `report["interpretations"]["alternatives"]`.

Las notas y la evidencia se conservan por perfil. La sesión también registra la ruta del DEM para distinguir levantamientos con el mismo nombre. Al cambiar las ventanas o el centro, la exportación y la opción de guardar una alternativa se desactivan mientras se recalcula la medición. Puedes seguir guardando la sesión con las selecciones pendientes.

## Versión de prueba 0.2.1rc17

### Antes de comparar resultados de rc16 y rc17

- **Ventanas desplazadas.** El ensayo de sensibilidad corrige el redondeo cuando el límite desplazado cae sobre una muestra. En un perfil guardado puede cambiar el rango de las nueve combinaciones de prueba. Para comparar estudios, registra la versión, las ventanas, el centro y el paso, y vuelve a calcular todas las sensibilidades con una misma versión.
- **Datos ausentes.** Si la banda seleccionada tiene reglas de valores sin datos distintas de las del archivo, guarda el ráster con la máscara deseada y vuelve a cargarlo. Tras editar el DEM o su máscara, vuelve a muestrear. Una sesión guarda las muestras obtenidas en su fecha de creación.
- **Sesiones.** Se comprueban longitud y posiciones del transecto antes de sustituir el perfil activo. Se conservan los decimales de los ajustes admitidos. Evita los nombres reservados Actual y Current para las alternativas.
- **GeoPackage.** Vincula las líneas de una misma serie al CSV o al PDF por el campo transect_id, que corresponde al identificador de presentación como T02. El identificador interno de la capa exportada puede cambiar. La longitud y el azimut se calculan sobre la geometría exportada en el SRC de la serie. Las líneas curvas carecen de azimut único. La estación y separación describen el diseño de generación, incluso si editaste una línea.

### Interpretar los controles de la medición

- El JSON guarda la separación con signo en `signed_separation`, calculada como superior menos inferior en el centro. Vs y la comparación con referencias externas siguen expresadas como magnitudes. Revisa cualquier fila con orden invertido. En `interpretations`, `order_conflict` indica si hay interpretaciones de signos opuestos y `signed_span` mide su amplitud.
- En `fit_diagnostics` se cuentan posiciones, huecos, exclusiones y muestras retenidas por superficie. Si los residuos son prácticamente nulos después de excluir puntos, contrasta el ajuste con mínimos cuadrados sin cribado y comprueba la resolución vertical del DEM. Un error estándar nulo puede deberse al redondeo de las cotas.
- Al abrir una medición se comprueban Vs, altura, pendiente máxima, error estándar y centro frente a los datos guardados. Si recibes un aviso, conserva el original y exporta la revisión por separado.

### Distinguir interpretaciones cercanas

Con una medición y al menos una alternativa guardada en el perfil, pulsa **Comparar…**. Cada columna muestra hasta cuatro cifras significativas de partida. Si dos valores distintos se ven iguales, esa columna aumenta el detalle hasta ocho cifras. Pasa el cursor sobre la celda para consultar el valor calculado. Las cifras adicionales ayudan a comparar resultados y mantienen la precisión de campo original.

El guion indica un resultado ausente. El cero representa un valor válido. Si falta una separación vertical, el rango de Vs queda sin calcular en la tabla. La amplitud describe únicamente las interpretaciones incluidas. Al cerrar la tabla se mantienen la medición activa, las ventanas y el centro.

### Comparar ventanas sin sustituir la medición

1. Mide el escarpe y pulsa **Comparar ventanas…**. La vista muestra la original y una prueba con ejes comunes. El centro C mantiene su posición medida, incluso cuando se calculó automáticamente. El ajuste y la configuración de incertidumbre se conservan.
2. Para A (alta) y B (baja) escribe los metros que deseas añadir **Hacia C** o **Hacia fuera**. Las flechas avanzan de muestra en muestra, incluso con espaciamiento irregular. Se propone una muestra exterior cuando hay espacio. El cero deja ese extremo en su lugar. El rayado muestra los tramos añadidos. Las posiciones de la tabla se miden desde el punto medio del transecto.
3. Comprueba en el mapa si continúa la misma superficie. Evita incorporar la cara, terrazas distintas, cauces u otros quiebres. Compara las dos separaciones, el error estándar condicional del ajuste, el número de muestras retenidas y los avisos. ΔVs es la separación ampliada menos la original. Un error estándar menor no garantiza una interpretación mejor.
4. **Cerrar** descarta la prueba. Si puedes justificarla, confirma la continuidad, pon un nombre y pulsa **Guardar como alternativa**. La medición original permanece activa con su centro automático o manual. **Comparar** permite ver las interpretaciones guardadas. Guarda la sesión o exporta la medición para conservar ambas. El JSON incluye la alternativa en `interpretations.alternatives` con su centro fijo, ventanas, métricas y notas. La figura del paquete corresponde a la medición activa.
5. La prueba impide cruzar el centro, los bordes o huecos de datos. Una señal débil, una franja incompleta o muchas exclusiones requieren revisión. El diagnóstico puede no ser evaluable aunque se pueda calcular una separación. Si no puedes defender una lectura única, conserva las alternativas y explica la discrepancia.

### Asistente de estabilidad

1. Elige una alternativa en **Comparar ventanas…**, desde **Ampliar en metros** o **Sensibilidad por extremo**. Pulsa **Asistente de estabilidad…** junto al centro C. El botón requiere un ajuste válido y que A se proyecte por encima de B en ambos casos.
2. Cada columna prueba ocho movimientos de una muestra sobre sus propias ventanas con el mismo centro resuelto y las mismas opciones. El porcentaje divide cada cambio de Vs por la separación de su columna. El máximo resume la magnitud del mayor cambio. Si falta una prueba se muestran el motivo y el recuento, sin comparar máximos parciales. Un porcentaje no calculable se muestra como **n/d**.
3. Una muestra retirada queda fuera de la ventana. Una excluida sigue dentro y deja de intervenir en la recta robusta. Las reincorporadas vuelven a intervenir. Revisa las distancias indicadas, la cobertura, el borde de la cara y las superficies sobre el mapa. Un cambio interior también puede modificar la pendiente máxima. Aunque se conserve la cara, las rectas y la altura por tangente pueden variar.
4. Usa **Copiar resumen** para conservar el diagnóstico como texto o **Volver a comparar** para probar otra elección. El asistente no cambia el perfil ni clasifica automáticamente las alternativas por exactitud. Cuando las superficies o el centro sean dudosos, abstente de informar una separación de falla. Para conservar una alternativa justificada usa el botón de guardado de la comparación y luego guarda la sesión o exporta.

### Sensibilidad por extremo · ±1 muestra

En **Medir escarpe → Comparar ventanas…**, abre **Sensibilidad por extremo**. Las ocho celdas muestran ΔVs en metros. Cada una parte de las ventanas originales y de la misma posición de C. Elige una para comparar sin acumular cambios.

- **A** es la superficie alta y **B** la baja, independientemente del sentido del perfil. **Interior** queda junto a la cara del escarpe y **Exterior** en el extremo opuesto. Sumar incorpora la siguiente muestra y quitar retira la última. Si ves un guion, púlsalo para leer el motivo.
- Las dos gráficas comparten ejes. La tabla compara la separación vertical Vs, la altura por tangente H y la pendiente máxima sin suavizar. Δ es la alternativa menos la original. Una altura sin dos intersecciones definidas aparece como **n/d**. Las medidas de pendiente a escala y el ajuste de la cara conservan sus opciones propias.
- Una **×** marca los máximos originales de pendiente que quedan fuera de la nueva cara. El aviso distingue una pérdida completa de la salida de parte de un empate. El borde de la cara se incluye en la comparación. Aunque el máximo permanezca dentro, el gradiente en un extremo puede cambiar al cambiar sus vecinos.
- No se seleccionan ventanas automáticamente. Revisa mapa, continuidad de las superficies, datos ausentes y exclusiones. Menor ΔVs no garantiza mejor interpretación. El botón **Guardar como alternativa** exige confirmación y conserva activa la medición inicial. Guarda la sesión o exporta la medición para archivar los resultados. Si cambias de celda o pestaña debes confirmar la nueva selección.

### Estabilidad a varias escalas · experimental

Al previsualizar una sugerencia o medir con A, B y C, lee **Desplazamientos hacia fuera**. La prueba desplaza una ventana entera cada vez, conservando su ancho, el otro flanco y el centro medido. Con un paso de 5 m se ensayan 5, 10 y 15 m. El paso es el mayor entre la mediana del espaciado, el tamaño de píxel declarado y el desplazamiento de ventana elegido.

Cada fila ΔVs muestra el cambio firmado de la separación proyectada en C al mover A o B. El aviso identifica la ventana que debes revisar en el mapa. Comprueba si hay una ruptura de pendiente, una terraza u otra superficie dentro o al lado de la ventana. Si no se puede justificar la continuidad, abstente de interpretar la separación. Una variación pequeña también puede darse en dos superficies equivocadas.

El aviso por desplazamiento requiere dos cambios consecutivos del mismo signo, el primero superior al 10 % de Vs y el segundo al 20 % en magnitud. El par de pasos 2 y 3 solo cuenta si hay seis pruebas válidas. Cada ajuste requiere cobertura continua, al menos diez muestras, una extensión de nueve intervalos efectivos y conservar como mínimo el 80 % de las muestras. «—» indica un ensayo descartado. «Parcial» implica que falta alguna prueba. «Datos insuficientes» indica que ningún lado permite comprobar el primer par. Ninguno de estos estados acredita estabilidad.

### Cómo interpretar la revisión de rc12

- **Contraste marginal** indica que la diferencia de pendientes es pequeña frente al margen de ruido correlacionado. Verifica la continuidad en el mapa. La ventana sigue disponible y la revisión queda abierta. Los cambios de Vs al trasladar las ventanas siguen visibles.
- Cuando la evidencia procede de la tendencia exterior sostenida de un solo flanco, el contraste de pendientes debe superar tres errores estándar de proyección y el 10 % de Vs más un margen de correlación. Este margen es el error estándar de proyección multiplicado por la raíz de la inflación adicional de varianza. La inflación se aproxima con (1 + ρ)/(1 − ρ), limitada al número de puntos retenidos, con ρ igual a la correlación positiva estimada entre residuos vecinos. Es una regla experimental. Las vías de desplazamiento, pérdida repetida de soporte y refuerzo de ambos flancos conservan sus criterios.
- Para conservar las propuestas, deja **Tolerancia por superficie** desactivada salvo que puedas fijar de antemano un límite en metros para tu estudio. Ese control filtra ventanas y se interpreta por separado.

- **Señal débil** significa que la separación proyectada es pequeña frente a la variabilidad de los flancos o el error de proyección. No la interpretes como evidencia de desplazamiento. Los avisos previos de la medición siguen visibles.
- **Revisa A o B** identifica el lado con evidencia. Comprueba el relieve antes de modificar las ventanas. En un perfil ruidoso, una alerta también puede aparecer con una separación cercana a la referencia.
- **Pendientes locales** compara la pendiente de la recta con las medianas de las pendientes a uno y dos pasos dentro de la ventana. Exige un efecto coherente sobre la proyección y entre tres y cinco observaciones exteriores del mismo lado. Si las tendencias de ambos flancos se refuerzan, se señala el flanco corroborado en el exterior. Se necesitan intervalos regulares y pasos enteros. Este contraste puede aportar información aunque el ajuste robusto rechace muestras al desplazar una ventana.
- **Parcial** identifica pruebas omitidas por margen insuficiente, huecos, espaciado o exclusiones. Distingue un desplazamiento descartado de una diferencia igual a cero. Si la ventana termina en el borde, amplía el transecto conservando la superficie original. Evita acortar ventanas solo para obtener una respuesta.
- El criterio de señal usa un factor de 2,5 sobre el mayor entre el error combinado de las proyecciones y la dispersión combinada de los flancos, ampliada por la correlación positiva entre residuos vecinos. La variación al desplazar una ventana considera el solapamiento entre los ajustes. Son criterios experimentales de revisión. No expresan niveles de confianza ni sustituyen los modelos de incertidumbre.

Este diagnóstico de pantalla se recalcula al volver a medir. Mantiene sin cambios las ventanas, el centro, los avisos anteriores, las fórmulas, los archivos de sesión y el contenido científico de las exportaciones. Al informar resultados, anota aparte cualquier aviso multiescala relevante.

### Sugerir ventanas · experimental

**Nuevo en rc9.** Las guías de longitudes independientes muestran cuánto varía la separación vertical (Vs) al alejar el borde interior de A o B de la cara, dejando fijo el otro lado y el centro C. Se ensayan desplazamientos del 10, 20 y 30 % de la distancia entre quiebres, redondeados al paso efectivo. Se omiten el cero y los repetidos. El panel indica el mayor cambio absoluto y cuántos desplazamientos superaron los controles. Una prueba parcial deja fuera desplazamientos que no superaron los filtros. El aviso «sin pruebas válidas» indica que ninguno los superó. Comprueba la cobertura, el orden de las superficies, la extrapolación y la estabilidad de los ajustes. Un valor pequeño puede persistir aun sobre una superficie equivocada. Comprueba la continuidad en el mapa y evita interpretar este diagnóstico como incertidumbre total. El diagnóstico conserva la guía, las ventanas marcadas y la medición.

**Longitudes independientes.** Cuando la búsqueda habitual carece de apoyo suficiente o da un ajuste inestable, puedes pedir un segundo recorrido. Marca el centro C y pulsa **Sugerir ventanas…**. Si aparece **Probar longitudes distintas**, pulsa ese botón solo si deseas orientación adicional. Mantiene C y los quiebres de cada escala y permite que cada superficie tenga una longitud diferente. Busca dos longitudes vecinas coherentes por flanco, conservando los controles de distancia, cobertura, número de muestras, estabilidad y tolerancia. Las propuestas nuevas se identifican como **Longitudes independientes** y son solo una guía visual. Revisa dónde terminan ambas superficies y márcalas con A y B si puedes justificarlo. No hay aplicación directa para este segundo recorrido. Los resultados previos de la búsqueda habitual tienen prioridad.

#### Búsqueda habitual

En **Medir escarpe**, elige **Centro (C)** y pulsa en el perfil donde se proyectará la separación. Abre **Sugerir ventanas…** para ver una propuesta. Si hay un centro automático calculado se muestra ese valor. Si aún no has elegido centro ni medido, se usa provisionalmente el punto medio del perfil. Para aplicar la sugerencia necesitas marcar el centro explícitamente. Usa **Marcar centro (C)**, pulsa en el perfil y pide la sugerencia de nuevo. El número de pares de escalas concordantes indica cuántas veces se repitió una solución entre radios vecinos. Esas escalas comparten datos. El rango por mitades indica cuánto varía la proyección sobre C al ajustar las mitades de cada tramo.

A (verde) y B (ocre) indican las superficies alta y baja. Las líneas discontinuas marcan dos posibles cambios de pendiente. Comprueba en el mapa que se trata de superficies correlativas. Deja fuera la cara, los cauces y los escalones secundarios. Un graben o un escarpe antitético puede producir una sugerencia geométricamente coherente. Si el diálogo advierte que otras escalas discrepan, revisa las alternativas manualmente antes de aceptar. La propuesta evita mostrar el valor de la separación antes de elegir. **Conservar selección** o Esc deja intacto el trabajo. Si solo coincide un par de escalas, usa la propuesta como guía visual y dibuja tus ventanas manualmente. Con dos o más pares concordantes y C marcado, confirma que revisaste las superficies y el centro en el mapa y el perfil. **Aplicar ventanas** sustituye ambos intervalos y fija el centro mostrado. Puedes corregirlos arrastrando A o B, deshacer con Ctrl+Z o recuperar con Ctrl+Shift+Z. Si quieres conservar una interpretación anterior en la sesión, guárdala como alternativa antes de aplicar.

El asistente compara ajustes continuos por tramos alrededor de C a distintas escalas. Busca una cara más inclinada que los flancos y dos cambios de pendiente, dejando un margen antes de ajustar los datos originales. Exige cobertura continua, suficientes muestras y concordancia entre escalas y entre mitades de las ventanas. Respeta el método y la tolerancia por superficie. Si no hay propuesta, revisa C y la longitud del transecto. Cuando falte evidencia para correlacionar los flancos, abstente. No cambies el centro para forzar un resultado. Los criterios de esta versión son experimentales. No identifican por sí solos fallas, edad o continuidad geomorfológica.

### Revisar extrapolación

En **Medir escarpe**, marca las superficies alta y baja y pulsa **Revisar extrapolación** junto a **Ajuste e incertidumbre**. La comparación mantiene el centro y el método de la medición. Cierra la ventana para volver al perfil. La revisión es opcional y de solo lectura. No altera la sesión, las alternativas, el JSON ni los gráficos exportados.

Una ventana debe contener entre 5 y 9 muestras válidas y la otra al menos 10. Cuando la distancia de la media de las posiciones de la primera al centro supera su longitud muestreada, se intenta igualar la longitud de la otra hacia el centro, con al menos 10 puntos y conservando la mitad del espacio libre. Si faltan datos, hay saltos grandes o la malla no permite igualar la longitud, se explica el motivo y se omite la comparación. Son reglas experimentales de detección, sin garantía de continuidad geológica.

La banda violeta indica el tramo añadido. ΔVs es la separación de contraste menos la original. Se omite ΔVs si las superficies coinciden o están invertidas en cualquiera de las dos mediciones. La distancia de extrapolación se mide desde la muestra retenida más cercana al centro. Para comparar los ajustes por mitades, fija de antemano la **Tolerancia por superficie** en **Ajuste e incertidumbre**. Se requieren al menos tres puntos retenidos a cada lado del punto medio, que se excluye en esta comprobación.

Revisa cambios de pendiente, huecos, cauces, vegetación, inversiones de orden y el pie del escarpe. Si no puedes justificar que el tramo añadido pertenece a la misma superficie, conserva la interpretación documentada o abstente de medir. Para adoptar otras ventanas, guarda la interpretación original y vuelve a medir todos los parámetros.

### Opciones de pendiente y cara

En **Medir escarpe → Ajuste e incertidumbre → Mediciones experimentales**, las dos opciones están desactivadas al inicio. La pendiente a escala usa una mediana de cinco muestras y regresiones de al menos cinco posiciones. Desde cada extremo y en ambos sentidos se elige el tramo más corto que alcanza la escala solicitada y contiene al menos cinco posiciones. El tramo efectivo puede ser mayor que el solicitado. La altura de la cara ajustada usa las intersecciones con las dos superficies. Mantén separados ese valor, la altura por tangente y la separación vertical.

El cálculo recorre el perfil desde la superficie alta hacia la baja y devuelve las posiciones en el eje original. Al invertir un transecto, conserva la identificación geológica de ambas superficies. Si varias zonas comparten la pendiente máxima, revisa el perfil y la altura por tangente. Fijar el centro manualmente solo cambia la proyección de las superficies.

La altura por cara ajustada es experimental. El panel indica cuántas muestras de la cara se usaron sobre el total disponible y la raíz del error cuadrático medio (RMSE). El JSON incluye ambos recuentos y los diagnósticos. El ajuste se resuelve en coordenadas normalizadas y se vuelve a expresar en las unidades originales.

Para evitar alturas espurias, la escala de control es el mayor valor entre el ruido local estimado y el 0,1 % del relieve de las muestras usadas. El ruido se estima mediante la desviación absoluta mediana de los residuos de interpolación entre vecinos, normalizados por el espaciado. Se omite la altura si una sola recta tiene RMSE menor o igual a 1,5 veces esa escala, si alguna superficie se aparta de su extremo de la cara en más de tres escalas si la altura no excede tres escalas o si el desnivel de la cara difiere en tres escalas o menos del de algún flanco en el mismo tramo horizontal. Estos umbrales son heurísticos y requieren contraste de campo. También se exigen dos intersecciones ordenadas entre las ventanas y al menos tres posiciones usadas sobre la cara. La separación vertical se calcula de forma independiente.

La revisión por mitades requiere al menos tres muestras válidas en cada mitad de cada ventana. Si faltan, el panel avisa que no se pudo evaluar esa superficie.

Si al mover las ventanas se invierte el orden de las superficies, comprueba su correlación antes de interpretar la separación. El valor absoluto puede ocultar el cambio de signo. Para volver a abrir una medición sin el DEM, guarda el JSON desde Exportar. Los paquetes antiguos pueden requerir su archivo profile.csv original.

Al **Aplicar distancias**, el centro se recalcula automáticamente si solo cambias una ventana y el centro estaba en modo automático. Para fijarlo manualmente, cambia su distancia o marca el punto con **Centro (C)**. Las series se exportan con el ancho de franja vigente. La tabla lo registra en width_m y la copia GeoPackage en ancho_m. La capa original conserva el ancho de generación. Las tablas CSV, TXT y XLSX son resúmenes. Elige JSON para reabrir la medición con los datos y las opciones de ajuste.

## Alcance actual

La lectura usa archivos ráster locales GDAL con CRS proyectado. El muestreo exige las celdas vecinas válidas para interpolar. Las marcas rojas bajo el perfil indican posiciones con cobertura incompleta. Mueve el cursor sobre la gráfica para ver cuántas muestras válidas hay de las solicitadas en cada posición. El panel y el PDF avisan si una ventana de ajuste o la cara del escarpe pierde cobertura. El CSV conserva ambos recuentos, el JSON resume la cobertura por zona y el GeoPackage identifica las zonas afectadas.

Cada recuento describe puntos de muestreo interpolados. Varias muestras pueden compartir píxeles del DEM. Una pérdida asimétrica de cobertura puede cambiar el promedio de la franja. La herramienta conserva los huecos sin muestras y requiere una cara sin huecos para calcular la medición.

**Window shift (m)** permite cambiar la distancia que se desplaza cada ventana al revisar la sensibilidad. **One sample** usa el espaciado del perfil. El desplazamiento de revisión afecta el rango y los avisos. La separación nominal conserva las ventanas originales y el centro elegido.

En la versión de desarrollo, **Profile error SD (m)** y **Correlation length (m)** activan un modelo exponencial de errores de elevación correlacionados. Configura ambos a partir del modelo de error del perfil y registra su fuente en las notas. El PDF muestra la desviación espacial, el JSON conserva los parámetros y el GeoPackage incorpora sus valores. Ambos en **Off** desactivan el modelo. La propagación considera las superficies y el centro fijos. [Matemáticas y pruebas](../docs/spatial-uncertainty.md)

Para comparar transectos distintos en el mapa, añade los GeoPackage exportados a un proyecto de QGIS.

**Surface review tolerance (m)** activa una comparación entre las proyecciones de las dos mitades y el ajuste completo de cada ventana. El complemento indica el flanco sensible y las mitades con muestras insuficientes. La tolerancia se guarda en JSON y GeoPackage. [Método y uso](../docs/surface-review.md)

## Prueba con QGIS

Para construir el complemento desde el código, ejecuta `python qgis_plugin/build_zip.py` y usa `dist/scarpkit_qgis.zip`.

La versión de desarrollo también ofrece **Center SD (m)**. Requiere un centro elegido explícitamente y los parámetros del modelo espacial. La posición se modela como normal e independiente de los errores de elevación. El PDF y el JSON informan la desviación combinada y los avisos geométricos. **Fixed** mantiene la posición fija. Registra la procedencia de la desviación en las notas. [Ecuaciones, hipótesis y simulación](../docs/center-uncertainty.md)

Puedes practicar con el [DEM real de Lost River y su referencia archivada](../examples/data/lost_river_demo/README.md). La guía identifica el depósito, la licencia, los parámetros y el valor esperado de aproximadamente 0,45 m. Si reconstruyes `dist/lost_river_demo.zip`, pasa su ruta mediante la variable `SCARPKIT_LOST_RIVER_DEMO` para comprobar también el caso publicado en QGIS.

Para el piloto de Nura, usa el ZIP para participantes. Incluye los casos codificados, el complemento y las plantillas de entrega. [Guía para participantes y descargas](../examples/validation_operators/GU%C3%8DA.md)

Prepara el recorte original con `python examples/prepare_pyosp.py`. Tras construir el ZIP, ejecuta `qgis_plugin/smoke_qgis.py` con el Python de QGIS. La prueba levanta QGIS en modo offscreen. Comprueba la selección interactiva y los cuatro archivos exportados en un DEM sintético de 3 m de separación con elevaciones en pies topográficos estadounidenses. También compara las 401 muestras del perfil de Teton con el CSV de referencia de scarpkit y recupera 149,80 m con las ventanas del ejemplo. La línea base de PyOSP no es una traza de falla verificada. Los 149,80 m sirven para comprobar la concordancia entre el complemento y la biblioteca sobre el mismo DEM y con los mismos parámetros. No se interpretan como altura de escarpe ni como desplazamiento tectónico.
