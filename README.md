# scarpkit

**Fault-scarp morphometry in QGIS and Python**

[![CI](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml/badge.svg)](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

Explore topographic profiles, measure vertical separation between fitted surfaces, and export the geometry, elevation samples and fitting choices needed to reproduce each result.

**[Download the QGIS plugin](https://github.com/henryconteron/scarpkit/releases/download/v0.2.0rc3.dev13/scarpkit-qgis-0.2.0rc3.dev13.zip)** · [Installation](#install-in-qgis) · [Python example](#run-the-included-teton-example) · [Field comparisons](#field-comparisons-and-limits) · [Citation](#citation)

Pre-release `0.2.0rc3.dev13` verified in QGIS 3.34.15 and 4.4.0 on Windows.

![Teton Range front swath profile. The arrow shows 149.80 m of vertical separation between the fitted surfaces at the projection center.](docs/readme-teton-profile.png)

*Teton Range front, sampled from the PyOSP DEM. The solid fit segments span retained samples and the dashed lines project the fits to a common position. The arrow measures their elevation difference at that position.* [Reproduce the measurement](#run-the-included-teton-example) · [DEM and sampling methods](examples/data/README.md#licking-river-y-teton)

## How it works

1. **Explore the terrain.** Draw a line or select one from a QGIS layer. Inspect a single profile or a topographic swath with mean, minimum and maximum elevations. Move the cursor on the map or in the graph to locate the same sample.
2. **Lay out and measure transects.** Set the spacing, length and swath width for a series along a mapped fault or a drawn trace. Choose perpendicular transects, an angle relative to the local trace, or a fixed grid azimuth. Fit the upper and lower surfaces of a straight transect and review the projection center.
3. **Review and reproduce the result.** Check coverage and sensitivity to fitting windows and center location. Compare interpretations, then save the QGIS session or export a measurement as JSON, CSV, PDF and GeoPackage. [Methods and validation limits](#field-comparisons-and-limits)

## Install in QGIS

Use QGIS 3.34 or later with GDAL, NumPy, SciPy and Matplotlib available in the QGIS Python environment. [Release notes](https://github.com/henryconteron/scarpkit/releases/tag/v0.2.0rc3.dev13)

1. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP** and select `scarpkit-qgis-0.2.0rc3.dev13.zip`.
2. Load a local DEM in a projected CRS. Open **Plugins → scarpkit → Explorar perfiles**, select a DEM band and confirm its elevation unit.
3. Draw a line or choose one from a vector layer. To measure a scarp, select a straight transect and click **Medir escarpe**. [Detailed QGIS guide in Spanish](qgis_plugin/README.md)

Use **Limpiar perfil** to clear map highlights and the active plot. The **Quitar…** menu removes an individual generated transect or an entire temporary series.

Change the interface under **Plugins → scarpkit → Language… / Idioma…**. To place one perpendicular transect from the measurement panel, choose a fault layer and click **Use or pick fault line**. If one feature is already selected, Scarpkit uses it. Otherwise, click the trace on the map.

![Scarpkit in QGIS showing the Porotoyacu Fault in Ecuador and a swath elevation profile linked to the map by an orange cursor.](docs/qgis-profile-explorer.png)

*Profile explorer at the Porotoyacu Fault, Ecuador. The line shows mean elevation across a 300 m swath, the shaded band spans the minimum and maximum elevations, and the orange cursor links the graph to the map.*

The Windows integration test installed the distributed ZIP in a clean profile for each QGIS version, generated five transects on a synthetic DEM and reproduced the 3.00 m separation of one transect from its exported JSON. [Tested workflow](https://github.com/henryconteron/scarpkit/releases/tag/v0.2.0rc3.dev13)

## Run the included Teton example

Install from the tagged source and measure the included CSV. Run these commands from a terminal with Python and Git.

```bash
git clone --branch v0.2.0rc3.dev13 https://github.com/henryconteron/scarpkit.git
cd scarpkit
python -m pip install .
python -m scarpkit docs/benchmark_teton.csv --distance-column distance_m --elevation-column scarpkit_mean_m --upper -1050 -700 --lower 500 1800 --unit m --source "PyOSP Teton DEM clip, station 0.5" --output measurement_teton.json
```

The example writes `measurement_teton.json` with a vertical separation of about **149.80 m** under the default robust fit. Python can replay the report from the saved profile and fit parameters.

```python
import json
from pathlib import Path
import scarpkit as sk

report = json.loads(Path("measurement_teton.json").read_text(encoding="utf-8"))
metrics = sk.measure_scarp(**report["profile"], **report["parameters"])
```

## Measure from a DEM with Python

Install the GIS dependencies with `python -m pip install ".[gis]"`. Replace the example file names with a projected DEM and a mapped fault trace. The example assumes a CRS in metres and a verified crossing at the swath midpoint. Choose the fitting windows and projection center for your own transect.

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

# 3. Export the profile figure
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

For your own profile, supply a UTF-8 CSV with strictly increasing distances and elevations in the same linear unit.

The JSON preserves the measured profile, units, fit windows, requested and measured center, fitted lines, excluded distances, sensitivity range, flags, software versions, and hashes of the CSV and the measurement code. Add survey or DEM identifiers, CRS, vertical datum, resolution, station, surface interpretation and acquisition details to the source and notes as appropriate. Convert mixed elevation and distance units before measurement. To compare an external measurement of the same surfaces, add `--reference-vs` and `--reference-source`. An optional `--agreement-tolerance` records agreement against an absolute tolerance chosen for the study. This comparison applies to the supplied reference and preserves all review flags.

## Reproducing the comparisons

The default robust fit screens isolated elevation residuals within each user-selected surface, then fits a line to the retained samples. The reported SE is conditional on those points, the windows and the projection center. The plot also gives the observed range under one-sample window shifts. Use `method="ols"` to reproduce all-sample regression. Set `stability_tolerance` to change the relative range that triggers a window sensitivity flag (default 0.20).

Run `python examples/prepare_pyosp.py` once with internet access, then `python examples/benchmark_real_dems.py` to compare scarpkit with the underlying DEM cells in the Licking River and Teton swaths. With `openpyxl` installed, run `python examples/benchmark_sparta.py` for a paired comparison against 2,400 published synthetic profiles. Both scripts export figures and numerical comparisons to `docs/`. [Methods, results and interpretation](examples/data/README.md)

Run `python examples/benchmark_lost_river.py` for an offline comparison with six archived expert picks on three real topographic profiles. The table retains the case with insufficient samples. [Field-profile comparison](examples/data/lost_river/README.md)

## Field comparisons and limits

`center_sigma` adds uncertainty for an explicit center when using the spatial error model. This models a normal position independent of elevation errors and propagates its interaction with uncertain slopes. CSV accepts `--center-sigma` and QGIS provides **Center SD (m)**. The JSON and figure identify when the central 95% position range reaches a fitting window. [Derivation, assumptions and validation](docs/center-uncertainty.md)

`surface_tolerance` reviews each selected surface by projecting fits from both half-windows to the measurement center. The result shows which surfaces change beyond the study's absolute tolerance. CSV accepts `--surface-tolerance` and QGIS provides **Surface review tolerance (m)**. [Method and field-profile checks](docs/surface-review.md)

The optional spatial covariance model uses `elevation_sigma` and `correlation_length` in the profile's linear unit to propagate a stationary exponential elevation-error covariance, including dependence across both surface windows. The figure and JSON report show `spatial_uncertainty` alongside the residual fit SE. CSV accepts `--elevation-sigma` and `--correlation-length`. QGIS provides **Profile error SD (m)** and **Correlation length (m)**. Both parameters require an error model justified for the sampled profile. [Equations, validation and scope](docs/spatial-uncertainty.md)

See the [release audit](docs/release-audit.md) for the software checks, data corrections and supported measurement workflow.

| Site and comparison | Profiles | Mean absolute difference |
| --- | ---: | ---: |
| Wyoming, OLS on published profiles with digitized expert geometry | 24 | 0.046 m |
| Wyoming, DEM extraction along reconstructed transects | 13 | 1.053 m |
| Lost River, DEM extraction along original transects with published center | 13 | 0.279 m |
| Lost River, same DEM profiles and windows with automatic center | 13 | 0.895 m |

Thirteen of 30 preselected Lost River transects supported the full DEM comparison. Agreement varied by sector. Reconstructing the fits on 22 archived curves with recovered windows yielded a mean absolute difference of 0.0029 m. That calculation used the published curves and fit geometry. [Wyoming methods and results](examples/validation_wyoming/README.md) · [Lost River methods and results](examples/validation_lost_river_catalogue/README.md)

The Nura benchmarks compare the original photogrammetric DSM with local field controls in two spatially separated cohorts. The separate operator pilot uses ten coded transects and a versioned participant package. The Asal benchmark reconstructs scan lines from a published map and checks the original DEM against archived scarp elevations withheld from the reconstruction. [Nura methods](examples/validation_operators/README.md) · [Nura participant package](https://github.com/henryconteron/scarpkit/releases/download/v0.2.0rc3.dev7/nura_piloto.zip) · [Asal methods](examples/validation_asal/README.md)

The fit SE assumes independent residuals and fixed choices of samples, windows and center. Interpolated neighbors can share DEM cells. The report gives the range of separations obtained by moving the center anywhere between the windows with both lines fixed. The fitting-window check moves each window independently by one sample step by default. Set `window_shift` in Python, `--window-shift` on the command line or **Window shift (m)** in QGIS to use a distance appropriate to the study. These ranges describe geometric sensitivity. For a new site, record acquisition accuracy, units, datum and independent checks appropriate to the size of the offset. Field comparisons above evaluate vertical separation. Validation of tangent height and peak slope in the field remains open.

Python DEM extraction uses horizontal CRS units for distance, width and output elevations. A recognized band unit is converted automatically. For a missing or ambiguous tag, specify `elevation_unit="m"`, `"ft"` (international), `"us-ft"` or `"crs"` after consulting the DEM metadata. An untagged band with no explicit choice uses the horizontal unit and emits a warning. CSV inputs must already have common units. A surface separation can be interpreted as tectonic displacement only with geological evidence linking the surfaces.

## Citation

Cite Henry Patricio Conteron Moreta, *scarpkit*, with the version or commit used in your study and the citation for each input dataset. [v0.2.0rc3.dev13 archive](https://doi.org/10.5281/zenodo.24992923) · [All versions on Zenodo](https://doi.org/10.5281/zenodo.24762172) · [v0.1.0 archive](https://doi.org/10.5281/zenodo.24762173)
