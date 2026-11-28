#!/usr/bin/env python3
"""One-time administrator setup for the isolated NullCorp intake deployment.

Run the reviewed bundle on the VPS with sudo. No website, DNS, SSH daemon or
other application's configuration is replaced. SMTP settings are never guessed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import tempfile
import time

SOURCE = Path(__file__).resolve().parents[1]
BASE = Path("/srv/apps/nullcorp-intake")
SETTINGS = Path("/etc/nullcorp-intake")
SITE = Path("/etc/nginx/sites-available/vps.nullcorp.dev")
INCLUDE = "include /etc/nginx/snippets/nullcorp-intake.conf;"
DEPLOY_USER = "nullcorp-intake-deploy"
UNITS = ("nullcorp-intake.service", "nullcorp-intake-notify.service", "nullcorp-intake-notify.timer",
         "nullcorp-intake-backup.service", "nullcorp-intake-backup.timer")


def attach_proxy(text):
    if INCLUDE in text:
        return text
    candidates = []
    for match in re.finditer(r"\bserver\s*\{", text):
        depth, end = 1, match.end()
        while end < len(text) and depth:
            depth += (text[end] == "{") - (text[end] == "}")
            end += 1
        block = text[match.start():end]
        if re.search(r"server_name\s+vps\.nullcorp\.dev\s*;", block) and re.search(r"listen\s+443\s+ssl", block):
            candidates.append(end - 1)
    if len(candidates) != 1 or re.search(r"location\s+[^\n{]*/api/intake", text):
        raise ValueError("Expected one existing vps.nullcorp.dev TLS server without intake routes")
    end = candidates[0]
    return text[:end] + "    " + INCLUDE + "\n" + text[end:]


def run(*args):
    subprocess.run(args, check=True)


def install(path, data, mode=0o644):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".intake-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data if isinstance(data, bytes) else data.encode())
        os.chmod(temporary, mode)
        os.chown(temporary, 0, 0)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def ensure_user(name, home, shell):
    try:
        account = pwd.getpwnam(name)
        if account.pw_dir != home or account.pw_shell != shell:
            raise ValueError("Existing service account does not match the intended account")
    except KeyError:
        run("useradd", "--system", "--home-dir", home, "--no-create-home", "--shell", shell, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-key", required=True, type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit("Run this reviewed bootstrap with sudo on the VPS. No changes made.")
    bundle = SOURCE.parent
    manifest = json.loads((bundle / "bootstrap-target.json").read_text())
    required = {"server/deploy/bootstrap.py", "server/deploy/release.py", "server/requirements.lock",
                "server/ops/nullcorp-intake.conf"} | {"server/ops/" + name for name in UNITS}
    if not required.issubset(manifest["files"]) or not any(name.startswith("wheels/") for name in manifest["files"]):
        raise ValueError("Setup bundle manifest is incomplete")
    if hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest() != manifest["machine_id_sha256"]:
        raise ValueError("This is not the inspected VPS")
    for name, digest in manifest["files"].items():
        path = bundle / name
        if path.is_symlink() or not path.resolve().is_relative_to(bundle.resolve()):
            raise ValueError("Unsafe setup bundle path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Setup bundle file changed: " + name)
    os.umask(0o077)
    public = args.public_key.read_text().strip()
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+={0,3}(?: [^\r\n]+)?", public):
        raise ValueError("One Ed25519 public deployment key is required")
    run("ssh-keygen", "-l", "-f", str(args.public_key))
    if not SITE.is_file():
        raise ValueError("The existing vps.nullcorp.dev Nginx site is missing")
    original_site = SITE.read_bytes()
    proposed_site = attach_proxy(original_site.decode())
    run("nginx", "-t")
    for command in ("systemctl", "visudo", "useradd", "python3"):
        if not shutil.which(command):
            raise ValueError("Required system command is missing: " + command)
    if not (BASE / "state.json").exists():
        with socket.socket() as probe:
            probe.settimeout(1)
            if probe.connect_ex(("127.0.0.1", 8787)) == 0:
                raise ValueError("Port 8787 is already in use")

    BASE.mkdir(mode=0o755, parents=True, exist_ok=True)
    BASE.chmod(0o755)
    (BASE / "releases").mkdir(mode=0o755, exist_ok=True)
    (BASE / "releases").chmod(0o755)
    SETTINGS.mkdir(mode=0o700, exist_ok=True)
    backup = BASE / "setup-backups" / str(time.time_ns())
    backup.mkdir(mode=0o700, parents=True)
    ensure_user("nullcorp-intake", "/var/lib/nullcorp-intake", "/usr/sbin/nologin")
    ensure_user(DEPLOY_USER, "/var/lib/nullcorp-intake-deploy", "/bin/sh")

    venv = BASE / "venv"
    if not (venv / "bin/python").is_file():
        run("python3", "-m", "venv", str(venv))
    run(str(venv / "bin/python"), "-m", "pip", "install", "--disable-pip-version-check",
        "--no-index", "--find-links", str(SOURCE.parent / "wheels"),
        "--require-hashes", "--only-binary=:all:", "--no-deps", "-r", str(SOURCE / "requirements.lock"))
    # The receiver account can read the venv but cannot modify it.
    for directory, directories, files in os.walk(venv):
        Path(directory).chmod(0o755)
        for name in files:
            path = Path(directory) / name
            if not path.is_symlink():
                path.chmod(0o755 if os.access(path, os.X_OK) else 0o644)

    destinations = {
        Path("/usr/local/libexec/nullcorp-intake-release"): ((SOURCE / "deploy/release.py").read_bytes(), 0o755),
        SETTINGS / "deployment.json": (json.dumps({"requirements_sha256": hashlib.sha256((SOURCE / "requirements.lock").read_bytes()).hexdigest()}) + "\n", 0o600),
        Path("/etc/nginx/snippets/nullcorp-intake.conf"): ((SOURCE / "ops/nullcorp-intake.conf").read_bytes(), 0o644),
        Path("/etc/nginx/conf.d/nullcorp-intake-limits.conf"): ("limit_req_zone $binary_remote_addr zone=nullcorp_intake:1m rate=10r/m;\n", 0o644),
        SITE: (proposed_site, 0o644),
    }
    for name in UNITS:
        destinations[Path("/etc/systemd/system") / name] = ((SOURCE / "ops" / name).read_bytes(), 0o644)
    if not (SETTINGS / "receiver.env").exists():
        destinations[SETTINGS / "receiver.env"] = (
            "NULLCORP_INTAKE_DB=/var/lib/nullcorp-intake/requests.sqlite3\n"
            "NULLCORP_ALLOWED_ORIGINS=https://nullcorp.dev\n"
            "NULLCORP_TRUST_LOCAL_PROXY=1\n", 0o600)
    home = Path("/var/lib/nullcorp-intake-deploy")
    for directory in (home, home / ".ssh"):
        directory.mkdir(mode=0o755, exist_ok=True)
        directory.chmod(0o755)
        os.chown(directory, 0, 0)
    forced = 'restrict,command="/usr/bin/sudo -n /usr/local/libexec/nullcorp-intake-release \\"$SSH_ORIGINAL_COMMAND\\"" '
    destinations[home / ".ssh/authorized_keys"] = (forced + public + "\n", 0o644)
    sudoers = Path("/etc/sudoers.d/nullcorp-intake-deploy")
    policy = f"{DEPLOY_USER} ALL=(root) NOPASSWD: /usr/local/libexec/nullcorp-intake-release\n"
    policy_check = backup / "sudoers.checked"
    install(policy_check, policy, 0o440)
    run("visudo", "-cf", str(policy_check))
    destinations[sudoers] = (policy, 0o440)
    previous = {}
    try:
        for index, (path, (data, mode)) in enumerate(destinations.items()):
            previous[path] = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
            if previous[path] is not None:
                install(backup / f"{index}-{path.name}", previous[path][0], 0o600)
            install(path, data, mode)
        run("nginx", "-t")
        run("visudo", "-c")
        run("systemctl", "daemon-reload")
        run("systemctl", "enable", "nullcorp-intake.service", "nullcorp-intake-notify.timer", "nullcorp-intake-backup.timer")
        run("systemctl", "reload", "nginx")
    except Exception:
        for path, item in reversed(list(previous.items())):
            if item is None:
                path.unlink(missing_ok=True)
            else:
                install(path, item[0], item[1])
        run("systemctl", "daemon-reload")
        run("nginx", "-t")
        raise
    print(json.dumps({"ok": True, "deployment_user": DEPLOY_USER,
                      "endpoint": "https://vps.nullcorp.dev/api/intake",
                      "setup_backup": str(backup), "next": "Enable and dispatch the intake GitHub workflow"}))


if __name__ == "__main__":
    main()
