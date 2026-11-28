#!/usr/bin/env python3
"""Verify FormSubmit with a synthetic private VPS inbox, without live lead writes."""
import argparse
import io
import json
import os
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from intake import IntakeApp, NotificationError, notify_pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--phase", choices=["submit", "status", "retry-after-activation"], default="submit")
    args = parser.parse_args()
    database = args.database.expanduser().resolve()
    safe_root = (Path.home() / ".local/share/nullcorp-formsubmit-validation").resolve()
    if not database.is_relative_to(safe_root):
        parser.error("Use a dedicated private validation inbox under the current user's data directory.")
    if args.phase == "submit" and database.exists():
        parser.error("This validation inbox already exists. Reuse its status or retry command.")
    if args.phase != "submit" and not database.is_file():
        parser.error("The validation inbox does not exist.")
    os.environ.update(NULLCORP_NOTIFY_BACKEND="formsubmit", NULLCORP_FORMSUBMIT_TO="hello@nullcorp.dev")
    app = IntakeApp(database, {"https://nullcorp.dev"})
    if args.phase == "submit":
        payload = {"kind": "project_brief", "requestId": str(uuid.uuid4()), "fields": {
            "name": "NullCorp delivery verification", "email": "test@example.com",
            "title": "TEST ONLY: NullCorp FormSubmit email verification",
            "description": "Synthetic notification setup check. No customer data. The request was stored in a private VPS validation inbox before this notification was attempted.",
            "outcome": "Verify that notifications reach hello@nullcorp.dev after private storage."}}
        body = json.dumps(payload).encode()
        response = {}
        def start(status, headers):
            response["status"] = int(status.split()[0])
        result = json.loads(b"".join(app({"REQUEST_METHOD": "POST", "PATH_INFO": "/api/intake",
            "HTTP_ORIGIN": "https://nullcorp.dev", "REMOTE_ADDR": "127.0.0.1",
            "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body)}, start)))
        if response["status"] != 201 or result.get("ok") is not True:
            raise RuntimeError("The synthetic request was not stored. No notification was attempted.")
    if args.phase == "retry-after-activation":
        with app._connect() as db:
            db.execute("UPDATE notification_deliveries SET next_attempt_at=0 WHERE backend='formsubmit' AND last_error='formsubmit_activation_required'")
    notification_error = None
    if args.phase != "status":
        try:
            notify_pending(app)
        except NotificationError as error:
            notification_error = error.code
    with app._connect() as db:
        rows = db.execute("""SELECT r.reference, r.notified_at, d.backend, d.last_error, d.receipt
                             FROM requests r LEFT JOIN notification_deliveries d USING(request_id)""").fetchall()
    print(json.dumps({"private_validation_inbox": str(database), "production_inbox_changed": False,
                      "notification_error": notification_error, "requests": [dict(row) for row in rows]}, indent=2))


if __name__ == "__main__":
    main()
