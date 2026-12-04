"""Stress-test fixed windows and center on every recovered Nura DEM profile."""

import argparse
import json
from itertools import product
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from prepare_nura import DATA, write_csv
from score import read_csv

import scarpkit as sk

# Defined in metres. Each factor moves independently; the field values play no
# role in deciding which fits to run.
WINDOW_SHIFTS = (-1.0, 0.0, 1.0)
CENTERS = (-0.5, 0.0, 0.5)


def test_case(report):
    params = report["parameters"]
    profile = report["profile"]
    cases = []
    for upper, lower, center in product(WINDOW_SHIFTS, WINDOW_SHIFTS, CENTERS):
        row = {"upper_shift_m": upper, "lower_shift_m": lower, "center_m": center}
        try:
            result = sk.measure_scarp(
                **profile,
                upper_range=np.asarray(params["upper_range"]) + upper,
                lower_range=np.asarray(params["lower_range"]) + lower,
                scarp_center=center,
                method="ols",
                assess_stability=False,
            )
        except ValueError as exc:
            row["status"] = str(exc)
        else:
            row.update(status="measured", vs_m=result.vertical_separation)
        cases.append(row)
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    args = parser.parse_args()
    data = args.data
    rows = read_csv(data / "resultados_diagnostico.csv")
    comparisons, summaries = [], []
    fig, ax = plt.subplots(figsize=(9, 5.8), layout="constrained")
    for index, row in enumerate(rows):
        case = row["case"]
        entry = {
            "case": case,
            "sector": row["sector"],
            "reference_m": row["field_vertical_m"],
        }
        if row["measurement_status"] != "measured":
            summaries.append(
                {**entry, "scenarios_measured": 0, "status": row["measurement_status"]}
            )
            continue
        report = json.loads(
            (data / "diagnosticos" / f"{case}.json").read_text(encoding="utf-8")
        )
        fits = test_case(report)
        comparisons.extend({"case": case, **fit} for fit in fits)
        values = np.array([fit["vs_m"] for fit in fits if "vs_m" in fit])
        low, high = float(values.min()), float(values.max())
        reference, nominal = float(row["field_vertical_m"]), float(row["Vs_fixed_m"])
        summaries.append(
            {
                **entry,
                "scenarios_measured": int(values.size),
                "status": "measured",
                "min_m": low,
                "max_m": high,
                "range_m": high - low,
                "nominal_m": nominal,
                "reference_in_range": low <= reference <= high,
            }
        )
        label = index == 2
        ax.hlines(
            index,
            low,
            high,
            linewidth=3,
            color="#6b9aa7",
            label="Rango de las 27 combinaciones" if label else None,
        )
        ax.scatter(
            nominal,
            index,
            color="#124f61",
            s=50,
            zorder=3,
            label="Centro y ventanas prefijados" if label else None,
        )
        ax.scatter(
            reference,
            index,
            color="#ad442c",
            marker="D",
            s=40,
            zorder=3,
            label="Componente vertical medida en campo" if label else None,
        )
    ax.set(
        yticks=range(len(rows)),
        yticklabels=[row["case"] for row in rows],
        xlabel="Separación o componente vertical (m)",
        title="Nura · sensibilidad a ventanas y centro",
    )
    ax.invert_yaxis()
    for index, row in enumerate(rows):
        if row["measurement_status"] != "measured":
            ax.text(0.02, index, "Sin celdas válidas", va="center", color=".36")
    ax.grid(axis="x", alpha=0.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    fig.savefig(data / "sensibilidad_nura.png", dpi=180)
    write_csv(data / "sensibilidad_casos.csv", summaries)
    write_csv(data / "sensibilidad_escenarios.csv", comparisons)
    print(
        f"{len(comparisons)} scenarios across {sum('range_m' in row for row in summaries)} profiles"
    )


if __name__ == "__main__":
    main()
