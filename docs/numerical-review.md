# Revisión adicional del 4 de diciembre de 2026

Versión local `0.2.0rc3.dev3`. Se revisaron extracción, ajuste, propagación de incertidumbre, diagnósticos, gráficas y registros exportados. Esta revisión encontró dos fallos reproducibles que las 52 pruebas existentes no detectaban. Las cinco pruebas nuevas fallaron antes de corregirlos y pasan con las correcciones.

## Orientación de trazas curvas y unidades

La biblioteca estimaba la tangente de la traza usando una distancia máxima de cinco unidades del CRS a cada lado de la estación. Cinco pies y cinco metros definen segmentos físicos diferentes. Cerca de un cambio de dirección, convertir el mismo mapa a pies podía cambiar la orientación del transecto y las elevaciones extraídas. El complemento QGIS ya convertía esa distancia a metros.

En el caso sintético de regresión, el azimut anterior fue 107,764276° en metros y 97,294681° en pies internacionales, una diferencia de 10,469595°. Se corrigió la biblioteca para usar en ambos casos `min(5 m, 5% de la longitud de la traza)`, recortando el segmento en los extremos. Se actualizaron también las llamadas de la comparación con celdas originales para conservar la misma geometría.

Las pruebas crean archivos DEM y trazas físicamente equivalentes en metros, pies internacionales y pies de agrimensura estadounidenses. Comprueban que coinciden el azimut, las distancias y las elevaciones después de convertir unidades. Es una comprobación completa de lectura y extracción. La distancia de cinco metros es una convención operativa de orientación; su pertinencia geomorfológica debe evaluarse en la traza utilizada.

Las extracciones previas en CRS de pies cerca de curvas merecen repetirse. Los perfiles ya exportados conservan sus cotas y pueden repetirse como mediciones del perfil archivado; reproducir su extracción requiere conservar la versión y la geometría originales.

## Precisión con correlación casi perfecta

El cálculo anterior de `wᵀ C w` sumaba contribuciones positivas y negativas y limitaba a cero una varianza negativa por redondeo. Cuando el error era casi común a todo el perfil, esa cancelación podía ocultar una incertidumbre positiva muy pequeña. Con sigma 0,2 m y longitud de correlación de 10¹⁸ m, el caso de prueba devolvía cero frente a aproximadamente 1,97143 × 10⁻⁹ m. Es una prueba numérica extrema, sin proponer esa longitud como parámetro realista de un levantamiento.

Se conserva exactamente el modelo exponencial. Para errores normalizados ordenados en distancia, se escribe

\[
e_i=\rho_i e_{i-1}+\eta_i,\qquad
\rho_i=\exp[-(x_i-x_{i-1})/L],
\]

con innovaciones independientes, \(\operatorname{Var}(e_0)=1\) y \(\operatorname{Var}(\eta_i)=1-\rho_i^2\). Definiendo hacia atrás \(b_{n-1}=w_{n-1}\) y \(b_i=w_i+\rho_{i+1}b_{i+1}\), resulta

\[
\operatorname{Var}\left(\sum_i w_i e_i\right)
=b_0^2+\sum_{i=1}^{n-1}(1-\rho_i^2)b_i^2.
\]

Se multiplica por sigma² para obtener la varianza dimensional. Todos los términos son no negativos. `expm1` evalúa la pequeña diferencia `1-rho²` sin restar números casi iguales. Se mantiene el coste lineal y se aplica la misma recurrencia a los pesos de pendiente usados en el modelo del centro.

Tres nuevas pruebas comparan con una matriz de covarianza completa evaluada independientemente, con longitudes 10¹², 10¹⁶ y 10¹⁸. Las pruebas anteriores de espaciado irregular, muestras excluidas, transformación de coordenadas y propagación conjunta siguen pasando.

## Interpretación de las gráficas

La banda del perfil representa la media ± una desviación estándar de las elevaciones muestreadas dentro de la franja. Describe variación del relieve y puede incluir variación del error de elevación. Por sí sola no estima el error de la media ni la incertidumbre de Vs. Se aclararon la leyenda y la descripción inicial del proyecto.

El error residual del ajuste, el modelo espacial y el modelo combinado de centro siguen siendo resultados distintos, condicionados por sus hipótesis y parámetros. Ninguno garantiza que se hayan correlacionado las superficies geológicas correctas.

## Comprobaciones

- 57 pruebas del código fuente aprobadas, incluidas cinco nuevas regresiones. Las tres advertencias corresponden a DEM sintéticos sin etiqueta de unidad vertical y comprueban el comportamiento documentado.
- Las mismas 57 pruebas aprobadas después de instalar el wheel en el entorno de auditoría y ejecutarlas en modo aislado.
- Las comparaciones automáticas de celdas originales de Licking y Teton siguen dentro de sus tolerancias anteriores.
- Análisis estático y comprobación del formato de los cambios sin incidencias.
- QGIS 3.34.15 en Windows, con el ZIP recién construido. Medición sintética de 3,00 m, Teton de 149,80 m y Lost River de 0,44657 m; se verificaron CSV, JSON, PDF y GeoPackage.
- Repetición de 2.000 simulaciones gaussianas con covarianza conocida. El modelo espacial correcto mantuvo cobertura del 94,95% para el intervalo nominal del 95%. Esta cobertura corresponde al escenario simulado con superficies planas y geometría fija.
- Seis escenarios del centro con 150.000 realizaciones por escenario. La desviación combinada calculada coincide con la simulada dentro del 1% en todos ellos.

Los paquetes y resultados de esta revisión se conservan localmente en `dist/numerical-audit/`. Las validaciones de incertidumbre guardan sus salidas en la subcarpeta `docs/`, conservando las salidas históricas de las versiones anteriores.

## Alcance científico pendiente

Esta revisión mejora la corrección del software bajo los modelos declarados. No añade controles de campo independientes, operadores humanos ni calibración de la incertidumbre total para nuevos sitios. Las limitaciones de interpretación geomorfológica, error espacial del DEM y comparación de la misma magnitud física permanecen documentadas. La altura por intersección de tangentes y la pendiente máxima requieren evaluación específica frente a controles de campo y a la resolución del perfil.
