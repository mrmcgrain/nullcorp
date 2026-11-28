#!/usr/bin/env python3
"""Read public readiness and CORS without creating leads or sending mail."""
import argparse
import json
import time
import urllib.error
import urllib.request

ENDPOINT = "https://vps.nullcorp.dev/api/intake"
USER_AGENT = "Mozilla/5.0 NullCorp-intake-deployment-health"


def check(revision):
    request = urllib.request.Request(ENDPOINT + "/health?release=" + revision,
                                     headers={"Cache-Control": "no-cache", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=10) as response:
        if json.load(response) != {"ok": True, "revision": revision}:
            raise ValueError("Public receiver revision does not match")
    request = urllib.request.Request(ENDPOINT, method="OPTIONS", headers={
        "User-Agent": USER_AGENT,
        "Origin": "https://nullcorp.dev", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type"})
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 204 or response.headers.get("Access-Control-Allow-Origin") != "https://nullcorp.dev":
            raise ValueError("Frontend CORS preflight failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    for attempt in range(6):
        try:
            check(args.revision)
            break
        except (OSError, ValueError, urllib.error.URLError):
            if attempt == 5:
                raise SystemExit("Public receiver readiness or CORS failed")
            time.sleep(2)
    print("Public receiver readiness, revision and frontend CORS passed")
