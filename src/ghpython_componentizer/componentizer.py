"""Generation of ``.ghuser`` files out of component source bundles.

This module talks to the .NET runtime through ``pythonnet``, so importing it
requires both ``pythonnet`` and a working .NET runtime.
"""

import base64
import os

from .bundle import discover_source_bundles
from .bundle import parse_param_access
from .bundle import parse_param_type_hint
from .bundle import parse_wire_display
from .bundle import replace_templates
from .bundle import validate_source_bundle
from .constants import ACCESS
from .constants import CPY_VER
from .constants import EXPOSURE
from .constants import SCRIPT_COMPONENT_GUID
from .constants import SCRIPT_PARAM_GUID
from .constants import WIRE_DISPLAY
from .ghio import ensure_ghio
from .runtime import prepare_runtime
from .runtime import require_drawing_support

# Which .NET runtime pythonnet uses is read from the environment while ``clr``
# boots up, so it has to be settled before the .NET imports below.
prepare_runtime()

import clr  # noqa: E402, F401  (required to bootstrap the .NET runtime)
import System  # noqa: E402
import System.IO  # noqa: E402


def create_ghuser_component(source, target, version=None, prefix=None, ghio_dir=None):
    """Create a single ``.ghuser`` component out of a source bundle.

    Parameters
    ----------
    source : str
        Path to the source bundle folder, containing ``code.py``, ``icon.png``
        and ``metadata.json``.
    target : str
        Path of the ``.ghuser`` file to write.
    version : str, optional
        Version to tag the component with, replacing the ``{{version}}``
        template variable in the code.
    prefix : str, optional
        Prefix to add to the name of the generated component.
    ghio_dir : str, optional
        Folder where the ``GH_IO.dll`` assembly is located. If not specified,
        and the assembly has not been loaded yet, it is downloaded from NuGet.

    Raises
    ------
    RuntimeError
        On macOS, if Mono cannot find the ``libgdiplus`` library it needs to
        embed the component icon.
    """
    require_drawing_support()
    ensure_ghio(ghio_dir)

    from GH_IO.Serialization import GH_LooseChunk

    icon, code, data = validate_source_bundle(source)

    code = replace_templates(code, version, data["name"], os.path.basename(target))
    icon = System.Convert.FromBase64String(base64.b64encode(icon).decode())

    instance_guid = data.get("instanceGuid")
    if not instance_guid:
        instance_guid = System.Guid.NewGuid()
    else:
        instance_guid = System.Guid.Parse(instance_guid)

    prefix = prefix or ""

    root = GH_LooseChunk("UserObject")
    root.SetGuid("BaseID", System.Guid.Parse(SCRIPT_COMPONENT_GUID))
    root.SetString("Name", prefix + data["name"])
    root.SetString("NickName", data["nickname"])
    root.SetString("Description", data.get("description", ""))
    root.SetString("ToolTip", data.get("description", ""))
    root.SetInt32("Exposure", data.get("exposure", EXPOSURE["default"]))
    root.SetString("Category", data["category"])
    root.SetString("SubCategory", data["subcategory"])
    root.SetGuid("InstanceGuid", instance_guid)
    root.SetByteArray("Icon", icon)

    ghpython_data = data["ghpython"]

    ghpython_root = GH_LooseChunk("UserObject")
    ghpython_root.SetString("Description", data.get("description", ""))
    bitmap_icon = System.Drawing.Bitmap.FromStream(System.IO.MemoryStream(icon))
    ghpython_root.SetDrawingBitmap("IconOverride", bitmap_icon)
    ghpython_root.SetBoolean("UsingLibraryInputParam", False)
    ghpython_root.SetBoolean("UsingScriptInputParam", False)
    ghpython_root.SetBoolean("UsingStandardOutputParam", False)
    ghpython_root.SetInt32("IconDisplay", ghpython_data.get("iconDisplay", 0))
    ghpython_root.SetString("Name", data["name"])
    ghpython_root.SetString("NickName", data["nickname"])
    ghpython_root.SetBoolean("MarshalGuids", ghpython_data.get("marshalGuids", True))

    params = ghpython_root.CreateChunk("ParameterData")
    inputParam = ghpython_data.get("inputParameters", [])
    outputParam = ghpython_data.get("outputParameters", [])

    params.SetInt32("InputCount", len(inputParam))
    for i, _pi in enumerate(inputParam):
        params.SetGuid("InputId", i, System.Guid.Parse(SCRIPT_PARAM_GUID))
    params.SetInt32("OutputCount", len(outputParam))
    for i, _po in enumerate(outputParam):
        params.SetGuid("OutputId", i, System.Guid.Parse(SCRIPT_PARAM_GUID))

    for i, pi in enumerate(inputParam):
        input_instance_guid = System.Guid.NewGuid()
        pi_chunk = params.CreateChunk("InputParam", i)
        pi_chunk.SetString("Name", pi["name"])
        pi_chunk.SetString("NickName", pi.get("nickname") or pi["name"])
        pi_chunk.SetString("Description", pi.get("description"))
        pi_chunk.SetBoolean("Optional", pi.get("optional", True))
        pi_chunk.SetString("ToolTip", pi.get("description", ""))
        pi_chunk.SetBoolean("AllowTreeAccess", pi.get("allowTreeAccess", True))
        pi_chunk.SetBoolean("ShowTypeHints", pi.get("showTypeHints", True))
        pi_chunk.SetInt32(
            "ScriptParamAccess",
            parse_param_access(pi.get("scriptParamAccess", ACCESS["default"])),
        )
        pi_chunk.SetInt32("SourceCount", pi.get("sourceCount", 0))
        pi_chunk.SetGuid("InstanceGuid", input_instance_guid)
        pi_chunk.SetGuid(
            "TypeHintID",
            System.Guid.Parse(parse_param_type_hint(pi.get("typeHintID"))),
        )
        pi_chunk.SetInt32(
            "WireDisplay",
            parse_wire_display(pi.get("wireDisplay", WIRE_DISPLAY["default"])),
        )
        pi_chunk.SetBoolean("ReverseData", pi.get("reverse", False))
        pi_chunk.SetBoolean("SimplifyData", pi.get("simplify", False))
        if pi.get("flatten", False):
            pi_chunk.SetInt32("Mapping", 1)
        elif pi.get("graft", False):
            pi_chunk.SetInt32("Mapping", 2)

    for i, po in enumerate(outputParam):
        output_instance_guid = System.Guid.NewGuid()
        po_chunk = params.CreateChunk("OutputParam", i)
        po_chunk.SetString("Name", po["name"])
        po_chunk.SetString("NickName", po.get("nickname") or po["name"])
        po_chunk.SetString("Description", po.get("description"))
        po_chunk.SetBoolean("Optional", po.get("optional", False))
        po_chunk.SetString("ToolTip", po.get("description", ""))
        po_chunk.SetInt32("SourceCount", po.get("sourceCount", 0))
        po_chunk.SetGuid("InstanceGuid", output_instance_guid)
        po_chunk.SetBoolean("ReverseData", po.get("reverse", False))
        po_chunk.SetBoolean("SimplifyData", po.get("simplify", False))
        if po.get("flatten", False):
            po_chunk.SetInt32("Mapping", 1)
        elif po.get("graft", False):
            po_chunk.SetInt32("Mapping", 2)

    script = ghpython_root.CreateChunk("Script")

    code_base64 = base64.b64encode(code.encode("utf-8")).decode()
    script.SetString("Text", code_base64)
    script.SetString("Title", "S")
    language_spec = script.CreateChunk("LanguageSpec")
    language_spec.SetString("Taxon", "*.*.python")
    language_spec.SetString("Version", CPY_VER)

    root.SetByteArray("Object", ghpython_root.Serialize_Binary())
    System.IO.File.WriteAllBytes(target, root.Serialize_Binary())


def build_components(sourcedir, targetdir, version=None, prefix=None, ghio_dir=None):
    """Build all component bundles found in a source directory.

    Parameters
    ----------
    sourcedir : str
        Directory containing one sub-directory per component.
    targetdir : str
        Directory to write the ``.ghuser`` files into. Created if missing.
    version : str, optional
        Version to tag the components with.
    prefix : str, optional
        Prefix to add to the name of each generated component.
    ghio_dir : str, optional
        Folder where the ``GH_IO.dll`` assembly is located. If not specified,
        the assembly is downloaded from NuGet.

    Returns
    -------
    list of str
        Paths of the generated ``.ghuser`` files.
    """
    sourcedir = os.path.abspath(sourcedir)
    targetdir = os.path.abspath(targetdir)

    require_drawing_support()
    ensure_ghio(ghio_dir)

    if not os.path.exists(targetdir):
        os.makedirs(targetdir)

    targets = []
    for name in discover_source_bundles(sourcedir):
        source = os.path.join(sourcedir, name)
        target = os.path.join(targetdir, name + ".ghuser")
        create_ghuser_component(source, target, version=version, prefix=prefix)
        targets.append(target)

    return targets
