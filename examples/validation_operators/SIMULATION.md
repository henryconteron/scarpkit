# Simulación de decisiones de operadores

Se usan las dos cohortes existentes de Nura (24 controles de campo) y la cohorte de Lost River (30 separaciones publicadas). Se conservan todos los casos, incluidos los que carecen de recorte o de cobertura en la sección medida. Las reglas de esta simulación fueron definidas antes de calcular sus resultados. Las cohortes ya se habían utilizado en otros contrastes de scarpkit. [Nura](PROTOCOL.md) · [Lost River](../validation_lost_river_catalogue/README.md)

## Decisiones simuladas

Los cinco operadores son reglas reproducibles. Sus diferencias ilustran la sensibilidad a decisiones plausibles. El acuerdo entre personas requiere medir con participantes independientes.

Las distancias de ventanas y centro de esta tabla se multiplican por 10 en Lost River. En Nura se usa un perfil de 16 m, un paso máximo de 0,1 m y una franja común de 0,5 m. En Lost River son 160 m, 0,3 m y 2 m, con el eje de muestreo común desplazado 1 m hacia la banda del estudio. El origen longitudinal corresponde a la posición archivada del cruce. La geometría de la banda y el punto publicado entran como datos de partida en Lost River. Las ventanas archivadas y la separación publicada se excluyen de las reglas de medición.

| Regla | Ventanas izquierda/derecha en metros de Nura | Centro | Ajuste | Cambios al redibujar (giro, traslado lateral a lo largo de la falla y ancho en Nura / Lost River) |
| --- | --- | --- | --- | --- |
| Cartográfico | −5 a −2 / 2 a 5 | Cruce | OLS | 0°, 0 / 0 m, 0,5 / 2 m |
| Próximo | −3 a −0,8 / 0,8 a 3 | Máximo gradiente absoluto suavizado en ±0,6 m | Robusto | +8°, +0,35 / +1 m, 0 / 0,5 m |
| Distal | −7 a −3,5 / 3,5 a 7 | Cruce | OLS | −7°, −0,5 / −1,5 m, 1,5 / 4 m |
| Automático | −5 a −2 / 2 a 5 | Máximo gradiente discreto de scarpkit | Robusto | +4°, −0,25 / −0,75 m, 0,25 / 1 m |
| Tramos rectos | A cada lado escoge 2–5, 3–6 o 4–7 m desde el cruce por menor RMSE de la recta | Cruce | Robusto | −4°, +0,5 / +1,5 m, 1 / 3 m |

El suavizado del operador próximo es gaussiano con sigma de 0,2 m en Nura y 2 m en Lost River. Para escoger tramos rectos se exige soporte completo y se prioriza el tramo más próximo en un empate. La ventana superior se asigna por mayor mediana de cota. Todas las reglas se abstienen si falta soporte de alguna muestra entre los límites exteriores de las ventanas, incluidos los puntos de la cara. Esta decisión conserva la misma exigencia en ambos sitios.

## Comparaciones predefinidas

- **Transecto común**. Varían ventanas, centro y tipo de ajuste.
- **Transecto redibujado**. Cambian también rumbo, posición y ancho según cada operador.
- **Solo trazado**. Se repite el criterio cartográfico sobre la geometría redibujada. Permite observar el efecto del trazado con una interpretación común. Los efectos pueden interactuar y las diferencias absolutas no son aditivas.

Se utiliza una tolerancia descriptiva de 0,20 m, tomada del piloto de Nura y aplicada también a Lost River para este ensayo. Se reportan intentos, abstenciones, diferencias emparejadas entre reglas y diferencias frente a referencias por sitio. Los conteos por pares están correlacionados dentro de cada caso. Una diferencia frente a la componente vertical de campo de Nura puede reflejar distintas estructuras o superficies. El acuerdo entre reglas también puede coexistir con una discrepancia externa compartida.

Se comparan los avisos existentes de sensibilidad de ventanas con el desplazamiento por defecto y uno explícito de 0,75 m en Nura y 7,5 m en Lost River. Ambos usan el umbral relativo existente de scarpkit. Se registran pérdidas de combinaciones como un diagnóstico propio. No se estiman parámetros de incertidumbre espacial o de centro a partir de los residuos de estas mediciones. La dispersión entre reglas representa variación de decisiones, y su amplitud depende del diseño del ensayo.

## Segunda ronda en Lost River con ventanas archivadas

Los recortes de Lost River se habían preparado alrededor de los perfiles y ventanas publicadas. Tras observar poca cobertura con el protocolo uniforme, se planteó otro ensayo alrededor de las ventanas recuperadas de las figuras publicadas. Las de Nura conservan sus reglas originales. En Lost River, el cartográfico y el automático usan esas ventanas como base. Las reglas próxima y distal trasladan cada ventana hacia o desde el cruce por el menor valor entre 20 % de su ancho y 40 % de su separación del cruce. La regla recta selecciona el menor RMSE entre el intervalo base y sus dos traslados de media amplitud. Los parámetros de trazado se mantienen. El centro del operador próximo se busca hasta 6 m, limitado por la ventana interior más cercana (mínimo un paso). El perfil abarca las ventanas más un margen de al menos 10 m a cada lado. Esta ronda mide la variabilidad alrededor de geometrías ya interpretadas en el estudio y su concordancia con los valores archivados.

