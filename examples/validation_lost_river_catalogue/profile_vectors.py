"""Read the archived vector profiles and projected surfaces in the PANGAEA PDFs."""

import csv

import geopandas as gpd
import numpy as np


def cohort(root):
    with (root / "cohort.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def lines(root):
    path = next(root.glob("Topographic_Profiles*/*.shp"))
    data = gpd.read_file(path).set_index("ID", verify_integrity=True)
    if data.crs.to_epsg() != 32612:
        raise ValueError(f"Expected EPSG:32612, got {data.crs}")
    return data.geometry


def recover_window(x, z, outer, center, z_outer, z_center):
    """Find the undisplayed inner bound implied by the archived OLS line."""
    outer_index = int(np.argmin(abs(x - outer)))
    if abs(x[outer_index] - outer) > 0.04:
        raise ValueError(
            "Outer endpoint of a projection is not on the profile sampling grid"
        )
    if outer < center:
        candidates = np.arange(outer_index, x.searchsorted(center))
    else:
        candidates = np.arange(
            outer_index, x.searchsorted(center, side="right") - 1, -1
        )
    x0 = x[candidates] - x[outer_index]
    z0 = z[candidates] - z_outer
    n = np.arange(1, len(candidates) + 1)
    sx, sy, ssx, sxy = (np.cumsum(v) for v in (x0, z0, x0 * x0, x0 * z0))
    use = slice(2, None)
    n, sx, sy, ssx, sxy = [v[use] for v in (n, sx, sy, ssx, sxy)]
    if n.size == 0:
        raise ValueError("Too few observations to recover the projection")
    slope = (sxy - sx * sy / n) / (ssx - sx * sx / n)
    baseline = (sy - slope * sx) / n
    projection_error = baseline + slope * (center - x[outer_index]) + z_outer - z_center
    residual = np.hypot(baseline, projection_error) / np.sqrt(2)
    best = int(np.argmin(residual))
    limit = int(n[best])
    selected = x[candidates[:limit]]
    return (
        (float(selected.min()), float(selected.max())),
        float(residual[best]),
        int((residual < 0.005).sum()),
    )


def vectors(page, station):
    drawings = page.get_drawings()
    border = next(
        d["rect"]
        for d in drawings
        if d["fill"] == (1, 1, 1)
        and len(d["items"]) == 1
        and d["items"][0][0] == "re"
        and d["rect"].width < 400
        and d["rect"].height > 200
    )
    ticks_x, ticks_y = [], []
    for drawn in drawings:
        if len(drawn["items"]) != 1 or drawn["items"][0][0] != "l":
            continue
        _, p1, p2 = drawn["items"][0]
        if abs(p1.y - border.y1) < 0.01 and p1.x == p2.x and 1 < abs(p2.y - p1.y) < 8:
            ticks_x.append(p1.x)
        if abs(p1.x - border.x0) < 0.01 and p1.y == p2.y and 1 < abs(p2.x - p1.x) < 8:
            ticks_y.append(p1.y)
    x_pairs, y_pairs = [], []
    for x0, y0, x1, y1, label, *_ in page.get_text("words"):
        try:
            tick_value = float(label.replace(",", ""))
        except ValueError:
            continue
        if border.y1 < y0 < border.y1 + 5:
            pixel = (x0 + x1) / 2
            x_pairs.append(
                (min(ticks_x, key=lambda tick: abs(tick - pixel)), tick_value)
            )
        if border.x0 - 6 < x1 < border.x0:
            pixel = (y0 + y1) / 2
            if border.y0 - 5 <= pixel <= border.y1 + 5:
                y_pairs.append(
                    (min(ticks_y, key=lambda tick: abs(tick - pixel)), tick_value)
                )
    ax = np.array(x_pairs)
    az = np.array(y_pairs)
    if min(len(ax), len(az)) < 2:
        raise ValueError("Fewer than two numeric ticks on an axis")
    xx, zz = (np.polyfit(t[:, 0], t[:, 1], deg=1) for t in (ax, az))
    for ticks, fit in ((ax, xx), (az, zz)):
        if max(abs(np.polyval(fit, ticks[:, 0]) - ticks[:, 1])) > 0.02:
            raise ValueError("Axis calibration failed")
    profile = max(
        (d for d in drawings if d["color"] == (0, 0, 0)), key=lambda d: len(d["items"])
    )
    items = profile["items"]
    pixels = np.array([tuple(items[0][1])] + [tuple(item[2]) for item in items])
    xx[1] -= np.polyval(xx, pixels[0, 0])
    x, z = np.polyval(xx, pixels[:, 0]), np.polyval(zz, pixels[:, 1])
    if not np.all(np.diff(x) > 0):
        raise ValueError("Plot profile has non-increasing distances")
    fw, hw = [], []
    for path in drawings:
        if path["width"] != 3 or len(path["items"]) != 1 or path["rect"].height < 0.001:
            continue
        _, p1, p2 = path["items"][0]
        if path["color"] == (1, 1, 0):
            hw.append((p1, p2))
        elif path["color"] and np.allclose(path["color"], 0.502, atol=0.005):
            fw.append((p1, p2))
    projection = []
    for a in fw:
        for b in hw:
            for edge_a in a:
                for edge_b in b:
                    if abs(edge_a.x - edge_b.x) < 0.02:
                        center = float(np.polyval(xx, (edge_a.x + edge_b.x) / 2))
                        projection.append(
                            (abs(center - station), center, a, b, edge_a, edge_b)
                        )
    if not projection:
        raise ValueError("Two archived surface projections could not be located")
    disagreement, center, a, b, edge_a, edge_b = min(
        projection, key=lambda match: match[0]
    )
    if disagreement > 1:
        raise ValueError(
            f"PDF center is {disagreement:.2f} m from the catalogue position"
        )
    legs = []
    for pair, near in ((a, edge_a), (b, edge_b)):
        far = max(pair, key=lambda pt: abs(pt.x - near.x))
        legs.append(
            (
                float(np.polyval(xx, far.x)),
                float(np.polyval(zz, far.y)),
                float(np.polyval(zz, near.y)),
            )
        )
    legs.sort()
    wings = np.array([leg[0] for leg in legs])
    if not wings[0] < center < wings[1]:
        raise ValueError("Archived projections do not span both sides of the scarp")
    recovered = [
        recover_window(x, z, outer, center, z_outer, z_center)
        for outer, z_outer, z_center in legs
    ]
    vs_plot = abs(float(np.polyval(zz, edge_a.y) - np.polyval(zz, edge_b.y)))
    return (
        x,
        z,
        center,
        [item[0] for item in recovered],
        vs_plot,
        disagreement,
        wings,
        recovered,
    )
