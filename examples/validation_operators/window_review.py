"""Compare sensitivity distances across the discovery and reserved Nura cohorts."""

import argparse
import json
from pathlib import Path

import numpy as np
from prepare_nura import write_csv
from score import read_csv

import scarpkit as sk


def compare(folder, cohort):
    results = []
    for row in read_csv(folder / "resultados_diagnostico.csv"):
        code = row["case"]
        result = {
            "cohort": cohort,
            "case": code,
            "sector": row["sector"],
            "status": row["measurement_status"],
        }
        if row["measurement_status"] == "measured":
            report = json.loads(
                (folder / "diagnosticos" / f"{code}.json").read_text(encoding="utf-8")
            )
            for tag, shift in (("default", None), ("one_metre", 1.0)):
                measured = sk.measure_scarp(
                    **report["profile"], **report["parameters"], window_shift=shift
                )
                stability = measured.stability
                result[f"{tag}_span_m"] = stability.maximum - stability.minimum
                result[f"{tag}_valid_combinations"] = stability.valid_combinations
                result[f"{tag}_flag"] = "window sensitivity" in stability.reasons
            result["field_difference_m"] = float(row["difference_m"])
            result["within_0_20_m"] = abs(result["field_difference_m"]) <= 0.20
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("discovery", type=Path)
    parser.add_argument("reserved", type=Path)
    args = parser.parse_args()
    rows = compare(args.discovery, "discovery") + compare(args.reserved, "reserved")
    write_csv(args.reserved / "window_review.csv", rows)
    for name in ("discovery", "reserved"):
        group = [row for row in rows if row["cohort"] == name]
        valid = [row for row in group if row["status"] == "measured"]
        same = [row for row in valid if row["within_0_20_m"]]
        for label in ("default", "one_metre"):
            misses = [
                row
                for row in valid
                if row[f"{label}_flag"] and not row["within_0_20_m"]
            ]
            print(
                name,
                label,
                f"n={len(valid)}/{len(group)}, field within 0.20 m={len(same)}, "
                f"MAE={np.mean([abs(r['field_difference_m']) for r in valid]):.3f} m, "
                f"median range={np.median([r[f'{label}_span_m'] for r in valid]):.3f} m, "
                f"flagged={sum(r[f'{label}_flag'] for r in valid)}, "
                f"flags among field differences >0.20 m={len(misses)}/{len(valid) - len(same)}",
            )


if __name__ == "__main__":
    main()
