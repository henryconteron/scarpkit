import csv
import io
import json

import numpy as np
import pytest
from scipy.special import erf

import scarpkit as sk
from scarpkit.__main__ import main


def _swath(with_coverage=True, outlier=True):
    x = np.linspace(-50.0, 50.0, 201)
    z = 2.4 * (1.0 - erf(x / 3.0)) + 0.02 * x
    if outlier:
        z[(x > -30.0) & (x < -26.0)] += 5.0
    std = np.full_like(z, 0.12)
    std[0] = np.nan
    return sk.SwathProfile(
        distance=x,
        mean=z,
        median=z - 0.01,
        std=std,
        min=z - 0.3,
        max=z + 0.3,
        width=40.0,
        azimuth_deg=95.0,
        valid_sample_counts=np.full(x.size, 5) if with_coverage else None,
        requested_samples_per_position=5 if with_coverage else None,
    )


def test_to_csv_writes_the_export_layout_and_round_trips(tmp_path):
    swath = _swath()
    path = swath.to_csv(tmp_path / "profile.csv")

    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == (
        "distance,elevation,median,std,min,max,valid_samples,requested_samples"
    )
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    assert len(rows) == swath.distance.size
    for column, values in (
        ("distance", swath.distance),
        ("elevation", swath.mean),
        ("median", swath.median),
        ("min", swath.min),
        ("max", swath.max),
        ("valid_samples", swath.valid_sample_counts),
    ):
        assert np.array_equal(np.array([float(row[column]) for row in rows]), values)
    assert {row["requested_samples"] for row in rows} == {"5"}
    # A non-finite sample stays a value the reader can parse, not an empty field.
    assert rows[0]["std"] == "nan"


def test_to_csv_without_coverage_counts_writes_six_columns(tmp_path):
    path = _swath(with_coverage=False).to_csv(tmp_path / "profile.csv")

    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "distance,elevation,median,std,min,max"
    assert "valid_samples" not in lines[0]


def test_csv_text_matches_the_formatted_export_it_replaced():
    """The QGIS export hashes this file, so the bytes must not change."""
    swath = _swath()

    expected = io.StringIO()
    np.savetxt(
        expected,
        np.column_stack(
            (
                swath.distance,
                swath.mean,
                swath.median,
                swath.std,
                swath.min,
                swath.max,
                swath.valid_sample_counts,
                np.full(
                    swath.distance.shape, swath.requested_samples_per_position
                ),
            )
        ),
        delimiter=",",
        header=(
            "distance,elevation,median,std,min,max,valid_samples,requested_samples"
        ),
        comments="",
        fmt="%.17g",
    )
    assert sk.swath_csv_text(swath) == expected.getvalue()


def test_to_csv_writes_lf_endings(tmp_path):
    raw = _swath().to_csv(tmp_path / "profile.csv").read_bytes()

    assert b"\r\n" not in raw
    assert raw.endswith(b"\n")


def test_to_csv_rejects_columns_of_different_lengths(tmp_path):
    swath = _swath()
    swath.mean = swath.mean[:-1]

    with pytest.raises(ValueError, match="arreglos 1D de igual longitud"):
        swath.to_csv(tmp_path / "profile.csv")
    assert not (tmp_path / "profile.csv").exists()


def test_swath_csv_feeds_the_measurement_cli(tmp_path):
    swath = _swath()
    path = swath.to_csv(tmp_path / "swath.csv")
    figure = tmp_path / "measurement.pdf"
    out = tmp_path / "measurement.json"
    main(
        [
            str(path),
            "--upper",
            "-45",
            "-15",
            "--lower",
            "15",
            "45",
            "--unit",
            "m",
            "--source",
            "DEM swath, station 0.5",
            "--output",
            str(out),
            "--figure",
            str(figure),
        ]
    )

    data = json.loads(out.read_text(encoding="utf-8"))
    expected = sk.measure_scarp(swath.distance, swath.mean, (-45, -15), (15, 45))
    assert data["profile"]["elevation"] == swath.mean.tolist()
    assert data["metrics"]["vertical_separation"] == pytest.approx(
        expected.vertical_separation, abs=1e-12
    )
    assert figure.stat().st_size > 0
