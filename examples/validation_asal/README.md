# Verificación desde el DEM original de Asal, Yibuti

La prueba usa la falla F7 del estudio de Giampietro et al. (2025). El DEM original del IGN francés tiene píxeles de 10 m en EPSG:32638. El suplemento contiene la topografía de cada perfil como curva vectorial. El mapa A2 de la página 7 de `Fault_F7_Synthesis.pdf` permite ubicar aproximadamente los transectos etiquetados. [Artículo](https://doi.org/10.1016/j.jsg.2025.105393) · [Depósito de Zenodo](https://doi.org/10.5281/zenodo.14676843)

Se probaron ocho perfiles con etiquetas legibles en el mapa. Se calibraron los ejes del mapa por sus graduaciones UTM. La posición se refinó minimizando diferencias de elevación en los extremos de la curva, hasta 135 m en cada coordenada y ±13° de rumbo. La sección entre 420 y 1.280 m quedó reservada para verificar la trayectoria reconstruida y debía tener un RMSE de elevación de 5 m o menos. Las coordenadas refinadas pueden diferir de las trazas exactas de los autores.

Siete perfiles pasaron el control. El RMSE de elevación en las secciones reservadas estuvo entre **0,77 y 1,76 m**. En esos siete, scarpkit dio diferencias absolutas medias de **0,204 m en separación vertical** entre el DEM y la curva archivada, usando las mismas ventanas de mínimos cuadrados y el mismo centro. La diferencia máxima fue **0,520 m**. El perfil 130 se conserva como abstención porque solo se pudo leer una marca de elevación en su PDF. [Tabla por perfil](asal_comparacion.csv) · [Elevaciones emparejadas](asal_perfiles.csv)

Las separaciones de la tabla se calcularon con scarpkit sobre ambas curvas, con ventanas de 100–400 m y 1.320–1.620 m. El centro proviene de la pendiente máxima entre las ventanas en la curva archivada. Este contraste evalúa la reconstrucción del perfil desde el DEM original y el efecto de las diferencias de muestreo sobre la separación a igual geometría. El catálogo de Auto_Throw calcula desplazamientos con ventanas y selección de escarpes propias. La precisión respecto a esos desplazamientos requiere un emparejamiento por estructura y perfil.

Para reproducir, extrae los archivos del depósito al directorio indicado en `--data`. El programa comprueba la proyección y la resolución del ráster. Se requiere scarpkit, Rasterio, SciPy, NumPy, Matplotlib y PyMuPDF.

| Archivo | Miembro del archivo ZIP | SHA-256 |
| --- | --- | --- |
| `AsalDEM_UTM38N.tif` | `DEMs_part2.zip`, `AsalRift_DEM/AsalDEM_UTM38N.tif` | `acbb815963158fe43c36171dbb41440d1086977d1987a38aa7e818ee24ef1cd2` |
| `Fault_F7(A1_2_4)_Profiles_clean.pdf` | `Analysis_outputs.zip`, `Analysis_outputs/Fault_F7_Profiles/Fault_F7(A1_2_4)_Profiles_clean.pdf` | `90e62e8136c050b0713637a62240723634727003917dcb7d7be0fa6966499399` |
| `Fault_F7_Synthesis.pdf` | `Results_outputs.zip`, `Results_outputs/Fi_Synthesis/Fault_F7_Synthesis.pdf` | `08564b3ca572e42ed2b2aecc2f8b2d8774f058bfbac570a88851b7ffe91c6fe9` |

```sh
python examples/validation_asal/compare.py --data dist/validation/auto_throw
```
