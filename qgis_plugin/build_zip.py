"""Build an installable QGIS ZIP containing the repository's scarpkit core."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "qgis_plugin/scarpkit_qgis"


def build(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for source in sorted(PLUGIN.iterdir()):
            if source.is_file() and source.suffix in (".py", ".txt"):
                archive.write(source, f"scarpkit_qgis/{source.name}")
        for source in sorted((ROOT / "src/scarpkit").glob("*.py")):
            archive.write(source, f"scarpkit_qgis/scarpkit/{source.name}")
        archive.write(ROOT / "LICENSE", "scarpkit_qgis/LICENSE")
        archive.write(ROOT / "qgis_plugin/README.md", "scarpkit_qgis/README.md")
    return output


if __name__ == "__main__":
    print(build(ROOT / "dist/scarpkit_qgis.zip"))
