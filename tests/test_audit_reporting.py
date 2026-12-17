import json

import numpy as np

from scarpkit import measurement_record


def test_record_distinguishes_gaps_from_screening():
    x = np.arange(61.)
    z = 100 - np.clip((x - 23) / 10, 0, 1)
    z[1:21:2] = np.nan
    doc = measurement_record(x, z, (0, 20), (40, 60), method="ols", unit="m", source="test")
    info = doc["fit_diagnostics"]["upper"]
    assert info == dict(requested=21, retained=11, missing_elevations=10, excluded=0,
                        reasons=["missing elevations in window"])
    assert not doc["fit_diagnostics"]["lower"]["reasons"]
    json.dumps(doc, allow_nan=False)


def test_exact_screened_fit_and_signed_order():
    x = np.arange(31.)
    z = 100 - np.clip(x - 14, 0, 1)
    z[[2, 5, 9]] = [101, 99, 101]
    for order in (1, -1):
        ranges = [(0, 9), (20, 30)][::order]
        doc = measurement_record(x, z, *ranges, scarp_center=15, method="robust", unit="m", source="test")
        side = "upper" if order == 1 else "lower"
        info = doc["fit_diagnostics"][side]
        assert info["retained"] == 7 and info["excluded"] == 3
        assert info["reasons"] == ["near-zero residuals after exclusions"]
        assert doc["signed_separation"] == order
        assert doc["metrics"]["vertical_separation"] == 1
        json.dumps(doc, allow_nan=False)
