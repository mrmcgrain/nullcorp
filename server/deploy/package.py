#!/usr/bin/env python3
"""Package only committed receiver runtime files, never local data or credentials."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

RUNTIME_FILES = ("server/intake.py", "server/gunicorn.conf.py", "server/requirements.lock")
ROOT = Path(__file__).resolve().parents[2]


def package(revision, output):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("A full Git commit ID is required")
    files = {name: subprocess.check_output(["git", "-C", str(ROOT), "show", f"{revision}:{name}"])
             for name in RUNTIME_FILES}
    metadata = {"service": "nullcorp-intake", "revision": revision,
                "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    files["release.json"] = (json.dumps(metadata, sort_keys=True) + "\n").encode()
    with tarfile.open(output, "w:gz") as archive:
        for name, data in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size, member.mode, member.mtime = len(data), 0o644, 0
            archive.addfile(member, io.BytesIO(data))
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", default="/tmp/nullcorp-intake-release.tar.gz")
    args = parser.parse_args()
    print(json.dumps(package(args.revision, args.output)))
