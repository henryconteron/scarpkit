"""Build an installable QGIS ZIP containing the repository's scarpkit core."""

import ast
from configparser import ConfigParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "qgis_plugin/scarpkit_qgis"
CORE = ROOT / "src/scarpkit"


def build(output):
    metadata = ConfigParser(interpolation=None)
    metadata.read(PLUGIN / "metadata.txt", encoding="utf-8")
    plugin_version = metadata["general"]["version"]
    module = ast.parse((CORE / "__init__.py").read_text(encoding="utf-8"))
    for statement in module.body:
        if isinstance(statement, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__version__"
            for target in statement.targets
        ):
            core_version = ast.literal_eval(statement.value)
            break
    else:
        raise ValueError("The bundled scarpkit core does not declare __version__.")
    if plugin_version != core_version:
        raise ValueError(
            f"QGIS plugin version {plugin_version} differs from core version {core_version}."
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for source in sorted(PLUGIN.iterdir()):
            if source.is_file() and source.suffix in (".py", ".txt"):
                archive.write(source, f"scarpkit_qgis/{source.name}")
        for source in sorted(CORE.glob("*.py")):
            archive.write(source, f"scarpkit_qgis/scarpkit/{source.name}")
        archive.write(ROOT / "LICENSE", "scarpkit_qgis/LICENSE")
        archive.write(ROOT / "qgis_plugin/README.md", "scarpkit_qgis/README.md")
    return output


if __name__ == "__main__":
    print(build(ROOT / "dist/scarpkit_qgis.zip"))
