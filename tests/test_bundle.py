import pytest

from ghpython_componentizer.bundle import discover_source_bundles
from ghpython_componentizer.bundle import parse_param_access
from ghpython_componentizer.bundle import parse_param_type_hint
from ghpython_componentizer.bundle import parse_wire_display
from ghpython_componentizer.bundle import replace_templates
from ghpython_componentizer.bundle import validate_source_bundle
from ghpython_componentizer.constants import TYPES_MAP


@pytest.mark.parametrize("value,expected", [("item", 0), ("list", 1), ("tree", 2), (0, 0), (2, 2), ("1", 1)])
def test_parse_param_access(value, expected):
    assert parse_param_access(value) == expected


def test_parse_param_access_rejects_unknown_value():
    with pytest.raises(ValueError):
        parse_param_access("banana")


@pytest.mark.parametrize("value,expected", [("default", 0), ("faint", 1), ("hidden", 2), (1, 1)])
def test_parse_wire_display(value, expected):
    assert parse_wire_display(value) == expected


def test_parse_wire_display_rejects_unknown_value():
    with pytest.raises(ValueError):
        parse_wire_display(7)


def test_parse_param_type_hint_by_name():
    assert parse_param_type_hint("float") == TYPES_MAP["float"]


def test_parse_param_type_hint_by_guid():
    assert parse_param_type_hint(TYPES_MAP["mesh"]) == TYPES_MAP["mesh"]


def test_parse_param_type_hint_defaults_to_ghdoc():
    assert parse_param_type_hint(None) == TYPES_MAP["ghdoc"]


def test_parse_param_type_hint_rejects_unknown_value():
    with pytest.raises(ValueError):
        parse_param_type_hint("not-a-type")


def test_replace_templates():
    code = "# {{name}} {{version}} {{ghuser_name}}"
    assert replace_templates(code, "1.2.3", "My Component", "Bundle.ghuser") == ("# My Component 1.2.3 Bundle.ghuser")


def test_replace_templates_keeps_version_placeholder_when_unversioned():
    assert replace_templates("v{{version}}", None, "Name", "File") == "v{{version}}"


def test_validate_source_bundle(make_bundle):
    icon, code, data = validate_source_bundle(make_bundle())

    assert icon.startswith(b"\x89PNG")
    assert "a = x" in code
    assert data["name"] == "Minimal component example"
    assert data["exposure"] == 2, "exposure should default to primary"


def test_validate_source_bundle_prepends_docstring_when_missing(make_bundle):
    _, code, _ = validate_source_bundle(make_bundle(code="a = x\n"))

    assert code.startswith('"""A minimal component"""')


def test_validate_source_bundle_keeps_existing_docstring(make_bundle):
    _, code, _ = validate_source_bundle(make_bundle(code='"""Mine"""\na = x\n'))

    assert code.startswith('"""Mine"""')


@pytest.mark.parametrize("missing", ["icon", "code", "metadata"])
def test_validate_source_bundle_requires_all_files(make_bundle, missing):
    files = [f for f in ("icon", "code", "metadata") if f != missing]

    with pytest.raises(ValueError, match=missing):
        validate_source_bundle(make_bundle(files=files))


def test_validate_source_bundle_rejects_invalid_exposure(make_bundle):
    bundle = make_bundle(metadata={"exposure": 3, "name": "N", "nickname": "N"})

    with pytest.raises(ValueError, match="exposure"):
        validate_source_bundle(bundle)


def test_discover_source_bundles(make_bundle, tmp_path):
    for name in ("B_Component", "A_Component"):
        make_bundle(name=name)
    for name in ("__pycache__", ".hidden"):
        (tmp_path / name).mkdir()
    (tmp_path / "README.md").write_text("not a bundle")

    assert discover_source_bundles(str(tmp_path)) == ["A_Component", "B_Component"]


def test_discover_source_bundles_finds_valid_bundles(make_bundle, tmp_path):
    make_bundle(name="Test_Component")

    assert discover_source_bundles(str(tmp_path)) == ["Test_Component"]
    validate_source_bundle(str(tmp_path / "Test_Component"))


def test_discover_source_bundles_skips_a_target_folder(make_bundle, tmp_path):
    make_bundle(name="Test_Component")
    (tmp_path / "ghuser").mkdir()
    (tmp_path / "ghuser" / "Test_Component.ghuser").write_bytes(b"a built component")

    assert discover_source_bundles(str(tmp_path)) == ["Test_Component"]


def test_discover_source_bundles_keeps_incomplete_bundles(make_bundle, tmp_path):
    make_bundle(name="Test_Component", files=("code", "metadata"))

    assert discover_source_bundles(str(tmp_path)) == ["Test_Component"]
    with pytest.raises(ValueError, match="icon missing"):
        validate_source_bundle(str(tmp_path / "Test_Component"))
