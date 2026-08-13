"""Setting up the .NET runtime so that the componentizer works on macOS.

On Windows the componentizer runs on .NET Framework and everything just works.
On macOS the only runtime that can load the ``net48`` assemblies this tool
needs (``GH_IO.dll`` and, above all, ``System.Drawing``) is Mono, and Mono
draws the component icons through the native ``libgdiplus`` library.

Homebrew installs ``libgdiplus`` into a prefix that the dynamic loader does
not search by default (``/opt/homebrew/lib`` on Apple Silicon), so embedding
an icon fails with a rather cryptic ``System.TypeInitializationException``.
The loader only reads ``DYLD_LIBRARY_PATH`` when a process starts, which means
the variable cannot be fixed from inside a process that is already running:
the componentizer therefore re-launches itself once, with the right
environment, before touching the .NET runtime.

Everything in this module is plain Python and a no-op outside macOS.
"""

import ctypes
import os
import platform
import shutil
import subprocess
import sys

#: Set in the environment of the re-launched process, to never relaunch twice.
RELAUNCH_FLAG = "GHPYTHON_COMPONENTIZER_RELAUNCHED"

LIBGDIPLUS = "libgdiplus.dylib"

#: Library folders to look for ``libgdiplus`` in, on top of the Homebrew prefix.
FALLBACK_LIB_DIRS = ("/opt/homebrew/lib", "/usr/local/lib")

INSTALL_HINT = "Install it with `brew install mono-libgdiplus` (and `brew install mono` for the runtime itself)."

_drawing_checked = False


def is_macos():
    """Return ``True`` if running on macOS."""
    return platform.system() == "Darwin"


def libgdiplus_is_loadable():
    """Return ``True`` if the dynamic loader can find ``libgdiplus``.

    The library is looked up by name, exactly like Mono does it, so a positive
    answer here means ``System.Drawing`` will be able to load it as well.
    """
    try:
        ctypes.CDLL(LIBGDIPLUS)
    except OSError:
        return False

    return True


def find_libgdiplus_dirs():
    """List the folders that contain a copy of ``libgdiplus``.

    Returns
    -------
    list of str
        Folders containing ``libgdiplus.dylib``, without duplicates, most
        specific first. Empty if the library is not installed.
    """
    candidates = []

    try:
        brew_prefix = subprocess.check_output(["brew", "--prefix"]).decode().strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    else:
        candidates.append(os.path.join(brew_prefix, "lib"))

    candidates.extend(FALLBACK_LIB_DIRS)

    return [libdir for libdir in dict.fromkeys(candidates) if os.path.exists(os.path.join(libdir, LIBGDIPLUS))]


def componentizer_env(env=None):
    """Build the environment a componentizer process needs.

    On macOS this selects the Mono runtime (pythonnet may otherwise default to
    a .NET Core runtime, which cannot load the ``net48`` assemblies) and adds
    the folder holding ``libgdiplus`` to ``DYLD_LIBRARY_PATH``, so that Mono
    can draw the component icons. On other platforms, the environment is
    returned unchanged.

    Use this when spawning the componentizer as a subprocess. Note that
    ``DYLD_*`` variables are stripped by macOS when the process is started
    through a protected binary, so spawn the interpreter directly instead of
    going through a shell.

    Parameters
    ----------
    env : dict, optional
        Environment to start from. Defaults to the current one.

    Returns
    -------
    dict
        A copy of ``env``, ready to be passed to ``subprocess``.
    """
    env = dict(os.environ if env is None else env)

    if not is_macos():
        return env

    if shutil.which("mono"):
        env.setdefault("PYTHONNET_RUNTIME", "mono")

    lib_dirs = find_libgdiplus_dirs()
    if env.get("DYLD_LIBRARY_PATH"):
        lib_dirs.append(env["DYLD_LIBRARY_PATH"])
    if lib_dirs:
        env["DYLD_LIBRARY_PATH"] = os.pathsep.join(dict.fromkeys(lib_dirs))

    return env


