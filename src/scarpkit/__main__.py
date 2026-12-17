"""Measure a distance/elevation CSV and write a self-contained JSON report."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

from .plotting import plot_measurement
from .reporting import measurement_record_and_metrics

FIGURE_SUFFIXES = (".pdf", ".svg", ".png")
OUTPUT_PATH_CONFLICT = "--output y --figure deben señalar archivos distintos"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "profile", type=Path, help="UTF-8 CSV with distance,elevation headers"
    )
    parser.add_argument(
        "--upper", nargs=2, type=float, required=True, metavar=("MIN", "MAX")
    )
    parser.add_argument(
        "--lower", nargs=2, type=float, required=True, metavar=("MIN", "MAX")
    )
    parser.add_argument(
        "--unit", required=True, help="Common linear unit of both columns, e.g. m or ft"
    )
    parser.add_argument("--distance-column", default="distance")
    parser.add_argument("--elevation-column", default="elevation")
    parser.add_argument(
        "--source", required=True, help="Survey, dataset DOI or transect identifier"
    )
    parser.add_argument(
        "--notes", default="", help="Surface interpretation and extraction details"
    )
    parser.add_argument(
        "--center", type=float, help="Projection center (default: automatic)"
    )
    parser.add_argument("--method", choices=("robust", "ols"), default="robust")
    parser.add_argument("--stability-tolerance", type=float, default=0.20)
    parser.add_argument("--window-shift", type=float,
                        help="Distance to move each fit window in the study sensitivity check")
    parser.add_argument("--elevation-sigma", type=float,
                        help="Elevation error SD of the sampled profile in the common linear unit")
    parser.add_argument("--correlation-length", type=float,
                        help="Exponential error correlation length in the common linear unit")
    parser.add_argument("--center-sigma", type=float,
                        help="Independent normal center SD; requires --center and spatial error parameters")
    parser.add_argument("--surface-tolerance", type=float,
                        help="Review the two halves of each surface with this absolute tolerance")
    parser.add_argument(
        "--reference-vs",
        type=float,
        help="External vertical separation magnitude in the same unit",
    )
    parser.add_argument(
        "--reference-source", help="Provenance of the external measurement"
    )
    parser.add_argument(
        "--agreement-tolerance",
        type=float,
        help="Maximum absolute difference allowed by the study",
    )
    parser.add_argument("--output", type=Path, required=True, help="New JSON file")
    parser.add_argument(
        "--figure",
        type=Path,
        help="Also write the measurement figure; ends in .pdf, .svg or .png",
    )
    parser.add_argument(
        "--figure-dpi", type=int, default=300, metavar="DPI",
        help="Resolution of a raster figure (default: 300)",
    )
    args = parser.parse_args(argv)
    if args.figure is not None and args.figure.suffix.lower() not in FIGURE_SUFFIXES:
        parser.error("--figure debe terminar en .pdf, .svg o .png")
    if args.figure_dpi < 1:
        parser.error("--figure-dpi debe ser un entero positivo")
    try:
        if args.figure is not None and args.output.resolve() == args.figure.resolve():
            parser.error(OUTPUT_PATH_CONFLICT)
        raw = args.profile.read_bytes()
        rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        fields = (args.distance_column, args.elevation_column)
        if fields[0] == fields[1] or any(
            (rows.fieldnames or []).count(k) != 1 for k in fields
        ):
            raise ValueError(
                f"Se requieren dos columnas distintas e inequívocas: {fields}"
            )
        x, z = [], []
        for row in rows:
            try:
                x.append(float(row[fields[0]]))
                value = row[fields[1]]
                z.append(float(value) if value and value.strip() else float("nan"))
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    f"Valor numérico inválido en la línea {rows.line_num}."
                ) from exc
        report, metrics = measurement_record_and_metrics(
            x,
            z,
            args.upper,
            args.lower,
            unit=args.unit,
            source=args.source,
            notes=args.notes,
            scarp_center=args.center,
            method=args.method,
            stability_tolerance=args.stability_tolerance,
            window_shift=args.window_shift,
            elevation_sigma=args.elevation_sigma,
            correlation_length=args.correlation_length,
            center_sigma=args.center_sigma,
            surface_tolerance=args.surface_tolerance,
            reference_vs=args.reference_vs,
            reference_source=args.reference_source,
            agreement_tolerance=args.agreement_tolerance,
        )
        report["input_csv"] = {
            "name": args.profile.name,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "distance_column": fields[0],
            "elevation_column": fields[1],
        }
        payload = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(payload + "\n")
        if args.figure is not None:
            # Some file systems only resolve case aliases once the file exists.
            if args.figure.exists() and args.figure.samefile(args.output):
                parser.error(OUTPUT_PATH_CONFLICT)
            plot_measurement(
                x,
                z,
                metrics,
                args.upper,
                args.lower,
                title=args.profile.name,
                save_path=args.figure,
                dpi=args.figure_dpi,
                unit=args.unit,
            )
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"scarpkit: {exc}\n")


if __name__ == "__main__":
    main()
