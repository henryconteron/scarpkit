# scarpkit

DOI: 10.5281/zenodo.24762173
[![CI](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml/badge.svg)](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

**`scarpkit`** is an open-source Python library for fault scarp morphometry and topographic swath profile analysis from high-resolution Digital Elevation Models (LiDAR / UAV-SfM photogrammetry).

![Fault Scarp Analysis Demo](docs/scarp_demo.png)

## Key Features
- **Automated Swath Profiling (`extract_swath`):** Extracts perpendicular topographic swaths across mapped fault traces (`.geojson`, `.gpkg`, `.shp`) over projected DEMs (`.tif`), computing mean, median, $\pm 1\sigma$ envelopes, and min/max bounds.
- **Fault Scarp Morphometry (`measure_scarp`):** Computes vertical separation ($V_s$) with propagated $1\sigma$ regression uncertainty, tangent-intersection scarp height ($H$), and maximum scarp slope ($\theta_{\max}$).
- **Publication-Ready Figures (`plot_scarp`):** Generates vector and high-DPI plots with uncertainty bands, projected far-field surface regressions, and summary metric annotations.

## Installation

```bash
git clone [https://github.com/henryconteron/scarpkit.git](https://github.com/henryconteron/scarpkit.git)
cd scarpkit
pip install -e ".[gis]"
```

## Quickstart

```python
import scarpkit as sk

# 1. Extract a 150 m long, 40 m wide swath profile perpendicular to a fault trace
swath = sk.extract_swath(
    dem_path="dem_utm.tif",
    fault_path="fault_trace.geojson",
    length=150.0,
    width=40.0,
    step=0.5,
)

# 2. Measure vertical separation and scarp geometry
metrics = sk.measure_scarp(
    distance=swath.distance,
    elevation=swath.mean,
    upper_range=(-65, -20),
    lower_range=(20, 65),
)

print(f"Vertical separation: {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} m")
print(f"Scarp height: {metrics.scarp_height:.2f} m | Max slope: {metrics.max_slope_deg:.1f}°")

# 3. Export publication-ready figure
sk.plot_scarp(
    swath=swath,
    metrics=metrics,
    upper_range=(-65, -20),
    lower_range=(20, 65),
    title="Fault Scarp Morphometric Profile",
    save_path="scarp_profile.pdf",
)
```

## Citation
If you use `scarpkit` in your research, please cite:
> Conteron Moreta, H. P. (2026). *scarpkit: Python library for fault scarp morphometry and swath profile analysis* (v0.1.0). GitHub: https://github.com/henryconteron/scarpkit