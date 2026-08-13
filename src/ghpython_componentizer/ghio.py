"""Locating, downloading and loading the ``GH_IO.dll`` assembly.

``GH_IO.dll`` ships with Grasshopper and is the assembly that knows how to
serialize the binary chunks a ``.ghuser`` file is made of. It can either be
pointed at with an existing folder, or downloaded on the fly from NuGet.
"""

import os
import tempfile
import urllib.request
import zipfile
from io import BytesIO

from .runtime import prepare_runtime

GRASSHOPPER_NUGET_URL = "https://www.nuget.org/api/v2/package/Grasshopper/"
GHIO_DLL = "GH_IO.dll"
GHIO_NUGET_PATH = "lib/net48/" + GHIO_DLL

_loaded_assembly = None


def fetch_ghio_lib(target_folder=None):
    """Fetch the GH_IO.dll library from the NuGet packaging system.

    Parameters
    ----------
    target_folder : str, optional
        Folder to download the assembly into. Defaults to a new temp folder.

    Returns
    -------
    str
        Path to the downloaded assembly.
    """
    if target_folder is None:
        target_folder = tempfile.mkdtemp("ghio")
    elif not os.path.exists(target_folder):
        os.makedirs(target_folder)

    response = urllib.request.urlopen(GRASSHOPPER_NUGET_URL)
    dst_file = os.path.join(target_folder, GHIO_DLL)
    zip_file = zipfile.ZipFile(BytesIO(response.read()))

    with zip_file.open(GHIO_NUGET_PATH, "r") as zipped_dll:
        with open(dst_file, "wb") as fp:
            fp.write(zipped_dll.read())

    return dst_file


def find_ghio_assembly(libdir):
    """Search a folder tree for the GH_IO.dll assembly.

    Parameters
    ----------
    libdir : str
        Folder to search recursively.

    Returns
    -------
    str or None
        Path to the assembly, or ``None`` if it was not found.
    """
    for root, _dirs, files in os.walk(libdir):
        for basename in files:
            if basename.upper() == GHIO_DLL.upper():
                filename = os.path.join(root, basename)
                return filename


def load_ghio(libdir=None):
    """Load the GH_IO.dll assembly into the .NET runtime.

    Parameters
    ----------
    libdir : str, optional
        Folder where the assembly is located. If not specified, the assembly
        is downloaded from NuGet into a temporary folder.

    Returns
    -------
    str
        Path to the assembly that was loaded.

    Raises
    ------
    IOError
        If the assembly cannot be found in the specified folder.
    """
    global _loaded_assembly

    if libdir is None:
        gh_io = fetch_ghio_lib()
    else:
        gh_io = find_ghio_assembly(os.path.abspath(libdir))
        if not gh_io:
            raise IOError("Cannot find the {} assembly in: {}".format(GHIO_DLL, libdir))

    prepare_runtime()

    import clr

    clr.AddReference(os.path.splitext(gh_io)[0])
    _loaded_assembly = gh_io

    return gh_io


def ensure_ghio(libdir=None):
    """Load the GH_IO.dll assembly unless it has already been loaded.

    Parameters
    ----------
    libdir : str, optional
        Folder where the assembly is located. If not specified, the assembly
        is downloaded from NuGet into a temporary folder.

    Returns
    -------
    str
        Path to the assembly currently loaded.
    """
    if _loaded_assembly is not None:
        return _loaded_assembly

    return load_ghio(libdir)
