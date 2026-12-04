"""Acquire the published PyOSP tracelines and native-grid DEM windows for the examples."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import rasterio
from rasterio.windows import Window

REVISION = "0023c52dc7a8d0be7a10a33d5346658a76c9a346"
REPO = "PyOSP-devs/pyosp-case-studies"
DATA = Path(__file__).resolve().parents[1] / "dist/pyosp"
CASES = {
    "licking": (Window(298, 692, 160, 160), 3089, ["shp", "shx", "dbf", "cpg"]),
    "teton": (Window(2725, 4565, 680, 680), 26912, ["shp", "shx", "dbf", "prj", "CPG"]),
}
CELL_HASHES = {
    "licking": "bf04651d0f52f444fb664929e284c28d343285bbc67f5aa8eb02db9bc56ec998",
    "teton": "85d0b35e88b0b3f6837c2c097fe2146022fbe622e944a3e0534360873ed92939",
}


def prepare(name, window, epsg, extensions):
    destination = DATA / (name + "_pyosp")
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as temp:
        work = Path(temp)
        for ext in extensions:
            filename = f"baseline.{ext}"
            url = (
                f"https://raw.githubusercontent.com/{REPO}/{REVISION}/{name}/{filename}"
            )
            with urlopen(url, timeout=45) as response:
                (work / filename).write_bytes(response.read())
        url = f"https://media.githubusercontent.com/media/{REPO}/{REVISION}/{name}/{name}_dem.tif"
        with (
            rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                GDAL_HTTP_TIMEOUT="45",
                GDAL_HTTP_MAX_RETRY="2",
            ),
            rasterio.open("/vsicurl/" + url) as source,
        ):
            if source.crs.to_epsg() != epsg or source.count != 1:
                raise ValueError(f"Unexpected raster metadata for {name}")
            pixels = source.read(1, window=window)
            digest = hashlib.sha256(pixels.astype("<f4").tobytes()).hexdigest()
            if digest != CELL_HASHES[name]:
                raise ValueError(f"Native pixel hash mismatch for {name}")
            with rasterio.open(
                work / f"{name}_dem_sample.tif",
                "w",
                driver="GTiff",
                width=int(window.width),
                height=int(window.height),
                count=1,
                dtype=pixels.dtype,
                crs=source.crs,
                nodata=source.nodata,
                transform=source.window_transform(window),
                compress="deflate",
            ) as out:
                out.write(pixels, 1)
                out.scales, out.offsets = source.scales, source.offsets
                if source.units[0]:
                    out.set_band_unit(1, source.units[0])
                out.update_tags(source_url=url, source_window=str(window))
        for path in work.iterdir():
            path.replace(destination / path.name)
    print(name, "SHA-256 of native float32 cells", digest)


if __name__ == "__main__":
    for site, parameters in CASES.items():
        prepare(site, *parameters)
