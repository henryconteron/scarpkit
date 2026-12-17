from copy import deepcopy

import numpy as np
import pytest

from scarpkit import compare_windows, measure_scarp


def fixture(automatic=False, reverse=False, **extra):
    x = np.arange(0., 400., 5.)
    z = 500. - .04*x + np.where(x < 200., 5., 0.) + .07*np.sin(x/13.)
    a, b = (50., 155.), (245., 350.)
    c = None if automatic else 200.
    if reverse:
        x, z = -x[::-1], z[::-1]
        a, b = (-a[1], -a[0]), (-b[1], -b[0])
        if c is not None:
            c = -c
    params = dict(upper_range=a, lower_range=b, scarp_center=c, **extra)
    return x, z, measure_scarp(x, z, **params), params


@pytest.mark.parametrize("auto", [True, False])
@pytest.mark.parametrize("method", ["robust", "ols"])
def test_center_fixed_and_parameters_preserved(auto, method):
    x, z, m, params = fixture(auto, method=method, window_shift=5., surface_tolerance=.5,
                              slope_scale=20., fit_scarp_face=True)
    before = deepcopy(params)
    z.setflags(write=False)
    view = compare_windows(x, z, m, params, upper=(25.,35.), lower=(25.,30.))
    assert view.added == (12,11)
    assert params == before
    expected = dict(params, scarp_center=m.scarp_center, upper_range=(15.,180.), lower_range=(220.,380.))
    assert view.parameters == expected
    assert view.expanded.scarp_center == m.scarp_center == view.scales.center
    assert view.expanded.vertical_separation == measure_scarp(x,z,**expected).vertical_separation
    assert view.delta == view.expanded.vertical_separation - m.vertical_separation
    assert view.ordered


def test_orientation_and_one_sided():
    normal = compare_windows(*fixture(), upper=(10.,20.))
    reverse = compare_windows(*fixture(reverse=True), upper=(10.,20.))
    assert reverse.parameters["upper_range"] == (-165.,-30.)
    assert reverse.parameters["lower_range"] == (-350.,-245.)
    assert normal.expanded.vertical_separation == reverse.expanded.vertical_separation
    assert normal.added == reverse.added == (6,0)
    assert reverse.delta == normal.delta


@pytest.mark.parametrize("extension", [(0.,0.),(-.01,1.),(50.,0.),(1.,0.),
                                      (0.,51.),(np.nan,2.),(np.inf,1.)])
def test_invalid_or_empty(extension):
    with pytest.raises(ValueError):
        compare_windows(*fixture(), upper=extension)


def test_gap_data_and_coverage_are_different():
    x,z,m,params=fixture()
    valid = np.ones(len(x),bool)
    valid[9] = False
    result=compare_windows(x,z,m,params,upper=(0.,10.),complete=valid)
    assert result.scales.status=="coverage" and not result.scales.evaluable
    z[9]=np.nan
    with pytest.raises(ValueError,match="gap"):
        compare_windows(x,z,m,params,upper=(0.,10.))
    with pytest.raises(ValueError,match="gap"):
        compare_windows(np.delete(x,9),np.delete(z,9),m,params,upper=(0.,10.))
    assert compare_windows(x,z,m,params,lower=(0.,10.)).added==(0,2)


def test_exact_edge_and_uncertainty():
    x,z,m,p=fixture(elevation_sigma=.2, correlation_length=15.,center_sigma=.5)
    v=compare_windows(x,z,m,p,upper=(0.,50.),lower=(0.,45.))
    assert v.parameters['lower_range'][1]==x[-1] and v.parameters['upper_range'][0]==x[0]
    assert v.expanded.center_uncertainty is not None
    assert v.expanded.spatial_uncertainty is not None
    assert not v.scales.all_checks_available


def test_bad_surface_order_is_visible():
    x,z,m,p=fixture()
    m=measure_scarp(x,-z,**p)
    assert not compare_windows(x,-z,m,p,lower=(0.,10.)).ordered


def test_no_collapsing_the_face():
    with pytest.raises(ValueError,match="three samples"):
        compare_windows(*fixture(),upper=(45.,0.),lower=(40.,0.))


def test_mismatched_original_settings():
    x,z,m,p=fixture()
    with pytest.raises(ValueError,match="changed"):
        compare_windows(x,z,m,dict(p,scarp_center=202.),upper=(0.,5.))


def test_decimal_edge_does_not_lose_final_sample():
    x = np.arange(-3., 21.)/10.
    z = np.where(x < 1., 5., 0.) - .03*x
    p = dict(upper_range=(-.1,.6),lower_range=(1.3,1.8),scarp_center=1.)
    v = compare_windows(x,z,measure_scarp(x,z,**p),p,upper=(0.,.2))
    assert v.parameters["upper_range"][0] == x[0] and v.added==(2,0)


@pytest.mark.parametrize("step", [1/3, 2/3])
def test_fractional_steps(step):
    x=np.arange(80)*step
    z=np.where(x < x[40],5.,0.)-.03*x
    p=dict(upper_range=(x[10],x[30]),lower_range=(x[50],x[70]),scarp_center=x[40])
    m=measure_scarp(x,z,**p)
    for n in range(1,10):
        v=compare_windows(x,z,m,p,upper=(step,n*step),lower=(0.,n*step))
        assert v.added==(n+1,n)


def test_existing_void_is_flagged_and_a_new_gap_is_rejected():
    x,z,m,p=fixture()
    z[15]=np.nan
    baseline=measure_scarp(x,z,**p)
    v=compare_windows(x,z,baseline,p,lower=(0.,10.))
    assert v.scales.status=='coverage' and not v.scales.evaluable
    z[71]=np.nan
    with pytest.raises(ValueError,match='gap'):
        compare_windows(x,z,baseline,p,lower=(0.,10.))
