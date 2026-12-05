# Prueba de scarpkit entre operadores

## Diseño previo a la extracción

La comparación de Nura usa el DSM original de OpenTopography y las observaciones de campo de Patyniak et al. En campo se midió la componente vertical local `UD`. Su comparabilidad con la separación topográfica depende de que el transecto atraviese la misma estructura y las mismas superficies. La tabla publicada también contiene graben y fisuras. En esos casos una sola diferencia de cotas puede representar otro objeto geomorfológico. [Artículo](https://doi.org/10.1029/2024TC008360) · [Controles de campo y trazas](https://doi.org/10.5281/zenodo.17207376) · [DSM](https://doi.org/10.5069/G9ZW1J4C)

Se evalúan cuatro tramos de 1,5 km según la coordenada longitudinal tabulada. En cada tramo se ordenan los controles por esa coordenada. Se eligen hasta tres controles en los centros de tres bloques de rango de igual tamaño. Son elegibles observaciones con UD positiva y rumbo y posición finitos, excluyendo clastos rotos y subsidencia. La traza cartografiada más cercana debe quedar a 1,5 m o menos. Se exige un solo cruce cartografiado hasta 6 m a cada lado del centro y una tesela que cubra un cuadrado de 24 m alrededor del control. Se conserva el resultado de cada caso elegido, incluida cualquier abstención técnica o geomorfológica.

Se fija una sección de 16 m, ortogonal al rumbo de campo, centrada en el cruce con la traza cartografiada. La franja de 0,5 m se interpola bilinealmente con separación máxima de 0,1 m, sobre píxeles nativos. Una corrida diagnóstica usa el centro cartografiado, ventanas de 2 a 5 m en ambos flancos y mínimos cuadrados. Su objetivo es probar la cadena completa y medir sensibilidad a una elección fija. Sus resultados quedan fuera del paquete que se comparte con operadores.

Para la comprobación adicional se repetirán los criterios de selección excluyendo cualquier control que quede a menos de 50 m de un caso de la primera cohorte, medidos por la coordenada longitudinal publicada. Se aplica el mismo diagnóstico y se comparan perturbaciones de ±0,1 m y ±1 m en las ventanas con el centro fijo. La prueba registra sensibilidad y diferencia frente a UD sin calibrar los ajustes con esos valores. Ambas cohortes pertenecen a la misma ruptura y al mismo levantamiento.

## Acuerdo entre personas

Se propone un piloto con tres operadores humanos, que midan todos los casos por separado, una sola vez, con el mismo paquete y sin consultar referencias ni resultados ajenos. Se registra versión de QGIS, experiencia, tiempo de instalación y resolución o abstención por caso. La guía de transecto y sus parámetros se mantienen fijos. Cada persona elige las superficies y el centro y guarda el JSON original del complemento. Esto mide variabilidad de interpretación con transectos fijos. Una segunda ronda con diseño libre permitiría medir también la variabilidad de trazado.

El piloto usa 0,20 m como tolerancia de comparación de campo y de diferencia entre dos personas. Es un umbral operativo para este ejercicio. Cada estudio debe elegir su tolerancia según su objetivo y la precisión de su referencia. Para cada sector se registran proporción resuelta, sesgo, error absoluto medio, proporción dentro de tolerancia y distribución de diferencias absolutas emparejadas entre personas. Se conserva la clasificación de comparabilidad geomorfológica registrada antes de abrir las referencias. Un caso con varias estructuras plausibles o superficies sin correlación debe quedar como abstención razonada. La prueba humana queda abierta hasta recibir las exportaciones.

## Coordinación del piloto con la versión publicada

Entrega el mismo `nura_piloto.zip` a los tres operadores. El paquete contiene los diez recortes con cobertura de la cohorte original, códigos nuevos en orden aleatorio y el ZIP de QGIS de la versión que se evalúa. Conserva `coordinacion_casos.csv` por separado. La tabla enlaza los códigos con los controles publicados. Las coordenadas de los datos permiten identificar el sitio, de modo que se solicita que los participantes se abstengan de consultar las referencias y que anoten cualquier conocimiento previo de los casos.

Antes de iniciar, registra la versión y el SHA-256 del ZIP, el plazo y el canal privado de entrega. Asigna códigos a los participantes y mantén sus datos de contacto separados de las mediciones. Aclara que se publicarán resultados del piloto resumidos y acuerda con ellos cualquier uso de notas textuales o identificación. Guarda los archivos originales. Si una persona solicita aclaraciones de procedimiento, comparte la misma aclaración con el grupo antes del cierre sin orientar la elección de superficies o centro.

En el resumen principal, registra cuántos de los diez casos tienen tres mediciones válidas y cuántos de esos casos tienen un rango entre operadores de hasta 0,20 m. Presenta también el número que cumple ambas condiciones sobre el total de diez. Conserva los casos con solo dos valores y sus diferencias en la tabla descriptiva. Los pares de un mismo caso comparten mediciones y se interpretan como observaciones relacionadas. Compara aparte con la componente de campo. Describe los problemas de cobertura, de interpretación y de instalación, y cualquier desviación acordada antes de examinar las referencias. La muestra sirve para diagnosticar el flujo con transectos fijos en Nura. Una decisión de versión estable debe tomar en cuenta las causas de las discrepancias y el alcance de uso que se quiera declarar.

Para generar el paquete desde los datos de la cohorte y el ZIP descargado de GitHub:

```sh
python examples/validation_operators/prepare_pilot.py --plugin ruta/scarpkit-qgis-0.2.0rc3.dev7.zip --output dist/piloto-nura
```

Después del cierre, coloca las carpetas con los códigos de operador en `entregas` y usa la misma versión de scarpkit que contiene el paquete:

```sh
python examples/validation_operators/score.py entregas --crops dist/piloto-nura/coordinacion_casos.csv --output evaluacion_nura
```

`intentos.csv` conserva cada intento, `casos.csv` recoge el número de medidas válidas y el rango por caso, `pares.csv` detalla las diferencias entre personas y `resumen.csv` agrupa por sector. Las tablas de trabajo pueden contener observaciones de participantes y sirven para preparar el resumen público.
