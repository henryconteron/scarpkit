# DEM de demostración de scarpkit · Lost River Fault

El DEM es un recorte del GeoTIFF `DEM0.TIF` del depósito de Chelsea Scott, Simone Bello y Federica Ferrarini (2020), asociado al artículo de Bello et al. en *Scientific Data*. El recorte conserva los píxeles originales, la resolución, el valor NoData y el CRS horizontal. Se añadió información de procedencia al GeoTIFF. La referencia de separación es el valor archivado para el primer cruce del transecto 1 de ese depósito. [Depósito de Zenodo](https://doi.org/10.5281/zenodo.4247586) · [Artículo de Bello et al., 2021](https://doi.org/10.1038/s41597-021-00838-6)

## Usarlo en QGIS

1. Descomprime este paquete y carga `lost_river_dem.tif` y la capa **station_guide** de `lost_river_lines.gpkg`. Si quieres ver el recorrido completo, carga también la capa **transect**.
2. En scarpkit, selecciona el DEM, **metres** como unidad de elevación, **Band 1**, **Width 2 m** y **Step 0,2 m**.
3. En el mapa, selecciona la entidad **Station guide**. En **Fault layer** elige la capa **station_guide**, fija **Station 50 %**, **Length 20 m** y pulsa **Use selected line**. La guía sitúa la franja en el centro de los 2 m muestreados por los autores. Su geometría se derivó del transecto.
4. En el gráfico, arrastra la ventana **superior** de **1,436 a 2,461 m** y la **inferior** de **−4,683 a −2,171 m**. Fija el centro en **0 m** con **Click measurement center** y elige **Least squares** para comparar con el ajuste de los autores. El gesto tiene precisión de pantalla. Los límites exactos en `case.json` y los puntos de `profile.csv` permiten repetir el cálculo numérico.
5. Deberías ver una separación cercana a **0,45 m**, con **11/11 muestras válidas** por posición. **Export measurement** guarda el informe, la figura, el perfil y la geometría.

## Procedencia y metadatos

| Campo | Información |
|---|---|
| Lugar | Falla de Lost River, Idaho, EE. UU. Centro de referencia en −113,8327565°, 44,1125125° |
| Identificador del recorte de origen | Depósito 4247586, versión 1, `DEM/DEM0_b.7z` → `DEM0.TIF` |
| Adquisición del proyecto | Fotogrametría UAV con Structure from Motion. La colección documenta vuelos del 19 al 28 de abril de 2019 |
| Producto | Modelo digital de superficie. GeoTIFF, una banda Float32, registro de píxel por área |
| CRS horizontal y unidad | WGS 84 / UTM zona 12N, EPSG:32612, metros |
| Tamaño del píxel del archivo archivado | 0,135391446 m por 0,135379000 m |
| Referencia vertical | OpenTopography documenta alturas elipsoidales WGS 84 para la colección. La cabecera de `DEM0.TIF` solo declara el CRS horizontal |
| Unidad de la banda y NoData | Metros, escala 1, desplazamiento 0, NoData −32767 |
| Licencia de los datos | CC BY 4.0, con atribución a los autores y al distribuidor |
| Huellas y geometría | `case.json` incluye SHA-256, ventana de recorte, afín, extensión y coordenadas de la franja |

Se comprobó que el transecto cae dentro del perímetro oficial de la colección. El catálogo informa un producto ráster de 0,3 m. La demostración usa el archivo suplementario de Zenodo, cuya resolución se leyó directamente del GeoTIFF. La fecha exacta de vuelo y la exactitud vertical de este recorte requieren información adicional a nivel de archivo. [Metadatos de OpenTopography](https://doi.org/10.5069/G94M92Q1) · [Informe de adquisición y procesamiento](https://cloud.sdsc.edu/v1/AUTH_opentopography/www/metadata/ID19_Bello_metadata.pdf)

## Comparación con la referencia

| Resultado | Separación vertical |
|---|---:|
| Scott, Bello y Ferrarini, transecto 1, cruce 1 | 0,43851 m |
| scarpkit, mínimos cuadrados y centro archivado | 0,44657 m |
| scarpkit, ajuste robusto y centro archivado | 0,45335 m |

La diferencia de **0,00806 m** con mínimos cuadrados mide la concordancia de dos procedimientos sobre la misma topografía. Los autores agruparon píxeles en intervalos solapados. Scarpkit usa una cuadrícula regular con interpolación bilineal. El acuerdo en este perfil sirve para comprobar el flujo de medición. La exactitud absoluta requiere una referencia independiente.

## Regeneración y atribución

Descarga el [archivo original `FaultVerticalSeparation.zip`](https://zenodo.org/records/4247586/files/FaultVerticalSeparation.zip), instala la biblioteca con el extra `gis` y ejecuta desde el repositorio:

```sh
python examples/prepare_lost_river_demo.py FaultVerticalSeparation.zip --seven-zip 7z --output dist/lost_river_demo.zip
```

En Windows, indica la ruta a `7z.exe` si el programa no está en el PATH. El generador comprueba las huellas del depósito y del GeoTIFF antes de recortar y verifica que las celdas resultantes conserven su valor original. El informe `measurement.json` permite repetir el ajuste con `scarpkit.measure_scarp(**report["profile"], **report["parameters"])`.

Datos de demostración derivados de Scott, C., Bello, S. y Ferrarini, F. (2020), *Matlab Algorithm for Systematic Vertical Separation Measurements of Tectonic Fault Scarps*, y de la colección documentada por Bello, S., Scott, C., Arrowsmith, R. y Scott, T. (2020), *High Resolution Topography along the Lost River Valley, Idaho 2019*, distribuida por OpenTopography. [Depósito de demostración](https://doi.org/10.5281/zenodo.4247586) · [Colección topográfica](https://doi.org/10.5069/G94M92Q1) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

La revisión de procedencia siguió GeoMaster, de la biblioteca de procedimientos de Kassis, T., Agarwal, V., He, Y., Patel, D. y Brueckner, A. M. (2026). [Scientific Agent Skills](https://doi.org/10.48550/arXiv.2609.00065)
