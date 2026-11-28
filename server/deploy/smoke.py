#!/usr/bin/env python3
"""Exercise the production Gunicorn entry point with a disposable synthetic inbox."""
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]


def main():
    with tempfile.TemporaryDirectory(prefix="nullcorp-intake-smoke-") as temporary:
        directory = Path(temporary)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        database = directory / "private/requests.sqlite3"
        revision = "a" * 40
        env = {**os.environ, "NULLCORP_INTAKE_DB": str(database), "NULLCORP_RELEASE_SHA": revision,
               "NULLCORP_ALLOWED_ORIGINS": "https://nullcorp.dev"}
        def request(path, data=None, method=None, origin="https://nullcorp.dev"):
            req = urllib.request.Request(base + path, method=method, data=json.dumps(data).encode() if data is not None else None,
                                         headers={"Content-Type": "application/json", "Origin": origin})
            try:
                response = urllib.request.urlopen(req, timeout=3)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                body = response.read()
                return response.status, json.loads(body) if body else {}, response.headers
        with (directory / "gunicorn.log").open("w") as log:
            process = subprocess.Popen([sys.executable, "-m", "gunicorn", "--config", "server/gunicorn.conf.py",
                                        "--bind", f"127.0.0.1:{port}", "server.intake:application"],
                                       cwd=ROOT, env=env, stdout=log, stderr=log)
            try:
                for _ in range(60):
                    if process.poll() is not None:
                        raise RuntimeError("Gunicorn exited before readiness")
                    try:
                        code, body, _ = request("/api/health")
                        if code == 200 and body == {"ok": True, "revision": revision}:
                            break
                    except OSError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Gunicorn readiness timed out")
                for kind in ("project_brief", "quote"):
                    data = {"kind": kind, "requestId": str(uuid.uuid4()), "fields": {
                        "name": "Synthetic CI", "email": "test@example.com", "title": "Receiver smoke test",
                        "description": "Synthetic deployment test, never a real customer request."}}
                    code, body, headers = request("/api/intake", data)
                    assert code == 201 and body["reference"].startswith("NC-")
                    assert headers["Access-Control-Allow-Origin"] == "https://nullcorp.dev"
                    retry = request("/api/intake", data)
                    assert retry[0] == 200 and retry[1] == body
                assert request("/api/intake", data, origin="https://untrusted.example")[0] == 403
                assert request("/api/intake", method="OPTIONS")[0] == 204
                assert request("/server/intake.py")[0] == 404
                assert request("/api/requests")[0] == 404
                subprocess.run([sys.executable, "server/intake.py", "backup"], cwd=ROOT, env=env,
                               check=True, stdout=subprocess.DEVNULL)
                with sqlite3.connect(database) as db:
                    assert db.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 2
                    assert db.execute("SELECT COUNT(*) FROM requests WHERE notified_at IS NOT NULL").fetchone()[0] == 0
                assert database.stat().st_mode & 0o777 == 0o600
            finally:
                process.terminate()
                process.wait(timeout=15)
    print("Gunicorn smoke passed: both form types, durable receipt, retries, CORS, private routes and backup")


if __name__ == "__main__":
    main()
