# scarpkit

[![CI](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml/badge.svg)](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

**`scarpkit`** is an open-source Python library for fault scarp morphometry and topographic swath profile analysis from high-resolution Digital Elevation Models (LiDAR / UAV-SfM photogrammetry).

Use it to measure the vertical separation of two surfaces that you can correlate across a scarp. Select the fitting windows, inspect the profile and DEM coverage, and record the projection center. A mapped fault crossing or an independently interpreted center is preferable when reporting a scientific measurement. The automatic center selects the steepest sampled face and can differ substantially from an expert pick.

![Fault Scarp Analysis Demo](docs/scarp_demo.png)

## Key Features
- **Automated Swath Profiling (`extract_swath`):** Extracts perpendicular topographic swaths across mapped fault traces (`.geojson`, `.gpkg`, `.shp`) over projected DEMs (`.tif`), computing mean, median, $\pm 1\sigma$ envelopes, and min/max bounds.
- **Fault Scarp Morphometry (`measure_scarp`):** Computes vertical separation ($V_s$) with propagated $1\sigma$ regression uncertainty, tangent-intersection scarp height ($H$), and maximum scarp slope ($\theta_{\max}$).
- **Publication-Ready Figures (`plot_scarp`):** Generates vector and high-DPI plots with uncertainty bands, projected far-field surface regressions, and summary metric annotations.

## Installation

```bash
git clone https://github.com/henryconteron/scarpkit.git
cd scarpkit
pip install -e ".[gis]"
```

## Quickstart

To work graphically with a local DEM, see [the scarpkit QGIS plugin](qgis_plugin/README.md). It lets you select a transect on the map, mark fitting windows on the profile and export the measurement with its geometry and inputs.

```python
import scarpkit as sk

# 1. Extract a 150 m long, 40 m wide swath profile perpendicular to a fault trace
swath = sk.extract_swath(
    dem_path="dem_utm.tif",
    fault_path="fault_trace.geojson",
    length=150.0,
    width=40.0,
    step=0.5,
    elevation_unit="m",  # Confirm with the DEM provider.
)

# 2. Measure vertical separation and scarp geometry
metrics = sk.measure_scarp(
    distance=swath.distance,
    elevation=swath.mean,
    upper_range=(-65, -20),
    lower_range=(20, 65),
    scarp_center=0.0,  # Here the verified crossing is at the swath midpoint.
)

print(f"Vertical separation: {metrics.vertical_separation:.2f} ± {metrics.uncertainty:.2f} m")
print(f"Scarp height: {metrics.scarp_height:.2f} m | Max slope: {metrics.max_slope_deg:.1f}°")
check = metrics.stability
print(f"Window range: {check.minimum:.2f} to {check.maximum:.2f} m "
      f"({check.valid_combinations}/9 combinations)")
for reason in check.reasons:
    print(f"Review: {reason}")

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

## Measuring a CSV and sharing the result

From a checkout, `python -m pip install .` installs the profile measurement tools. The GIS extra is required for DEM extraction. A UTF-8 CSV needs one distance and one elevation column in the same linear unit, with distances strictly increasing. The example below runs on the included Teton profile and writes a new file.

```shell
python -m scarpkit docs/benchmark_teton.csv --distance-column distance_m --elevation-column scarpkit_mean_m --upper -1050 -700 --lower 500 1800 --unit m --source "PyOSP Teton DEM clip, station 0.5" --notes "Transverse swath 4000 by 400 m, 10 m spacing; mean elevation." --output measurement_teton.json
```

The JSON preserves the measured profile, units, fit windows, requested and measured center, fitted lines, excluded distances, sensitivity range, flags, software versions, and hashes of the CSV and the measurement code. Add survey or DEM identifiers, CRS, vertical datum, resolution, station, surface interpretation and acquisition details to the source and notes as appropriate. Convert mixed elevation and distance units before measurement. To compare an external measurement of the same surfaces, add `--reference-vs` and `--reference-source`. An optional `--agreement-tolerance` records agreement against an absolute tolerance chosen for the study. This comparison applies to the supplied reference and preserves all review flags.

To replay a report from Python:

```python
import json
from pathlib import Path
import scarpkit as sk

report = json.loads(Path("measurement_teton.json").read_text(encoding="utf-8"))
metrics = sk.measure_scarp(**report["profile"], **report["parameters"])
```

## Reproducing the comparisons

The default robust fit screens isolated elevation residuals within each user-selected surface, then fits a line to the retained samples. The reported SE is conditional on those points, the windows and the projection center. The plot also gives the observed range under one-sample window shifts. Use `method="ols"` to reproduce all-sample regression. Set `stability_tolerance` to change the relative range that triggers a window sensitivity flag (default 0.20).

Run `python examples/prepare_pyosp.py` once with internet access, then `python examples/benchmark_real_dems.py` to compare scarpkit with the underlying DEM cells in the Licking River and Teton swaths. With `openpyxl` installed, run `python examples/benchmark_sparta.py` for a paired comparison against 2,400 published synthetic profiles. Both scripts export figures and numerical comparisons to `docs/`. [Methods, results and interpretation](examples/data/README.md)

Run `python examples/benchmark_lost_river.py` for an offline comparison with six archived expert picks on three real topographic profiles. The table retains the case with insufficient samples. [Field-profile comparison](examples/data/lost_river/README.md)

## Field comparisons and limits

See the [release audit](docs/release-audit.md) for the software checks, data corrections and supported measurement workflow.

On 24 published Wyoming profiles, scarpkit reproduced vertical separation with a mean absolute difference of 0.046 m using OLS and digitized expert geometry. Extraction from DEMs along 13 reconstructed lines gave 1.053 m. [Wyoming methods and results](examples/validation_wyoming/README.md)

At Lost River, 13 of 30 preselected transects supported the full DEM comparison. The mean absolute difference was 0.279 m with the published center and 0.895 m with an automatic center and the same windows. Agreement varied by sector. A 0.0029 m difference on 22 archived curves measures reconstruction of published fits using those curves and recovered windows. [Lost River methods and results](examples/validation_lost_river_catalogue/README.md)

The Nura benchmarks use two spatially separated cohorts and compare the original photogrammetric DSM with local field controls. The Asal benchmark reconstructs scan lines from a published map and checks the original DEM against archived scarp elevations withheld from the reconstruction. [Nura](examples/validation_operators/README.md) · [Asal](examples/validation_asal/README.md)

The fit SE assumes independent residuals and fixed choices of samples, windows and center. Interpolated neighbors can share DEM cells. The report gives the range of separations obtained by moving the center anywhere between the windows with both lines fixed. The fitting-window check moves each window independently by one sample step by default. Set `window_shift` in Python, `--window-shift` on the command line or **Window shift (m)** in QGIS to use a distance appropriate to the study. These ranges describe geometric sensitivity. For a new site, record acquisition accuracy, units, datum and independent checks appropriate to the size of the offset. Field comparisons above evaluate vertical separation. Validation of tangent height and peak slope in the field remains open.

Python DEM extraction uses horizontal CRS units for distance, width and output elevations. A recognized band unit is converted automatically. For a missing or ambiguous tag, specify `elevation_unit="m"`, `"ft"` (international), `"us-ft"` or `"crs"` after consulting the DEM metadata. An untagged band with no explicit choice uses the horizontal unit and emits a warning. CSV inputs must already have common units. A surface separation can be interpreted as tectonic displacement only with geological evidence linking the surfaces.

## Citation

The candidate is `0.2.0rc2`. Cite the exact revision or version archive used in your study alongside the data. The following DOI identifies **v0.1.0**. [Original archived release](https://doi.org/10.5281/zenodo.24762173)
