# Prueba de extremo a extremo en Nura

## Piloto con operadores

El paquete conserva scarpkit `0.2.0rc3.dev7` para que los operadores utilicen la misma versión durante el piloto. Incluye diez casos codificados, la guía y las plantillas de entrega. Completa las mediciones sin consultar los resultados de diagnóstico de este repositorio. Envía los archivos a la coordinación por el canal privado acordado. [ZIP del piloto](https://github.com/henryconteron/scarpkit/releases/download/v0.2.0rc3.dev14/nura_piloto.zip) · [SHA-256 del ZIP](https://github.com/henryconteron/scarpkit/releases/download/v0.2.0rc3.dev14/nura_piloto.sha256) · [Guía para participantes](GU%C3%8DA.md)

La coordinación conserva la correspondencia de los códigos del piloto con los controles de campo y la usa al cerrar la ronda. [Protocolo y comando de evaluación](PROTOCOL.md#coordinación-del-piloto-con-la-versión-publicada) · [Evaluador](score.py)

## Cohorte y datos

El piloto amplía el ensayo desde DEM a una ruptura distinta de Lost River y Wyoming. Se usaron los modelos de fotogrametría UAV de 2018 y los controles de campo de la ruptura de 2008 en Kirguistán. El [protocolo](PROTOCOL.md) fija la selección de 12 casos en cuatro tramos antes de extraer los perfiles. Las celdas de los recortes provienen de las cuadrículas originales, en EPSG:32643, con resoluciones de aproximadamente 4 a 6 cm en la muestra. [Patyniak et al., 2024](https://doi.org/10.1029/2024TC008360) · [DSM original](https://doi.org/10.5069/G9ZW1J4C) · [Controles de campo](https://doi.org/10.5281/zenodo.17207376)

## Resultados del diagnóstico técnico

| Criterio | Centro cartografiado | Centro automático |
| --- | ---: | ---: |
| Casos medidos / seleccionados | 10/12 | 10/12 |
| Diferencia absoluta media frente a UD | 0,310 m | 0,352 m |
| Diferencia media con signo | +0,292 m | +0,339 m |
| Casos a 0,20 m o menos | 4/10 | 4/10 |

Dos casos quedaron en zonas sin celdas válidas pese a caer dentro del rectángulo de una tesela. En N11 se midieron 0,405 m frente a 0,430 m en campo. En N09 se midieron 1,081 m frente a 0,400 m. El perfil de N09 tiene varios cambios de pendiente y las ventanas fijas abarcan una zona mayor que el escalón local. La diferencia observada combina decisiones de ventanas, geometría y comparabilidad con la medición de campo. La tabla retiene los 12 casos y solo los 10 con resultado entran al cálculo de las diferencias. [Tabla completa](resultados_diagnostico.csv) · [Manifiesto de recortes](crops.csv)

QGIS 3.34.15 procesó los diez casos a partir del mismo ZIP preparado para los operadores. El complemento reprodujo los perfiles y las separaciones de la biblioteca con tolerancia numérica de 0,0000001 m y generó los cuatro archivos de salida por caso.

## Comprobación con casos reservados

Se procesaron otros doce controles, separados al menos 50 m de los antiguos por coordenada longitudinal y seleccionados antes de inspeccionar sus perfiles. Diez tenían celdas válidas. Con el centro cartografiado y las ventanas prefijadas, la diferencia absoluta media frente a UD fue de **0,525 m**. Dos casos quedaron dentro de 0,20 m. Compartir levantamiento y ruptura limita la generalización entre sitios.

| Distancia de revisión | Amplitud mediana en los 10 casos | Avisos entre los 8 con diferencia >0,20 m | Avisos entre los 2 con diferencia ≤0,20 m |
| --- | ---: | ---: | ---: |
| 0,1 m, un paso de muestreo | 0,052 m | 1 | 0 |
| 1 m | 0,454 m | 8 | 2 |

Los avisos aplican el umbral relativo del 20 % que ya usa scarpkit. La ampliación del desplazamiento revela cuánto cambia la estimación en superficies curvas. Los resultados de Nura tampoco sostienen usar 1 m como filtro de aceptación universal. Ambas distancias mantienen la misma separación nominal. [Resultados reservados](holdout_results.csv) · [Manifiesto de recortes reservados](holdout_crops.csv) · [Comparación caso a caso](window_review.csv)

## Sensibilidad de las selecciones

Se desplazó cada ventana de ajuste por separado en −1, 0 y +1 m. Para cada pareja se proyectaron las rectas en −0,5, 0 y +0,5 m respecto del cruce cartografiado. Se conservaron las 270 combinaciones calculadas, 27 en cada uno de los diez perfiles. El rango por perfil tuvo una amplitud mediana de 0,93 m. En N09 el resultado osciló entre 0,009 y 2,391 m. Estos rangos describen las consecuencias de aplicar la misma perturbación a todos los casos. La posición de los controles de campo dentro de algunos rangos puede reflejar poca capacidad de resolución cuando las rectas se extrapolan desde superficies curvas. [Rangos por caso](sensibilidad_casos.csv) · [Combinaciones completas](sensibilidad_escenarios.csv)

## Reproducción

Guarda `SlipVectors.txt` y `2008NuraRupture.zip` de Zenodo y el HTML de la [ficha de teselas](https://portal.opentopography.org/dataspace/dataset?opentopoID=OTDS.032024.32643.1), con nombre `opentopo.html`, en `dist/validation/nura`. La preparación comprueba las huellas publicadas de ambos archivos de campo. Desde la raíz, con scarpkit y sus dependencias GIS instaladas:

```sh
python qgis_plugin/build_zip.py
python examples/validation_operators/prepare_nura.py
python examples/validation_operators/prepare_nura.py --download-crops
python examples/validation_operators/run_nura.py
python examples/validation_operators/sensitivity.py
```

`run_nura.py` exporta la figura, los informes JSON y el ZIP usado en el diagnóstico técnico. `prepare_pilot.py` prepara los casos codificados para participantes y guarda el manifiesto de coordinación aparte. `sensitivity.py` usa los perfiles JSON para producir la gráfica y las dos tablas de perturbaciones. `check_qgis.py` verifica el paquete de diagnóstico con el Python de QGIS. Recibe como argumento el directorio de datos.

Para repetir la segunda cohorte, copia los archivos originales de origen al nuevo directorio de datos y ejecuta:

```sh
python examples/validation_operators/prepare_nura.py --data dist/validation/nura_holdout --exclude-near dist/validation/nura/cohort.csv
python examples/validation_operators/prepare_nura.py --data dist/validation/nura_holdout --download-crops
python examples/validation_operators/run_nura.py --data dist/validation/nura_holdout
python examples/validation_operators/window_review.py dist/validation/nura dist/validation/nura_holdout
```

## Recepción de las pruebas humanas

La simulación documentada incluye cinco reglas de interpretación y trazado en Nura y Lost River. Sus medidas, abstenciones, avisos y repetición en QGIS permiten diseñar la prueba humana con ejemplos de acuerdo y discrepancia. [Protocolo ejecutado y resultados](SIMULATION.md)

Cada operador devuelve una carpeta con su código y los archivos que indica la guía del ZIP. La coordinación reúne las carpetas y ejecuta el evaluador con su manifiesto privado según el [protocolo](PROTOCOL.md#coordinación-del-piloto-con-la-versión-publicada). El programa verifica la geometría y reproduce cada cálculo. Tabula los casos ausentes, las abstenciones, las diferencias frente a campo y el acuerdo por caso y entre pares de operadores. La comparación entre personas queda pendiente hasta recibir sus mediciones.
