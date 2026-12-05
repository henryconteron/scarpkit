# Incertidumbre de la ubicación del centro

La versión de desarrollo `0.2.0rc3.dev1` incorpora `center_sigma`, la desviación estándar de la posición donde se proyectan las superficies. Se expresa en la unidad lineal del perfil y se proporciona junto con un centro explícito y los parámetros del [modelo espacial](spatial-uncertainty.md).

## Hipótesis

La posición se representa por una normal de media `scarp_center` y desviación `center_sigma`, independiente de los errores de elevación. Ambos valores deben proceder de controles o de una interpretación respaldada por el estudio. Una posición elegida automáticamente con la pendiente del mismo perfil ruidoso puede depender de esos errores. Este modelo requiere un centro explícito y declarar independencia.

Las ventanas, las superficies interpretadas y los puntos retenidos permanecen fijos. En modo robusto, la incertidumbre es condicional a la selección de puntos. La posición describe un movimiento a lo largo del perfil ya extraído. Cambios de rumbo, ancho, posición bidimensional del transecto o deformación del DEM pueden cambiar las cotas y requieren otro modelo de extracción.

## Derivación

La separación firmada se escribe como

\[
D=A+B\epsilon,
\]

donde \(A\) es la diferencia entre rectas en el centro medio, \(B=m_u-m_l\) es la diferencia de pendientes y \(\epsilon\) es el desplazamiento independiente del centro con media cero y varianza \(s_x^2\).

La covarianza espacial determina \(\operatorname{Var}(A)=a^T C a\) y \(\operatorname{Var}(B)=b^T C b\). Los pesos de pendiente son \((x_i-\bar x)/S_{xx}\), con signos opuestos para cada superficie. Se conserva la covarianza de pendientes y ordenadas y entre ambas ventanas.

Por independencia y \(E(\epsilon)=0\), se tiene \(\operatorname{Cov}(A,B\epsilon)=0\) y \(\operatorname{Var}(B\epsilon)=s_x^2 E(B^2)\). Por tanto

\[
\operatorname{Var}(D)=\operatorname{Var}(A)
+s_x^2\left[(E B)^2+\operatorname{Var}(B)\right].
\]

Se usa la diferencia de pendientes ajustadas como media de \(B\). La fórmula incluye la interacción entre centro y pendientes inciertas y proporciona los momentos exactos del modelo condicional adoptado. La propagación con covarianzas tiene como referencia general las reglas de incertidumbre de medición. La expresión anterior es una derivación específica del modelo bilineal de scarpkit. [NIST, propagación de incertidumbre](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty)

Si las rectas son conocidas exactamente y paralelas, mover el centro conserva su separación. Con pendientes inciertas puede existir una contribución de interacción incluso cuando sus medias son iguales. Con `center_sigma=0`, la desviación combinada coincide con el modelo espacial de centro fijo.

El resultado es una desviación estándar de la separación firmada. Su distribución, y especialmente la de su magnitud absoluta cerca de cero, puede ser asimétrica. Un intervalo probabilístico de la magnitud requiere calcular sus cuantiles.

## Uso

Los valores siguientes son hipotéticos y deben reemplazarse por parámetros respaldados por el estudio.

```python
import scarpkit as sk

metrics = sk.measure_scarp(
    distance, elevation,
    upper_range=(-32, -12), lower_range=(12, 32),
    scarp_center=1.0,
    elevation_sigma=0.12, correlation_length=4.0,
    center_sigma=2.0,
)
print(metrics.center_uncertainty.standard_error)
```

CSV admite `--center-sigma` junto con `--center`, `--elevation-sigma` y `--correlation-length`. `measurement_record` acepta los mismos parámetros y registra la definición del modelo en el JSON.

En QGIS, **Center SD (m)** se configura después de elegir un centro explícito y los parámetros espaciales. **Fixed** usa un centro fijo. El PDF identifica la desviación combinada. El GeoPackage añade `combined_sd_m`, `center_sigma_m`, `center_gap_probability` y `center_review`. El JSON conserva los componentes para repetir el cálculo.

## Diagnóstico de geometría

El informe calcula la probabilidad de que el centro normal esté entre los límites interiores de las ventanas. Ese valor describe únicamente la posición bajo el modelo suministrado. La correlación geológica de superficies requiere evidencias propias.

Si la media ±1,96 desviaciones alcanza una ventana, se conserva el aviso `95% center range crosses fit windows`. Las colas gaussianas se incluyen en el cálculo. Una interpretación que limite estrictamente la posición a la cara requiere otra distribución. Truncar la distribución cambia sus momentos.

## Verificación reproducible

```sh
python examples/validate_center_uncertainty.py
```

El ensayo contrasta la fórmula con 150.000 realizaciones por caso. Genera conjuntamente diferencias de altura y pendiente a partir de una matriz de diseño independiente y una covarianza espacial completa. Después muestrea posiciones independientes y calcula la separación firmada.

Con diferencia de pendientes de 0,25, error de elevación de 0,12 m y longitud de correlación de 4 m, se obtuvo

| Desviación del centro | Desviación combinada calculada | Desviación simulada |
| --- | --- | --- |
| 0 m | 0,28874 m | 0,28817 m |
| 1 m | 0,38213 m | 0,38251 m |
| 2 m | 0,57791 m | 0,57838 m |
| 10 m | 2,51967 m | 2,52304 m |

En el último caso, la probabilidad del centro dentro del hueco entre ventanas es aproximadamente 0,768 y se activa el aviso. Los seis casos del programa coinciden dentro de un 1 % en desviación estándar. [Resultados completos](center_uncertainty.json)

![Desviaciones calculadas y simuladas](center_uncertainty.png)

Las pruebas cubren conversión de unidades, traslación del origen, inversión del perfil, exclusiones robustas, parámetros inválidos, centro fijo, superficies paralelas y repetición del JSON. La traslación identificó un problema de redondeo del filtro robusto sobre rectas casi exactas. Se corrigió su tolerancia para considerar el error de coordenadas multiplicado por la pendiente, además de la precisión de las cotas.

Estos ensayos verifican implementación y momentos bajo hipótesis conocidas. La calibración con controles de campo y la dependencia entre interpretación geomorfológica y ruido quedan pendientes.
