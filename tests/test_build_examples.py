"""End to end: build the example bundles and read the components back.

These tests need a working .NET runtime, so they are marked `dotnet` and skip
themselves when there is none. Set `GHPYTHON_COMPONENTIZER_REQUIRE_DOTNET=1` to
turn that skip into a failure, which is what CI does.
"""

import json
import os
from pathlib import Path

import pytest

from ghpython_componentizer import run_componentizer
from ghpython_componentizer.bundle import discover_source_bundles

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "cpy"
PREFIX = "(TEST) "
VERSION = "1.2.3"

pytestmark = pytest.mark.dotnet


def dotnet_is_available():
    try:
        import clr  # noqa: F401
    except Exception:
        return False

    return True


if not EXAMPLES.exists():
    pytest.skip("example bundles are not part of the distribution", allow_module_level=True)

if not dotnet_is_available() and os.environ.get("GHPYTHON_COMPONENTIZER_REQUIRE_DOTNET") != "1":
    pytest.skip("no .NET runtime available", allow_module_level=True)


def read_component(path):
    """Read a .ghuser file back into the chunk it was serialized from."""
    from ghpython_componentizer.ghio import ensure_ghio

    ensure_ghio()

    import System
    from GH_IO.Serialization import GH_LooseChunk

    chunk = GH_LooseChunk("UserObject")
    chunk.Deserialize_Binary(System.IO.File.ReadAllBytes(str(path)))

    return chunk


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """Build every example bundle once, and return the target folder."""
    target = tmp_path_factory.mktemp("ghuser")
    run_componentizer(EXAMPLES, target, version=VERSION, prefix=PREFIX)

    return target


def test_builds_one_component_per_bundle(built):
    expected = sorted(name + ".ghuser" for name in discover_source_bundles(str(EXAMPLES)))

    assert sorted(p.name for p in built.iterdir()) == expected


def test_components_are_readable_by_gh_io(built):
    for bundle in discover_source_bundles(str(EXAMPLES)):
        metadata = json.loads((EXAMPLES / bundle / "metadata.json").read_text())
        component = read_component(built / (bundle + ".ghuser"))

        assert component.GetString("Name") == PREFIX + metadata["name"]
        assert component.GetString("NickName") == metadata["nickname"]
        assert component.GetString("Category") == metadata["category"]
        assert component.GetString("SubCategory") == metadata["subcategory"]


def test_components_carry_their_icon(built):
    for bundle in discover_source_bundles(str(EXAMPLES)):
        component = read_component(built / (bundle + ".ghuser"))

        icon = component.GetByteArray("Icon")
        assert icon.Length == (EXAMPLES / bundle / "icon.png").stat().st_size
