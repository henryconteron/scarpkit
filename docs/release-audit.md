# Auditoría de scarpkit 0.2.0rc2

La versión candidata implementa medición asistida de separación vertical a partir de perfiles o de un DEM. El operador correlaciona las dos superficies, elige las ventanas y revisa la posición donde se proyectan las rectas. El centro por pendiente máxima está disponible para explorar el perfil.

## Geometría, unidades y trazabilidad

- La extracción en Python conserva el sentido de una traza simple y rechaza capas desconectadas o ramificadas. La interpolación lee una ventana alrededor de la franja y exige soporte válido en los centros de celda.
- La biblioteca aplica escala y desplazamiento de la banda antes de convertir cotas a la unidad horizontal del CRS. Una etiqueta `ft` requiere declarar qué pie empleó el proveedor. El complemento QGIS exporta métricas en metros y registra la ventana ráster, la huella de sus celdas enmascaradas y la conversión usada.
- Los dos ejemplos de PyOSP se reconstruyeron sobre las cuadrículas originales con una revisión fija y huellas verificadas. Teton da 149,80 m, frente a los 152,03 m del recorte desplazado anterior. Licking da 63,32 pies frente a 63,76. Estas dos pruebas verifican extracción y consistencia con el ráster local. [Método y resultados](../examples/data/README.md)
- El JSON conserva el perfil y los parámetros para repetir el cálculo. La gráfica y el informe muestran el error estándar condicional, la sensibilidad a los límites de las ventanas y el rango entre todos los centros posibles dentro de la cara con las rectas fijas.

## Qué respaldan los datos

| Evidencia | Resultado | Alcance |
| --- | --- | --- |
| SPARTA, 2.400 perfiles | El robusto reduce la diferencia media absoluta de 4,23 a 1,82 m en perfiles ruidosos de 1 m y de 11,00 a 8,09 m a 5 m | Comparación con geometría conocida en perfiles simulados |
| Lost River, demostración con archivo original | 0,44657 m en scarpkit y 0,43851 m en el archivo | Un transecto con centro y ventanas documentados |
| Lost River, catálogo amplio | Diferencia media absoluta de 0,279 m en 13 transectos desde el DEM con centro publicado. Con el automático, 0,895 m | 13 de 30 transectos preseleccionados. La diferencia varía por sector |
| Wyoming, 24 curvas archivadas | 0,046 m con OLS y geometría digitalizada. En los 13 transectos reconstruidos desde el DEM, 1,053 m | Compatibilidad del cálculo y efecto de recuperar geometría de los mapas |

Las comparaciones externas evalúan principalmente la separación. La altura por tangente y la pendiente máxima cuentan con pruebas analíticas. Su validación de campo, la incertidumbre total y la generalización del centro automático a otros relieves requieren controles adicionales. Los casos omitidos o discrepantes se conservan en las tablas. [Lost River](../examples/validation_lost_river_catalogue/README.md) · [Wyoming](../examples/validation_wyoming/README.md) · [SPARTA](../examples/data/README.md)

El ensayo posterior en Nura añade cuatro tramos de una ruptura de Kirguistán y una cohorte predefinida de 12 casos. Diez se reprodujeron en Python y QGIS. Con las ventanas fijas y el centro cartografiado, la diferencia absoluta media frente a la componente vertical de campo fue de 0,310 m. Quedó preparado un paquete ciego para evaluar el acuerdo entre operadores humanos. [Nura y protocolo multioperador](../examples/validation_operators/README.md)

La cohorte reservada de Nura añadió doce casos a más de 50 m de los anteriores según su posición longitudinal. Diez tuvieron cobertura. La diferencia absoluta media fue de 0,525 m y ocho casos discreparon por más de 0,20 m. Con un desplazamiento de ventanas de 0,1 m, la herramienta marcó uno de esos ocho. Con 1 m marcó los ocho y también los dos menores de 0,20 m. Por ello la distancia se puede declarar en metros en QGIS y en las unidades del perfil en Python y CSV. El aviso indica sensibilidad, y la separación nominal conserva su valor. [Prueba de las distancias de revisión en Nura](../examples/validation_operators/README.md)

En Asal, Yibuti, siete de ocho trayectorias reconstruidas desde un DEM de 10 m reprodujeron la parte reservada de las curvas publicadas con un RMSE de 0,77 a 1,76 m. Las separaciones calculadas sobre el DEM y sobre las curvas archivadas con la misma geometría discreparon en 0,204 m de media absoluta. [Verificación desde DEM en Asal](../examples/validation_asal/README.md)

## Cómo verificar la distribución

El archivo Wheel instala la biblioteca y el comando `python -m scarpkit`. El paquete fuente incluye ejemplos, pruebas y la construcción del ZIP de QGIS. El complemento se verificó en QGIS 3.34.15 para Windows. La matriz de integración se configuró para Python 3.9 a 3.13. El DOI de Zenodo que aparece en el proyecto identifica la versión 0.1.0.

Desde el código fuente, tras instalar los extras `gis,dev`:

```sh
python examples/prepare_pyosp.py
python -m pytest -q
python qgis_plugin/build_zip.py
```

La prueba de QGIS abre el ZIP construido, dibuja y selecciona un perfil, verifica sus cuatro exportaciones y compara el resultado con los datos preparados. [Guía del complemento](../qgis_plugin/README.md)
