# Revisión de las superficies por mitades

En `0.2.0rc3.dev2`, `surface_tolerance` permite revisar cuánto depende la proyección de la zona de cada ventana que se usa para ajustar la recta. La prueba se aplica a cada flanco y conserva los resultados parciales en el informe. La tolerancia expresa una diferencia de proyección relevante para el estudio en la unidad lineal común del perfil.

Curvatura, erosión y rasgos locales pueden dificultar el ajuste de superficies en un escarpe. MCSST y SPARTA discuten este problema en taludes complejos. La comparación por mitades de scarpkit es una comprobación de sensibilidad para la geometría ya seleccionada. [MCSST](https://doi.org/10.5194/esurf-8-211-2020) · [SPARTA](https://doi.org/10.5194/se-10-27-2019)

## Qué calcula

Se divide cada ventana por el punto medio de su intervalo de distancia. El punto medio se deja fuera de ambas mitades. Para cada mitad se usan las cotas finitas retenidas por el ajuste original, con un mínimo de tres. Se ajusta una recta OLS en cada mitad y se proyectan ambas al mismo centro de la medición nominal.

Si las proyecciones son \(z_p\) y \(z_l\) para las mitades próxima y lejana, y \(z_0\) para la ventana completa, se conservan \(z_p-z_0\), \(z_l-z_0\) y la amplitud \(\max(z_p,z_l,z_0)-\min(z_p,z_l,z_0)\). Con el otro flanco fijo, esta amplitud equivale al rango de cambio de la separación firmada al variar esa recta. Las dos amplitudes informan la sensibilidad de cada flanco por separado.

| Estado | Significado |
| --- | --- |
| `sensitive` | Las proyecciones abarcan más que la tolerancia |
| `within_tolerance` | Las proyecciones abarcan hasta la tolerancia seleccionada |
| `insufficient_samples` | Al menos una mitad tiene menos de tres cotas finitas retenidas |

La amplitud puede crecer con la curvatura, irregularidades, ruido y extrapolación. Se interpreta junto con la cobertura, los residuos y la correlación de superficies en el terreno. Su valor describe las dos comparaciones parciales del perfil. Los casos con varias estructuras o con un sesgo común a las dos mitades pueden pasar esta revisión.

## Activación y exportación

En Python, pasa por ejemplo `surface_tolerance=0.20` a `measure_scarp` o `measurement_record` si la tolerancia documentada es de 0,20 m para ese estudio. En el comando CSV usa `--surface-tolerance 0.20`. En QGIS, escribe la tolerancia en **Surface review tolerance (m)**. El valor **Off** desactiva el cálculo adicional.

El JSON registra el parámetro, las dos amplitudes, los recuentos y los estados. El PDF identifica qué flanco requiere revisión. El GeoPackage registra la tolerancia, las amplitudes y los estados, con valores nulos para amplitudes sin soporte suficiente. Los informes archivados pueden repetirse con los parámetros que contienen.

## Cómo reproducir el ensayo sobre DSM reales

Se repite la [simulación previa](../examples/validation_operators/SIMULATION.md) con los mismos recortes, ventanas, centros y cinco reglas. Se usa 0,20 m, la tolerancia operativa de ese piloto. La revisión por mitades produce un aviso cuando alguna superficie excede el umbral. Se comparan los avisos con la diferencia descriptiva frente a la referencia publicada. Los contrastes de Nura incluyen graben y otras rupturas cuya componente vertical de campo puede diferir de la separación entre las superficies del perfil.

```powershell
python examples/validation_operators/simulate.py --lost-river-archive-windows --surface-tolerance 0.20 --output dist/validation/surface_review
```

## Resultados con tolerancia de 0,20 m

La repetición conservó los estados y separaciones nominales de los 810 intentos de la ronda anterior. Entre los escenarios medidos con transecto redibujado se obtuvieron los avisos siguientes. La columna de comparación usa únicamente el aviso de sensibilidad por desplazamiento de un paso, sin contar las otras señales de revisión existentes.

| Sitio y diferencia frente al control | Aviso al desplazar la ventana un paso | Aviso al ajustar por mitades |
| --- | ---: | ---: |
| Nura, >0,20 m | 8/71 | 54/71 |
| Nura, ≤0,20 m | 5/29 | 16/29 |
| Lost River con ventanas archivadas, >0,20 m | 6/28 | 28/28 |
| Lost River con ventanas archivadas, ≤0,20 m | 1/18 | 18/18 |

El diagnóstico detectó más proyecciones sensibles. En Lost River marcó todas las mediciones de esa ronda, incluso aquellas cercanas a la referencia. El umbral de 0,20 m representa un contraste común del piloto y su utilidad depende de la geometría de cada ventana. Usar la señal como regla de rechazo eliminaría también resultados que coinciden con las referencias.

En el graben H01, cuatro de las cinco interpretaciones quedaron dentro de la tolerancia del diagnóstico de mitades y conservaron diferencias frente al control de campo. La quinta marcó la superficie inferior. La comparación geomorfológica sigue requiriendo verificar qué superficie se midió en el terreno y en el perfil. Las proporciones anteriores son descriptivas, con cinco interpretaciones correlacionadas en cada sitio y caso.