def prepare_runtime():
    """Apply the parts of :func:`componentizer_env` that work in-process.

    Selecting the pythonnet runtime is picked up from the environment when the
    .NET runtime is loaded, so it can still be done here. Call this before
    importing ``clr``. The ``libgdiplus`` lookup path cannot be fixed this way,
    see :func:`relaunch_for_macos`.
    """
    if not is_macos():
        return

    if "PYTHONNET_RUNTIME" not in os.environ and shutil.which("mono"):
        os.environ["PYTHONNET_RUNTIME"] = "mono"


def require_drawing_support():
    """Check that Mono will be able to draw the component icons.

    Raises
    ------
    RuntimeError
        If running on macOS without a usable ``libgdiplus``, with an
        explanation of how to fix it.
    """
    global _drawing_checked

    if _drawing_checked or not is_macos():
        return

    if libgdiplus_is_loadable():
        _drawing_checked = True
        return

    if not find_libgdiplus_dirs():
        raise RuntimeError("Cannot find {}, which Mono needs to embed the component icons. {}".format(LIBGDIPLUS, INSTALL_HINT))

    if os.environ.get(RELAUNCH_FLAG):
        raise RuntimeError(
            "{} is installed but the dynamic loader still cannot find it. "
            "macOS strips DYLD_* variables when the interpreter is a protected "
            "binary, which is the case for /usr/bin/python3: use a Python from "
            "python.org, Homebrew or uv instead.".format(LIBGDIPLUS)
        )

    raise RuntimeError(
        "{} is installed but the dynamic loader cannot find it. It only reads "
        "DYLD_LIBRARY_PATH when a process starts, so run the "
        "`ghpython-componentizer` command line (which takes care of this "
        "itself), or start your process with the environment returned by "
        "ghpython_componentizer.componentizer_env().".format(LIBGDIPLUS)
    )


def run_componentizer(sourcedir, targetdir, version=None, prefix=None, ghio_dir=None, python=None):
    """Build components in a subprocess set up for the local platform.

    Same job as :func:`ghpython_componentizer.build_components`, but the work
    happens in a separate interpreter started with :func:`componentizer_env`.
    That is the only way to build components from a process that is already
    running on macOS, where the ``libgdiplus`` lookup path cannot be fixed
    after the fact. Use it from build scripts and task runners.

    Parameters
    ----------
    sourcedir : str
        Directory containing one sub-directory per component.
    targetdir : str
        Directory to write the ``.ghuser`` files into.
    version : str, optional
        Version to tag the components with.
    prefix : str, optional
        Prefix to add to the name of each generated component.
    ghio_dir : str, optional
        Folder where the ``GH_IO.dll`` assembly is located. Downloaded from
        NuGet if not specified.
    python : str, optional
        Interpreter to run the componentizer with. Defaults to the current one.

    Raises
    ------
    subprocess.CalledProcessError
        If the componentizer fails.
    """
    command = [
        python or sys.executable,
        "-m",
        "ghpython_componentizer",
        os.path.abspath(sourcedir),
        os.path.abspath(targetdir),
    ]
    if version:
        command += ["--version", version]
    if prefix:
        command += ["--prefix", prefix]
    if ghio_dir:
        command += ["--ghio", os.path.abspath(ghio_dir)]

    # Started without a shell on purpose: macOS drops DYLD_* variables when a
    # protected binary such as /bin/sh sits in between.
    subprocess.run(command, env=componentizer_env(), check=True)


def relaunch_for_macos(argv):
    """Re-launch this process with an environment Mono is happy with.

    Does nothing outside macOS, when the loader can already find
    ``libgdiplus``, or when this process is itself the result of a re-launch.
    Otherwise the current process is replaced, so this function does not
    return.

    Parameters
    ----------
    argv : list of str
        Command-line arguments to pass on to the new process, without the
        program name.
    """
    if not is_macos() or os.environ.get(RELAUNCH_FLAG):
        return

    if libgdiplus_is_loadable() or not find_libgdiplus_dirs():
        # Nothing to fix, or nothing we can fix: let the checks report it.
        return

    env = componentizer_env()
    env[RELAUNCH_FLAG] = "1"

    command = [sys.executable, "-m", "ghpython_componentizer"] + list(argv)
    os.execve(sys.executable, command, env)
