# Comparación y validación de scarpkit

## Reproducción

Desde la raíz del proyecto, con Python y el entorno virtual activado:

```shell
python -m pip install -e ".[gis,dev]" openpyxl
python examples/prepare_pyosp.py
python examples/benchmark_real_dems.py
python examples/benchmark_sparta.py
python examples/benchmark_lost_river.py
python -m pytest -q
```

Los tres ejemplos escriben sus figuras y tablas CSV en `docs/`. La preparación de PyOSP descarga las trazas y lee ventanas enteras de los GeoTIFF originales en la revisión `0023c52dc7a8d0be7a10a33d5346658a76c9a346`. Comprueba el SHA-256 de los píxeles y conserva la transformación afín de cada ventana. Tras la preparación, las tres comparaciones funcionan sin conexión.

## Qué respalda cada prueba

| Pregunta científica | Evidencia disponible | Alcance |
|---|---|---|
| ¿Se muestrea correctamente el DEM? | Plano analítico y comparación con celdas de Licking y Teton | Geometría del muestreo e interpolación dentro de los recortes |
| ¿Qué error tiene la separación vertical con una referencia conocida? | 2.400 perfiles sintéticos de SPARTA | Relieves, ruido, ventanas y resoluciones del ensayo |
| ¿Otra implementación obtiene una separación parecida sobre perfiles reales? | Seis selecciones de expertos en Lost River, cinco evaluables | Una localidad, misma topografía y mismas ventanas de ajuste |
| ¿Qué precisión tengo en un sitio nuevo? | Control independiente que aporte el estudio | Depende de la adquisición, las superficies correlacionadas, la posición de la traza y la resolución |

Los ensayos externos cuantifican principalmente la separación vertical. La altura por intersección de tangentes y la pendiente máxima tienen definiciones y fuentes de error propias. [Resultados reales de Lost River](lost_river/README.md)

## Evidencia que conviene acompañar a una publicación

Conserva el perfil y la figura, el identificador del DEM o levantamiento, la unidad horizontal y vertical, la resolución y los criterios geomorfológicos con que elegiste las superficies. Para un DEM registra además el CRS, la traza, la estación y la geometría del muestreo. El informe JSON permite repetir el cálculo desde el perfil. Si la versión de trabajo incluye cambios locales, archiva esa revisión o el código usado con el estudio.

Establece la diferencia máxima relevante para la pregunta científica antes de ver el resultado. Si hay mediciones de control, compara las mismas superficies y el mismo lugar, registra el origen y la precisión del control y conserva también los perfiles que no pudieron medirse. Informa la fracción resuelta, el sesgo y los errores por resolución y tipo de relieve. Dos personas que interpretan las superficies por separado también permiten medir la variabilidad de esa elección. [Ejemplo de informe reproducible](../../docs/measurement_teton.json)

## Licking River y Teton

