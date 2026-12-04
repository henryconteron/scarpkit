"""Run the frozen Nura diagnostic and package the blinded operator inputs."""

import argparse
import csv
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib.pyplot as plt
import numpy as np
from prepare_nura import DATA, ROOT, write_csv

import scarpkit as sk

LENGTH, WIDTH, STEP = 16, 0.5, 0.1
WINDOWS = (-5, -2), (2, 5)


def run_case(data, row):
    folder = data / "operadores" / row["case"]
    dem = folder / "superficie.tif"
    if hashlib.sha256(dem.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError("The DEM crop differs from the manifest")
    profile = sk.extract_swath(
        dem,
        folder / "guia.gpkg",
        length=LENGTH,
        width=WIDTH,
        step=STEP,
        elevation_unit="m",
    )
    section = (profile.distance >= -5) & (profile.distance <= 5)
    fractional = profile.valid_sample_counts / profile.requested_samples_per_position
    coverage = float(fractional[section].min())
    relative = profile.mean - np.nanmedian(profile.mean[section])
    if coverage < 1:
        return (
            profile.distance,
            relative,
            None,
            {"measurement_status": "incomplete DSM support", "min_coverage": coverage},
        )
    left, right = WINDOWS
    windows = [
        profile.mean[(profile.distance >= start) & (profile.distance <= stop)]
        for start, stop in WINDOWS
    ]
    if np.median(windows[1]) > np.median(windows[0]):
        left, right = right, left
    result = sk.measure_scarp(
        profile.distance, profile.mean, left, right, scarp_center=0, method="ols"
    )
    automatic = sk.measure_scarp(
        profile.distance, profile.mean, left, right, method="ols"
    )
    record = sk.measurement_record(
        profile.distance,
        profile.mean,
        left,
        right,
        unit="m",
        source=f"Nura DSM {row['case']}",
        notes="Frozen diagnostic; fixed windows.",
        scarp_center=0,
        method="ols",
        reference_vs=float(row["field_vertical_m"]),
        reference_source=f"Patyniak et al. field UD, {row['field_id']}",
        agreement_tolerance=0.20,
    )
    reports = data / "diagnosticos"
    reports.mkdir(exist_ok=True)
    (reports / f"{row['case']}.json").write_text(
        json.dumps(record, allow_nan=False, indent=2) + "\n",
        encoding="utf-8",
    )
    offset = float(np.nanmedian(profile.mean[section]))
    fits = [
        replace(fit, z_mean=fit.z_mean - offset)
        for fit in (result.upper_fit, result.lower_fit)
    ]
    return (
        profile.distance,
        relative,
        fits,
        {
            "measurement_status": "measured",
            "min_coverage": coverage,
            "Vs_fixed_m": result.vertical_separation,
            "fit_se_m": result.uncertainty,
            "Vs_auto_m": automatic.vertical_separation,
            "auto_center_m": automatic.scarp_center,
            "difference_m": record["reference_comparison"]["difference"],
            "flags": "|".join(result.stability.reasons),
        },
    )


def plot_panel(ax, row, x, z, fits):
    ax.plot(x, z, color="#205875", lw=1.5)
    for window in WINDOWS:
        ax.axvspan(*window, color="#dfcea6", alpha=0.5)
    ax.axvline(0, color=".45", lw=1, ls=":")
    if fits:
        for fit in fits:
            outside = fit.x_min if fit.x_min < 0 else fit.x_max
            end = np.array([outside, 0.0])
            ax.plot(end, fit.elevation_at(end), color="#a4382d", ls="--", lw=1.2)
    label = row["measurement_status"]
    if "Vs_fixed_m" in row:
        field = float(row["field_vertical_m"])
        label = f"Campo {field:.2f} · scarpkit {row['Vs_fixed_m']:.2f} m"
    ax.set_title(f"{row['case']} · {row['feature']}\n{label}", fontsize=9)
    ax.grid(alpha=0.2)


def pack(data, cases, output):
    guide = Path(__file__).with_name("GUÍA.md")
    plugin = ROOT / "dist/scarpkit_qgis.zip"
    if not plugin.is_file():
        raise FileNotFoundError(
            "Build the QGIS package with python qgis_plugin/build_zip.py"
        )
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.write(guide, "GUIA.md")
        archive.write(plugin, plugin.name)
        archive.writestr(
            "sesion.txt",
            "Codigo de operador:\nVersion de QGIS:\nSistema operativo:\n"
            "Experiencia en QGIS y geomorfologia:\nMinutos de instalacion:\n",
        )
        lines = ["caso,estado,archivo_json,observaciones"]
        for case in cases:
            lines.append(f"{case},,{case}.json,")
            folder = data / "operadores" / case
            for name in ("superficie.tif", "guia.gpkg"):
                archive.write(folder / name, f"casos/{case}/{name}")
        archive.writestr("registro.csv", "\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    data = args.data
    with (data / "crops.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    figure, axes = plt.subplots(
        int(np.ceil(len(rows) / 3)),
        3,
        figsize=(11.7, 9),
        layout="constrained",
        squeeze=False,
    )
    figure.suptitle("Nura · diagnóstico previo a la prueba con operadores")
    results, ready = [], []
    for row, ax in zip(rows, axes.flat):
        try:
            if row["status"] != "cropped":
                raise ValueError(row["status"])
            x, z, fits, result = run_case(data, row)
            ready.append(row["case"])
        except (OSError, ValueError) as exc:
            x, z, fits = [], [], None
            result = {"measurement_status": str(exc)}
        combined = {**row, **result}
        results.append(combined)
        plot_panel(ax, combined, x, z, fits)
    for ax in list(axes.flat)[len(rows) :]:
        ax.set_visible(False)
    figure.supxlabel("Distancia desde el cruce cartografiado (m)")
    figure.supylabel("Elevación relativa a la mediana local (m)")
    figure.savefig(data / "diagnostico_nura.pdf")
    figure.savefig(data / "diagnostico_nura.png", dpi=180)
    write_csv(data / "resultados_diagnostico.csv", results)
    pack(data, ready, data / "nura_prueba_operadores.zip")
    print(
        f"{sum('Vs_fixed_m' in row for row in results)}/{len(rows)} "
        f"diagnostics measured, {len(ready)} cases bundled."
    )


if __name__ == "__main__":
    main()
