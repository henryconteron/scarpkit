# scarpkit

**Fault-scarp morphometry in QGIS and Python**

[![CI](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml/badge.svg)](https://github.com/henryconteron/scarpkit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![DOI for Scarpkit 0.2.1rc17](https://zenodo.org/badge/DOI/10.5281/zenodo.25335249.svg)](https://doi.org/10.5281/zenodo.25335249)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

Explore topographic profiles, measure vertical separation between fitted surfaces, and export the geometry, elevation samples and fitting choices needed to reproduce each result.

**[Download the QGIS plugin](https://github.com/henryconteron/scarpkit/releases/download/v0.2.1rc17/scarpkit-qgis-0.2.1rc17.zip)** · [Installation](#install-in-qgis) · [QGIS screenshots and PDFs](#porotoyacu-qgis-workflow) · [Python example](#run-the-included-teton-example) · [Citation](#citation)

**Research preview · 0.2.1rc17**

Automated installation, measurement and export checks passed in clean profiles on QGIS 3.34.15 and 4.4.0 for Windows. The plugin and its measurement JSON both report `0.2.1rc17`. Independent operator testing and field validation of the experimental metrics remain open. [Release notes and limitations](docs/rc17.md)

![Teton Range front swath profile. The arrow shows 149.80 m of vertical separation between the fitted surfaces at the projection center.](docs/readme-teton-profile.png)

*Teton Range front, sampled from the PyOSP DEM. The solid fit segments span retained samples and the dashed lines project the fits to a common position. The arrow shows the vertical separation for the retained samples. The result is sensitive to which samples enter the fits.* [Reproduce the measurement](#run-the-included-teton-example) · [DEM and sampling methods](examples/data/README.md#licking-river-y-teton)

## How it works in QGIS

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

## Porotoyacu QGIS workflow

The four screenshots and four PDFs in this section are the examples archived with [Scarpkit 0.2.0rc3.dev14](https://doi.org/10.5281/zenodo.25020474). They illustrate the workflow. The panel layout and controls have since changed.

![Scarpkit's Profile tab in QGIS, with a transect crossing the Porotoyacu Fault and an orange marker at the corresponding position on the map and elevation graph.](docs/qgis-profile-explorer.png)

*Porotoyacu Fault, Ecuador. The 1.4 km transect samples a 700 m swath. The curve shows the mean elevation, the shaded band shows the minimum and maximum, and the orange marker links the active sample on the map and graph.*

### Transect series, measurement and export

![QGIS transect series tab with nine profiles perpendicular to the Porotoyacu Fault and the active elevation profile below the map.](docs/porotoyacu/qgis-porotoyacu-transects.png)

*Generate a series along the fault trace. This example uses 300 m spacing and 900 m transects. The plot displays the active transect.*

![QGIS scarp measurement tab with upper and lower fitting windows, projected surface fits and a vertical separation arrow.](docs/porotoyacu/qgis-porotoyacu-scarp.png)

*Choose the upper and lower fitting windows and the projection center. The arrow marks the vertical separation between the two fitted surfaces at that center.*

![QGIS export tab with three transects selected and controls for PDF layout, print scale and vertical exaggeration.](docs/porotoyacu/qgis-porotoyacu-export.png)

*Select the transects for a map plate and set the horizontal print scale and vertical exaggeration before exporting.*

### Exported PDFs

The PDFs show the original Porotoyacu exports. The 300 m swath follows a different transect from the 700 m swath in the screenshot. The scarp measurement below comes from the archived example.

| PDF | Contents |
| --- | --- |
| [Scarp measurement](docs/porotoyacu/Porotoyacu-escarpe.pdf) | Fitting windows, projected surfaces and 34.05 ± 1.96 m of vertical separation (one conditional standard error). |
| [Topographic swath](docs/porotoyacu/Porotoyacu-swath.pdf) | Mean elevation, minimum–maximum band and sample coverage for a 300 m swath. |
| [Three transects with location map](docs/porotoyacu/Porotoyacu-tres-transectos.pdf) | T02, T05 and T08 on identical axes in a 177 mm plate at 1:9,000 horizontal scale and 3× vertical exaggeration. |
| [Three transects on separate pages](docs/porotoyacu/Porotoyacu-transectos-por-pagina.pdf) | Shared axes at 1:5,000 horizontal scale and 5× vertical exaggeration. |

## Run the included Teton example

Install from the tagged source and measure the included CSV. Run these commands from a terminal with Python and Git.

```bash
git clone --branch v0.2.1rc17 https://github.com/henryconteron/scarpkit.git
cd scarpkit
python -m pip install .
python -m scarpkit docs/benchmark_teton.csv --distance-column distance_m --elevation-column scarpkit_mean_m --upper -1050 -700 --lower 500 1800 --unit m --source "PyOSP Teton DEM clip, station 0.5" --output measurement_teton.json
```

The default robust fit gives **149.80 m** of vertical separation at a projection center of −620 m. The conditional standard error is **1.20 m** for the retained samples, windows and center.

**Sensitivity to sample selection.** The fit retains 33 of 36 upper points and 123 of 131 lower points. Including all samples at the same center gives **139.16 m**. The nearest retained lower point lies 1,200 m from the center, so a small change in slope can shift the projected elevation appreciably. The JSON flags this sensitivity. Use this example to reproduce a calculation. Its geological interpretation requires independent evidence that the two flanks preserve the same original surface.

Python can replay the report from the saved profile and fit parameters.

```python
import json
from pathlib import Path
import scarpkit as sk

report = json.loads(Path("measurement_teton.json").read_text(encoding="utf-8"))
metrics = sk.measure_scarp(**report["profile"], **report["parameters"])
```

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
  --upper -65 -20 --lower 20 65 --unit m --source "Teton DEM swath, station 0.5" \
  --output measurement.json --figure measurement.pdf
```

## Measuring a CSV and sharing the result

For your own profile, supply a UTF-8 CSV with strictly increasing distances and elevations in the same linear unit.

Add `--figure measurement.pdf` (or `.svg`, `.png`) to write the measurement figure next to the JSON. It shows the sampled elevation and both fitted surfaces with the same review notes as the QGIS export; the swath envelope, azimuth and width belong to `plot_scarp`, which needs the sampled swath. Set `--figure-dpi` for raster output.

The JSON preserves the measured profile, units, fit windows, requested and measured center, fitted lines, excluded distances, sensitivity range, flags, software versions, and hashes of the CSV and the measurement code. Add survey or DEM identifiers, CRS, vertical datum, resolution, station, surface interpretation and acquisition details to the source and notes as appropriate. Convert mixed elevation and distance units before measurement. To compare an external measurement of the same surfaces, add `--reference-vs` and `--reference-source`. An optional `--agreement-tolerance` records agreement against an absolute tolerance chosen for the study. This comparison applies to the supplied reference and preserves all review flags.

## Reproducing the comparisons

The default robust fit screens isolated elevation residuals within each user-selected surface, then fits a line to the retained samples. The reported SE is conditional on those points, the windows and the projection center. The plot also gives the observed range under one-sample window shifts. Use `method="ols"` to reproduce all-sample regression. Set `stability_tolerance` to change the relative range that triggers a window sensitivity flag (default 0.20).

Run `python examples/prepare_pyosp.py` once with internet access, then `python examples/benchmark_real_dems.py` to compare scarpkit with the underlying DEM cells in the Licking River and Teton swaths. With `openpyxl` installed, run `python examples/benchmark_sparta.py` for a paired comparison against 2,400 published synthetic profiles. Both scripts export figures and numerical comparisons to `docs/`. [Methods, results and interpretation](examples/data/README.md)

Run `python examples/benchmark_lost_river.py` for an offline comparison with six archived expert picks on three real topographic profiles. The table retains the case with insufficient samples. [Field-profile comparison](examples/data/lost_river/README.md)

## Field comparisons and limits

`center_sigma` adds uncertainty for an explicit center when using the spatial error model. This models a normal position independent of elevation errors and propagates its interaction with uncertain slopes. CSV accepts `--center-sigma` and QGIS provides **Center SD (m)**. The JSON and figure identify when the central 95% position range reaches a fitting window. [Derivation, assumptions and validation](docs/center-uncertainty.md)

`surface_tolerance` reviews each selected surface by projecting fits from both half-windows to the measurement center. The result shows which surfaces change beyond the study's absolute tolerance. CSV accepts `--surface-tolerance` and QGIS provides **Surface review tolerance (m)**. [Method and field-profile checks](docs/surface-review.md)

The optional spatial covariance model uses `elevation_sigma` and `correlation_length` in the profile's linear unit to propagate a stationary exponential elevation-error covariance, including dependence across both surface windows. The figure and JSON report show `spatial_uncertainty` alongside the residual fit SE. CSV accepts `--elevation-sigma` and `--correlation-length`. QGIS provides **Profile error SD (m)** and **Correlation length (m)**. Both parameters require an error model justified for the sampled profile. [Equations, validation and scope](docs/spatial-uncertainty.md)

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

Cite the specific version used in your analysis and cite each input dataset separately. The project DOI resolves to the latest deposit. [Archived dev15](https://doi.org/10.5281/zenodo.25032509) · [Archived dev14](https://doi.org/10.5281/zenodo.25020474)