**Alcance del control de Teton.** La línea base de PyOSP sirve para comprobar el muestreo del relieve. No se ha verificado como traza de falla. Los 149,80 m son la separación entre dos rectas ajustadas en una posición elegida. No se pueden atribuir a la altura de un escarpe ni al desplazamiento de la falla de Teton. Para comprobar el método con una separación conocida, usa el [ejemplo sintético de 3 m](../../README.md#synthetic-example).

![Comparación de los recortes de Licking y Teton](../../docs/benchmark_comparison.png)

Los mapas muestran el DEM local, la línea base de PyOSP y la franja de scarpkit. En Licking, la línea distribuida carece de archivo de proyección. El ejemplo le asigna explícitamente EPSG:3089 según la documentación del conjunto local y la coincidencia espacial con el ráster. En Teton usa EPSG:26912. Las longitudes horizontales y las cotas se interpretan en pies en Licking y en metros en Teton, de acuerdo con los ejemplos de los autores. Los GeoTIFF locales carecen de etiqueta de unidad vertical. [Datos originales de PyOSP](https://github.com/PyOSP-devs/pyosp-case-studies)

El panel central reconstruye el contexto longitudinal del recorte. La distancia se mide desde el inicio de la línea original. Cada 200 unidades, incluida la estación central, se leen las celdas atravesadas por una sección perpendicular de 4.000 unidades. Se conservan únicamente las secciones con cobertura completa. La mediana no interviene en la línea central, que representa la media. La envolvente exterior muestra los extremos y la interior los cuartiles. La cobertura del recorte y la selección del método importan. En Licking, Zhu et al. filtraron por posición topográfica (TPI) y por pendiente para identificar terrazas. En Teton usaron el límite del macizo para definir la franja. [Método de Licking](https://yichuanzhu.com/post/pyosp_case_licking/) · [Método de Teton](https://yichuanzhu.com/post/pyosp_case_teton/)

El panel derecho compara dos lecturas del mismo terreno. Los puntos promedian las elevaciones de los centros de celda del GeoTIFF local dentro de cada intervalo transversal. La curva usa interpolación bilineal en una cuadrícula regular sobre la misma franja. El RMSE de elevación es la raíz de la media de las diferencias cuadráticas entre los dos perfiles, dando igual peso a cada intervalo emparejado. Los CSV contienen las dos medias y el número de celdas de cada intervalo.

| Lugar | Estación desde el inicio | Centro del ajuste transversal | Separación scarpkit ± 1 error estándar | Separación de las celdas al mismo centro | RMSE de elevación |
|---|---:|---:|---:|---:|---:|
| Licking | 56.116,4 ft | −1.050 ft | 63,32 ± 4,03 ft | 63,62 ft | 1,73 ft (81 intervalos) |
| Teton | 33.732,2 m | −620 m | 149,80 ± 1,20 m | 147,43 m | 3,69 m (401 intervalos) |

La flecha marca la separación de las rectas ajustadas a las dos superficies en una posición común. Se conservaron la estación y los rangos del ejemplo local. Al desplazar independientemente cada ventana en −1, 0 o +1 pasos y recalcular el centro, las nueve combinaciones producen 60,08–64,90 ft en Licking (paso de 50 ft) y 149,64–149,97 m en Teton (paso de 10 m). Son estimaciones topográficas locales. En Licking el rasgo es fluvial. Atribuir la separación a movimiento de falla requiere una interpretación geológica y superficies correlacionables. El artículo de PyOSP estudia otras franjas y los materiales consultados carecen de un valor de separación vertical para estas ventanas locales. [Zhu, Dortch, Massey, Haneberg y Curl, 2021, Geomorphology 387, 107778](https://doi.org/10.1016/j.geomorph.2021.107778)

## Control con valores publicados

![Valores de referencia publicados y calculados en 2.400 perfiles de SPARTA](../../docs/benchmark_sparta.png)

El archivo original corresponde a SPARTA v1.0.0, revisión `f69137547711a85d048f93359ae8dd953a3ec6bb`, SHA-256 del ZIP `a004756657a94901ae48d80d2aadb9416fd7621cd930af6d376ab081af2bf3c1`. Se incluyeron los ocho catálogos completos de 1 y 5 m, con 100 y 500 perfiles por combinación de tamaño y ruido, respectivamente. Para comparar magnitudes se toma el valor absoluto de la referencia. El CSV conserva también el valor publicado con signo. Los CSV originales contienen distancias y elevaciones. La referencia independiente es la columna `Scarp Height Real (m)` del libro de los autores. Su ecuación 5 mide la diferencia entre las dos superficies proyectadas al punto medio. Esa magnitud corresponde a la separación vertical de scarpkit. La altura entre cresta y pie usa otra geometría. [Catálogo de Hodge, 2018](https://github.com/mshodge/sparta/tree/f69137547711a85d048f93359ae8dd953a3ec6bb) · [Hodge et al., 2019, ecuación 5](https://doi.org/10.5194/se-10-27-2019)

Las ventanas comunes son 0–75 m y 375 m hasta la última observación (399 m o 395 m). Se comparan dos ajustes con idénticas ventanas y detección automática del centro. El CSV también incluye una estimación robusta con el centro fijado en la cresta del catálogo más la mitad de su ancho. Todos los perfiles entran en el cálculo del error, incluidos aquellos con avisos.

Se probaron el ajuste ordinario, el ajuste robusto y un filtro de mediana de cinco muestras para localizar el centro usando los perfiles impares de 1 m de cada catálogo. El filtro adicional empeoró el RMSE en los escarpes pequeños con ruido y se mantuvo el gradiente original. Los catálogos de 5 m se evaluaron después de fijar el método. Ambos grupos de resolución provienen del mismo generador sintético.

| Resolución y terreno | Perfiles | Error absoluto medio ordinario → robusto (m) | RMSE ordinario → robusto (m) |
|---|---:|---:|---:|
| 1 m, limpio | 200 | 0,058 → 0,058 | 0,072 → 0,072 |
| 1 m, con ruido | 200 | 4,229 → 1,823 | 8,043 → 3,317 |
| 5 m, limpio | 1.000 | 0,808 → 0,808 | 1,577 → 1,577 |
| 5 m, con ruido | 1.000 | 10,998 → 8,091 | 19,942 → 17,902 |

En el perfil 40 de `SC_N_LS_1`, con referencia de 34,18 m, el cálculo pasa de 95,49 a 34,20 m. El centro automático sigue a 71,5 m del punto medio del catálogo. En el perfil 237 de `SC_N_LS_5`, con referencia de 17,63 m, el ajuste robusto todavía entrega 174,26 m. La gráfica o el CSV indican que el centro está en el borde de la cara, que hay extrapolación larga y que los cambios de ventana producen entre 96,46 y 174,26 m. En la prueba a 5 m con ruido, el percentil 95 del error absoluto es 38,44 m. Estos datos miden el rendimiento de la separación sobre perfiles ya extraídos.

## Cómo leer los avisos

En ventanas con cinco o más muestras se estima una recta inicial por medianas repetidas de Siegel. El piloto usa hasta 129 puntos espaciados por índice para acotar su coste. Todos los residuos participan en la selección. Se conservan las muestras a menos de 3,5 desviaciones absolutas medianas escaladas (factor 1,4826) del residuo mediano, con un margen numérico de redondeo. El ajuste final usa mínimos cuadrados en los puntos retenidos. En ventanas de tres o cuatro muestras se conservan todas y se avisa de la limitación. Los campos `upper_fit` y `lower_fit` contienen las rectas usadas en la figura y sus recuentos.

La amplitud entre el mínimo y el máximo de hasta nueve desplazamientos (−1, 0, +1 pasos por ventana) genera un aviso si supera el 20 % de la separación nominal. El paso es la mediana del espaciado en distancia. Los desplazamientos que salen del dominio, solapan ventanas o carecen de muestras suficientes quedan fuera y se informa del número de combinaciones válidas. El usuario puede cambiar el umbral mediante `stability_tolerance`.

También se indica si la distancia proyectada supera la longitud observada de una superficie, si se excluye al menos el 20 % de una ventana, si cambia el orden de las superficies o si el centro automático cae en el borde de la cara. El aviso de sensibilidad a exclusiones se activa cuando volver a incluir los puntos mueve la separación más de dos errores estándar condicionales. Son criterios de revisión geométrica. En Teton, por ejemplo, las nueve variantes robustas quedan entre 149,64 y 149,97 m, pero la misma medición con todos los puntos da 139,16 m. En Licking se activa el aviso por proporción de puntos excluidos.

## Matemáticas e interpretación

Para las rectas superior e inferior `z = m x + b`, la separación es `Vs = |(m_u − m_l) x0 + b_u − b_l|`. El error estándar de cada recta en `x0` es `s sqrt(1/n + (x0 − media(x))² / Σ(x − media(x))²)`, con `s² = Σ(residuo²)/(n − 2)`. Se combinan ambos errores en cuadratura bajo el supuesto de independencia. Esta incertidumbre está condicionada a las ventanas y al centro elegidos. La autocorrelación espacial, el error del DEM y la elección de superficies pueden aumentar la incertidumbre real.

La altura H se calcula entre las intersecciones de la tangente más inclinada con las superficies ajustadas. Una tangente paralela a una de las superficies deja H indefinida. La pendiente máxima es el ángulo de la mayor derivada absoluta en la cara seleccionada, por lo que elevaciones y distancias deben usar la misma unidad. La dispersión gris y azul del panel transversal describe variación topográfica dentro de la franja. El error estándar de Vs describe la precisión formal de las rectas.
