import numpy as np
from scipy.special import erf

import scarpkit as sk

# Simulación de un swath profile sobre un escarpe de falla en ladera inclinada
rng = np.random.default_rng(42)
x = np.linspace(-80, 80, 321)
z_mean = -0.05 * x + (2.85 / 2.0) * (1.0 - erf(x / 3.5)) + rng.normal(0, 0.04, size=x.shape)
z_std = np.full_like(x, 0.22)

swath = sk.SwathProfile(
    distance=x,
    mean=z_mean,
    median=z_mean,
    std=z_std,
    min=z_mean - 0.55,
    max=z_mean + 0.55,
    width=40.0,
    azimuth_deg=115.0,
)

metrics = sk.measure_scarp(
    distance=swath.distance,
    elevation=swath.mean,
    upper_range=(-70, -20),
    lower_range=(20, 70),
)

sk.plot_scarp(
    swath=swath,
    metrics=metrics,
    upper_range=(-70, -20),
    lower_range=(20, 70),
    title="Fault Scarp Morphometric Analysis (scarpkit demo)",
    save_path="docs/scarp_demo.png",
    dpi=200,
)
print(f"Saved demo figure -> Vs = {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} m")