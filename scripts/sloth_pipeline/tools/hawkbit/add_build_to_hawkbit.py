"""Making a build available in hawkBit.  No board installs it yet."""

from urllib.parse import quote

from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitRefused, call_hawkbit
from sloth_pipeline.tools.hawkbit._upload_swu import upload_swu


def add_build_to_hawkbit(server, image, build_id, swu, sha256):
    """Return the ID of the distribution set of a build; make what is missing.

    hawkBit keeps a file in a "software module", and a "distribution set" of
    modules is what a board gets.  Both are called <image>, version <build ID>.
    """
    module = (_find(server, "softwaremodules", image, build_id)
              or _create(server, "softwaremodules", image, build_id))
    files = call_hawkbit(server, "GET", f"softwaremodules/{module}/artifacts") or []
    if not files:
        upload_swu(server, module, swu, sha256)
    elif [f["hashes"]["sha256"] for f in files] != [sha256]:
        raise HawkbitRefused(f"hawkBit has another file as {image} {build_id}; delete it there")
    else:
        print("  hawkBit has the .swu already")
    return (_find(server, "distributionsets", image, build_id)
            or _create(server, "distributionsets", image, build_id, modules=[{"id": module}]))


def _find(server, what, name, version):
    query = quote(f"name=={name};version=={version}")
    found = call_hawkbit(server, "GET", f"{what}?q={query}")["content"]
    return found[0]["id"] if found else None


def _create(server, what, name, version, **more):
    new = {"name": name, "version": version, "type": "os", **more}
    return call_hawkbit(server, "POST", what, [new])[0]["id"]
