import numpy as np
import pytest

from scarpkit import compare_windows, edge_sensitivity, measure_scarp, peak_review


def profile(reverse=False, auto=False, **options):
    x = np.arange(0., 400., 5.)
    z = 500. - .04*x + np.where(x < 200., 5., 0.) + .07*np.sin(x/13.)
    a, b, c = (50., 155.), (245., 350.), 200.
    if reverse:
        x, z = -x[::-1], z[::-1]
        a, b, c = (-155., -50.), (-350., -245.), -c
    p = dict(upper_range=a, lower_range=b, scarp_center=None if auto else c, **options)
    return x, z, measure_scarp(x, z, **p), p


@pytest.mark.parametrize("method", ["robust", "ols"])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("auto", [True, False])
def test_eight_independent_single_sample_trials(method, reverse, auto):
    x, z, m, p = profile(reverse, auto, method=method, elevation_sigma=.2, correlation_length=15.,
                          center_sigma=None if auto else .5, window_shift=5., surface_tolerance=.8,
                          slope_scale=15., fit_scarp_face=True)
    before = repr((m, p))
    x.setflags(write=False)
    z.setflags(write=False)
    probes = list(edge_sensitivity(x, z, m, p))
    assert len(probes) == 8
    for i, probe in enumerate(probes):
        assert probe.surface == ("lower" if i >= 4 else "upper")
        assert probe.edge == ("inner" if i % 4 < 2 else "outer")
        assert probe.change == (-1 if i % 2 else 1)
        trial = probe.comparison
        assert not probe.reason and trial.ordered
        assert trial.parameters["scarp_center"] == m.scarp_center
        assert repr(trial.expanded) == repr(measure_scarp(x, z, **trial.parameters))
        for key in ("upper", "lower"):
            a, b = p[key+"_range"]
            aa, bb = trial.parameters[key+"_range"]
            if key != probe.surface:
                assert (a, b) == (aa, bb)
                continue
            assert ((bb - aa) - (b - a)) == probe.change * 5
            assert sum(t != u for t, u in zip((a, b), (aa, bb))) == 1
            if probe.change == 1:
                args = (5., 0.) if probe.edge == "inner" else (0., 5.)
                assert repr(trial) == repr(compare_windows(x, z, m, p, **{key: args}))
        assert trial.delta == trial.expanded.vertical_separation - m.vertical_separation
    assert before == repr((m, p))


def test_irregular_axis_with_off_grid_bounds():
    x, z, _, p = profile()
    x[32] += .3
    p["upper_range"] = (48.5, 157.3)
    m = measure_scarp(x, z, **p)
    a, b, c, d, *rest = list(edge_sensitivity(x, z, m, p))
    assert [t.comparison.parameters["upper_range"] for t in (a,b,c,d)] == [
        (48.5, 160.3), (48.5, 150.), (45., 157.3), (55., 157.3)]
    assert all(t.comparison.parameters["upper_range"] == (48.5, 157.3) for t in rest)


@pytest.mark.parametrize("gap", ["missing", "spacing", "boundary", "short"])
def test_failed_move_has_reason_and_does_not_disable_other_side(gap):
    x, z, _, p = profile()
    if gap == "missing":
        z[9] = np.nan
    elif gap == "spacing":
        x, z = np.delete(x, 9), np.delete(z, 9)
    elif gap == "boundary":
        p["upper_range"] = (0., 155.)
    else:
        p["upper_range"] = (50., 60.)
    m = measure_scarp(x, z, **p)
    results = list(edge_sensitivity(x, z, m, p))
    bad = results[3 if gap == "short" else 2]
    assert bad.reason and bad.comparison is None
    assert all(r.comparison is not None for r in results[4:])


def test_wrong_center_and_invalid_order():
    x,z,m,p = profile()
    with pytest.raises(ValueError, match="changed"):
        list(edge_sensitivity(x,z,m,dict(p,scarp_center=210.)))
    wrong = measure_scarp(x, -z, **p)
    tests = list(edge_sensitivity(x,-z,wrong,p))
    assert all(t.reason and not t.comparison.ordered for t in tests)


@pytest.mark.parametrize("reverse", [True, False])
def test_peak_outside_or_tied_and_inclusive_edges(reverse):
    x = np.arange(13.)
    z = np.array([8.,8.,8.,8.,4.,4.,4.,4.,4.,4.,4.,4.,4.])
    orig = dict(upper_range=(0.,3.), lower_range=(9.,12.))
    mod = dict(orig, upper_range=(0.,4.))
    if reverse:
        orig = dict(upper_range=(9.,12.), lower_range=(0.,3.))
        mod = dict(orig, upper_range=(8.,12.), lower_range=(0.,3.))
        z = z[::-1]
    assert not peak_review(x,z,orig,orig).outside
    peaks = peak_review(x,z,orig,mod)
    assert peaks.locations == peaks.outside == ((9.,) if reverse else (3.,))
    # Equal raw slope throughout the face. Only the cropped sample is lost.
    tied = peak_review(x,2*x,orig,mod)
    assert len(tied.locations) == 7 and len(tied.outside) == 1
    assert peak_review(x,0*x,orig,mod).locations == ()
    z[5] = np.nan
    with pytest.raises(ValueError,match="maximum"):
        peak_review(x,z,orig,mod)


def test_edge_review_holds_center_and_respects_face_limits():
    x,z,_,p = profile()
    p.update(upper_range=(50.,195.), lower_range=(205.,350.))
    m = measure_scarp(x,z,**p)
    opts = list(edge_sensitivity(x,z,m,p))
    assert not opts[0].comparison and not opts[4].comparison
    assert "three" in opts[0].reason
    assert opts[1].comparison.ordered


def test_outer_removal_can_trim_a_gap_without_adding_terrain():
    x,z,m,p = profile()
    x,z = np.delete(x,11),np.delete(z,11)
    out = list(edge_sensitivity(x,z,measure_scarp(x,z,**p),p))
    assert out[3].comparison.parameters["upper_range"] == (60.,155.)


def test_original_center_uncertainty_still_requires_manual_center():
    with pytest.raises(ValueError,match="center_sigma"):
        profile(auto=True,center_sigma=.5,elevation_sigma=.2,correlation_length=15.)
