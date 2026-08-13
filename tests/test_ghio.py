import pytest

from ghpython_componentizer.ghio import find_ghio_assembly
from ghpython_componentizer.ghio import load_ghio


def test_find_ghio_assembly(tmp_path):
    nested = tmp_path / "Grasshopper" / "lib" / "net48"
    nested.mkdir(parents=True)
    (nested / "GH_IO.dll").write_bytes(b"not really an assembly")

    found = find_ghio_assembly(str(tmp_path))

    assert found is not None
    assert found.endswith("GH_IO.dll")


def test_find_ghio_assembly_is_case_insensitive(tmp_path):
    (tmp_path / "gh_io.DLL").write_bytes(b"not really an assembly")

    assert find_ghio_assembly(str(tmp_path)) is not None


def test_find_ghio_assembly_returns_none_when_missing(tmp_path):
    (tmp_path / "Grasshopper.dll").write_bytes(b"not really an assembly")

    assert find_ghio_assembly(str(tmp_path)) is None


def test_load_ghio_reports_missing_assembly(tmp_path):
    with pytest.raises(IOError, match="GH_IO.dll"):
        load_ghio(str(tmp_path))
