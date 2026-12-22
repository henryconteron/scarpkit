# Scarpkit

**Fault-scarp morphometry in QGIS and Python** · [Español](README.es.md)

[![DOI for Scarpkit 0.2.1rc17](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25335249-007396.svg)](https://doi.org/10.5281/zenodo.25335249)
[![CI](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml/badge.svg)](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Scarpkit is an open-source QGIS plugin and Python library for measuring **vertical separation across fault scarps**. Extract a profile or a swath from a digital elevation model (DEM). Compare how the estimate changes when you move the fitting windows or the projection center. Save the samples and fit parameters so another researcher can reproduce the measurement.

**[Download for QGIS](https://github.com/henryconteron/scarpkit/releases/download/v0.2.1rc17/scarpkit-qgis-0.2.1rc17.zip)** · [Install](#install-in-qgis) · [Python example](#synthetic-example) · [Evidence and limits](#field-comparisons-and-limits) · [Cite](#citation)

![Synthetic elevation profile with two fitting windows. Projecting both fitted lines to the center gives 3.0 m of vertical separation.](docs/synthetic-profile.png)

**Why does a 4.60 m elevation difference give 3.00 m of separation?** In this synthetic profile, the two marked points are 40 m apart. The 4% slope accounts for 1.60 m of the difference. Projecting both fitted lines to the same position recovers the **3.00 m** built into the profile.

[Input data · 501 samples](examples/synthetic-scarp.csv) · [View the rc17 result](examples/synthetic-scarp-result.json) · [Raw CSV](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/examples/synthetic-scarp.csv) · [Raw JSON](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/examples/synthetic-scarp-result.json)

**Offline copy.** Right-click [Save the bilingual HTML file](https://github.com/henryconteron/scarpkit/raw/refs/heads/main/docs/Scarpkit-rc17.html) and choose **Save link as**. Keep the `.html` extension and open the saved file in a browser. It includes the CSV and JSON.

The figure illustrates the calculation. The JSON contains the original Python result. Field interpretation requires independent evidence that the two flanks preserve the same original surface.

**What changes when the surfaces are not parallel?** The first example gives 3.00 m at any center. In this second profile, the upper surface falls 6 cm per meter and the lower one falls 2 cm. Move the projection center 5 m to the right, keeping both fits fixed, and the separation decreases by **0.20 m**.

![The same two lines give 3.20 m at −5 m, 3.00 m at 0 m and 2.80 m at +5 m. The shaded fitting windows stay fixed.](docs/synthetic-nonparallel.png)

The three arrows show alternative readings of **one profile**. Zero is a chosen reference. Locating a fault trace in the field requires independent evidence.

[Reproduce all three projections](#nonparallel-surfaces) · [Input CSV](examples/synthetic-nonparallel.csv) · [Results in JSON](examples/synthetic-nonparallel-results.json)

**Research preview · 0.2.1rc17**  
Developed by [Henry Patricio Conteron Moreta](https://orcid.org/0009-0004-8681-3594). Automated installation, measurement and export checks passed on QGIS 3.34.15 and 4.4.0 for Windows. [Release notes and limitations](docs/rc17.md)

## How it works in QGIS

1. Select a projected DEM and draw a profile or generate transects along a fault trace.
2. Mark both surfaces and choose a projection center. Compare alternative fits without replacing your first interpretation.
3. Export the profile, figure and measurement report. [Guía de instalación y medición en español](qgis_plugin/README.md#instalación-y-medición)


| Tab | Workflow |
| --- | --- |
| **Profile** | Draw a line or select an existing feature. Sample the centerline or a swath with mean and minimum–maximum elevations. Move the cursor on the map or graph to inspect the corresponding sample. |
| **Transect series** | Generate transects along a mapped or drawn trace. Set spacing, length, swath width and orientation. Use the local perpendicular, an angle relative to the trace or a fixed grid azimuth. |
| **Measure scarp** | Fit the upper and lower surfaces of a straight transect and choose the projection center. Review coverage and sensitivity. Returning to a previously measured profile restores its fitting windows and center. |
| **Export** | Choose a profile, swath, transect series or scarp measurement. Export PDF, SVG or PNG figures, with shared axes and print scale for comparing transects. Data formats include CSV, tab-delimited TXT and XLSX with openpyxl, plus GeoPackage for series geometry and JSON for scarp measurements. |

[Detailed QGIS guide in Spanish](qgis_plugin/README.md) · [Methods and validation limits](#field-comparisons-and-limits)

### Review a measurement

1. Use **Suggest windows** to preview fitting intervals. Check that the two flanks represent the same displaced surface before accepting either interval.
2. Open **Compare windows** and inspect the **Stability assistant**. It moves one window edge at a time, keeping the center fixed. The original interpretation stays active.
3. Use **Review extrapolation** to inspect the projected surfaces. A small range under window shifts is conditional on the interpretation. Preserve plausible alternatives if they give different separations.

Scale-dependent slope and face fitting are experimental options under **Fit and uncertainty**. [Screening rules and worked instructions in Spanish](qgis_plugin/README.md)

## Install in QGIS

The plugin requires QGIS 3.34 or later with GDAL, NumPy, SciPy and Matplotlib. Excel export also requires openpyxl. [Release notes](https://github.com/henryconteron/scarpkit/releases/tag/v0.2.1rc17)

1. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP** and select `scarpkit-qgis-0.2.1rc17.zip`.
2. Load a local DEM in a projected CRS. Open **Plugins → scarpkit → Explorar perfiles**, select a DEM band and confirm its elevation unit.
3. Draw a line or choose one from a vector layer. To measure a scarp, select a straight transect and click **Medir escarpe**. [Detailed QGIS guide in Spanish](qgis_plugin/README.md)

**Verify the installer.** The SHA-256 of `scarpkit-qgis-0.2.1rc17.zip` is
`86e25b71818ae72e216a8f40e48280f56864c9fca7c2a80da8f25bea765938ee`.
If you downloaded the source archive from Zenodo, extract it once and select the [inner installer](qgis_plugin/installers/scarpkit-qgis-0.2.1rc17.zip) in QGIS. Leave the installer compressed.

Use **Limpiar perfil** to clear map highlights and the active plot. The **Quitar…** menu removes an individual generated transect or an entire temporary series.

Change the interface under **Plugins → scarpkit → Language… / Idioma…**. To place one perpendicular transect from the measurement panel, choose a fault layer and click **Use or pick fault line**. If one feature is already selected, Scarpkit uses it. Otherwise, click the trace on the map.

## Synthetic example

Use the [501-sample CSV](examples/synthetic-scarp.csv) to reproduce the measurement illustrated above. The two planar surfaces follow `z = 103 − 0.04x` and `z = 100 − 0.04x`, with distance and elevation in metres. A smooth transition joins them from −9 to +9 m. Each fit uses 156 samples outside the transition. The projection center is fixed at 0 m.

From the repository root, use Python 3.9 or later. The example file is in the current documentation. For the archived rc17 release, [download the CSV separately](https://raw.githubusercontent.com/henryconteron/scarpkit/main/examples/synthetic-scarp.csv) and place it in `examples/`.

```bash
python -m pip install .
python -m scarpkit examples/synthetic-scarp.csv --upper -45 -14 --lower 14 45 --center 0 --method ols --unit m --source "Synthetic scarp, 4 percent slope" --output synthetic.json --figure synthetic.svg
```

The command writes a JSON report and an SVG measurement plot. Use new output names when repeating the command. Compare `metrics.vertical_separation` with the [reference JSON](examples/synthetic-scarp-result.json). The expected separation is **3.00 m** to two decimal places. The SVG layout differs from the explanatory figure above. This checks the calculation for known geometry. Field accuracy and agreement between independent operators remain open questions.

To replay the measurement from the saved samples and fitting parameters in Python, run

```python
import json
from pathlib import Path

import scarpkit as sk

report = json.loads(Path("synthetic.json").read_text(encoding="utf-8"))
metrics = sk.measure_scarp(**report["profile"], **report["parameters"])
print(f"{metrics.vertical_separation:.2f} m")
```

### Nonparallel surfaces

The [second CSV](examples/synthetic-nonparallel.csv) uses the same 501 distances, sampling interval (0.20 m) and fitting windows as the first example. For distance `x` in metres, the two lines are `A(x) = 103 − 0.06x` and `B(x) = 100 − 0.02x`. Between −9 and +9 m, a smooth transition joins them with `z = A + (B − A)t²(3 − 2t)`, where `t = (x + 9)/18`. The profile follows A to the left and B to the right.

At a common center `C`, the separation is `|A(C) − B(C)| = |3 − 0.04C|` metres. Across the three positions below, the upper line stays above the lower one.

| Center (m) | Upper projection (m) | Lower projection (m) | Vertical separation (m) |
|---:|---:|---:|---:|
| −5 | 103.30 | 100.10 | **3.20** |
| 0 | 103.00 | 100.00 | **3.00** |
| +5 | 102.70 | 99.90 | **2.80** |

Run this from the repository root after installing Scarpkit. If you use the archived rc17 distribution, save the [second CSV](https://raw.githubusercontent.com/henryconteron/scarpkit/main/examples/synthetic-nonparallel.csv) in `examples/` first.

```python
import numpy as np
import scarpkit as sk

x, z = np.loadtxt("examples/synthetic-nonparallel.csv", delimiter=",", skiprows=1).T
for center in (-5, 0, 5):
    m = sk.measure_scarp(x, z, (-45, -14), (14, 45), scarp_center=center, method="ols")
    print(f"{center:+d} m  {m.vertical_separation:.2f} m")
    assert abs(m.vertical_separation - abs(3 - 0.04 * center)) < 1e-9
```

The [comparison JSON](examples/synthetic-nonparallel-results.json) summarizes these three runs. The 0.40 m span measures sensitivity to the chosen positions. It does not quantify field accuracy or define a confidence interval.

## Measure from a DEM with Python

> **External DEM masks.** Use an isolated Python environment. When Rasterio 1.5.2 inherited GDAL drivers from a QGIS installation, LIBERTIFF ignored an external mask in a test. Check the active driver and a known invalid pixel before interpreting profiles. [Diagnostic and scope](docs/rc17.md#external-raster-masks)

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

# 4. Keep the sampled profile for the command line, QGIS or a repository
swath.to_csv("swath_profile.csv")
```

`SwathProfile.to_csv` writes `distance`, `elevation`, `median`, `std`, `min`, `max` and, when the swath kept its coverage counts, `valid_samples` and `requested_samples`. The `elevation` column holds the swath mean, so the file measures straight away:

```bash
python -m scarpkit swath_profile.csv \
  --upper -65 -20 --lower 20 65 --unit m --source "Survey DEM, transect 01" \
  --output measurement.json --figure measurement.pdf
```

## Measuring a CSV and sharing the result

For your own profile, supply a UTF-8 CSV with strictly increasing distances and elevations in the same linear unit.

Add `--figure measurement.pdf` (or `.svg`, `.png`) to write the measurement figure next to the JSON. It shows the sampled elevation and both fitted surfaces with the same review notes as the QGIS export; the swath envelope, azimuth and width belong to `plot_scarp`, which needs the sampled swath. Set `--figure-dpi` for raster output.

The JSON preserves the measured profile, units, fit windows, requested and measured center, fitted lines, excluded distances, sensitivity range, flags, software versions, and hashes of the CSV and the measurement code. Add survey or DEM identifiers, CRS, vertical datum, resolution, station, surface interpretation and acquisition details to the source and notes as appropriate. Convert mixed elevation and distance units before measurement. To compare an external measurement of the same surfaces, add `--reference-vs` and `--reference-source`. An optional `--agreement-tolerance` records agreement against an absolute tolerance chosen for the study. This comparison applies to the supplied reference and preserves all review flags.

## Reproducing the comparisons

The default robust fit screens isolated elevation residuals within each user-selected surface, then fits a line to the retained samples. The reported SE is conditional on those points, the windows and the projection center. The plot also gives the observed range under one-sample window shifts. Use `method="ols"` to reproduce all-sample regression. Set `stability_tolerance` to change the relative range that triggers a window sensitivity flag (default 0.20).

Run `python examples/prepare_pyosp.py` once with internet access, then `python examples/benchmark_real_dems.py` to compare scarpkit with the underlying DEM cells in two topographic swaths from PyOSP. With `openpyxl` installed, run `python examples/benchmark_sparta.py` for a paired comparison against 2,400 published synthetic profiles. Both scripts export figures and numerical comparisons to `docs/`. [Methods, results and interpretation](examples/data/README.md)

Run `python examples/benchmark_lost_river.py` for an offline comparison with six archived expert picks on three real topographic profiles. The table retains the case with insufficient samples. [Field-profile comparison](examples/data/lost_river/README.md)

## Field comparisons and limits

`center_sigma` adds uncertainty for an explicit center when using the spatial error model. This models a normal position independent of elevation errors and propagates its interaction with uncertain slopes. CSV accepts `--center-sigma` and QGIS provides **Center SD (m)**. The JSON and figure identify when the central 95% position range reaches a fitting window. [Derivation, assumptions and validation](docs/center-uncertainty.md)

`surface_tolerance` reviews each selected surface by projecting fits from both half-windows to the measurement center. The result shows which surfaces change beyond the study's absolute tolerance. CSV accepts `--surface-tolerance` and QGIS provides **Surface review tolerance (m)**. [Method and field-profile checks](docs/surface-review.md)

The optional spatial covariance model uses `elevation_sigma` and `correlation_length` in the profile's linear unit to propagate a stationary exponential elevation-error covariance, including dependence across both surface windows. The figure and JSON report show `spatial_uncertainty` alongside the residual fit SE. CSV accepts `--elevation-sigma` and `--correlation-length`. QGIS provides **Profile error SD (m)** and **Correlation length (m)**. Both parameters require an error model justified for the sampled profile. [Equations, validation and scope](docs/spatial-uncertainty.md)

A numerical comparison on the same input data tests consistency. A field estimate also depends on the choice of surfaces, the fault trace and the scale of the topography. Independent operator agreement and field validation of experimental metrics remain pending.

See the [rc17 checks and known limitations](docs/rc17.md). The [earlier 0.2.0rc2 audit](docs/release-audit.md) documents the origin of the benchmark examples. Archived reports retain the software version used to create them.

| Site and comparison | Profiles | Mean absolute difference |
| --- | ---: | ---: |
| Wyoming, OLS on published profiles with digitized expert geometry | 24 | 0.046 m |
| Wyoming, DEM extraction along reconstructed transects | 13 | 1.053 m |
| Lost River, DEM extraction along original transects with published center | 13 | 0.279 m |
| Lost River, same DEM profiles and windows with automatic center | 13 | 0.895 m |

Thirteen of 30 preselected Lost River transects supported the full DEM comparison. Agreement varied by sector. Reconstructing the fits on 22 archived curves with recovered windows yielded a mean absolute difference of 0.0029 m. That calculation used the published curves and fit geometry. [Wyoming methods and results](examples/validation_wyoming/README.md) · [Lost River methods and results](examples/validation_lost_river_catalogue/README.md)

The Nura benchmarks compare the original photogrammetric DSM with local field controls in two spatially separated cohorts. The legacy Nura participant download contains ten coded transects and its own dev14 plugin. Keep that protocol separate from rc17 testing. The Asal benchmark reconstructs scan lines from a published map and checks the original DEM against archived scarp elevations withheld from the reconstruction. [Nura methods](examples/validation_operators/README.md) · [Nura participant guide and downloads](examples/validation_operators/GU%C3%8DA.md) · [Asal methods](examples/validation_asal/README.md)

The fit SE assumes independent residuals and fixed choices of samples, windows and center. Interpolated neighbors can share DEM cells. The report gives the range of separations obtained by moving the center anywhere between the windows with both lines fixed. The fitting-window check moves each window independently by one sample step by default. Set `window_shift` in Python, `--window-shift` on the command line or **Window shift (m)** in QGIS to use a distance appropriate to the study. These ranges describe geometric sensitivity. For a new site, record acquisition accuracy, units, datum and independent checks appropriate to the size of the offset. Field comparisons above evaluate vertical separation. Validation of tangent height and peak slope in the field remains open.

Python DEM extraction uses horizontal CRS units for distance, width and output elevations. A recognized band unit is converted automatically. For a missing or ambiguous tag, specify `elevation_unit="m"`, `"ft"` (international), `"us-ft"` or `"crs"` after consulting the DEM metadata. An untagged band with no explicit choice uses the horizontal unit and emits a warning. CSV inputs must already have common units. A surface separation can be interpreted as tectonic displacement only with geological evidence linking the surfaces.

## Citation

Conteron Moreta, H. P. (2026). *Scarpkit* (0.2.1rc17) [Software]. Zenodo. [10.5281/zenodo.25335249](https://doi.org/10.5281/zenodo.25335249)

[GitHub release](https://github.com/henryconteron/scarpkit/releases/tag/v0.2.1rc17) · [Project DOI, all versions](https://doi.org/10.5281/zenodo.24762172)

Cite the specific version used in your analysis and cite each input dataset separately. The project DOI resolves to the latest deposit.
