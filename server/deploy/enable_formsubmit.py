#!/usr/bin/env python3
"""Switch only the intake notification worker to the verified FormSubmit recipient."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

BASE = Path("/srv/apps/nullcorp-intake")
SETTINGS = Path("/etc/nullcorp-intake")
DATABASE = Path("/var/lib/nullcorp-intake/requests.sqlite3")
DROPINS = Path("/etc/systemd/system/nullcorp-intake-notify.service.d")
RECIPIENT = "hello@nullcorp.dev"


def validate_bundle(bundle):
    target = json.loads((bundle / "target.json").read_text())
    if set(target.get("files", {})) != {"enable_formsubmit.py", "nullcorp-intake-notify-formsubmit.conf"}:
        raise ValueError("The setup manifest must contain only the reviewed worker setup files.")
    for name, expected in target["files"].items():
        path = bundle / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("A reviewed setup file changed.")
    proof = target.get("verification", {})
    if (proof.get("recipient") != RECIPIENT or proof.get("activation_verified") is not True
            or not re.fullmatch(r"NC-[A-F0-9]{16}", proof.get("reference", ""))
            or not re.fullmatch(r"[a-f0-9]{8,40}", proof.get("gmail_message_id", ""))):
        raise ValueError("Verify an activated recipient and matching mailbox message before switching the worker.")
    if not re.fullmatch(r"[a-f0-9]{64}", target.get("intake_sha256", "")):
        raise ValueError("The reviewed receiver source hash is missing.")
    return target


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError("Service command failed: " + " ".join(args[:3]))
    return result.stdout.strip()


def install(path, data, mode):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".formsubmit-", dir=path.parent)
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


def inbox_state():
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Inbox integrity check failed.")
        rows = db.execute("SELECT request_id,reference,kind,created_at,payload FROM requests ORDER BY request_id").fetchall()
        hashes = {row[0]: hashlib.sha256(json.dumps(row, ensure_ascii=False).encode()).hexdigest() for row in rows}
        pending = db.execute("SELECT COUNT(*) FROM requests WHERE notified_at IS NULL").fetchone()[0]
    return hashes, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply the reviewed worker switch as the VPS administrator")
    args = parser.parse_args()
    bundle = Path(__file__).resolve().parent
    target = validate_bundle(bundle)
    if hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest() != target["machine_id_sha256"]:
        raise ValueError("This is not the inspected VPS.")
    try:
        current = (BASE / "current").resolve(strict=True)
        deployed = hashlib.sha256((current / "server/intake.py").read_bytes()).hexdigest() == target["intake_sha256"]
    except PermissionError:
        if args.apply:
            raise ValueError("Run the reviewed setup with sudo on the VPS. No changes made.") from None
        print(json.dumps({"bundle_verified": True, "recipient": RECIPIENT,
                          "mailbox_test_verified": True, "source_check_requires_admin": True,
                          "changes_made": False}))
        return
    if not args.apply:
        print(json.dumps({"bundle_verified": True, "recipient": RECIPIENT,
                          "mailbox_test_verified": True, "reviewed_receiver_deployed": deployed,
                          "changes_made": False}))
        return
    if os.geteuid() != 0:
        raise ValueError("Run the reviewed setup with sudo on the VPS. No changes made.")
    if not deployed:
        raise ValueError("Deploy the reviewed FormSubmit receiver before switching the worker.")
    os.umask(0o077)
    with (BASE / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Check under the deployment lock as well as during the initial review.
        if (BASE / "current").resolve(strict=True) != current:
            raise ValueError("The receiver changed during setup. Recheck before activation.")
        run("systemctl", "is-active", "--quiet", "nullcorp-intake.service")
        present = {p.name for p in DROPINS.glob("*.conf")} if DROPINS.exists() else set()
        if present - {"slack.conf", "formsubmit.conf"}:
            raise ValueError("Unreviewed notification drop-ins exist. Preserve them for review.")
        old_slack = DROPINS / "slack.conf"
        if old_slack.exists() and hashlib.sha256(old_slack.read_bytes()).hexdigest() != target.get("previous_slack_dropin_sha256"):
            raise ValueError("The existing Slack worker configuration changed since inspection.")
        before, pending_before = inbox_state()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = BASE / "setup-backups" / ("formsubmit-" + stamp)
        backup.mkdir(mode=0o700, parents=True)
        new_dropin = DROPINS / "formsubmit.conf"
        if new_dropin.exists() and hashlib.sha256(new_dropin.read_bytes()).hexdigest() != target["files"]["nullcorp-intake-notify-formsubmit.conf"]:
            raise ValueError("An existing FormSubmit worker configuration needs review.")
        settings = SETTINGS / "notifications.env"
        paths = [old_slack, new_dropin, settings]
        previous = {path: (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None for path in paths}
        for index, path in enumerate(paths):
            if previous[path] is not None:
                install(backup / f"{index}-{path.name}", previous[path][0], 0o600)
        with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as source, closing(sqlite3.connect(backup / "requests.sqlite3")) as destination:
            source.backup(destination)
        timer_was_active = subprocess.run(["systemctl", "is-active", "--quiet", "nullcorp-intake-notify.timer"], capture_output=True).returncode == 0
        try:
            run("systemctl", "stop", "nullcorp-intake-notify.timer", "nullcorp-intake-notify.service")
            install(settings, f"NULLCORP_NOTIFY_BACKEND=formsubmit\nNULLCORP_FORMSUBMIT_TO={RECIPIENT}\n".encode(), 0o600)
            install(new_dropin, (bundle / "nullcorp-intake-notify-formsubmit.conf").read_bytes(), 0o644)
            old_slack.unlink(missing_ok=True)
            run("systemctl", "daemon-reload")
            run("systemctl", "start", "nullcorp-intake-notify.service")
            run("systemctl", "enable", "--now", "nullcorp-intake-notify.timer")
            after, pending_after = inbox_state()
            if not all(after.get(key) == digest for key, digest in before.items()):
                raise ValueError("An existing inbox request changed unexpectedly.")
            files = run("systemctl", "show", "nullcorp-intake-notify.service", "--property=EnvironmentFiles", "--value")
            if "slack-bot.env" in files or "mail.env" in files:
                raise ValueError("The FormSubmit worker must not load SMTP or Slack credentials.")
            report = {"ok": True, "recipient": RECIPIENT, "backend": "formsubmit",
                      "receiver_revision": current.name, "requests_before": len(before),
                      "requests_after": len(after), "pending_before": pending_before,
                      "pending_after": pending_after, "inbox_preserved": True,
                      "timer_active": True, "mailbox_test_verified": True,
                      "backup": str(backup)}
            install(BASE / "formsubmit-notifications.json", (json.dumps(report, indent=2) + "\n").encode(), 0o644)
            print(json.dumps(report, indent=2))
        except Exception:
            run("systemctl", "stop", "nullcorp-intake-notify.timer", "nullcorp-intake-notify.service")
            for path, contents in previous.items():
                if contents is None:
                    path.unlink(missing_ok=True)
                else:
                    install(path, contents[0], contents[1])
            run("systemctl", "daemon-reload")
            if timer_was_active:
                run("systemctl", "start", "nullcorp-intake-notify.timer")
            raise


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FormSubmit worker setup failed: " + str(error) if isinstance(error, ValueError)
              else "FormSubmit worker setup failed: " + type(error).__name__)
        raise SystemExit(1)
