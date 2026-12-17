"""Safety properties for the second, visual-only search."""

import numpy as np
import pytest

from scarpkit import suggest_windows
from scarpkit import suggestions as s


@pytest.mark.parametrize(
    "status", ["ok", "gap", "shape", "ambiguous", "order", "tolerance"]
)
def test_no_second_pass_for_known_or_unsafe_solutions(monkeypatch, status):
    x = np.linspace(-100.0, 100.0, 401)
    calls = []

    def search(*args, adaptive):
        calls.append(adaptive)
        return s.WindowSuggestion(status, 0.0)

    monkeypatch.setattr(s, "_search", search)
    assert suggest_windows(x, x, 0.0, independent_lengths=True).status == status
    assert calls == [False]


@pytest.mark.parametrize("status", ["unstable", "short"])
def test_adaptive_cannot_apply_even_with_many_scales(monkeypatch, status):
    x = np.linspace(-100.0, 100.0, 401)

    def search(*args, adaptive):
        if adaptive:
            return s.WindowSuggestion("ok", 0.0, support=4, adaptive=True)
        return s.WindowSuggestion(status, 0.0)

    monkeypatch.setattr(s, "_search", search)
    assert suggest_windows(x, x, 0.0).status == status
    proposal = suggest_windows(x, x, 0.0, independent_lengths=True)
    assert proposal.adaptive and not proposal.can_apply


def test_vary_one_flank_without_crossing_outer_limit():
    x = np.arange(-80, 81)

    def check(a, b):
        return ((a, b), 10.0, 0.1, 0.1), "ok"

    wide = s._outer_window(10, 40, 0, x, 1, 40, 1, check)
    short = s._outer_window(10, 40, 0, x[x <= 26], 1, 40, 1, check)
    assert wide[0] == (10, 35)
    assert short[0] == (10, 25)
    assert s._outer_window(10, 40, 0, x[x <= 21], 1, 40, 1, check) is None


def test_no_cherry_picking_windows_with_conflicting_projections():
    x = np.arange(-80, 81)

    def evaluate(a, b):
        return ((a, b), 5.0 if b <= 26 else 2.0, 0.1, 0.05), "ok"

    assert s._outer_window(10, 40, 0, x, 1, 40, 1, evaluate) is None


def test_window_is_rejected_if_only_one_length_works():
    x = np.arange(-80, 81)

    def evaluate(a, b):
        if b == 25:
            return ((a, b), 1.0, 0.1, 0.1), "ok"
        return None, "unstable"

    assert s._outer_window(10, 40, 0, x, 1, 40, 1, evaluate) is None


def test_no_recovery_when_two_steps_straddle_a_bench():
    x = np.linspace(-110.0, 110.0, 441)
    z = 5 * np.clip((-x - 8) / 3, -1.0, 1.0) + 4 * np.clip((-x + 8) / 3, -1.0, 1.0)
    assert suggest_windows(x, z, 0, independent_lengths=True).status != "ok"
