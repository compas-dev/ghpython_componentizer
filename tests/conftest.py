import base64
import json

import pytest

# 1x1 transparent PNG
PNG_1PX = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")

MINIMAL_METADATA = {
    "name": "Minimal component example",
    "nickname": "Minimal",
    "description": "A minimal component",
    "category": "Componentizer",
    "subcategory": "MAIN",
    "ghpython": {
        "inputParameters": [{"name": "x"}],
        "outputParameters": [{"name": "a"}],
    },
}


@pytest.fixture
def make_bundle(tmp_path):
    """Create a component source bundle on disk and return its path."""

    def _make_bundle(name="Test_Component", code=None, metadata=None, files=("icon", "code", "metadata")):
        bundle = tmp_path / name
        bundle.mkdir()

        if "icon" in files:
            (bundle / "icon.png").write_bytes(PNG_1PX)
        if "code" in files:
            (bundle / "code.py").write_text(code if code is not None else "a = x\n")
        if "metadata" in files:
            data = MINIMAL_METADATA if metadata is None else metadata
            (bundle / "metadata.json").write_text(json.dumps(data))

        return str(bundle)

    return _make_bundle
