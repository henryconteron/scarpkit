"""Use the same scarpkit sources in the plugin ZIP and Python library."""

from importlib.util import find_spec

if find_spec(f"{__package__}.scarpkit") is not None:
    from . import scarpkit as sk
    from .scarpkit.plotting import mark_incomplete_coverage
    from .scarpkit.profiles import _axis, _sample_swath
else:
    import scarpkit as sk
    from scarpkit.plotting import mark_incomplete_coverage
    from scarpkit.profiles import _axis, _sample_swath

__all__ = ["_axis", "_sample_swath", "mark_incomplete_coverage", "sk"]
