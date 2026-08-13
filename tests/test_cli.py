import pytest

from ghpython_componentizer.cli import create_parser


def test_parses_source_and_target():
    args = create_parser().parse_args(["components", "build"])

    assert args.source == "components"
    assert args.target == "build"
    assert args.ghio is None
    assert args.version is None
    assert args.prefix is None


def test_parses_optional_arguments():
    args = create_parser().parse_args(["components", "build", "--ghio", "./lib", "--version", "0.1.2", "--prefix", "(COMPAS)"])

    assert args.ghio == "./lib"
    assert args.version == "0.1.2"
    assert args.prefix == "(COMPAS)"


def test_requires_source_and_target():
    with pytest.raises(SystemExit):
        create_parser().parse_args(["components"])
