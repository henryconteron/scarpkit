"""Build the participant ZIP and a separate coordinator manifest for Nura."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from random import SystemRandom
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import geopandas as gpd
from prepare_nura import DATA, write_csv
from score import read_csv


def prepare(data, plugin, output):
    references = [r for r in read_csv(data / "crops.csv") if r["status"] == "cropped"]
    if not references:
        raise ValueError("No eligible DSM crops")
    SystemRandom().shuffle(references)
    output.mkdir(parents=True, exist_ok=False)
    manifest = []
    register = io.StringIO()
    writer = csv.writer(register)
    writer.writerow(("caso", "estado", "archivo_json", "observaciones"))
    package = output / "nura_piloto.zip"
    with TemporaryDirectory() as work, ZipFile(package, "w", ZIP_DEFLATED) as archive:
        archive.write(Path(__file__).with_name("GUÍA.md"), "GUIA.md")
        archive.write(plugin, "scarpkit_qgis.zip")
        archive.writestr(
            "sesion.txt",
            "Código de operador:\nVersión de QGIS:\nVersión de Scarpkit:\nSistema operativo:\n"
            "Experiencia en QGIS y geomorfología:\nMinutos de instalación:\n"
            "Minutos para completar los casos:\nProblemas técnicos:\n",
        )
        for i, reference in enumerate(references, 1):
            code = f"P{i:02}"
            folder = data / "operadores" / reference["case"]
            dem = folder / "superficie.tif"
            if hashlib.sha256(dem.read_bytes()).hexdigest() != reference["sha256"]:
                raise ValueError(f"Unexpected DSM content in {reference['case']}")
            guide = gpd.read_file(folder / "guia.gpkg")
            if len(guide) != 1 or guide.crs.to_epsg() != 32643:
                raise ValueError(f"Unexpected guide in {reference['case']}")
            coded_guide = Path(work) / f"{code}.gpkg"
            guide[["geometry"]].assign(caso=code).to_file(
                coded_guide, layer="guia", index=False
            )
            archive.write(dem, f"casos/{code}/superficie.tif")
            archive.write(coded_guide, f"casos/{code}/guia.gpkg")
            manifest.append({**reference, "original_case": reference["case"], "case": code})
            writer.writerow((code, "", f"{code}.json", ""))
        archive.writestr("registro.csv", register.getvalue())
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    package.with_suffix(".sha256").write_text(f"{digest}  {package.name}\n", encoding="ascii")
    write_csv(output / "coordinacion_casos.csv", manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--plugin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.data, args.plugin, args.output)
