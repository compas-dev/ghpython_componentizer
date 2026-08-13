"""Build Grasshopper ``.ghuser`` components out of plain Python source bundles.

The high-level entry point is :func:`build_components`, which turns a folder
of component source bundles into a folder of ``.ghuser`` files::

    from ghpython_componentizer import build_components

    build_components("components", "build", version="0.1.2")

The names backed by .NET (:func:`build_components` and
:func:`create_ghuser_component`) are imported lazily, so the rest of the
package remains usable on machines without a .NET runtime.
"""

__version__ = "0.1.1"

from typing import TYPE_CHECKING

from .bundle import discover_source_bundles
from .bundle import parse_param_access
from .bundle import parse_param_type_hint
from .bundle import parse_wire_display
from .bundle import replace_templates
from .bundle import validate_source_bundle
from .ghio import fetch_ghio_lib
from .ghio import find_ghio_assembly
from .ghio import load_ghio
from .runtime import componentizer_env
from .runtime import require_drawing_support
from .runtime import run_componentizer

if TYPE_CHECKING:  # pragma: no cover
    from .componentizer import build_components
    from .componentizer import create_ghuser_component

__all__ = [
    "__version__",
    "build_components",
    "componentizer_env",
    "create_ghuser_component",
    "discover_source_bundles",
    "fetch_ghio_lib",
    "find_ghio_assembly",
    "load_ghio",
    "parse_param_access",
    "parse_param_type_hint",
    "parse_wire_display",
    "replace_templates",
    "require_drawing_support",
    "run_componentizer",
    "validate_source_bundle",
]

_LAZY_NAMES = {
    "build_components": ".componentizer",
    "create_ghuser_component": ".componentizer",
}


def __getattr__(name):
    if name in _LAZY_NAMES:
        import importlib

        module = importlib.import_module(_LAZY_NAMES[name], __name__)
        value = getattr(module, name)
        globals()[name] = value
        return value

    raise AttributeError("module {!r} has no attribute {!r}".format(__name__, name))
