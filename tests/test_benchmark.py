from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest


@pytest.mark.parametrize(
    ("case_name", "station", "rmse"),
    [
        ("LICKING", 56116.35, 1.73),
        ("TETON", 33732.17, 3.69),
    ],
)
def test_local_comparison_has_covered_stations_and_paired_dem_bins(
    case_name, station, rmse, tmp_path, monkeypatch
):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "examples"))
    import benchmark_real_dems as benchmark

    monkeypatch.setattr(benchmark, "DOCS_DIR", tmp_path)
    case = getattr(benchmark, case_name)
    if not (
        benchmark.DATA_DIR / f"{case.name}_pyosp" / f"{case.name}_dem_sample.tif"
    ).exists():
        pytest.skip("Optional PyOSP DEM fixture. Run python examples/prepare_pyosp.py")
    fig, axes = plt.subplots(1, 3)
    try:
        benchmark.draw_case(case, axes)
        longitudinal, marker = axes[1].lines
        chainage = longitudinal.get_xdata()
        assert chainage[0] < station < chainage[-1]
        assert np.isfinite(longitudinal.get_ydata()).sum() >= 3
        assert marker.get_xdata()[0] == pytest.approx(station, abs=0.01)
        table = np.loadtxt(
            tmp_path / f"benchmark_{case.name}.csv", delimiter=",", skiprows=1
        )
        assert np.all(table[:, 3] > 0)
        assert np.sqrt(np.mean((table[:, 1] - table[:, 2]) ** 2)) == pytest.approx(
            rmse, abs=0.01
        )
    finally:
        plt.close(fig)
