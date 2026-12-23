#!/usr/bin/env python3
"""Install the static Ava Resource Portal behind the existing Ava owner gate.

Run --check as an unprivileged preflight. --install requires administrator sudo.
It verifies anonymous denial; the owner checks signed-in access afterward.
"""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
from datetime import datetime, timezone


SOURCE = Path(__file__).with_name("index.html")
SOURCE_SHA256 = "30bc753829277042f0795b7ff683e3352c05d28fe14e8e51ce1534f11a48b86a"
SITE = Path("/etc/nginx/sites-available/nullcorp-projects")
SITE_SHA256 = "0ef69b877fad891f0282928e9bab1296e3b2274ce32a36454cd85f3a0e0742a8"
BASE = Path("/srv/apps/nullcorp-ava-resource-portal")
HOST = "projects.nullcorp.dev"
PATH = "/ava-first-72/resource-portal/"
MARKER = "    include /etc/nginx/snippets/ava-first-72.conf;"
BLOCK = """    # Static Ava Resource Portal. The parent Ava Hub rule grants owner access.
    location = /ava-first-72/resource-portal {
        return 308 /ava-first-72/resource-portal/;
    }
    location ^~ /ava-first-72/resource-portal/ {
        auth_basic off;
        auth_request /_hub_access/auth;
        alias /srv/apps/nullcorp-ava-resource-portal/current/;
        index index.html;
        try_files $uri $uri/ =404;
        autoindex off;
        default_type text/html;
        add_header Cache-Control "private, no-store" always;
        add_header X-Robots-Tag "noindex, nofollow" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy "same-origin" always;
    }

"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def preflight():
    source = SOURCE.read_bytes()
    if digest(source) != SOURCE_SHA256:
        raise RuntimeError("Portal source differs from the reviewed Sites snapshot")
    config = SITE.read_bytes()
    if digest(config) != SITE_SHA256:
        raise RuntimeError("Projects Nginx configuration changed; reinspect before installing")
    text = config.decode("utf-8")
    if text.count(MARKER) != 1 or text.count("include /etc/nginx/snippets/nullcorp-hub-access-gateway.conf;") != 1:
        raise RuntimeError("Expected Ava route or Hub gateway is missing")
    if "resource-portal" in text:
        raise RuntimeError("A Resource Portal route already exists; reinspect before installing")
    return source, text


def origin_request(path):
    headers = {"Host": HOST, "User-Agent": "NullCorp portal install check"}
    connection = http.client.HTTPSConnection(
        "127.0.0.1", 443, timeout=8, context=ssl._create_unverified_context()
    )
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        return response.status, {name.lower(): value for name, value in response.getheaders()}, response.read(100_000)
    finally:
        connection.close()


def atomic_bytes(path, data, mode):
    fd, temporary = tempfile.mkstemp(prefix=".ava-portal-", dir=path.parent)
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


def nginx_reload():
    subprocess.run(["nginx", "-t"], check=True)
    subprocess.run(["systemctl", "reload", "nginx"], check=True)


def install():
    if os.geteuid() != 0:
        raise RuntimeError("--install requires administrator sudo access")
    source, config = preflight()
    if origin_request(PATH)[0] != 401:
        raise RuntimeError("The parent Ava rule did not deny anonymous access")

    release = BASE / "releases" / SOURCE_SHA256[:16]
    backup = BASE / "backups" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    release.mkdir(parents=True, mode=0o755, exist_ok=True)
    backup.mkdir(parents=True, mode=0o700, exist_ok=False)
    if (release / "index.html").exists() and digest((release / "index.html").read_bytes()) != SOURCE_SHA256:
        raise RuntimeError("Existing release file differs from the reviewed source")
    atomic_bytes(release / "index.html", source, 0o644)
    atomic_bytes(backup / "nullcorp-projects.before.conf", config.encode(), 0o600)

    current = BASE / "current"
    if current.exists() or current.is_symlink():
        raise RuntimeError("An Ava Resource Portal release already exists; reinspect before installing")
    staged_link = BASE / ".current-new"
    staged_link.symlink_to(release)
    os.replace(staged_link, current)
    updated = config.replace(MARKER, BLOCK + MARKER, 1)
    applied = False
    try:
        atomic_bytes(SITE, updated.encode(), 0o644)
        applied = True
        nginx_reload()
        for path in (PATH, PATH + "index.html"):
            anonymous, headers, body = origin_request(path)
            if anonymous != 401 or b"Find the help you need" in body:
                raise RuntimeError("Anonymous Portal request was not denied")
            if "no-store" not in headers.get("cache-control", ""):
                raise RuntimeError("Anonymous Portal response lacks no-store")
        if digest((current / "index.html").read_bytes()) != SOURCE_SHA256:
            raise RuntimeError("Installed Portal source differs from the reviewed page")
    except Exception:
        if applied and SITE.read_text() == updated:
            atomic_bytes(SITE, config.encode(), 0o644)
            nginx_reload()
        current.unlink(missing_ok=True)
        raise
    print(json.dumps({"status": "installed-and-anonymous-protected", "url": f"https://{HOST}{PATH}",
                      "source_sha256": SOURCE_SHA256, "backup": str(backup)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--check", action="store_true")
    operation.add_argument("--install", action="store_true")
    args = parser.parse_args()
    if args.check:
        preflight()
        print(json.dumps({"status": "ready", "source_sha256": SOURCE_SHA256,
                          "site_sha256": SITE_SHA256, "url": f"https://{HOST}{PATH}"}))
    else:
        install()


if __name__ == "__main__":
    main()
