# Prueba con transectos originales de Lost River

Esta prueba amplía la demostración de Lost River con perfiles georreferenciados del catálogo de Bello et al. (2021). Se comparan magnitudes de separación vertical en metros. El CSV conserva la separación con su signo original cuando el catálogo la publicó con signo. [Artículo en Scientific Data](https://doi.org/10.1038/s41597-021-00838-6) · [Shapefile original](https://doi.org/10.1594/PANGAEA.921054) · [Tabla de referencia](https://doi.org/10.1594/PANGAEA.920953)

## Resultados

| Prueba | Perfiles | Diferencia media absoluta | RMSE |
| --- | ---: | ---: | ---: |
| Curva publicada, centro y ventanas recuperados, OLS | 22 | 0,0029 m | 0,0035 m |
| Curva publicada, selección automática del centro, OLS | 22 | 0,656 m | 1,102 m |
| DEM, transecto original, banda del estudio y centro publicado | 13 | 0,279 m | 0,617 m |
| El mismo DEM con centro automático | 13 | 0,895 m | 1,296 m |

Los 22 ajustes sobre la curva del PDF reconstruyen valores publicados ya conocidos. Sirven para verificar la compatibilidad numérica del ajuste OLS y la lectura de las figuras. En los perfiles extraídos del DEM, la diferencia media absoluta fue **0,028 m** en los tres de Lime Creek, **0,027 m** en los cinco de Jepson Canyon y **0,682 m** en los cinco de Thousand Springs.

En Thousand Springs se registraron diferencias medias de elevación absoluta de aproximadamente 65 a 141 m en cuatro de los cinco perfiles. El quinto, 1063, tuvo una discrepancia de 2,01 m en separación y de 0,92 m en la forma del perfil, después de quitar la diferencia media de elevación. El catálogo geográfico ubica la medición y la figura en la misma estación. Queda por verificar la versión local de la superficie utilizada para producir esas figuras. Se conservaron las discrepancias en las métricas y en la gráfica.

El promedio por celdas nativas, que sigue la geometría de muestreo del MATLAB publicado, dio diferencias medias de unos 0,007 m en 10 casos de Lime Creek y Jepson Canyon, con cuatro y seis perfiles respectivamente. En los cinco casos de Thousand Springs la diferencia media fue de 0,754 m con ese muestreo. Las cifras por celdas son un diagnóstico del ejemplo y quedan identificadas en el CSV. [Código de referencia de Scott, Bello y Ferrarini](https://doi.org/10.5281/zenodo.4247586)

## Selección y trazabilidad

Se ordenaron por ID los perfiles con una sola medición válida de tipo P_CoR, D_CoR o Qfs en cada uno de los sectores 2, 3, 5, 8 y 12. Se tomaron seis rangos equiespaciados, incluyendo los dos extremos. Se definió la selección antes de comparar resultados. Los perfiles cercanos dentro del mismo sector comparten topografía y posibles errores de adquisición. El número de perfiles describe cobertura del ensayo.

El archivo `cohort.csv` fija los 30 casos. Cinco PDFs no se pudieron descargar, dos centros archivados discreparon de su posición en la línea y una longitud de figura discrepó 8,72 m de la geometría original. De los 22 perfiles que pasaron estos controles, seis quedaron fuera de las teselas disponibles en el índice descargado y tres tuvieron muestras incompletas en la banda. Se conservaron los 30 casos en la tabla.

- La fuente geográfica es el shapefile de PANGAEA 921054 en EPSG:32612. Se ubicó el punto de medición de PANGAEA 920953 proyectándolo sobre la línea correspondiente.
- Las figuras vectoriales archivadas proceden de PANGAEA 921056. Se calibraron distancias y elevaciones con sus marcas de ejes. Se alineó el primer vértice de la curva con el origen de la línea y se comprobó la longitud total y la posición del centro. [Figuras originales](https://doi.org/10.1594/PANGAEA.921056)
- Las dos rectas dibujadas conservan el extremo exterior de los datos usados para el ajuste y su proyección al centro. Para recuperar el extremo interior se recorrieron los intervalos contiguos de la curva y se eligió el que mejor reproducía la recta publicada en ambos extremos. El CSV registra el desajuste de las rectas y cuántos intervalos quedaron dentro de 5 mm. Los resultados obtenidos con intervalos recuperados tienen esa dependencia de la referencia.
- Se utilizó el DSM fotogramétrico de OpenTopography. Los recortes conservaron la malla original y los valores de las celdas. El catálogo documenta alturas en metros referidas al elipsoide WGS 84. `dem_crops.csv` registra la tesela exacta, ventana de lectura, resolución y SHA-256 de cada recorte. [DSM de Lost River de OpenTopography](https://doi.org/10.5069/G94M92Q1)
- Para el contraste principal se aplicó una banda de 2 m al lado positivo de la normal a la línea, siguiendo la convención identificada en el código MATLAB. Scarpkit muestreó 11 posiciones transversales por estación mediante interpolación bilineal. Se exigió cobertura completa en el intervalo analizado. El diagnóstico por celdas calcula un promedio de centros de píxeles en intervalos longitudinales de 0,3 m y la misma banda de 2 m.
- La prueba automática conserva las ventanas recuperadas y permite a scarpkit elegir el punto de mayor pendiente entre ellas. Evalúa la selección del centro dentro de esas ventanas.

## Reproducción local

Consulta la [tabla de los 30 casos](catalogue_comparison.csv), los [perfiles muestreados](catalogue_profiles.csv), el [resumen](catalogue_summary.json) y el [manifiesto de los recortes](dem_crops.csv). Las tablas permiten revisar resultados y omisiones sin volver a descargar los rásteres.

Para repetir la extracción, copia `cohort.csv` y `dem_crops.csv` al directorio de datos. Extrae la capa original de PANGAEA 921054 en la carpeta `Topographic_Profiles_WGS84_UTM12N`. Descarga las figuras de los IDs en la cohorte desde PANGAEA 921056. Los archivos tienen nombres como `TopographicProfileID_1142.pdf`. Para cada fila marcada `downloaded` en el manifiesto, guarda la ventana de la tesela especificada por `col,row,width,height` como `profile_<ID>_dem.tif` sin remuestrear. Los archivos originales se atribuyen a Bello et al. bajo CC BY 4.0. Se requiere scarpkit, GeoPandas, Rasterio, NumPy, SciPy, Matplotlib y PyMuPDF.

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python examples/validation_lost_river_catalogue/compare.py --data-dir dist/validation/lost_river_catalogue
```

El programa genera `catalogue_comparison.csv`, `catalogue_profiles.csv`, `catalogue_summary.json` y la figura comparativa. Los recortes se pueden recrear con la URL y la ventana en píxeles que figuran en `dem_crops.csv`.
