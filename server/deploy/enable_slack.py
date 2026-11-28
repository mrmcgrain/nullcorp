#!/usr/bin/env python3
"""Enable intake alerts using the existing Hub bot, with no credential transfer.

Run the pinned staged copy as an administrator after the Slack-capable receiver
is deployed. This changes the intake notification worker only.
"""
from contextlib import closing
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import urllib.request
import uuid

BASE = Path("/srv/apps/nullcorp-intake")
SETTINGS = Path("/etc/nullcorp-intake")
BOT_FILE = Path("/etc/nullcorp-todo/slack-bot.env")
DATABASE = Path("/var/lib/nullcorp-intake/requests.sqlite3")
CHANNEL = "C0CMHJW1M51"
TEAM = "T0CHFVACZR9"
BOT = "B0CKZTB7W9X"
BOT_USER = "U0CKRPUQS2F"


def read_bot(path):
    info = path.lstat()
    if path.is_symlink() or info.st_uid != 0 or info.st_mode & 0o077:
        raise ValueError("Existing Hub bot settings must be root-owned and private")
    lines = [line.strip() for line in path.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if len(lines) != 1 or not lines[0].startswith("HUB_SLACK_BOT_TOKEN="):
        raise ValueError("Expected the dedicated Hub bot credential file only")
    token = lines[0].split("=", 1)[1].strip().strip("\"'")
    if not re.fullmatch(r"xoxb-[A-Za-z0-9-]{20,1000}", token):
        raise ValueError("Existing bot credential format is invalid")
    return token


def slack_api(method, token, body):
    request = urllib.request.Request("https://slack.com/api/" + method,
        data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + token,
        "Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read(100000))
        scopes = {x.strip() for x in response.headers.get("X-OAuth-Scopes", "").split(",") if x.strip()}
    if not isinstance(result, dict) or not result.get("ok"):
        code = str(result.get("error", "slack_api_error")) if isinstance(result, dict) else "slack_api_error"
        code = code if re.fullmatch(r"[a-z0-9_]{1,80}", code) else "slack_api_error"
        raise RuntimeError("Slack did not accept the request: " + code)
    return result, scopes


def validate_identity(result, scopes):
    if (result.get("team_id"), result.get("user_id"), result.get("bot_id")) != (TEAM, BOT_USER, BOT):
        raise ValueError("Existing credential is not the approved Hub Alerts bot")
    if "chat:write" not in scopes or scopes - {"chat:write", "incoming-webhook"}:
        raise ValueError("Existing bot permissions do not match the approved posting-only scopes")


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise RuntimeError("Service command failed: " + " ".join(args[:3]))
    return result.stdout.strip()


def install(path, data, mode):
    path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".slack-", dir=path.parent)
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


def counts():
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Inbox integrity check failed")
        total, pending = db.execute("SELECT COUNT(*), COUNT(CASE WHEN notified_at IS NULL THEN 1 END) FROM requests").fetchone()
        slack = db.execute("SELECT COUNT(*) FROM notification_deliveries WHERE backend='slack' AND delivered_at IS NOT NULL").fetchone()[0]
    return {"requests": total, "pending": pending, "delivered_to_slack": slack}


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run this reviewed setup with sudo on the VPS. No changes made.")
    bundle = Path(__file__).resolve().parent
    target = json.loads((bundle / "target.json").read_text())
    if hashlib.sha256(Path("/etc/machine-id").read_bytes()).hexdigest() != target["machine_id_sha256"]:
        raise ValueError("This is not the inspected VPS")
    if set(target["files"]) != {"enable_slack.py", "nullcorp-intake-notify-slack.conf"}:
        raise ValueError("Setup manifest is incomplete")
    for name, digest in target["files"].items():
        path = bundle / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Reviewed setup file changed")
    os.umask(0o077)
    with (BASE / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = (BASE / "current").resolve(strict=True)
        if hashlib.sha256((current / "server/intake.py").read_bytes()).hexdigest() != target["intake_sha256"]:
            raise ValueError("Deploy the reviewed Slack-capable receiver before running this setup")
        run("systemctl", "is-active", "--quiet", "nullcorp-intake.service")
        token = read_bot(BOT_FILE)
        identity, scopes = slack_api("auth.test", token, {})
        validate_identity(identity, scopes)
        before = counts()
        # A successful synthetic probe confirms this bot can post to this chosen
        # channel before any pending visitor request is sent there.
        probe, _ = slack_api("chat.postMessage", token, {
            "channel": CHANNEL, "text": "Website intake notifications: setup test. New quote requests and project briefs will be delivered here by the existing Hub Alerts bot. This is a synthetic configuration test.",
            "mrkdwn": False, "parse": "none", "unfurl_links": False, "unfurl_media": False,
            "client_msg_id": str(uuid.uuid5(uuid.NAMESPACE_URL, "nullcorp-intake-slack-setup:" + target["machine_id_sha256"] + ":" + CHANNEL))})
        if probe.get("channel") != CHANNEL or not re.fullmatch(r"[0-9]+\.[0-9]+", str(probe.get("ts", ""))):
            raise ValueError("The selected channel test did not return a receipt")
        timer_was_active = subprocess.run(["systemctl", "is-active", "--quiet", "nullcorp-intake-notify.timer"]).returncode == 0
        run("systemctl", "stop", "nullcorp-intake-notify.timer", "nullcorp-intake-notify.service")
        destinations = {
            Path("/etc/systemd/system/nullcorp-intake-notify.service.d/slack.conf"): ((bundle / "nullcorp-intake-notify-slack.conf").read_bytes(), 0o644),
            SETTINGS / "notifications.env": (f"NULLCORP_NOTIFY_BACKEND=slack\nNULLCORP_SLACK_CHANNEL={CHANNEL}\n".encode(), 0o600),
        }
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = BASE / "setup-backups" / ("slack-" + stamp)
        backup.mkdir(mode=0o700, parents=True)
        previous = {}
        try:
            for index, (path, (data, mode)) in enumerate(destinations.items()):
                previous[path] = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
                if previous[path] is not None:
                    install(backup / f"{index}-{path.name}", previous[path][0], 0o600)
                install(path, data, mode)
            run("systemctl", "daemon-reload")
            run("systemctl", "start", "nullcorp-intake-notify.service")
            run("systemctl", "enable", "--now", "nullcorp-intake-notify.timer")
            after = counts()
            if before["requests"] > after["requests"]:
                raise ValueError("Inbox request count unexpectedly decreased")
            web_files = run("systemctl", "show", "nullcorp-intake.service", "--property=EnvironmentFiles", "--value")
            if str(BOT_FILE) in web_files:
                raise ValueError("The public receiver must not receive the Slack credential")
            report = {"ok": True, "channel_id": CHANNEL, "bot_id": BOT,
                      "receiver_revision": current.name, "setup_test_ts": probe["ts"],
                      "before": before, "after": after, "timer_active": True,
                      "credential_in_worker_only": True, "backup": str(backup)}
            install(BASE / "slack-notifications.json", (json.dumps(report, indent=2) + "\n").encode(), 0o644)
            print(json.dumps(report, indent=2))
        except Exception:
            run("systemctl", "stop", "nullcorp-intake-notify.timer", "nullcorp-intake-notify.service")
            for path, previous_file in reversed(list(previous.items())):
                if previous_file is None:
                    path.unlink(missing_ok=True)
                else:
                    install(path, previous_file[0], previous_file[1])
            run("systemctl", "daemon-reload")
            if timer_was_active:
                run("systemctl", "start", "nullcorp-intake-notify.timer")
            raise


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Never print credential values, Slack response bodies or lead payloads.
        print("Slack notification setup failed: " + type(error).__name__ + ": " + str(error)
              if isinstance(error, (ValueError, RuntimeError)) else
              "Slack notification setup failed: " + type(error).__name__)
        raise SystemExit(1)
