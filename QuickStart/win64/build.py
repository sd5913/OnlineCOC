"""Build the Win64 trial preview from verified public inputs and this checkout."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = "OnlineCOC-preview/"
VERSION = "v0.1.0-preview.4"
BASE_SHA256 = "92db163718d9e9dde0e6516905dee01652d09bff319af930b27e482f5e8a37f6"
CONNECTION_SHA256 = "3a61f741b34f8866a18a7e4706cccc21d207a939c23f116855e78d49da2cab84"


def checked(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Unexpected release input: " + path.name)


def build(base, connection, output):
    checked(base, BASE_SHA256)
    checked(connection, CONNECTION_SHA256)
    here = Path(__file__).resolve().parent
    repo = here.parents[1]
    overrides = {"README.txt": (here / "README.txt").read_bytes()}
    for name in ("course_preset.py", "course-key.js", "course-key.html"):
        overrides["integrations/ai/" + name] = (here / name).read_bytes()
    with ZipFile(connection) as public:
        if set(public.namelist()) != {"connection.json", "trial-ca.pem"}:
            raise ValueError("Unexpected invitation contents")
        for name in public.namelist():
            overrides["integrations/ai/" + name] = public.read(name)
    with ZipFile(base) as old, ZipFile(output, "x", ZIP_DEFLATED) as new:
        manifest = json.loads(old.read(ROOT + "MANIFEST.sha256.json"))
        for name in manifest["files"]:
            if name.startswith(("engineering/ai/src/", "engineering/ai/web/")):
                overrides[name] = (repo / name).read_bytes()
        for module in ("owner_log", "trial"):
            name = f"engineering/ai/src/onlinecoc_ai/{module}.py"
            overrides[name] = (repo / name).read_bytes()
        for name in ("PREVIEW.txt", "package/start.ps1"):
            overrides[name] = old.read(ROOT + name).replace(b"v0.1.0-preview.3", VERSION.encode())
        for name in sorted(set(manifest["files"]) | set(overrides)):
            data = overrides[name] if name in overrides else old.read(ROOT + name)
            new.writestr(ROOT + name, data)
            manifest["files"][name] = hashlib.sha256(data).hexdigest()
        manifest.update(version=VERSION, baseRelease="v0.1.0-preview.3", aiSourceTag=VERSION)
        new.writestr(ROOT + "MANIFEST.sha256.json", json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("base", "connection", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    build(args.base, args.connection, args.output)
