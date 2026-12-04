"""Freeze a spatial cohort and prepare native DSM crops for the operator trial."""

import argparse
import csv
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dist/validation/nura"
SOURCES = {
    "SlipVectors.txt": "264a01657f131efeb023eed307c7a235",
    "2008NuraRupture.zip": "3c4f338be5a3cf656322a045ba758cee",
}


def write_csv(path, rows):
    fields = list(dict.fromkeys(field for row in rows for field in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def tiles(data):
    html = (data / "opentopo.html").read_bytes().decode("utf-8", errors="replace")
    anchors = re.split(
        r'href="(https://opentopography\.s3\.sdsc\.edu/[^"]+/set\d_dem_\d.TIF)"',
        html,
    )
    for url, part in zip(anchors[1::2], anchors[2::2]):
        extent = re.search(
            r"North-East \(X, Y\): \(([\d.]+), ([\d.]+)\).*?"
            r"South-West \(X, Y\): \(([\d.]+), ([\d.]+)\)",
            part,
            re.DOTALL,
        )
        if extent:
            east, north, west, south = map(float, extent.groups())
            yield url, west, south, east, north


def select(data, excluded_stations=(), *, prefix="N"):
    for name, expected in SOURCES.items():
        digest = hashlib.md5((data / name).read_bytes(), usedforsecurity=False)
        if digest.hexdigest() != expected:
            raise ValueError(f"Source hash mismatch for {name}")
    archive = data / "2008NuraRupture.zip"
    path = "2008NuraRupture/2008Nura_UTM43N.shp"
    shape = gpd.read_file(f"/vsizip/{archive.resolve().as_posix()}/{path}")
    if shape.crs.to_epsg() != 32643:
        raise ValueError("Unexpected CRS of source lines")
    tile_bounds = list(tiles(data))
    if not tile_bounds:
        raise ValueError("No Nura tile extents found")
    with (data / "SlipVectors.txt").open(encoding="utf-8-sig", newline="") as stream:
        controls = list(csv.DictReader(stream, delimiter="\t"))
    groups = [[], [], [], []]
    for row in controls:
        try:
            e, n, bearing, ud, station = [
                float(row[k])
                for k in (
                    "xcoord",
                    "ycoord",
                    "local trace bearing",
                    "UD [cm]",
                    "rel. Distance along strike",
                )
            ]
        except (TypeError, ValueError):
            continue
        if not np.isfinite([e, n, bearing, ud, station]).all() or ud <= 0:
            continue
        if row["feature"].lower() in ("broken clast", "subsidence"):
            continue
        point = Point(e, n)
        distances = shape.geometry.distance(point)
        closest = shape.loc[distances.idxmin()]
        if distances.min() > 1.5 or not 0 <= station < 6000:
            continue
        if any(abs(station - other) < 50 for other in excluded_stations):
            continue
        az = np.deg2rad(bearing)
        along = np.array([np.sin(az), np.cos(az)])
        across = np.array([along[1], -along[0]])
        xy = np.array([e, n])
        intersection = closest.geometry.intersection(
            LineString([xy - 2 * across, xy + 2 * across])
        )
        if intersection.geom_type != "Point" or intersection.is_empty:
            continue
        center = np.array([intersection.x, intersection.y])
        face = LineString([center - 6 * across, center + 6 * across])
        intersections = (
            shape.loc[shape.intersects(face)].geometry.union_all().intersection(face)
        )
        if intersections.geom_type != "Point":
            continue
        x, y = center
        candidates = [
            url
            for url, west, south, east, north in tile_bounds
            if west + 12 < x < east - 12 and south + 12 < y < north - 12
        ]
        if not candidates:
            continue
        sector = int(station // 1500) + 1
        groups[sector - 1].append(
            {
                "sector": sector,
                "field_id": row["GPS name (#)"],
                "feature": row["feature"],
                "field_vertical_m": ud / 100,
                "field_description": row["Comment"],
                "station_m": station,
                "trace_id": int(closest.OBJECTID),
                "field_offset_from_trace_m": intersection.distance(point),
                "easting": x,
                "northing": y,
                "bearing": bearing,
                "source_urls": "|".join(sorted(candidates)),
            }
        )
    selected = []
    for eligible in groups:
        ordered = sorted(eligible, key=lambda row: (row["station_m"], row["field_id"]))
        for block in np.array_split(ordered, min(3, len(ordered))) if ordered else ():
            selected.append(
                dict(block[len(block) // 2], case=f"{prefix}{len(selected) + 1:02}")
            )
    return selected


def crop(data, row):
    name = row["case"]
    x, y = float(row["easting"]), float(row["northing"])
    folder = data / "operadores" / name
    folder.mkdir(parents=True, exist_ok=True)
    # Keep the source's pixel grid and elevations, including mask and scale.
    for url in row["source_urls"].split("|"):
        with rasterio.Env(  # noqa: SIM117
            GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
            GDAL_HTTP_TIMEOUT="25",
            GDAL_HTTP_MAX_RETRY="1",
        ):
            with rasterio.open("/vsicurl/" + url) as src:
                if src.crs.to_epsg() != 32643 or src.count != 1:
                    raise ValueError("Unexpected source raster specifications")
                cut = from_bounds(
                    x - 12, y - 12, x + 12, y + 12, transform=src.transform
                )
                window = cut.round_offsets().round_lengths()
                array = src.read(1, window=window, masked=True)
                mask = np.ma.getmaskarray(array)
                if mask.all():
                    continue
                path = folder / "superficie.tif"
                with rasterio.open(
                    path,
                    "w",
                    driver="GTiff",
                    width=array.shape[1],
                    height=array.shape[0],
                    count=1,
                    dtype=array.dtype,
                    crs=src.crs,
                    transform=src.window_transform(window),
                    nodata=src.nodata,
                    compress="deflate",
                ) as out:
                    out.write(array, 1, masked=True)
                    out.scales, out.offsets = src.scales, src.offsets
                    out.set_band_unit(1, "metre")
                    out.update_tags(SOURCE_DOI="10.5069/G9ZW1J4C", SOURCE_TILE=url)
                angle = np.deg2rad(float(row["bearing"]))
                dx, dy = 6 * np.sin(angle), 6 * np.cos(angle)
                guide = LineString([(x - dx, y - dy), (x + dx, y + dy)])
                gpd.GeoDataFrame(
                    {"caso": [name]}, geometry=[guide], crs=src.crs
                ).to_file(
                    folder / "guia.gpkg",
                    layer="guia",
                    index=False,
                )
                return {
                    **row,
                    "tile": url,
                    "width_px": array.shape[1],
                    "height_px": array.shape[0],
                    "col_off": int(window.col_off),
                    "row_off": int(window.row_off),
                    "resolution_x": src.res[0],
                    "resolution_y": src.res[1],
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "status": "cropped",
                }
    return {**row, "status": "no valid DSM cells"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--download-crops", action="store_true")
    parser.add_argument(
        "--exclude-near",
        type=Path,
        help="Exclude stations within 50 m of the supplied discovery cohort CSV",
    )
    args = parser.parse_args()
    cohort_path = args.data / "cohort.csv"
    if args.download_crops:
        with cohort_path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(lambda row: crop(args.data, row), rows))
        write_csv(args.data / "crops.csv", results)
        print(
            f"Cropped {sum(row['status'] == 'cropped' for row in results)}/{len(results)} cases"
        )
    else:
        excluded_stations = []
        if args.exclude_near:
            with args.exclude_near.open(encoding="utf-8", newline="") as stream:
                excluded_stations = [
                    float(row["station_m"]) for row in csv.DictReader(stream)
                ]
        cohort = select(
            args.data, excluded_stations, prefix="H" if args.exclude_near else "N"
        )
        if not cohort:
            raise ValueError("No cases selected")
        write_csv(cohort_path, cohort)
        print(
            f"Selected {len(cohort)} cases. Add --download-crops to download local windows."
        )


if __name__ == "__main__":
    main()
