import matplotlib.pyplot as plt
import numpy as np

import scarpkit as sk

# 1. Rutas a tus datos reales (reemplaza con tus archivos locales)
DEM_PATH = r"C:\ruta\a\tu\dem_utm.tif"
FAULT_PATH = r"C:\ruta\a\tu\traza_falla.gpkg"

# 2. Extraer el swath profile (ajusta length, width y station entre 0.0 y 1.0)
swath = sk.extract_swath(
    dem_path=DEM_PATH,
    fault_path=FAULT_PATH,
    length=120.0,   # Largo total del perfil transversal (m)
    width=20.0,     # Ancho de la franja de promediado (m)
    step=0.25,      # Resolución de muestreo (m)
    station=0.5,    # Posición a lo largo de la traza (0.0 inicio, 0.5 centro, 1.0 fin)
)

# Diagnóstico rápido para verificar qué lado quedó arriba (bloque levantado vs hundido)
print(f"Azimut del perfil: {swath.azimuth_deg:.1f}°")
print(f"Elevación inicio (x = {swath.distance[0]:.1f} m): {np.nanmean(swath.mean[:10]):.2f} m")
print(f"Elevación final  (x = {swath.distance[-1]:.1f} m): {np.nanmean(swath.mean[-10:]):.2f} m")

# 3. Definir los rangos de ajuste de las superficies superior e inferior (en metros)
# Si el bloque alto quedó a la izquierda -> upper_range negativo, lower_range positivo
# Si el bloque alto quedó a la derecha   -> upper_range positivo, lower_range negativo
UPPER_RANGE = (-50.0, -12.0)
LOWER_RANGE = (12.0, 50.0)

# 4. Medir usando la MEDIA y la MEDIANA (útil si hay ruido de vegetación residual)
metrics_mean = sk.measure_scarp(
    distance=swath.distance,
    elevation=swath.mean,
    upper_range=UPPER_RANGE,
    lower_range=LOWER_RANGE,
)

metrics_median = sk.measure_scarp(
    distance=swath.distance,
    elevation=swath.median,
    upper_range=UPPER_RANGE,
    lower_range=LOWER_RANGE,
)

print("\n--- RESULTADOS (PERFIL MEDIO) ---")
print(f"Separación vertical (Vs): {metrics_mean.vertical_separation:.2f} ± {metrics_mean.uncertainty:.2f} m")
print(f"Altura del escarpe (H):   {metrics_mean.scarp_height:.2f} m")
print(f"Pendiente máxima:         {metrics_mean.max_slope_deg:.1f}° (en x = {metrics_mean.scarp_center:.1f} m)")

print("\n--- RESULTADOS (PERFIL MEDIANA) ---")
print(f"Separación vertical (Vs): {metrics_median.vertical_separation:.2f} ± {metrics_median.uncertainty:.2f} m")
print(f"Altura del escarpe (H):   {metrics_median.scarp_height:.2f} m")
print(f"Pendiente máxima:         {metrics_median.max_slope_deg:.1f}°")

# 5. Guardar gráfico para comparar visualmente con tu perfil de referencia
fig, ax = sk.plot_scarp(
    swath=swath,
    metrics=metrics_mean,
    upper_range=UPPER_RANGE,
    lower_range=LOWER_RANGE,
    title="Validación DEM Real",
    save_path="validacion_real.png",
    dpi=300,
)
plt.show()