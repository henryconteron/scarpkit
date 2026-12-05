# Comparación técnica de scarpkit con herramientas de escarpes y desplazamientos

Revisión del 4 de diciembre de 2026. scarpkit examinado en `0.2.0rc2`, revisión `c741d5aeff1018b42fe41cff378433caa964c3f6`.

## Resultado para el proyecto

Scarpkit tiene una base funcional para medir separación vertical con interpretación de superficies, revisión gráfica, QGIS y un informe reproducible. La mayor oportunidad científica está en mejorar la estimación de incertidumbre, comprobar la validez de las superficies y conservar la ambigüedad de las soluciones. La evidencia actual permite proponer esas mejoras. Una comparación controlada de las herramientas completas sobre los mismos datos sigue pendiente.

La selección de herramientas se hizo por cercanía al cálculo de separación vertical y por utilidad para una futura ampliación. Se consultaron artículos originales, depósitos de autores y cuatro repositorios con revisión fija. Se inspeccionó el código de Auto_Throw, SPARTA, MCSST, FaultVerticalSeparation y la aplicación de LaDiCaoz. Para 3D_Fault_Offsets se revisó el artículo original. Las pruebas de esta revisión ejecutan únicamente el detector de SPARTA y scarpkit. Los hallazgos sobre Auto_Throw y MCSST incluyen comprobaciones algebraicas independientes de expresiones de su código. Sus interfaces completas de MATLAB y Jupyter quedaron sin ejecutar.

Los resultados reproducibles están en [el programa de comparación](../examples/validation_methods/compare.py) y [su salida numérica](../examples/validation_methods/results.json). Las copias de lectura de terceros permanecen en `dist/tool_comparison`. Se conservaron versiones concretas para que los hallazgos puedan revisarse aunque cambien los proyectos.

## Qué mide cada herramienta

| Herramienta | Magnitud y procedimiento | Capacidad que conviene estudiar para scarpkit |
| --- | --- | --- |
| scarpkit 0.2.0rc2 | Dos rectas de superficies, separación vertical en un centro y error estándar condicional. Ajuste robusto opcional | Trazabilidad del resultado, control de cobertura y revisión desde QGIS |
| FaultVerticalSeparation | Ajuste lineal de ambas superficies y proyección a la ubicación elegida de falla | Reproducción de una interpretación experta sobre topografía real |
| SPARTA | Filtrado, detección por umbrales, ajuste y morfometría de perfiles | Exploración de parámetros, perfiles por lotes y evaluación con sintéticos |
| MCSST | Regresiones de superficies y cara, geometría de falla y simulación de deslizamiento | Distribuciones de posición, buzamiento y edad |
| Auto_Throw | Segmentación lineal, selección de superficies/caras y agrupación de soluciones | Varias hipótesis de escarpe y barrido de segmentaciones |
| LaDiCaoz v2.2 | Reconstrucción de marcadores mediante desplazamiento y estiramiento de perfiles | Retrodesplazamiento visual y selección ciega |
| 3D_Fault_Offsets | Marcadores 3D proyectados al plano de falla | Geometría tridimensional e incertidumbre de posición y orientación |

Las referencias y revisiones de cada fila se detallan a continuación.

## Primero hay que igualar la magnitud física

En scarpkit se calcula

\[
V_s(x_0)=|\hat z_u(x_0)-\hat z_l(x_0)|.
\]

Si las dos superficies originales eran paralelas con pendiente \(m\), un desplazamiento de componentes \((\Delta x,\Delta z)\) produce

\[
V_s=|\Delta z-m\Delta x|.
\]

Por ello, la separación vertical topográfica puede diferir de la componente vertical del desplazamiento cuando hay pendiente y movimiento horizontal. Para un deslizamiento de magnitud \(D\) sobre una falla de buzamiento \(\delta\), la componente vertical tiene magnitud \(|D\sin\delta|\). La conversión exige fijar convenciones, dirección del movimiento y geometría de los marcadores. Las comparaciones deben identificar cuál de estas cantidades publica cada autor.

También hay diferencias entre altura por tangente, separación entre rectas, anchura entre rupturas de pendiente y pendiente máxima. En nuestro catálogo sintético anterior se usaron los perfiles y valores conocidos de SPARTA, con ventanas de scarpkit. Ese ensayo cuantifica el error de scarpkit respecto de la referencia del generador. Una comparación directa con las predicciones del algoritmo SPARTA requiere ejecutar además su detector, filtros y selección de parámetros. [Ensayo sintético existente](../examples/data/README.md)

## FaultVerticalSeparation de Scott, Bello y Ferrarini

