# Medición independiente en QGIS

Usa tu código de operador y conserva una fila por caso, incluso cuando no puedas medir. Completa todas las mediciones antes de consultar las referencias o conversar con otro participante.

1. Descomprime el paquete. Instala `scarpkit_qgis.zip` en **Complementos → Administrar e instalar complementos → Instalar desde ZIP**. El paquete se verificó con QGIS 3.34.15 en Windows. Anota tu versión de QGIS, sistema operativo, experiencia y minutos de instalación en `sesion.txt`.
2. Para cada caso abre `superficie.tif` y `guia.gpkg` de su carpeta en QGIS. Selecciona la única entidad de la guía en la tabla de atributos.
3. En scarpkit elige ese DEM, banda 1, **metres** y la guía en **Fault layer**. Fija **Station (%)** en 50, **Length (m)** en 16, **Width** en 0,5 y **Step** en 0,1. Pulsa **Use selected line**.
4. Revisa el mapa y el perfil. Identifica dos superficies correlacionables y marca una ventana en cada una. Fija manualmente el centro con **Click measurement center**. Elige **Least squares** y revisa las rectas, la cobertura y los avisos. Si hay más de una estructura plausible, faltan datos o no puedes correlacionar las superficies, registra una abstención y el motivo.
5. En las notas escribe el código del caso, el motivo de tus selecciones y los avisos que afecten la interpretación. Pulsa **Export measurement**. Copia el JSON original a la carpeta de entrega con el nombre que indica `registro.csv`. Marca `medido` o `abstencion` y agrega tus observaciones.
6. Entrega tu `registro.csv`, `sesion.txt` y los JSON en una carpeta con tu código. Comparte esa carpeta con quien coordina el estudio.

Datos derivados de Patyniak, Williams y Arrowsmith (2024), *Survey of the 2008 Nura earthquake surface rupture, Kyrgyzstan, 2018*. Se extrajeron ventanas de píxeles nativos y se construyó una guía cartesiana para cada transecto. [OpenTopography](https://doi.org/10.5069/G9ZW1J4C) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
