#!/usr/bin/env python3
"""Apply the approved non-main-Ava hostname moves, with scoped rollback."""
from pathlib import Path
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import stat

HERE = Path(__file__).resolve().parent
HOST = "projects.nullcorp.dev"
ORIGIN = "https://" + HOST
SERVICES = {"ava-first-72.service", "voice-agent.service", "item-value-doc-app.service"}
CONFIGS = {"/etc/nginx/sites-available/ai-receptionist", "/etc/nginx/sites-available/nullcorp-projects"}


def run(args, timeout=120):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {(result.stderr or result.stdout)[-1800:]}")
    return result.stdout


def atomic_write(path, content, mode=0o644):
    parent_existed = path.parent.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not parent_existed:
        path.parent.chmod(0o755)
    fd, temporary = tempfile.mkstemp(prefix=".project-hosts-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def request(url, *, origin=False, method="GET", headers=None, body=None, follow=True):
    command = ["curl", "--silent", "--show-error", "--max-time", "10", "--user-agent", "Mozilla/5.0", "--write-out", "\n%{http_code}"]
    if follow:
        command += ["--location", "--max-redirs", "4"]
    if origin:
        command += ["--resolve", f"{HOST}:443:127.0.0.1"]
    if method != "GET":
        command += ["--request", method]
    for key, value in (headers or {}).items():
        command += ["--header", key + ": " + value]
    if body is not None:
        command += ["--data", body]
    output = run(command + [url], timeout=20)
    content, status = output.rsplit("\n", 1)
    return int(status), content


def wait_check(url, statuses=(200,), contains=None, *, origin=False, headers=None):
    last = "not checked"
    for attempt in range(10):
        try:
            status, body = request(url, origin=origin, headers=headers)
            if status in statuses and (contains is None or contains in body):
                return status, body
            last = f"HTTP {status}, expected {statuses} and the selected page marker"
        except RuntimeError as error:
            last = str(error)
        if attempt < 9:
            time.sleep(2)
    raise RuntimeError(f"Readiness check failed for {url}: {last}")


def reload_nginx():
    run(["nginx", "-t"])
    run(["systemctl", "reload", "nginx"])


def setting_files(plan):
    assert set(plan["service_settings"]) == SERVICES
    result = {}
    for unit, values in plan["service_settings"].items():
        name = unit.removesuffix(".service")
        environment = Path("/etc/nullcorp-projects") / (name + ".env")
        assert all(key in {"AVA_PUBLIC_ORIGIN", "DEMO_ORIGIN", "BASE_PATH", "PUBLIC_BASE_URL"} for key in values)
        assert all(value == ORIGIN or value.startswith(ORIGIN + "/") or value == "/voice-agent" for value in values.values())
        result[environment] = "".join(key + "=" + value + "\n" for key, value in values.items())
        result[Path("/etc/systemd/system") / (unit + ".d") / "99-projects-host.conf"] = "[Service]\nEnvironmentFile=" + str(environment) + "\n"
    return result


def verify_destinations():
    checks = [
        ("/black-pearl-massage/", (200,), "Black Pearl Massage"),
        ("/item-value/", (200,), "Lens to Listings"),
        ("/item-value/healthz", (200,), None),
        ("/leads-dashboard/", (200,), "Client Leads Dashboard"),
        ("/leads-dashboard/api/status", (200,), None),
        ("/ava-first-72/", (401,), None),
        ("/ava-first-72/api/health", (401,), None),
        ("/voice-agent/healthz", (200,), None),
        ("/voice-agent/login", (200,), "/voice-agent/access/login"),
        ("/voice-agent/api/state", (401,), None),
        ("/phoenix-heat-treating/", (200,), "Phoenix | Operations workspace"),
    ]
    for direct in [True, False]:
        for path, statuses, marker in checks:
            wait_check(ORIGIN + path, statuses, marker, origin=direct)
    _, health = wait_check("http://127.0.0.1:3072/api/health", headers={"Host": HOST, "Origin": ORIGIN})
    assert json.loads(health)["project"] == "ava-first-72"
    status, _ = request(ORIGIN + "/voice-agent/access/login", origin=True, method="POST", headers={"Origin": "https://untrusted.invalid", "Content-Type": "application/json"}, body="{}")
    assert status == 403, "Voice Agent origin protection changed"
    # An anonymous logout only clears this check's response cookie; no account
    # or stored session is changed. It proves the new browser origin is accepted.
    status, _ = request(ORIGIN + "/voice-agent/access/logout", origin=True, method="POST", headers={"Origin": ORIGIN, "Content-Type": "application/json"}, body="{}")
    assert status == 200, "Voice Agent did not accept its new configured origin"
    return {"origin_and_public_checks": len(checks) * 2, "ava_basic_gate": "retained", "voice_owner_gate": "retained", "voice_wrong_origin_rejected": True}


def verify_redirects(plan):
    result = []
    for route in plan["routes"]:
        old = "https://receptionist.nullcorp.dev" + route["old_path"]
        target = ORIGIN + route["new_path"] + "/"
        for suffix, expected in [("", target), ("/", target), ("/nested-check?from=legacy&v=2", target + "nested-check?from=legacy&v=2")]:
            for attempt in range(8):
                headers = run(["curl", "--silent", "--show-error", "--max-time", "10", "--head", "--resolve", "receptionist.nullcorp.dev:443:127.0.0.1", old + suffix])
                status = int(headers.splitlines()[0].split()[1])
                location = next((line.partition(":")[2].strip() for line in headers.splitlines() if line.lower().startswith("location:")), "")
                if status == route["status"] and location == expected:
                    result.append({"old_path": route["old_path"] + suffix, "status": status, "location": location})
                    break
                if attempt == 7:
                    raise RuntimeError("Legacy redirect mismatch for " + old + suffix)
                time.sleep(2)
    return result


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run this reviewed migration with sudo on srv1819908.")
    plan = json.loads((HERE / "plan.json").read_text())
    assert Path("/etc/machine-id").read_text().strip() == plan["machine_id"], "Wrong host"
    assert {item["path"] for item in plan["configs"]} == CONFIGS
    files = setting_files(plan)
    with Path("/run/lock/nullcorp-project-hosts.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if all(Path(item["path"]).read_text() == item["after"] for item in plan["configs"]):
            assert all(path.exists() and path.read_text() == body for path, body in files.items())
            verify_destinations()
            verify_redirects(plan)
            print(json.dumps({"status": "already-applied", "routes": plan["routes"]}, indent=2))
            return
        for item in plan["configs"]:
            assert Path(item["path"]).read_text() == item["before"], "Nginx changed; reinspect before applying"
        previous = {}
        for path, body in files.items():
            previous[path] = path.read_text() if path.exists() else None
            assert previous[path] is None or previous[path] == body, "Existing host override differs; reinspect it"
        credentials_before = {path: hashlib.sha256(Path(path).read_bytes()).digest() for path in plan["unchanged_credential_files"]}
        _, ava_before = request("http://127.0.0.1:3072/api/health")
        ava_release = json.loads(ava_before)["release"]
        _, item_before = request("http://127.0.0.1:8092/healthz")
        item_release = json.loads(item_before).get("revision")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = HERE / ("applied-" + stamp)
        backup.mkdir(mode=0o700)
        for item in plan["configs"]:
            (backup / (Path(item["path"]).name + ".before.conf")).write_text(item["before"])
        profile_path = Path("/etc/nullcorp-release/websitesdemo.json")
        profile_before = profile_path.read_text() if profile_path.exists() else None
        profile_after = None
        if profile_before is not None:
            profile = json.loads(profile_before)
            assert profile["id"] == "websitesdemo" and profile["base"] == "/srv/apps/websitesdemo-ci"
            for patch in profile.get("config_patches", []):
                if patch["path"] == "/etc/nginx/sites-available/ai-receptionist" and patch["new"] == "proxy_pass http://127.0.0.1:8140/;":
                    patch["path"] = "/etc/nginx/sites-available/nullcorp-projects"
            profile.setdefault("snapshot_files", [])
            if "/etc/nginx/sites-available/nullcorp-projects" not in profile["snapshot_files"]:
                profile["snapshot_files"].append("/etc/nginx/sites-available/nullcorp-projects")
            for check in profile.get("public_health", []):
                check["url"] = check["url"].replace("https://receptionist.nullcorp.dev/demos/", ORIGIN + "/").replace("https://receptionist.nullcorp.dev/leads-dashboard/", ORIGIN + "/leads-dashboard/")
            profile_after = json.dumps(profile, indent=2) + "\n"
            (backup / "websitesdemo-profile.before.json").write_text(profile_before)
        phase = "prepare"
        restarted = False
        try:
            phase = "new projects routes"
            print("Preparing the new Projects routes...", flush=True)
            for item in plan["configs"]:
                if item["path"].endswith("/nullcorp-projects"):
                    atomic_write(Path(item["path"]), item["after"])
            reload_nginx()
            phase = "public origin overrides"
            for path, body in files.items():
                atomic_write(path, body)
            run(["systemctl", "daemon-reload"])
            print("Applying public origin settings to First 72, Item Value and the standalone voice preview...", flush=True)
            restarted = True
            run(["systemctl", "restart", *sorted(SERVICES)])
            phase = "destination verification"
            print("Checking destination pages, APIs and private access gates...", flush=True)
            checks = verify_destinations()
            _, ava_after = request("http://127.0.0.1:3072/api/health")
            assert json.loads(ava_after)["release"] == ava_release, "Unexpected Ava release change"
            _, item_after = request("http://127.0.0.1:8092/healthz")
            assert json.loads(item_after).get("revision") == item_release, "Unexpected Item Value release change"
            for unit, values in plan["service_settings"].items():
                pid = run(["systemctl", "show", "--value", "-p", "MainPID", unit]).strip()
                raw = Path("/proc") / pid / "environ"
                active = dict(entry.split(b"=", 1) for entry in raw.read_bytes().split(b"\0") if b"=" in entry)
                assert all(active.get(key.encode()) == value.encode() for key, value in values.items()), "Expected service origin settings were not loaded"
            if profile_after is not None:
                assert profile_path.read_text() == profile_before, "Deployment profile changed during migration"
                atomic_write(profile_path, profile_after, stat.S_IMODE(profile_path.stat().st_mode))
            phase = "old link redirects"
            for item in plan["configs"]:
                if item["path"].endswith("/ai-receptionist"):
                    assert Path(item["path"]).read_text() == item["before"], "Receptionist config changed during preparation"
                    atomic_write(Path(item["path"]), item["after"])
            reload_nginx()
            redirects = verify_redirects(plan)
            wait_check("https://receptionist.nullcorp.dev/")
            unchanged = all(hashlib.sha256(Path(path).read_bytes()).digest() == digest for path, digest in credentials_before.items())
            assert unchanged, "An original environment file changed concurrently; inspect it"
            result = {"status": "applied", "routes": plan["routes"], "backup": str(backup), "checks": checks, "redirect_variants": len(redirects), "main_ava": "unchanged and reachable", "original_environment_files_unchanged": unchanged, "legacy_billing_callback": "kept at its registered URL", "new_public_origin": ORIGIN, "restarted_services": sorted(SERVICES), "existing_deployment_profile_updated": profile_after is not None}
            atomic_write(HERE / "result.json", json.dumps(result, indent=2) + "\n")
            print(json.dumps(result, indent=2))
        except BaseException as error:
            if profile_after is not None and profile_path.read_text() == profile_after:
                atomic_write(profile_path, profile_before, stat.S_IMODE(profile_path.stat().st_mode))
            for item in plan["configs"]:
                current = Path(item["path"]).read_text()
                if current == item["after"]:
                    atomic_write(Path(item["path"]), item["before"])
            for path, body in files.items():
                if path.exists() and path.read_text() == body:
                    if previous[path] is None:
                        path.unlink()
                    else:
                        atomic_write(path, previous[path])
            run(["systemctl", "daemon-reload"])
            if restarted:
                run(["systemctl", "restart", *sorted(SERVICES)])
            reload_nginx()
            report = {"status": "rolled-back", "phase": phase, "error": str(error)[-1800:], "backup": str(backup)}
            atomic_write(HERE / "result.json", json.dumps(report, indent=2) + "\n")
            print(json.dumps(report, indent=2))
            raise


if __name__ == "__main__":
    main()
