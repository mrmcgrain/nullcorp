#!/usr/bin/python3 -I
"""Root-owned deployment entry point. Only three commands and fixed paths are allowed.

The deployment key can replace unprivileged application code. It cannot install
systemd units, change proxy settings, select paths, or install new dependencies.
"""
from contextlib import closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

BASE = Path("/srv/apps/nullcorp-intake")
DATABASE = Path("/var/lib/nullcorp-intake/requests.sqlite3")
CONFIG = Path("/etc/nullcorp-intake/deployment.json")
FILES = {"server/intake.py", "server/gunicorn.conf.py", "server/requirements.lock"}
TIMERS = ("nullcorp-intake-notify.timer", "nullcorp-intake-backup.timer")
JOBS = ("nullcorp-intake-notify.service", "nullcorp-intake-backup.service")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data, mode=0o600):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=".new-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def extract(stream, destination, revision, requirements_sha):
    found = {}
    total = 0
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for member in archive:
            if (member.name not in FILES | {"release.json"} or member.name in found
                    or not member.isfile() or member.size < 0):
                raise ValueError("Unexpected, duplicate or non-regular archive member")
            total += member.size
            if total > 2 * 1024 * 1024:
                raise ValueError("Receiver release exceeds 2 MiB")
            data = archive.extractfile(member).read(member.size + 1)
            if len(data) != member.size:
                raise ValueError("Truncated archive")
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o644)
            found[member.name] = sha(data)
    if set(found) != FILES | {"release.json"}:
        raise ValueError("Incomplete release")
    expected = {"service": "nullcorp-intake", "revision": revision,
                "files": {name: found[name] for name in FILES}}
    if json.loads((destination / "release.json").read_text()) != expected:
        raise ValueError("Release identity or file hashes do not match")
    if found["server/requirements.lock"] != requirements_sha:
        raise ValueError("Production dependencies changed; an administrator must approve and install them")
    (destination / "release.env").write_text(f"NULLCORP_RELEASE_SHA={revision}\n")
    (destination / "release.env").chmod(0o644)
    return expected


def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)


def healthy(revision):
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8787/api/health", timeout=2) as response:
                result = json.load(response)
            if result == {"ok": True, "revision": revision}:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def rows():
    if not DATABASE.exists():
        return {}
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Existing inbox integrity check failed")
        return {row[0]: sha(json.dumps(row).encode())
                for row in db.execute("SELECT * FROM requests")}


def backup():
    if not DATABASE.exists():
        return None
    directory = BASE / "backups"
    directory.mkdir(mode=0o700, exist_ok=True)
    target = directory / (str(time.time_ns()) + ".sqlite3")
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(target)) as destination:
            source.backup(destination)
            if destination.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("Inbox backup failed validation")
    target.chmod(0o600)
    return str(target)


def point(target):
    temporary = BASE / ".next-current"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    os.replace(temporary, BASE / "current")


def stop():
    run("systemctl", "stop", *TIMERS, *JOBS, "nullcorp-intake.service")


def start():
    run("systemctl", "start", "nullcorp-intake.service")


def activate(target, revision, previous, previous_revision):
    stop()
    try:
        before = rows()
        saved = backup()
        point(target)
        start()
        if not healthy(revision):
            raise RuntimeError("Receiver readiness failed")
        after = rows()
        # New submissions may arrive during the health check. All old rows must remain.
        if any(after.get(key) != value for key, value in before.items()):
            raise RuntimeError("Existing inbox rows changed during deployment")
        state = {"revision": revision, "current": str(target),
                 "previous": str(previous) if previous else None,
                 "previous_revision": previous_revision, "backup": saved}
        run("systemctl", "start", *TIMERS)
        atomic_write(BASE / "state.json", (json.dumps(state) + "\n").encode())
        return state
    except Exception:
        stop()
        if previous:
            point(previous)
            start()
            if not healthy(previous_revision):
                raise RuntimeError("Activation failed and previous code did not recover")
            run("systemctl", "start", *TIMERS)
        else:
            (BASE / "current").unlink(missing_ok=True)
        # Code rollback never restores an older database over accepted submissions.
        raise


def status(revision):
    state = json.loads((BASE / "state.json").read_text())
    if state["revision"] != revision or not healthy(revision):
        raise ValueError("Requested revision is not healthy and active")
    target = (BASE / "releases" / revision).resolve(strict=True)
    if (BASE / "current").resolve(strict=True) != target:
        raise ValueError("Active symlink does not match the revision")
    run("systemctl", "is-active", "--quiet", "nullcorp-intake.service", *TIMERS)
    pid = subprocess.check_output(["systemctl", "show", "nullcorp-intake.service",
                                   "--property=MainPID", "--value"], text=True).strip()
    if Path(os.readlink(f"/proc/{int(pid)}/cwd")).resolve() != target:
        raise ValueError("Receiver process is outside the requested release")
    return {"ok": True, "revision": revision, "inbox_preserved": True}


def main():
    os.umask(0o022)
    if os.geteuid() != 0 or len(sys.argv) != 2:
        raise SystemExit("A root-owned, fixed deployment command is required")
    match = re.fullmatch(r"(deploy|status|rollback) ([0-9a-f]{40})", sys.argv[1])
    if not match:
        raise SystemExit("Only deploy, status or rollback followed by a full commit ID is accepted")
    operation, revision = match.groups()
    config = json.loads(CONFIG.read_text())
    with (BASE / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if operation == "status":
            print(json.dumps(status(revision)))
            return
        state = json.loads((BASE / "state.json").read_text()) if (BASE / "state.json").exists() else {}
        old = (BASE / "current").resolve(strict=True) if (BASE / "current").exists() else None
        if operation == "rollback":
            if state.get("revision") != revision:
                raise ValueError("Rollback requires the active revision")
            if not state.get("previous"):
                stop()
                (BASE / "current").unlink(missing_ok=True)
                atomic_write(BASE / "state.json", b'{"revision":null,"current":null}\n')
                print(json.dumps({"ok": True, "rolled_back": True, "revision": None}))
                return
            target = Path(state["previous"])
            previous_revision = state["previous_revision"]
            activate(target, previous_revision, old, revision)
            print(json.dumps({"ok": True, "rolled_back": True, "revision": previous_revision}))
            return
        if shutil.disk_usage(BASE).free < 256 * 1024 * 1024:
            raise ValueError("Less than 256 MiB of free deployment space")
        staging = Path(tempfile.mkdtemp(prefix=".incoming-", dir=BASE))
        try:
            metadata = extract(sys.stdin.buffer, staging, revision, config["requirements_sha256"])
            target = BASE / "releases" / revision
            if target.exists():
                if any(sha((target / name).read_bytes()) != digest
                       for name, digest in metadata["files"].items()):
                    raise ValueError("Published revision has different source")
            else:
                staging.chmod(0o755)
                staging.rename(target)
            if state.get("revision") == revision:
                print(json.dumps(status(revision)))
                return
            activate(target, revision, old, state.get("revision"))
            print(json.dumps({"ok": True, "revision": revision, "inbox_preserved": True}))
        finally:
            if staging.exists():
                shutil.rmtree(staging)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Do not print row contents, configuration values or exception payloads.
        print(json.dumps({"ok": False, "error": type(error).__name__}), file=sys.stderr)
        raise SystemExit(1)
