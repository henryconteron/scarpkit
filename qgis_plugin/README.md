# scarpkit para QGIS

Complemento de escritorio para obtener un perfil transversal a partir de un DEM y medir separación vertical, altura y pendiente. Está pensado para QGIS 3.x desde 3.34, con NumPy, SciPy, Matplotlib y GDAL en el Python de QGIS. La prueba de integración usa QGIS 3.34.15 para Windows.

## Instalación y medición

1. Desde este repositorio ejecuta `python qgis_plugin/build_zip.py` para construir `dist/scarpkit_qgis.zip`.
2. En QGIS abre **Complementos → Administrar e instalar complementos → Instalar desde ZIP** y selecciona ese archivo. Abre **Complementos → scarpkit**.
3. Añade un GeoTIFF con CRS proyectado. En el panel elige el DEM y confirma la unidad de elevación según la fuente. El programa convierte distancias y elevaciones a metros. **Width** es el ancho total de la franja. Con ancho cero se muestrea una línea. **Step** es el espaciado máximo en ambos ejes.
4. Pulsa **Draw transect** y marca los dos extremos en el mapa. El primero corresponde a las distancias negativas del perfil. Para una sección perpendicular a una falla, selecciona una entidad lineal en QGIS, indica **Fault layer**, **Station (%)** y **Length (m)** y pulsa **Use selected line**. La estación se mide desde el inicio de la línea.
5. Arrastra primero sobre la superficie superior y luego sobre la inferior. En el selector de la gráfica puedes volver a dibujar cualquiera de las ventanas. Usa **Click measurement center** para fijar el centro o **Auto center** para que el ajuste lo estime. La figura muestra las ventanas, las rectas, la flecha de separación y los avisos. Puedes elegir ajuste robusto o mínimos cuadrados.
6. Escribe la procedencia y la interpretación de las superficies y pulsa **Export measurement**. Cada exportación crea una carpeta nueva con `transect.gpkg`, `profile.csv`, `profile.pdf` y `measurement.json`. El JSON registra el CRS, los extremos, la banda, la unidad vertical original, los parámetros y la versión del cálculo. El SHA-256 de la ventana usa celdas en orden de fila, Float64 little endian, con datos inválidos normalizados a NaN, antes de escala y conversión. Conserva el identificador y el datum vertical del DEM en las notas.

## Alcance actual

La lectura usa archivos ráster locales GDAL con CRS proyectado. El muestreo exige las celdas vecinas válidas para interpolar. Las marcas rojas bajo el perfil indican posiciones con cobertura incompleta. Mueve el cursor sobre la gráfica para ver cuántas muestras válidas hay de las solicitadas en cada posición. El panel y el PDF avisan si una ventana de ajuste o la cara del escarpe pierde cobertura. El CSV conserva ambos recuentos, el JSON resume la cobertura por zona y el GeoPackage identifica las zonas afectadas.

Cada recuento describe puntos de muestreo interpolados. Varias muestras pueden compartir píxeles del DEM. Una pérdida asimétrica de cobertura puede cambiar el promedio de la franja. La herramienta conserva los huecos sin muestras y requiere una cara sin huecos para calcular la medición.

**Window shift (m)** permite cambiar la distancia que se desplaza cada ventana al revisar la sensibilidad. **One sample** usa el espaciado del perfil. El desplazamiento de revisión afecta el rango y los avisos. La separación nominal conserva las ventanas originales y el centro elegido.

El panel admite una sección activa y crea una carpeta por exportación. Para comparar mediciones, añade los GeoPackage exportados a un proyecto de QGIS.

## Prueba con QGIS

Puedes practicar con el [DEM real de Lost River y su referencia archivada](../examples/data/lost_river_demo/README.md). La guía identifica el depósito, la licencia, los parámetros y el valor esperado de aproximadamente 0,45 m. Si reconstruyes `dist/lost_river_demo.zip`, pasa su ruta mediante la variable `SCARPKIT_LOST_RIVER_DEMO` para comprobar también el caso publicado en QGIS.

Prepara el recorte original con `python examples/prepare_pyosp.py`. Tras construir el ZIP, ejecuta `qgis_plugin/smoke_qgis.py` con el Python de QGIS. La prueba levanta QGIS en modo offscreen. Comprueba la selección interactiva y los cuatro archivos exportados en un DEM sintético de 3 m de separación con elevaciones en pies topográficos estadounidenses. También compara las 401 muestras del perfil de Teton con el CSV de referencia de scarpkit y recupera 149,80 m con las ventanas del ejemplo. Esa cifra comprueba la concordancia entre el complemento y la biblioteca sobre el mismo DEM y los mismos parámetros.
