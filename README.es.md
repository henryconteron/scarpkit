# Scarpkit

**Morfometría de escarpes de falla en QGIS y Python** · [English](README.md)

[Henry Patricio Conteron Moreta](https://orcid.org/0009-0004-8681-3594) · Autor y desarrollador · [Versión preliminar 0.2.1rc17](https://doi.org/10.5281/zenodo.25335249) · [Licencia MIT](LICENSE)

Scarpkit permite medir la **separación vertical entre dos superficies** a partir de un perfil topográfico. Puedes comparar cómo cambia la estimación al mover las ventanas de ajuste o el centro de proyección. El informe guarda las muestras y los parámetros para que otra persona pueda repetir la medición.

**[Descargar para QGIS](https://github.com/henryconteron/scarpkit/releases/download/v0.2.1rc17/scarpkit-qgis-0.2.1rc17.zip)** · [Instalación y medición](qgis_plugin/README.md#instalación-y-medición) · [Ejemplo en Python](README.md#synthetic-example) · [Citar](#cómo-citar)

![Perfil sintético con dos ventanas de ajuste. La flecha mide los 3 m de separación entre las rectas proyectadas al centro.](docs/synthetic-profile.png)

## ¿Por qué 4,60 m de desnivel dan 3,00 m de separación?

En el perfil sintético, dos puntos separados 40 m tienen cotas de 103,80 y 99,20 m. La pendiente del 4 % explica 1,60 m de la diferencia. Al proyectar ambas rectas a la misma posición se recuperan los **3,00 m** introducidos en el ejemplo.

[Ver las 501 muestras](examples/synthetic-scarp.csv) · [Ver el resultado de rc17](examples/synthetic-scarp-result.json) · [CSV original](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/examples/synthetic-scarp.csv) · [JSON original](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/examples/synthetic-scarp-result.json)

**Copia sin conexión.** Haz clic derecho en [Guardar la ficha bilingüe en HTML](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/docs/Scarpkit-rc17.html) y elige **Guardar enlace como**. Conserva la extensión `.html` y abre el archivo guardado en tu navegador. Incluye el CSV y el JSON.

El ejemplo usa mínimos cuadrados ordinarios entre −45 y −14 m y entre +14 y +45 m. Cada ventana contiene 156 muestras. Con el centro en 0 m, el campo `metrics.vertical_separation` del JSON da 3,00 m al redondear a dos decimales. La figura ilustra el cálculo. La salida gráfica del programa tiene otro diseño.

## ¿Qué cambia si las superficies no son paralelas?

En el primer ejemplo la separación es de 3,00 m en cualquier centro. En este segundo perfil, por cada metro hacia la derecha, la superficie superior desciende 6 cm y la inferior, 2 cm. Al mover el centro 5 m hacia la derecha sin cambiar las ventanas ni los ajustes, la separación disminuye **0,20 m**.

![Perfil con ventanas fijas y ampliación de las tres proyecciones. La separación disminuye de 3,20 a 2,80 m.](docs/synthetic-nonparallel.es.png)

| Centro (m) | Proyección alta (m) | Proyección baja (m) | Separación vertical (m) |
|---:|---:|---:|---:|
| −5 | 103,30 | 100,10 | **3,20** |
| 0 | 103,00 | 100,00 | **3,00** |
| +5 | 102,70 | 99,90 | **2,80** |

Las tres flechas representan distintas lecturas del **mismo perfil**. Las rectas son `A(x) = 103 − 0,06x` y `B(x) = 100 − 0,02x`. Al proyectarlas al centro `C` se obtiene `|A(C) − B(C)| = |3 − 0,04C|` en metros. El cero es una referencia elegida para el ejemplo. Localizar la traza de una falla requiere evidencia independiente.

El rango de 0,40 m expresa la sensibilidad a la elección del centro. No es un intervalo de confianza ni una medida de exactitud en campo.

[Perfil de 501 muestras (CSV)](examples/synthetic-nonparallel.csv) · [Resultados (JSON)](examples/synthetic-nonparallel-results.json) · [Repetir los tres cálculos en Python](README.md#nonparallel-surfaces)

## Del modelo de elevación a la medición

1. **Perfil.** Selecciona un modelo digital de elevación (DEM) en coordenadas proyectadas, confirma la unidad vertical y dibuja o elige una línea. Para una franja, examina la media y el rango de elevaciones.
2. **Serie de transectos.** Selecciona la traza, ajusta orientación, longitud y espaciado y elige los perfiles de interés.
3. **Medir escarpe.** Marca la superficie alta y la baja. Justifica el centro de proyección, revisa las extrapolaciones y compara ajustes conservando la interpretación inicial.
4. **Exportar.** Guarda las muestras, las figuras y el informe JSON. Documenta también el origen del DEM y el criterio geomorfológico utilizado.

[Guía completa del complemento](qgis_plugin/README.md) · [Comprobaciones y limitaciones de rc17](docs/rc17.md)

## Alcance científico

El ejemplo comprueba el cálculo bajo una geometría conocida. Para atribuir la separación a desplazamiento tectónico hace falta demostrar que ambos flancos conservan la misma superficie original. Los rangos de sensibilidad indican cómo influyen las decisiones del análisis. La concordancia entre operadores independientes y la exactitud de campo requieren evaluación adicional.

Las pruebas automatizadas de instalación, medición y exportación se realizaron en Windows con QGIS 3.34.15 y 4.4.0. Consulta las [comparaciones con datos publicados](README.md#field-comparisons-and-limits).

## Cómo citar

Conteron Moreta, H. P. (2026). *Scarpkit* (0.2.1rc17) [Software]. Zenodo. [10.5281/zenodo.25335249](https://doi.org/10.5281/zenodo.25335249)

Cita también las fuentes de los datos que utilices.
