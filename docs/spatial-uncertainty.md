# Incertidumbre espacial del perfil

La versión de desarrollo `0.2.0rc3.dev0` añade un modelo opcional de errores correlacionados para la separación vertical. Se ofrece en Python, CSV y QGIS. El informe conserva sus parámetros para repetirlo. El error estándar residual se mantiene en `uncertainty`. El nuevo resultado se guarda en `spatial_uncertainty.standard_error` y se identifica como desviación del modelo espacial en la gráfica.

Desde `0.2.0rc3.dev1`, el parámetro adicional `center_sigma` permite propagar una posición normal independiente y su interacción con las pendientes. El resultado combinado se guarda en `center_uncertainty`. [Modelo del centro](center-uncertainty.md)

## Parámetros del estudio

`elevation_sigma` es la desviación estándar marginal del error de elevación del **perfil analizado**. `correlation_length` es la distancia a la que la correlación exponencial cae a aproximadamente 0,368. Se expresan en la misma unidad lineal que distancia y elevación.

Ambos parámetros deben justificarse a partir de controles de precisión, réplicas o un análisis espacial de errores del levantamiento. La resolución de píxel, el RMSE de una adquisición y la longitud de correlación describen cantidades diferentes. Si se analiza el promedio de una franja, la desviación requerida corresponde al promedio del perfil y su covarianza. El número de muestras interpoladas dentro de la franja puede compartir celdas originales.

El modelo se activa al proporcionar ambos parámetros. Python permite sigma cero. En QGIS ambos valores cero desactivan el modelo y ambos valores positivos lo activan. Una configuración incompleta impide exportar hasta que se complete o desactive.

## Cálculo

Se modelan los errores mediante

\[
C_{ij}=\sigma_z^2\exp(-|x_i-x_j|/L).
\]

Esta es la covarianza exponencial, equivalente al núcleo Matérn con parámetro de suavidad 0,5. Se asume estacionaria y homogénea sobre las posiciones del perfil. [Referencia del núcleo](https://scikit-learn.org/stable/modules/generated/sklearn.gaussian_process.kernels.Matern.html)

Para cada superficie, la predicción OLS en el centro es una combinación de cotas con pesos

\[
a_i=\frac{1}{n}+\frac{(x_0-\bar x)(x_i-\bar x)}{\sum_j(x_j-\bar x)^2}.
\]

Los pesos de ambas ventanas se concatenan con signos opuestos en un vector \(w\). La varianza del estimador de separación firmada es

\[
\operatorname{Var}(\widehat{\Delta z})=w^\mathsf{T} C w.
\]

Así se conserva la covarianza de pendiente y ordenada y la covarianza entre ventanas. Un error casi común a todo el perfil puede cancelarse al restar superficies. Una mayor longitud de correlación puede reducir la incertidumbre de la diferencia cuando domina ese componente común.

El código evalúa la forma cuadrática por una recurrencia de coste lineal con posiciones ordenadas. Las pruebas la contrastan con una matriz completa, incluyendo espaciado irregular, cotas ausentes y muestras excluidas por el ajuste robusto.

Desde `0.2.0rc3.dev3` se usa una suma de contribuciones no negativas de innovaciones independientes para evitar cancelación numérica cuando la correlación es casi perfecta. El modelo de covarianza permanece igual. [Derivación y pruebas del cambio](numerical-review.md)

## Uso

Este ejemplo usa parámetros hipotéticos de una simulación. Para un levantamiento real hay que sustituirlos por valores respaldados por el estudio.

```python
import scarpkit as sk

metrics = sk.measure_scarp(
    distance, elevation,
    upper_range=(-32, -12), lower_range=(12, 32),
    scarp_center=0,
    elevation_sigma=0.12,
    correlation_length=4.0,
)
print(metrics.spatial_uncertainty.standard_error)
```

Al usar `measurement_record`, pasar los mismos parámetros y registrar su procedencia en `notes`. En el comando CSV se añaden `--elevation-sigma 0.12 --correlation-length 4`. En QGIS se configuran **Profile error SD (m)** y **Correlation length (m)**. Las exportaciones incorporan el modelo al JSON y tres campos al GeoPackage, `spatial_sd_m`, `elevation_sigma_m` y `correlation_length_m`.

## Pruebas realizadas

El programa `python examples/validate_spatial_uncertainty.py` usa 2.000 realizaciones gaussianas con sigma de 0,12 m, longitud de 4 m y separación verdadera de 6 m. Las superficies son planas en las ventanas. El centro y la geometría se fijan antes del ensayo.

| Intervalo simétrico de ±1,96 desviaciones | Fracción que contiene la separación verdadera |
| --- | --- |
| Error estándar residual con independencia | 51,90 % |
| Modelo espacial con longitud de 1 m | 82,50 % |
| Modelo espacial con longitud verdadera de 4 m | 94,95 % |
| Modelo espacial con longitud de 12 m | 94,40 % |

La cobertura indica calibración en este ensayo. Los parámetros erróneos pueden producir intervalos mal calibrados. Este resultado exige ampliar la evaluación con errores, geometrías y controles representativos de cada estudio.

En el perfil de interpolación, aumentar la densidad de 1 a 10 muestras por metro cambia la desviación espacial de 0,28847 a 0,29978 m, un 3,92 %. El error estándar residual cae de 0,10096 a 0,03159 m. El pequeño cambio del nuevo modelo y de la separación se debe a los pesos de ajuste sobre la cuadrícula. La información original permanece fija. [Datos reproducibles](spatial_uncertainty.json)

![Sensibilidad a la densidad y cobertura de intervalos](spatial_uncertainty.png)

## Alcance e interpretación

La propagación espacial mantiene fijos el centro, las ventanas, las muestras retenidas y la elección de superficies. El modelo adicional `center_sigma` permite una posición normal independiente a lo largo del perfil. La selección robusta puede depender de los errores observados. Su incertidumbre de selección, la interpretación geomorfológica y los errores de georreferenciación que cambien el perfil extraído quedan pendientes de modelar.

La desviación corresponde al modelo de separación firmada. Cuando la separación se aproxima a cero, su magnitud absoluta tiene una distribución plegada y un intervalo simétrico puede ser inadecuado. Las tablas de simulación anteriores usan una separación de 6 m, suficientemente alejada de cero en ese ensayo.

Los vecinos interpolados del DEM también dependen del método de extracción y del soporte original. La covarianza exponencial suministrada es una aproximación que debe contrastarse. La matriz exacta de interpolación y la covarianza bidimensional de las celdas podrían propagarse en una ampliación posterior. La validación de campo del nuevo modelo queda pendiente.
