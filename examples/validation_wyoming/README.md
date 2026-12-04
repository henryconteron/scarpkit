# Comparación externa de scarpkit en Wyoming

Este ejercicio mide la separación vertical de superficies (VSO) en los 24 perfiles de las cuatro fallas descritas por Mauch, Barrette y Wittke (2022). El reconocimiento y las mediciones de referencia corresponden al Wyoming State Geological Survey (WSGS). La tabla A-1 distingue el valor preferido de la media y la desviación estándar de cinco selecciones de superficies. Usamos el valor preferido porque las figuras muestran las ventanas de esa selección. Conservamos los otros valores en el CSV. [Informe del WSGS, apéndice A](https://www.wsgs.wyo.gov/products/wsgs-2022-ofr-04.pdf#page=42)

## Resultados

| Comparación | Perfiles | Diferencia media absoluta | RMSE |
| --- | ---: | ---: | ---: |
| Perfil publicado, OLS y centro publicado | 24 | 0,046 m | 0,075 m |
| Perfil publicado, ajuste robusto y centro publicado | 24 | 0,075 m | 0,109 m |
| Perfil publicado, OLS y centro automático | 24 | 0,194 m | 0,394 m |
| DEM, transectos reconstruidos a partir de mapas | 13 | 1,053 m | 1,396 m |

En OLS con centro fijo, 21 de 24 perfiles quedaron a menos de 0,10 m de la referencia. Los 11 perfiles medidos en campo tuvieron una diferencia media absoluta de 0,051 m. Los 13 perfiles publicados que proceden de LiDAR tuvieron una diferencia media absoluta de 0,042 m. El valor de referencia se publica con una cifra decimal. Las diferencias combinan el efecto de esa precisión, de recuperar la geometría de una figura y de aplicar el ajuste de scarpkit.

El centro automático eligió una posición con diferencia de 1,59 m en TL4. La mayor discrepancia con los transectos reconstruidos fue UH03, cuya separación preferida publicada fue 3,9 m. El ajuste al perfil digitalizado dio 3,88 m. El muestreo del DEM con la línea reconstruida dio 1,20 m. El registro diagnóstico por forma, que ajustó la posición y el rumbo a la topografía de la figura sin usar la separación publicada, tuvo una diferencia media absoluta de 1,075 m para los 13 perfiles. Se conservan ambos resultados para inspección.

## Datos de elevación

- **Uhl Hill (9 perfiles).** DEM de terreno desnudo USGS 3DEP OPR 1484, producto citado por el informe para Uhl Hill. Tamaño de píxel de 1 m, elevación float32, NoData de −999999, escala 1 y desplazamiento 0. El informe de adquisición sitúa el levantamiento entre el 27 de agosto y el 11 de septiembre de 2014 y documenta UTM 12N, NAD83 (2011) y NAVD88 con GEOID12A. El GeoTIFF describe la proyección UTM y el elipsoide GRS 1980 y deja sin identificar la realización horizontal en su CRS incrustado. El proveedor reportó una precisión vertical fundamental de 0,152 m al 95 % en terreno abierto y un percentil 95 consolidado de 0,227 m. Estas cifras describen la elevación del producto. La separación entre superficies requiere su propia estimación de incertidumbre. [DEM y metadatos del USGS](https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/OPR/Projects/WY_Grand%20Teton%20and%20National%20Elk%20Refuge%20LiDAR_15/WY_GrandTetonElkRefuge_2014/) · [Informe de calidad LiDAR](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/metadata/WY_Grand_Teton_and_National_Elk_Refuge_LiDAR_15/WY_GrandTetonElkRefuge_2014/reports/Grand_Teton_Elk_Refuge_Lidar_Report.pdf)
- **Davis Hill (4 perfiles).** Las líneas reconstruidas caen fuera de los píxeles válidos del OPR 1484. Se realizó una comparación con la tesela USGS 3DEP `USGS_1M_12_x54y486_WY_North_Converse_2020_D20`, de 1 m en EPSG:26912 y NAVD88 según el catálogo. Es una fuente distinta cuya coincidencia con el DEM de Davis Hill usado por el WSGS queda sin verificar. La tesela cubre las cuatro líneas reconstruidas. [Tesela oficial](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/WY_North_Converse_2020_D20/TIFF/USGS_1M_12_x54y486_WY_North_Converse_2020_D20.tif) · [Metadatos de la tesela](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/WY_North_Converse_2020_D20/metadata/USGS_1M_12_x54y486_WY_North_Converse_2020_D20.xml)

## Método y alcance

1. Se tomaron los 24 perfiles del apéndice A, incluidos 11 levantados en campo. Se recuperaron los puntos rojos de las imágenes incrustadas en el PDF mediante detección de color y calibración de sus ejes. Se digitalizaron el centro dibujado y las ventanas que se reconocen por círculos azules. `figure_controls.py` conserva las coordenadas de control.
2. Scarpkit ajustó las dos superficies y evaluó su separación con el centro publicado y con el modo automático. El ajuste OLS brinda una comparación directa con rectas de mínimos cuadrados. El modo robusto puede excluir puntos que los autores conservaron. La separación analizada es VSO, en metros.
3. Se georreferenciaron los mapas A-1 y A-6 con marcas de latitud y longitud y se trazaron líneas aproximadas sobre los transectos visibles. Se alineó su punto medio con el del perfil dibujado. El informe muestra que varios perfiles se recortaron tras el muestreo. En algunas líneas la discrepancia entre las longitudes del mapa y de la figura es grande. Se aplicó la interpolación bilineal de scarpkit en las posiciones digitalizadas para conservar las mismas posiciones de ajuste. Los resultados de este paso incluyen las diferencias de ubicación y rumbo, el recorte y, en Davis Hill, la elección del DEM. La cubierta de píxeles válidos comprueba el muestreo, aunque los píxeles puedan corresponder a otro recorrido.
4. Se registraron los 13 perfiles LiDAR como diagnóstico adicional con desplazamientos acotados y ajustes de orientación dentro de 8°. El objetivo fue la desviación estándar de las diferencias de elevación. Se reportaron los resultados con la misma regla para todos los perfiles, incluso los que empeoraron.

La prueba con perfiles digitalizados aporta evidencia sobre el cálculo con geometría conocida. Una validación independiente de la extracción desde DEM necesita líneas georreferenciadas originales y posiciones de las superficies e intersecciones con las que se obtuvieron los valores publicados. Para estudiar la selección automática también se necesita una cohorte reservada de perfiles con centros interpretados independientemente y conservar todos los casos sin resultado.

## Reproducción

Las tablas de [resultados por perfil](comparacion.csv), [elevaciones usadas](perfiles.csv) y [resumen](resumen.csv) están disponibles con el código.

El comando usa Python con scarpkit, NumPy, SciPy, Rasterio, PyProj, Pillow, Matplotlib y PyMuPDF. Se ejecuta desde la raíz del repositorio y desde PowerShell.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python examples/validation_wyoming/compare.py --data-dir dist/validation/wyoming
```

El directorio de datos requiere estos tres archivos. Los recortes se hicieron alineados con los píxeles originales y con compresión sin pérdida.

| Archivo | Ventana de origen (columna, fila, ancho, alto) | SHA-256 local |
| --- | --- | --- |
| `wsgs-2022-ofr-04.pdf` | Informe original | `68d610fde05ba251ec0e50b5502f567b27f682ffc3e56a8bd9ca3e2e04bb33c1` |
| `uhl_opr_1484.tif` | 35500, 34271, 4780, 5251 | `6517049a0fb9ba1828ccbcf44d867d01bddf8b05f41e98e0c684993575220357` |
| `davis_3dep_crop.tif` | 4277, 2294, 2760, 3907 | `902214996b2c8e8172098004574262d9d904b0f45d3c45ff7a5e08e66e7015e7` |

El comando genera `comparacion.csv` con los resultados por perfil, `perfiles.csv` con las elevaciones usadas, `resumen.csv` con las métricas y la figura `comparacion` en PNG y PDF. El CSV de perfiles distingue las elevaciones digitalizadas, leídas en el DEM y leídas en el DEM después del registro diagnóstico.