## Resultados con scarpkit 0.2.0rc3.dev1

La ronda de ventanas uniformes ejecutó 810 intentos y obtuvo 335 mediciones. En Lost River solo dos perfiles permitieron comparación entre dos o más operadores en cada modo. Las ventanas uniformes excedieron a menudo el soporte de los recortes. Las cifras principales de Lost River de la tabla siguiente corresponden a la segunda ronda, en torno a ventanas archivadas. Los resultados de Nura se repiten en ambas corridas con las mismas reglas.

| Conjunto y modo | Intentos resueltos | Perfiles con pares | Pares a ≤0,20 m | Mediana de diferencia entre reglas | Diferencia absoluta media frente a la referencia |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nura, transecto común | 99/120 | 20 | 80/196 | 0,273 m | 0,606 m |
| Nura, solo trazado | 100/120 | 20 | 161/200 | 0,067 m | 0,409 m |
| Nura, redibujado e interpretado | 100/120 | 20 | 78/200 | 0,285 m | 0,579 m |
| Lost River, transecto común | 62/150 | 13 | 45/114 | 0,299 m | 0,462 m |
| Lost River, solo trazado | 50/150 | 13 | 34/76 | 0,233 m | 0,519 m |
| Lost River, redibujado e interpretado | 46/150 | 13 | 19/63 | 0,367 m | 0,580 m |

Para comparar sobre casos emparejados, se tomó la regla cartográfica sobre el transecto común como punto de partida. Se incluyó cada combinación de caso y otra regla que dio un valor en las tres modalidades. Las 79 comparaciones en Nura cambiaron, en mediana, 0,208 m al variar solo la interpretación, 0,045 m al variar solo el trazado y 0,204 m al variar ambos. En Lost River las 31 comparaciones cambiaron 0,136 m, 0,215 m y 0,395 m respectivamente. El orden depende del relieve, la geometría y las variaciones ensayadas.

En H01 todas las reglas redibujadas quedaron en 0,833–1,004 m, frente a 0,35 m de componente vertical de campo. La amplitud entre reglas fue 0,172 m. El control corresponde a un graben y la equivalencia geomorfológica entre ambas mediciones requiere revisión. En N09 los resultados oscilaron entre 0,226 y 2,216 m, frente a 0,40 m. A escala de la muestra de Nura, la regla próxima fue la de menor diferencia media frente al control en ambos grupos (0,145 y 0,212 m). Su rendimiento depende del contexto. En Lost River, la regla cartográfica parte de ventanas recuperadas de las figuras publicadas y tiene relación directa con la referencia.

### Avisos de sensibilidad

| Conjunto redibujado | Desplazamiento | Avisos entre diferencias >0,20 m | Avisos entre diferencias ≤0,20 m | Evaluaciones con menos de nueve combinaciones |
| --- | --- | ---: | ---: | ---: |
| Nura | 0,1 m | 8/71 | 5/29 | 0/100 |
| Nura | 0,75 m | 59/71 | 27/29 | 20/100 |
| Lost River con ventanas archivadas | un paso, ≈0,3 m | 6/28 | 1/18 | 0/46 |
| Lost River con ventanas archivadas | 7,5 m | 27/28 | 18/18 | 23/46 |

El desplazamiento mayor elevó el número de avisos en ambas columnas. El desempeño observado apoya usar el aviso para revisar la dependencia de las ventanas. Su utilidad para aceptar mediciones depende de la tolerancia y de la estructura. Como la evaluación enfrenta Vs del modelo con UD de campo en Nura, una diferencia incluye la posible comparación de magnitudes geomorfológicas distintas.

### Repetición en QGIS

Se seleccionó el primer escenario medido en orden de la cohorte para cada combinación de sitio y regla con transecto redibujado. QGIS 3.34.15 reprodujo **10 de 10** separaciones con una diferencia máxima de **1,24 × 10⁻⁹ m** respecto a Python. En cada caso se verificaron las cuatro exportaciones y se recalculó el valor desde el JSON. Este resultado cuantifica consistencia entre interfaces sobre entradas especificadas. El acuerdo humano sigue pendiente.

## Reproducción

Se requieren las carpetas de datos `dist/validation/nura`, `nura_holdout` y `lost_river_catalogue`, preparadas con sus respectivas guías, y scarpkit con el extra GIS. El programa verifica el SHA-256 de los recortes que procesa y registra versión, huella del módulo de cálculo y las decisiones en `intentos.csv`.

```powershell
python examples/validation_operators/simulate.py --output dist/validation/operator_simulation/fixed_windows
python examples/validation_operators/simulate.py --lost-river-archive-windows --output dist/validation/operator_simulation/published_windows
python qgis_plugin/build_zip.py
& 'C:/Program Files/QGIS 3.34.15/bin/python-qgis-ltr.bat' examples/validation_operators/check_simulated_qgis.py --attempts dist/validation/operator_simulation/published_windows/intentos.csv --output dist/validation/operator_simulation/published_windows/qgis
```

Cada ronda exporta `intentos.csv`, `casos.csv`, `pares.csv`, `resumen.json` y la figura en PNG y PDF. En la figura, el rombo representa el control publicado, el punto azul es la mediana de las reglas con resultado y la línea azul conecta sus extremos. Una fila con solo rombo carece de resultados válidos en esa ronda. El directorio `qgis` conserva las verificaciones y las exportaciones de muestra.
