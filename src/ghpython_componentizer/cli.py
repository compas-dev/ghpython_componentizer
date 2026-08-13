"""Command-line interface of the GHPython componentizer."""

import argparse
import os
import sys

from . import __version__
from .bundle import discover_source_bundles
from .runtime import relaunch_for_macos
from .runtime import require_drawing_support


def create_parser():
    parser = argparse.ArgumentParser(
        prog="ghpython-componentizer",
        description="Create GHUser components out of python code.",
    )
    parser.add_argument(
        "source",
        type=str,
        help="Source directory where code for all components is stored",
    )
    parser.add_argument("target", type=str, help="Target directory for ghuser files")
    parser.add_argument(
        "--ghio",
        type=str,
        required=False,
        help="Folder where the GH_IO.dll assembly is located. Defaults to downloading it from NuGet",
    )
    parser.add_argument("--version", type=str, required=False, help="Version to tag components")
    parser.add_argument(
        "--prefix",
        type=str,
        required=False,
        help="Add this prefix to the name of each generated component",
    )
    parser.add_argument(
        "--tool-version",
        action="version",
        version="ghpython_componentizer {}".format(__version__),
        help="Show the version of this tool and exit",
    )

    return parser


def main(argv=None):
    args = create_parser().parse_args(argv)

    if argv is None:
        # On macOS the .NET side needs environment variables that can only be
        # set before the process starts, so we start over. Only safe to do when
        # we own the process, ie. when the arguments come from the command line.
        relaunch_for_macos(sys.argv[1:])

    try:
        require_drawing_support()
    except RuntimeError as e:
        print("[-] {}".format(e))
        return 1

    try:
        from .componentizer import create_ghuser_component
        from .ghio import ensure_ghio
    except ImportError as e:
        print("[-] Cannot load the .NET runtime: {}".format(e))
        print("    Make sure pythonnet and a .NET runtime are available.")
        return 1

    sourcedir = os.path.abspath(args.source)
    targetdir = os.path.abspath(args.target)
    source_bundles = discover_source_bundles(sourcedir)

    print("GHPython componentizer")
    print("======================")

    print("[x] Source: {} ({} components)".format(sourcedir, len(source_bundles)))
    print("[ ] Target: {}\r".format(targetdir), end="")
    if not os.path.exists(targetdir):
        os.makedirs(targetdir)
    print("[x]")

    try:
        gh_io = ensure_ghio(args.ghio)
    except IOError as e:
        print("[-] {} Aborting.".format(e))
        return 1

    print("[x] GH_IO assembly: {}".format(gh_io))

    print("Processing component bundles:")
    for name in source_bundles:
        source = os.path.join(sourcedir, name)
        target = os.path.join(targetdir, name + ".ghuser")
        print("  [ ] {}\r".format(name), end="")
        create_ghuser_component(source, target, args.version, args.prefix)
        print("  [x] {} => {}".format(name, target))

    return 0


if __name__ == "__main__":
    sys.exit(main())
