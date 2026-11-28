"""Exercise durable receipt, retry behavior, and public/private boundaries."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from intake import IntakeApp, PROJECT_ROOT, notify_pending, backup_inbox
import sqlite3


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nullcorp-intake-test-")
        self.addCleanup(self.temp.cleanup)
        self.app = IntakeApp(Path(self.temp.name) / "private/requests.sqlite3", {"https://nullcorp.dev"}, rate_limit=100)
        self.payload = {
            "kind": "project_brief", "requestId": str(uuid4()),
            "fields": {"name": "Synthetic Test", "email": "test@example.com", "title": "Test workflow",
                       "description": "A synthetic request used to verify form receipt.", "services": ["Voice agents"]},
        }

    def call(self, data=None, *, method="POST", path="/api/intake", origin="https://nullcorp.dev", raw=None, app=None):
        body = raw if raw is not None else json.dumps(data if data is not None else self.payload).encode()
        environ = {"REQUEST_METHOD": method, "PATH_INFO": path, "HTTP_ORIGIN": origin,
                   "REMOTE_ADDR": "127.0.0.1", "CONTENT_TYPE": "application/json",
                   "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body)}
        result = {}
        def start_response(status, headers):
            result.update(status=int(status.split()[0]), headers=dict(headers))
        result["body"] = b"".join((app or self.app)(environ, start_response))
        if result["body"] and "application/json" in result["headers"]["Content-Type"]:
            result["json"] = json.loads(result["body"])
        return result

    def count(self):
        with self.app._connect() as db:
            return db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]

    def test_both_request_types_are_durable_and_private(self):
        for kind in ("project_brief", "quote"):
            self.payload.update(kind=kind, requestId=str(uuid4()))
            response = self.call()
            self.assertEqual(response["status"], 201)
            reference = response["json"]["reference"]
            with self.app._connect() as db:
                row = db.execute("SELECT * FROM requests WHERE reference = ?", (reference,)).fetchone()
            self.assertEqual(json.loads(row["payload"])["email"], "test@example.com")
            self.assertIsNone(row["notified_at"])
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.app.database.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.app.database.parent.stat().st_mode & 0o777, 0o700)
        for path in ("/api/intake", "/api/requests", "/requests.sqlite3", "/logs/prompt-log.md"):
            self.assertEqual(self.call(method="GET", path=path)["status"], 404)

    def test_concurrent_retries_create_one_request_and_keep_reference(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(lambda _: self.call(), range(4)))
        self.assertEqual(sorted(reply["status"] for reply in replies), [200, 200, 200, 201])
        self.assertEqual(len({reply["json"]["reference"] for reply in replies}), 1)
        self.assertEqual(self.count(), 1)
        changed = deepcopy(self.payload)
        changed["fields"]["description"] = "Different content with the same request ID."
        self.assertEqual(self.call(changed)["status"], 409)
        self.assertEqual(self.count(), 1)

    def test_invalid_and_spam_payloads_are_not_stored(self):
        for key, value in (("name", ""), ("email", "test@example.com\r\nBcc: attacker@example.com"),
                           ("email", "attacker, test@example.com"), ("description", "short"),
                           ("description", "x" * 5001), ("website", "javascript:alert(1)"),
                           ("website", "https://user:password@example.com"),
                           ("services", ["invented"]), ("company_website", "spam")):
            with self.subTest(field=key, value=value[:30] if isinstance(value, str) else value):
                invalid = deepcopy(self.payload)
                invalid["fields"][key] = value
                self.assertEqual(self.call(invalid)["status"], 400)
        self.assertEqual(self.call(raw=b"not json")["status"], 400)
        self.assertEqual(self.call(raw=b"x" * 32769)["status"], 413)
        self.assertEqual(self.count(), 0)

    def test_origin_and_rate_controls_fail_without_accepting_request(self):
        for origin in ("https://other.example", "null", ""):
            response = self.call(origin=origin)
            self.assertEqual(response["status"], 403)
            self.assertNotIn("Access-Control-Allow-Origin", response["headers"])
        preflight = self.call(method="OPTIONS")
        self.assertEqual(preflight["status"], 204)
        self.assertEqual(preflight["headers"]["Access-Control-Allow-Origin"], "https://nullcorp.dev")
        self.app.rate_limit = 1
        self.assertEqual(self.call()["status"], 201)
        response = self.call()
        self.assertEqual(response["status"], 429)
        self.assertIn("Retry-After", response["headers"])
        self.assertEqual(self.count(), 1)

    def test_storage_failure_never_returns_success(self):
        with patch.object(self.app, "_connect", side_effect=OSError("synthetic storage failure")):
            with patch("sys.stderr", new=io.StringIO()) as output:
                response = self.call()
        self.assertEqual(response["status"], 503)
        self.assertFalse(response["json"]["ok"])
        self.assertNotIn("test@example.com", output.getvalue())

    def test_database_cannot_be_placed_in_public_or_source_tree(self):
        for path in (PROJECT_ROOT / "_site/requests.sqlite3", PROJECT_ROOT / "assets/requests.sqlite3"):
            with self.assertRaises(ValueError):
                IntakeApp(path, {"https://nullcorp.dev"})

    def test_backup_preserves_received_request_and_private_permissions(self):
        reference = self.call()["json"]["reference"]
        backup = backup_inbox(self.app)
        with closing(sqlite3.connect(backup)) as db:
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("SELECT reference FROM requests").fetchone()[0], reference)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.count(), 1)

    def test_readiness_checks_storage_and_reports_revision_without_private_data(self):
        with patch.dict(os.environ, {"NULLCORP_RELEASE_SHA": "a" * 40}):
            response = self.call(method="GET", path="/api/health")
        self.assertEqual(response["status"], 200)
        self.assertEqual(response["json"], {"ok": True, "revision": "a" * 40})
        self.assertNotIn("test@example.com", response["body"].decode())
        with patch.object(self.app, "_connect", side_effect=OSError("synthetic storage failure")):
            with patch("sys.stderr", new=io.StringIO()):
                response = self.call(method="GET", path="/api/health")
        self.assertEqual(response["status"], 503)

    def test_notifications_use_owner_destination_and_preserve_failed_items(self):
        self.call()
        settings = {"NULLCORP_SMTP_HOST": "smtp.example.com", "NULLCORP_SMTP_USER": "test",
                    "NULLCORP_SMTP_PASSWORD": "synthetic-placeholder", "NULLCORP_NOTIFY_FROM": "sender@example.com",
                    "NULLCORP_NOTIFY_TO": "owner@example.com"}
        with patch.dict(os.environ, settings), patch("intake.smtplib.SMTP_SSL") as transport:
            smtp = transport.return_value.__enter__.return_value
            smtp.send_message.side_effect = OSError("synthetic SMTP failure")
            with self.assertRaises(OSError):
                notify_pending(self.app)
            with self.app._connect() as db:
                self.assertIsNone(db.execute("SELECT notified_at FROM requests").fetchone()[0])
            smtp.send_message.side_effect = None
            self.assertEqual(notify_pending(self.app), 1)
            message = smtp.send_message.call_args.args[0]
            self.assertEqual(message["To"], "owner@example.com")
            self.assertEqual(message["Reply-To"], "test@example.com")
            self.assertEqual(notify_pending(self.app), 0)


if __name__ == "__main__":
    unittest.main()