La herramienta construye perfiles y proyecta las rectas de las superficies al lugar de falla elegido. Su depósito ofrece un ejemplo real de Lost River. Es la comparación más cercana al estimador principal de scarpkit. [Depósito original](https://doi.org/10.5281/zenodo.4247586)

En `line_fitting.m` se usan ecuaciones normales con inversión explícita y diferencias firmadas de las predicciones. La localización y los intervalos dependen de selecciones del operador. Scarpkit usa coordenadas centradas para el ajuste y conserva intervalos, centro, exclusiones y parámetros en JSON. Su modo OLS permite reproducir el ajuste con todos los puntos. La elección de superficies sigue necesitando interpretación geológica en ambas herramientas. [Código examinado](https://github.com/cpscottasu/FaultVerticalSeparation/blob/78ab01cba72fd11f6a189c251b1872ceacc55b85/CALCULATE_SCARP_HEIGHT/line_fitting.m)

El ensayo previo con cinco selecciones resolubles del ejemplo archivado dio una diferencia absoluta media de 0,0031 m con OLS y geometría publicada. La sexta selección se conserva con muestras insuficientes. Esto respalda compatibilidad del cálculo sobre esos perfiles. [Resultados y alcance](../examples/data/lost_river/README.md)

## SPARTA de Hodge y colaboradores

El artículo describe detección de cresta y base mediante pendiente y derivada de pendiente, filtrado y búsqueda de parámetros. Reconoce sensibilidad a umbrales, filtros, resolución y rasgos ajenos al escarpe. La anchura depende especialmente de localizar bien cresta y pie. La configuración descrita trata un escarpe compuesto como uno solo. Estas son limitaciones del método que conviene ensayar en scarpkit. [Artículo original](https://doi.org/10.5194/se-10-27-2019)

### Hallazgo reproducido en el código inspeccionado

La revisión `d64197d` calcula `dzdx` a partir de diferencias de elevación entre filas, sin dividir por el incremento en distancia. Después compara ese valor con la tangente del umbral angular. Se pierde la consistencia dimensional para espaciados diferentes de una unidad. [Función inspeccionada](https://github.com/mshodge/sparta/blob/d64197d4f141269ef011525a78da5acde9d04aca/scripts/find_scarp.py)

Ejecuté esa función sin modificarla sobre una cara planar de 20° con umbral de 30° y el mismo terreno a dos espaciados. A 1 m quedaron cero muestras marcadas. A 5 m quedó una muestra marcada y cresta y base en 105 m. Las diferencias usadas como pendiente pasaron de 0,364 a 1,820. La prueba confirma el problema en esa función y revisión. El efecto sobre todo el catálogo y las versiones archivadas requiere otra ejecución.

Scarpkit calcula el gradiente con las distancias explícitas. Para diferenciarlo conviene verificar invariancia frente a unidades, espaciado irregular y densificación, además de ofrecer anchura y segmentación solo con definiciones evaluadas.

## MCSST de Wolfe y colaboradores

MCSST usa selección gráfica de componentes, regresión y Monte Carlo para obtener deslizamiento, componentes y tasas cuando existen edades. Permite incorporar distribuciones de buzamiento y posición. El artículo ya describe integración con QGIS y Jupyter. También señala dificultades en pendientes cóncavas o complejas. Por ello, incorporar QGIS en scarpkit es una ventaja práctica cuyo valor debe medirse en facilidad y reproducibilidad de uso. [Artículo original](https://doi.org/10.5194/esurf-8-211-2020)

### Hallazgo algebraico en el notebook revisado

En `MCSST_jupyternotebook_revised.ipynb`, las pendientes y las ordenadas se muestrean con llamadas normales separadas y posteriormente con elecciones independientes. Esa construcción pierde su covarianza de regresión. [Revisión inspeccionada](https://github.com/wolfefranklin/MCSST_2019/tree/ac2ba7fc2fed1e1321029ea253f7914963cd840b/JupyterNotebook)

Para una recta \(z=b+mx\), la varianza de predicción incluye

\[
\operatorname{Var}(\hat z(x_0))=
\operatorname{Var}(b)+x_0^2\operatorname{Var}(m)
+2x_0\operatorname{Cov}(b,m).
\]

El ejemplo controlado usa 101 posiciones entre 100 y 200 m y desviación residual de 0,1 m. En 150 m, la desviación de predicción es 0,00995 m con covarianza y 0,07308 m al asumir independencia. La razón es 7,34. Centrar las coordenadas devuelve el valor correcto. La dirección y magnitud del cambio dependen de la geometría, por lo que este factor caracteriza el ejemplo. El flujo completo del notebook quedó sin ejecutar.

Una futura simulación de scarpkit debería muestrear los coeficientes conjuntamente o remuestrear bloques de observaciones, y comprobar que trasladar el origen de coordenadas conserva los resultados.

## Auto_Throw de Giampietro y colaboradores

El depósito contiene código, DEM y salidas del estudio. El núcleo inspeccionado usa `findchangepts` con ajuste lineal para distintos umbrales, restricciones de pendiente y longitud, tripletas superficie–cara–superficie y agrupación de soluciones por posición y magnitud. La rutina de Monte Carlo utiliza 10.000 realizaciones, perturbaciones de elevación, posición sobre la cara y buzamiento. [Depósito original y código](https://doi.org/10.5281/zenodo.14676843)

### Inconsistencia dimensional de la incertidumbre

En `M2_site_offsets.m`, función local `Lin_Reg`, línea 1321 del archivo extraído, `sigma_b` recibe la expresión de la **varianza** de la ordenada. La rutina `MC_Offset_Complete` utiliza ese valor como escala de una normal. La misma expresión aparece en las variantes mediana y moda del ZIP verificado con MD5 `d051be22c7d691e20d29146334e08ad2`.

En el ejemplo algebraico con posiciones de 0 a 10 y error de elevación de 0,1, la expresión vale 0,003182 y su raíz vale 0,056408. Multiplicar todas las longitudes por diez multiplica la expresión por cien, mientras que una desviación estándar debe multiplicarse por diez. Es una inconsistencia verificable de la expresión y su uso en esa distribución. Existen recortes adicionales de la escala y más perturbaciones en la rutina. Cuantificar su efecto en las incertidumbres finales publicadas requiere ejecutar el flujo completo con MATLAB.

Scarpkit podría aprovechar el concepto de varias segmentaciones admisibles, conservando cada hipótesis y sus motivos de aceptación. Las repeticiones de un algoritmo sobre la misma topografía comparten información. Un conjunto de segmentaciones requiere justificar sus pesos antes de interpretarlo como una distribución probabilística.

## LaDiCaoz v2.2

El repositorio de Zielke ofrece una aplicación MATLAB para desplazamientos horizontales y verticales. Se inspeccionó el código XML dentro de `LaDiCaoz_2v2.mlapp`, revisión `89a433d`. En el callback `Findoffsets_ButtonPushed`, la búsqueda recorre traslación horizontal, vertical y estiramiento, minimizando una suma de distancias a puntos próximos del otro perfil. `BackslipDEM_ButtonPushed` genera una reconstrucción topográfica. [Repositorio del autor](https://github.com/OlafZielke-EQ/LaDiCaoz_v2/tree/89a433db5ce8c38dce9948286f55ad1bb8bb74ee)

Ese procedimiento exige correlacionar el mismo marcador y controlar el solapamiento. La función de ajuste, los límites de búsqueda y la posibilidad de deformación o erosión del marcador pueden cambiar la solución. Son cuestiones que merecen pruebas, cuya magnitud quedó sin cuantificar aquí. Su reconstrucción visual y la opción de medición ciega ofrecen ideas aplicables a scarpkit. Incorporar desplazamiento lateral requeriría otro estimador y un catálogo de validación propio. [Publicación de la versión 2](https://doi.org/10.1002/2015GC006033)

## 3D_Fault_Offsets de Stewart y colaboradores

El artículo describe nueve rasgos geométricos, ajustes de líneas 3D y sus intersecciones con un plano de falla. Propaga fuentes de incertidumbre de DEM, puntos y geometría de falla mediante Monte Carlo. Su evaluación abarca 88 marcadores. Los autores reconocen sensibilidad a la longitud seleccionada, erosión y preservación diferencial. Algunos pequeños desplazamientos verticales resultan poco resueltos. [Artículo original, método y limitaciones](https://doi.org/10.1002/2017JB014863)

Se revisó la descripción publicada. El código ejecutable y sus resultados quedaron sin reensayar. Para scarpkit, la lección es conservar la incertidumbre del plano de falla y la correspondencia del marcador cuando se amplíe a 3D. La calidad de un intervalo depende de su calibración frente a controles independientes.

## Limitación propia reproducida en scarpkit

El error estándar actual supone residuos independientes con centro, muestras y ventanas fijados. El cálculo centrado incorpora la covarianza de pendiente y ordenada para predecir cada superficie. La dependencia entre observaciones vecinas queda fuera de ese modelo.

Construí un perfil con 81 observaciones originales y añadí puntos por interpolación lineal. Las ventanas, el centro, el método OLS y la información original se conservaron.

| Espaciado | Muestras en ventana superior | Separación | Error estándar condicional |
| --- | --- | --- | --- |
| 1 m | 21 | 6,20170 m | 0,10096 m |
| 0,1 m | 201 | 6,22531 m | 0,03159 m |

El error estándar se redujo por un factor de 3,20. La pequeña variación de separación procede del cambio de ponderación al añadir puntos. La precisión de la adquisición conserva su información original. Esta prueba respalda priorizar el tratamiento de correlación y soporte del DEM. La limitación del SE ya se declara en el proyecto. [Prueba y resultados](../examples/validation_methods/results.json)

La extracción de franjas, la integración con QGIS, el ajuste robusto y Monte Carlo tienen precedentes en este conjunto de herramientas. La diferenciación defendible de scarpkit puede venir de combinarlos en un flujo reproducible y demostrar mejores decisiones de aceptación o revisión con controles independientes. Para extracción de franjas también existe PyOSP. [PyOSP y sus datos](../examples/data/README.md)

## Mejoras priorizadas y pruebas de aceptación

| Prioridad | Mejora propuesta | Prueba necesaria antes de anunciarla |
| --- | --- | --- |
| 1 | Incertidumbre que considere correlación espacial y soporte original. Evaluar remuestreo por bloques o un modelo explícito de covarianza | Reinterpolar la misma información conserva la incertidumbre dentro de una tolerancia declarada. Evaluar cobertura de intervalos sobre sintéticos correlacionados y controles reservados |
| 2 | Incorporar incertidumbre de centro y posición de traza, con coeficientes conjuntos | Trasladar el origen y convertir unidades conserva la distribución equivalente. Si las pendientes son iguales, mover el centro conserva Vs |
| 3 | Diagnóstico de superficies curvas, exclusiones influyentes y extrapolación | Ensayar curvatura, vegetación, pendientes cóncavas y superficies incorrectamente correlacionadas. Tabular falsos avisos, errores sin aviso y abstenciones |
| 4 | Conservar varias segmentaciones y centros posibles | Comparar escarpes simples, múltiples y erosionados con interpretaciones expertas reservadas. Mostrar soluciones alternativas y sus criterios |
| 5 | Sesiones por lotes con revisión, reanudación y exportaciones comparables | Recuperar exactamente cada sesión y conservar casos fallidos. Medir tiempo y acuerdo entre operadores cuando haya participantes |
| 6 | Deslizamiento y tasas con geometría de falla y edades explícitas | Validar contra casos analíticos y referencias que publiquen la misma magnitud. Ensayar denominadores próximos a cero y distribuciones multimodales |

Para comparar rendimiento entre programas completos hay que congelar sus versiones y parámetros, usar las mismas magnitudes, conservar todas las abstenciones, separar ajuste de parámetros y evaluación reservada, y reportar error absoluto, sesgo, colas, cobertura de intervalos y tiempo de revisión. Los ensayos reales existentes de scarpkit aportan controles para diseñar esa evaluación. [Auditoría y límites actuales](release-audit.md)

## Reproducción de esta revisión

Con scarpkit instalado en el entorno, se requieren NumPy y pandas. Clonar los repositorios públicos en los siguientes destinos y seleccionar las revisiones que registra `results.json`.

```sh
git clone https://github.com/mshodge/sparta.git dist/tool_comparison/sparta_git
git clone https://github.com/wolfefranklin/MCSST_2019.git dist/tool_comparison/MCSST_2019_git
git clone https://github.com/cpscottasu/FaultVerticalSeparation.git dist/tool_comparison/FaultVerticalSeparation_git
git clone https://github.com/OlafZielke-EQ/LaDiCaoz_v2.git dist/tool_comparison/LaDiCaoz_v2_git
```

Guardar el ZIP original de Auto_Throw en `dist/validation/auto_throw/Auto_Throw_code_2025.zip` y extraer `Auto_Throw_functions/M2_site_offsets.m` del ZIP, conservando su contenido, como `dist/tool_comparison/auto_throw/M2_site_offsets.m`. El miembro puede incluir una carpeta raíz adicional. El programa comprueba las revisiones Git y el MD5 publicado del ZIP. Después ejecutar

```sh
python examples/validation_methods/compare.py
```

Las hipótesis y comprobaciones matemáticas de esta revisión son elaboración propia. Los hallazgos permanecen asociados a los archivos y revisiones indicados. La revisión técnica y sus ensayos se realizaron con asistencia de IA y quedan disponibles para inspección y repetición.
