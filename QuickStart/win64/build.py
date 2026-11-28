"""Build preview.3 from the published preview.2 ZIP and the launcher files beside this script."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

BASE_SHA256 = "bf6a91acd0699a8e086a4dee6f60f0427c9b4e00f144c524e4b19168cc05d7a0"
ROOT = "OnlineCOC-preview/"
VERSION = "v0.1.0-preview.3"


def build(base, output):
    if hashlib.sha256(base.read_bytes()).hexdigest() != BASE_SHA256:
        raise ValueError("Expected the official v0.1.0-preview.2 ZIP")
    source = Path(__file__).resolve().parent
    with ZipFile(base) as old, ZipFile(output, "x", ZIP_DEFLATED) as new:
        manifest = json.loads(old.read(ROOT + "MANIFEST.sha256.json"))
        names = set(manifest["files"]) | {"Tools.cmd"}
        for name in sorted(names):
            if name in {"Start.cmd", "Tools.cmd", "README.txt", "package/launcher.py"}:
                data = (source / Path(name).name).read_bytes()
            else:
                data = old.read(ROOT + name)
                if name in {"PREVIEW.txt", "package/start.ps1"}:
                    data = data.replace(b"v0.1.0-preview.2", VERSION.encode())
            new.writestr(ROOT + name, data)
            manifest["files"][name] = hashlib.sha256(data).hexdigest()
        manifest.update(version=VERSION, launcherSourceTag=VERSION)
        new.writestr(ROOT + "MANIFEST.sha256.json", json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.base, args.output)
