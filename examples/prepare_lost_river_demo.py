"""Prepare the Lost River QGIS demo from the pinned Zenodo supplementary archive."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.windows import Window
from scipy.io import loadmat
from shapely.geometry import LineString

import scarpkit as sk

ARCHIVE_SHA = "944adf668e49545ee04405b437cfe1ca4b1ee0ceebe6c017fe98600ca5ef9d08"
DEM_SHA = "c053ee616711e9f4011564f91aa241a807f57743870d90995c4bd4f8a6204171"
SUPPLEMENT = "https://doi.org/10.5281/zenodo.4247586"
COLLECTION = "https://doi.org/10.5069/G94M92Q1"
STUDY = "https://doi.org/10.1038/s41597-021-00838-6"
SOURCE_FOLDER = "FaultVerticalSeparation"
LENGTH, WIDTH, STEP = 20.0, 2.0, 0.2
GUIDE = Path(__file__).resolve().parent / "data/lost_river_demo/README.md"


def sha256(file):
    with file.open("rb") as handle:
        digest = hashlib.sha256()
        for part in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def crop_dem(source, output, midpoint):
    # Choose a 25 m margin on the west and stay inside the published western tile.
    x, y = midpoint
    with rasterio.open(source) as src:
        if src.crs.to_epsg() != 32612 or src.units != ("metre",):
            raise ValueError("Unexpected CRS or elevation unit in the source GeoTIFF.")
        window = src.window(x - 25, y - 25, x + 13, y + 25)
        left, top = int(np.floor(window.col_off)), int(np.floor(window.row_off))
        right = int(np.ceil(window.col_off + window.width))
        bottom = int(np.ceil(window.row_off + window.height))
        if not (0 <= left < right <= src.width and 0 <= top < bottom <= src.height):
            raise ValueError("The crop exceeds the source tile.")
        window = Window(left, top, right - left, bottom - top)
        pixels = src.read(1, window=window)
        transform = src.window_transform(window)
        with rasterio.open(
            output,
            "w",
            driver="GTiff",
            width=window.width,
            height=window.height,
            count=1,
            dtype=src.dtypes[0],
            crs=src.crs,
            transform=transform,
            nodata=src.nodata,
            compress="deflate",
        ) as dst:
            dst.write(pixels, 1)
            dst.set_band_unit(1, "metre")
            dst.update_tags(
                AREA_OR_POINT="Area",
                SOURCE_DOI=SUPPLEMENT,
                LICENSE="CC BY 4.0",
                SOURCE_DEM="DEM0.TIF",
            )
    with rasterio.open(output) as cropped:
        if not np.array_equal(cropped.read(1), pixels, equal_nan=True):
            raise ValueError("The crop altered source pixel values.")
        return {
            "horizontal_crs": "EPSG:32612",
            "horizontal_unit": "m",
            "elevation_unit": "m",
            "vertical_reference_collection": "WGS 84 ellipsoid, as documented by OpenTopography",
            "vertical_reference_in_source_geotiff": None,
            "pixel_size_m": list(cropped.res),
            "dtype": cropped.dtypes[0],
            "pixel_registration": "area",
            "width_pixels": cropped.width,
            "height_pixels": cropped.height,
            "bounds_utm": list(cropped.bounds),
            "nodata": cropped.nodata,
            "scale": cropped.scales[0],
            "offset": cropped.offsets[0],
            "transform": list(cropped.transform)[:6],
            "source_window_col_row_width_height": [
                left,
                top,
                window.width,
                window.height,
            ],
            "processing": "Pixel-aligned crop and lossless compression; elevations and horizontal CRS unchanged.",
        }


def prepare(archive_path, output_zip, seven_zip):
    if sha256(archive_path) != ARCHIVE_SHA:
        raise ValueError(
            "The input archive SHA-256 does not match the published fixture."
        )
    with TemporaryDirectory() as directory:
        work = Path(directory)
        with ZipFile(archive_path) as archive:
            packed_dem = work / "DEM0_b.7z"
            packed_dem.write_bytes(
                archive.read(f"{SOURCE_FOLDER}/DEM/{packed_dem.name}")
            )
            mat = work / "transect_1.mat"
            mat.write_bytes(
                archive.read(f"{SOURCE_FOLDER}/MEASURES_EXAMPLE/{mat.name}")
            )
        subprocess.run(
            [seven_zip, "e", "-y", "-o" + directory, str(packed_dem), "DEM0.TIF"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        source = work / "DEM0.TIF"
        if sha256(source) != DEM_SHA:
            raise ValueError("Unexpected checksum for DEM0.TIF.")
        pick = loadmat(mat, simplify_cells=True)["transect_results"][0]

        # The archived line is at the start of the published 2 m cross-line band.
        # Shift its midpoint halfway across so the scarpkit swath spans that strip.
        angle = np.deg2rad(pick["strike_major_fault"])
        cross = np.array([np.cos(angle), -np.sin(angle)])
        tangent = np.array([-cross[1], cross[0]])
        fault_position = np.array([pick["x"][2], pick["y"][2]])
        midpoint = fault_position + tangent * (WIDTH / 2)
        guide_start = fault_position
        guide_end = fault_position + tangent * WIDTH
        start, end = midpoint - cross * LENGTH / 2, midpoint + cross * LENGTH / 2
        picks = pick["x_rot"][:5] - pick["rupture_dist"]
        # The east (right) projected surface is higher for this archived pick.
        upper, lower = tuple(picks[3:5]), tuple(picks[:2])
        reference = float(pick["throw"])
        dem = work / "lost_river_dem.tif"
        raster = crop_dem(source, dem, midpoint)

        vectors = work / "lost_river_lines.gpkg"
        gpd.GeoDataFrame(
            {"name": ["Station guide"]},
            geometry=[LineString([guide_start, guide_end])],
            crs=32612,
        ).to_file(vectors, layer="station_guide", index=False)
        gpd.GeoDataFrame(
            {"name": ["Measurement transect"]},
            geometry=[LineString([start, end])],
            crs=32612,
        ).to_file(vectors, layer="transect", index=False, mode="a")

        # Pass only the station guide to the library's vector-file entry point.
        guide = work / "station_guide.gpkg"
        gpd.read_file(vectors, layer="station_guide").to_file(guide, index=False)
        swath = sk.extract_swath(dem, guide, length=LENGTH, width=WIDTH, step=STEP)
        results = {
            method: sk.measure_scarp(
                swath.distance, swath.mean, upper, lower, 0.0, method=method
            )
            for method in ("ols", "robust")
        }
        if swath.valid_sample_counts.min() != swath.requested_samples_per_position:
            raise ValueError("The reference measurement expects complete DEM coverage.")
        expected = {
            "reference_vs_m": reference,
            **{
                f"{method}_vs_m": result.vertical_separation
                for method, result in results.items()
            },
        }
        report = sk.measurement_record(
            swath.distance,
            swath.mean,
            upper,
            lower,
            unit="m",
            source="Lost River Fault, Zenodo 4247586, DEM0.TIF",
            notes="Transect 1 / pick 1. Station 50%, 20 m by 2 m swath, step 0.2 m. WGS 84 ellipsoid per collection metadata.",
            scarp_center=0.0,
            method="ols",
            reference_vs=reference,
            reference_source=SUPPLEMENT,
        )
        report["coverage"] = swath.coverage_summary(upper, lower)
        report["coverage"]["valid_samples_per_position"] = (
            swath.valid_sample_counts.tolist()
        )
        (work / "measurement.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        with (work / "profile.csv").open("w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(
                ["distance", "elevation", "valid_samples", "requested_samples"]
            )
            writer.writerows(
                zip(
                    swath.distance,
                    swath.mean,
                    swath.valid_sample_counts,
                    [swath.requested_samples_per_position] * swath.distance.size,
                )
            )
        fig, _ = sk.plot_scarp(
            swath,
            results["ols"],
            upper,
            lower,
            title="Lost River Fault · Transect 1",
            save_path=work / "profile.pdf",
            show_windows=True,
        )
        plt.close(fig)

        case = {
            "source": {
                "study_doi": STUDY,
                "archive_doi": SUPPLEMENT,
                "archive_sha256": ARCHIVE_SHA,
                "raster_collection_doi": COLLECTION,
                "archive_dem": "DEM/DEM0_b.7z:DEM0.TIF",
                "archive_dem_sha256": DEM_SHA,
                "licence": "CC BY 4.0",
                "licence_url": "https://creativecommons.org/licenses/by/4.0/",
                "reference_file": "MEASURES_EXAMPLE/transect_1.mat",
                "reference_pick": 1,
                "reference_quality_code": int(pick["quality"]),
            },
            "raster": raster,
            "parameters": {
                "length_m": LENGTH,
                "width_m": WIDTH,
                "step_m": STEP,
                "station_fraction": 0.5,
                "upper_range_m": list(upper),
                "lower_range_m": list(lower),
                "fixed_center_m": 0.0,
                "azimuth_grid_deg": swath.azimuth_deg,
                "elevation_unit": "metres",
                "fault_pick_utm": fault_position.tolist(),
                "station_midpoint_utm": midpoint.tolist(),
                "transect_start_utm": start.tolist(),
                "transect_end_utm": end.tolist(),
            },
            "expected": expected,
            "checksums": {
                name: sha256(work / name)
                for name in (dem.name, vectors.name, "profile.csv")
            },
        }
        (work / "case.json").write_text(
            json.dumps(case, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        output_zip.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output_zip, "x", ZIP_DEFLATED) as result_zip:
            for name in (
                dem.name,
                vectors.name,
                "case.json",
                "measurement.json",
                "profile.csv",
                "profile.pdf",
            ):
                result_zip.write(work / name, name)
            result_zip.write(GUIDE, "README.md")
        print(json.dumps({"result_zip": str(output_zip), **expected}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive",
        type=Path,
        help="Original FaultVerticalSeparation.zip from Zenodo 4247586",
    )
    parser.add_argument("--seven-zip", default="7z", help="Path to the 7z executable")
    parser.add_argument("--output", type=Path, required=True, help="New ZIP file")
    args = parser.parse_args()
    prepare(args.archive, args.output, args.seven_zip)
