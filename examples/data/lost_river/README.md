# Lost River Fault, Idaho

Tres perfiles topográficos reales y seis mediciones de referencia proceden del ejemplo de Scott, Bello y Ferrarini (2020). Los archivos `.xyz` y `.mat` son copias sin modificaciones de los seis archivos de `MEASURES_EXAMPLE` del depósito v1. Se verificó el MD5 del ZIP completo, `df64385fd73b289a0d0cc0888e34d98b`, y la identidad byte a byte de los seis archivos con la revisión pública `78ab01cba72fd11f6a189c251b1872ceacc55b85`. Se distribuyen con atribución según CC BY 4.0. La tabla y la gráfica de scarpkit son resultados derivados. [Depósito de Scott, Bello y Ferrarini](https://doi.org/10.5281/zenodo.4247586) · [Licencia](https://creativecommons.org/licenses/by/4.0/) · [Estudio de Bello et al.](https://doi.org/10.1038/s41597-021-00838-6)

Ejecuta `python examples/benchmark_lost_river.py` desde la raíz del repositorio. Incluye todas las selecciones del ejemplo original. Rota las coordenadas UTM de los XYZ al eje de distancia de los autores y usa los límites abiertos de sus intervalos. El tercer punto de `x_rot` es el centro publicado. La comparación toma el valor absoluto de `throw`, el nombre histórico del campo que guarda la separación entre las rectas proyectadas. Se conservan las ventanas publicadas en las tres variantes. La variante automática elige únicamente el centro. [Código y datos de los autores](https://github.com/cpscottasu/FaultVerticalSeparation/tree/78ab01cba72fd11f6a189c251b1872ceacc55b85)

| Medida de scarpkit | Resultados comparables | Diferencia absoluta media | Mayor diferencia absoluta |
|---|---:|---:|---:|
| Mínimos cuadrados, centro publicado | 5 de 6 | 0,31 cm | 0,72 cm |
| Ajuste robusto, centro publicado | 5 de 6 | 2,82 cm | 7,95 cm |
| Ajuste robusto, centro automático | 5 de 6 | 3,31 cm | 8,88 cm |

La tercera selección del transecto 2 tiene dos puntos finitos en la ventana izquierda. Scarpkit requiere tres para estimar la dispersión de un ajuste lineal. La tabla conserva la referencia de 0,299 m y el motivo de la abstención. Todas las diferencias anteriores usan las cinco mediciones resueltas. Las coordenadas exportadas tienen dos decimales y las elevaciones tres. Las marcas sombreadas muestran las ventanas publicadas, la línea punteada el centro publicado y el segmento rojo la separación robusta en el centro automático. [Tabla completa](../../../docs/benchmark_lost_river.csv) · [Perfiles](../../../docs/benchmark_lost_river.png)

Esta prueba mide concordancia con otra implementación y con selecciones de expertos sobre la misma topografía. Los seis casos pertenecen a una sola falla y tres transectos cercanos. Para estimar exactitud absoluta en otra zona hacen falta controles de terreno independientes, representativos de su relieve y resolución. Una evaluación debe declarar de antemano la tolerancia útil para la pregunta, conservar las abstenciones y reportar por separado cobertura y diferencias.
