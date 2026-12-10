import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

import scarpkit as sk
from scarpkit.__main__ import main


def test_csv_report_replays_and_preserves_flags(tmp_path):
    x = np.arange(-40.0, 41.0)
    z = np.clip(5 - x, 0, 10)
    z[2] = np.nan
    z[(x >= -20) & (x <= -16)] += 25
    profile = tmp_path / "survey.csv"
    np.savetxt(
        profile, np.column_stack((x, z)), header="s,h", comments="", delimiter=","
    )
    out = tmp_path / "report.json"
    args = [
        str(profile),
        "--distance-column",
        "s",
        "--elevation-column",
        "h",
        "--upper",
        "-30",
        "-10",
        "--lower",
        "10",
        "30",
        "--unit",
        "m",
        "--source",
        "Field transect A",
        "--output",
        str(out),
        "--reference-vs",
        "10",
        "--reference-source",
        "Second survey",
        "--agreement-tolerance",
        "0.05",
        "--window-shift",
        "2.5",
    ]
    main(args)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert (
        data["input_csv"]["sha256"] == hashlib.sha256(profile.read_bytes()).hexdigest()
    )
    assert data["profile"]["elevation"][2] is None
    assert data["metrics"]["upper_fit"]["excluded_distances"] == [
        -20.0,
        -19.0,
        -18.0,
        -17.0,
        -16.0,
    ]
    assert data["reference_comparison"]["within_tolerance"]
    assert data["metrics"]["stability"]["reasons"]
    assert data["parameters"]["window_shift"] == 2.5
    assert data["metrics"]["stability"]["step"] == 2.5
    replay = sk.measure_scarp(**data["profile"], **data["parameters"])
    assert json.loads(json.dumps(asdict(replay))) == data["metrics"]
    before = out.read_bytes()
    with pytest.raises(SystemExit):
        main(args)
    assert out.read_bytes() == before


def test_undefined_height_and_optional_reference():
    x = np.arange(-10.0, 11.0)
    params = {"upper_range": (-9, -4), "lower_range": (4, 9), "unit": "ft", "source": "survey"}
    record = sk.measurement_record(x, x, **params)
    assert record["metrics"]["scarp_height"] is None
    assert "reference_comparison" not in record
    json.dumps(record, allow_nan=False)
    with pytest.raises(ValueError, match="referencia"):
        sk.measurement_record(x, x, **params, agreement_tolerance=0.1)
    with pytest.raises(ValueError, match="no negativas"):
        sk.measurement_record(
            x,
            x,
            **params,
            reference_vs=1,
            reference_source="site",
            agreement_tolerance=-1,
        )


def test_measurement_record_and_metrics_share_one_measurement():
    x = np.arange(-40.0, 41.0)
    z = np.clip(5 - x, 0, 10)
    params = {"upper_range": (-30, -10), "lower_range": (10, 30), "unit": "m", "source": "survey"}

    record, metrics = sk.measurement_record_and_metrics(x, z, **params)

    assert sk.measurement_record(x, z, **params) == record
    assert asdict(metrics) == record["metrics"]
    assert metrics.vertical_separation == record["metrics"]["vertical_separation"]


def _measurement_csv(tmp_path):
    x = np.arange(-40.0, 41.0)
    z = np.clip(5 - x, 0, 10)
    profile = tmp_path / "profile.csv"
    np.savetxt(profile, np.column_stack((x, z)), header="distance,elevation", comments="", delimiter=",")
    return [
        str(profile),
        "--upper",
        "-30",
        "-10",
        "--lower",
        "10",
        "30",
        "--unit",
        "m",
        "--source",
        "Field transect A",
    ]


def test_cli_writes_the_figure_beside_the_report(tmp_path):
    args = _measurement_csv(tmp_path)
    out = tmp_path / "report.json"
    figure = tmp_path / "report.png"

    main(
        [
            *args,
            "--output",
            str(out),
            "--figure",
            str(figure),
            "--figure-dpi",
            "110",
        ]
    )

    assert out.stat().st_size > 0
    assert figure.stat().st_size > 0
    assert figure.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--figure", "report.tif"], "--figure debe terminar"),
        (["--figure", "report.pdf", "--figure-dpi", "0"], "--figure-dpi debe ser un entero positivo"),
    ],
)
def test_cli_refuses_an_invalid_figure_request(tmp_path, capsys, extra, message):
    out = tmp_path / "report.json"

    with pytest.raises(SystemExit) as exit_info:
        main([*_measurement_csv(tmp_path), "--output", str(out), *extra])

    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize("figure_path", ["report.pdf", "figures/../report.pdf"])
def test_cli_refuses_a_figure_at_the_report_path(tmp_path, monkeypatch, capsys, figure_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "figures").mkdir()
    out = tmp_path / "report.pdf"

    with pytest.raises(SystemExit) as exit_info:
        main([*_measurement_csv(tmp_path), "--output", str(out), "--figure", figure_path])

    assert exit_info.value.code == 2
    assert "--output y --figure deben señalar archivos distintos" in capsys.readouterr().err
    assert not out.exists()


def test_lost_river_includes_every_archived_pick(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "examples"))
    from benchmark_lost_river import records

    rows = [row for row, *_ in records()]
    assert len(rows) == 6
    ok = [r for r in rows if r["status"] == "measured"]
    assert len(ok) == 5
    failed = [r for r in rows if r["status"] != "measured"]
    assert [(r["transect"], r["pick"], r["n_left"]) for r in failed] == [(2, 3, 2)]
    # Detect changes in units, rotation, window conventions or selection of the reference.
    assert max(abs(r["ols_fixed_m"] - r["published_vs_m"]) for r in ok) < 0.008
    mae = np.mean([abs(r["robust_auto_m"] - r["published_vs_m"]) for r in ok])
    assert mae == pytest.approx(0.0331, abs=0.0001)
