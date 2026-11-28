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
from unittest.mock import patch, MagicMock
import threading
from uuid import uuid4

from intake import (IntakeApp, PROJECT_ROOT, notify_pending, backup_inbox, NotificationError,
                    slack_message, post_slack, formsubmit_message, post_formsubmit)
import sqlite3
from urllib.error import HTTPError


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

    def test_slack_delivers_both_kinds_with_full_plain_text_and_durable_receipts(self):
        for kind in ("quote", "project_brief"):
            self.payload.update(kind=kind, requestId=str(uuid4()))
            self.payload["fields"]["description"] = "<!channel> " + "x" * 4900
            self.assertEqual(self.call()["status"], 201)
        settings = {"NULLCORP_NOTIFY_BACKEND": "slack", "NULLCORP_SLACK_CHANNEL": "C0CKZP8UG9X",
                    "NULLCORP_SLACK_BOT_TOKEN": "synthetic-slack-token"}
        with patch.dict(os.environ, settings), patch("intake.post_slack", return_value="1234567890.123456") as send:
            with patch("intake.time.sleep"):
                self.assertEqual(notify_pending(self.app), 2)
            self.assertEqual(notify_pending(self.app), 0)
            self.assertEqual(send.call_count, 2)
        kinds = set()
        for call in send.call_args_list:
            token, channel, row = call.args
            self.assertEqual(channel, "C0CKZP8UG9X")
            message = slack_message(row, channel)
            self.assertFalse(message["mrkdwn"])
            self.assertFalse(message["link_names"])
            self.assertFalse(message["unfurl_links"])
            self.assertEqual(message["parse"], "none")
            self.assertEqual("".join(block["text"]["text"] for block in message["blocks"]), message["text"])
            self.assertTrue(all(block["text"]["type"] == "plain_text" and len(block["text"]["text"]) <= 3000
                                for block in message["blocks"]))
            self.assertIn(self.payload["fields"]["description"], message["text"])
            self.assertIn(row["reference"], message["text"])
            self.assertEqual(slack_message(row, channel)["client_msg_id"], message["client_msg_id"])
            kinds.add(row["kind"])
        self.assertEqual(kinds, {"quote", "project_brief"})
        with self.app._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests WHERE notified_at IS NOT NULL").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM notification_deliveries WHERE backend='slack' AND receipt IS NOT NULL").fetchone()[0], 2)

    def test_slack_failure_keeps_request_pending_and_honors_persistent_retry_after(self):
        self.call()
        settings = {"NULLCORP_NOTIFY_BACKEND": "slack", "NULLCORP_SLACK_CHANNEL": "C0CKZP8UG9X",
                    "NULLCORP_SLACK_BOT_TOKEN": "synthetic-slack-token"}
        with patch.dict(os.environ, settings), patch("intake.post_slack", side_effect=NotificationError("slack_http_429", 120)) as send:
            with self.assertRaises(NotificationError):
                notify_pending(self.app)
            self.assertEqual(notify_pending(self.app), 0)
            self.assertEqual(send.call_count, 1)
        with self.app._connect() as db:
            self.assertIsNone(db.execute("SELECT notified_at FROM requests").fetchone()[0])
            row = db.execute("SELECT * FROM notification_deliveries").fetchone()
            self.assertEqual(row["attempts"], 1)
            self.assertEqual(row["last_error"], "slack_http_429")
            self.assertGreater(row["next_attempt_at"], __import__('time').time() + 110)
            db.execute("UPDATE notification_deliveries SET next_attempt_at=0")
        with patch.dict(os.environ, settings), patch("intake.post_slack", return_value="1234567890.123456"):
            self.assertEqual(notify_pending(self.app), 1)
        with self.app._connect() as db:
            row = db.execute("SELECT * FROM notification_deliveries").fetchone()
            self.assertEqual(row["attempts"], 2)
            self.assertEqual(row["last_error"], "")
            self.assertEqual(row["next_attempt_at"], 0)

    def test_slack_requires_accepted_response_and_exact_destination_receipt(self):
        self.call()
        with self.app._connect() as db:
            row = db.execute("SELECT * FROM requests").fetchone()
        for result in ({"ok": False, "error": "invalid_auth"}, {"ok": True, "channel": "C0CKZP8UG9X"},
                       {"ok": True, "channel": "COTHER12345", "ts": "1234567890.123456"},
                       {"ok": False, "error": "arbitrary private response should never be logged"}):
            response = MagicMock()
            response.__enter__.return_value.read.return_value = json.dumps(result).encode()
            with patch("intake.urlopen", return_value=response):
                with self.assertRaises(NotificationError) as error:
                    post_slack("synthetic-slack-token", "C0CKZP8UG9X", row)
                self.assertNotIn("private response", str(error.exception))
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"ok": True, "channel": "C0CKZP8UG9X", "ts": "1234567890.123456"}).encode()
        with patch("intake.urlopen", return_value=response) as send:
            self.assertEqual(post_slack("synthetic-slack-token", "C0CKZP8UG9X", row), "1234567890.123456")
        self.assertEqual(send.call_args.args[0].full_url, "https://slack.com/api/chat.postMessage")

    def test_notification_lock_prevents_simultaneous_workers_from_sending_twice(self):
        self.call()
        entered, finish = threading.Event(), threading.Event()
        def send(*args):
            entered.set()
            if not finish.wait(3):
                raise RuntimeError("synthetic test timed out")
            return "1234567890.123456"
        settings = {"NULLCORP_NOTIFY_BACKEND": "slack", "NULLCORP_SLACK_CHANNEL": "C0CKZP8UG9X",
                    "NULLCORP_SLACK_BOT_TOKEN": "synthetic-slack-token"}
        with patch.dict(os.environ, settings), patch("intake.post_slack", side_effect=send) as transport:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(notify_pending, self.app)
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(notify_pending(self.app), 0)
                finally:
                    finish.set()
                self.assertEqual(future.result(), 1)
            self.assertEqual(transport.call_count, 1)

    def test_notification_backend_misconfiguration_does_not_send_or_mark_requests(self):
        self.call()
        for settings in ({"NULLCORP_NOTIFY_BACKEND": "invalid"},
                         {"NULLCORP_NOTIFY_BACKEND": "slack", "NULLCORP_SLACK_CHANNEL": "https://untrusted.example"}):
            with patch.dict(os.environ, settings), self.assertRaises(ValueError):
                notify_pending(self.app)
        with self.app._connect() as db:
            self.assertIsNone(db.execute("SELECT notified_at FROM requests").fetchone()[0])

    def test_formsubmit_sends_both_stored_request_types_to_configured_owner(self):
        for kind in ("quote", "project_brief"):
            self.payload.update(kind=kind, requestId=str(uuid4()))
            self.payload["fields"].update(organization="Synthetic organization", outcome="Keep this complete outcome.",
                                          services=["Voice agents"], budget="Not sure yet")
            self.assertEqual(self.call()["status"], 201)
        settings = {"NULLCORP_NOTIFY_BACKEND": "formsubmit", "NULLCORP_FORMSUBMIT_TO": "hello@nullcorp.dev"}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"success":"true","message":"Thanks! The form was submitted successfully."}'
        def transport(*args, **kwargs):
            # At the moment an external notification is sent, both requests
            # must already be committed in the private inbox.
            self.assertEqual(self.count(), 2)
            return response
        with patch.dict(os.environ, settings), patch("intake.urlopen", side_effect=transport) as send, patch("intake.time.sleep"):
            self.assertEqual(notify_pending(self.app), 2)
            self.assertEqual(notify_pending(self.app), 0)
        self.assertEqual(send.call_count, 2)
        for call in send.call_args_list:
            request = call.args[0]
            self.assertEqual(request.full_url, "https://formsubmit.co/ajax/hello@nullcorp.dev")
            payload = json.loads(request.data)
            self.assertEqual(payload["_replyto"], "test@example.com")
            self.assertIn(payload["Reference"], payload["message"])
            self.assertIn("Keep this complete outcome.", payload["message"])
            self.assertIn("Voice agents", payload["message"])
            self.assertFalse({"_cc", "_autoresponse", "_webhook"} & payload.keys())
        with self.app._connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM requests WHERE notified_at IS NOT NULL").fetchone()[0], 2)
            rows = db.execute("SELECT * FROM notification_deliveries").fetchall()
            self.assertTrue(all(row["backend"] == "formsubmit" and row["receipt"].startswith("accepted:NC-") for row in rows))

    def test_formsubmit_activation_stays_queued_and_does_not_repeat_each_minute(self):
        self.call()
        settings = {"NULLCORP_NOTIFY_BACKEND": "formsubmit", "NULLCORP_FORMSUBMIT_TO": "hello@nullcorp.dev"}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"success":"true","message":"Please activate your form using the activation email."}'
        with patch.dict(os.environ, settings), patch("intake.urlopen", return_value=response) as send:
            with self.assertRaises(NotificationError) as error:
                notify_pending(self.app)
            self.assertEqual(error.exception.code, "formsubmit_activation_required")
            self.assertEqual(notify_pending(self.app), 0)
            self.assertEqual(send.call_count, 1)
        with self.app._connect() as db:
            self.assertIsNone(db.execute("SELECT notified_at FROM requests").fetchone()[0])
            delivery = db.execute("SELECT * FROM notification_deliveries").fetchone()
            self.assertGreater(delivery["next_attempt_at"], __import__('time').time() + 3500)
            self.assertEqual(delivery["last_error"], "formsubmit_activation_required")
            self.assertIsNone(delivery["receipt"])

    def test_formsubmit_rate_limit_keeps_data_and_retries_after_backoff(self):
        self.call()
        settings = {"NULLCORP_NOTIFY_BACKEND": "formsubmit", "NULLCORP_FORMSUBMIT_TO": "hello@nullcorp.dev"}
        error = HTTPError("https://formsubmit.co/ajax/hello@nullcorp.dev", 429, "Too many requests", {"Retry-After": "180"}, None)
        with patch.dict(os.environ, settings), patch("intake.urlopen", side_effect=error) as send:
            with self.assertRaises(NotificationError):
                notify_pending(self.app)
            self.assertEqual(notify_pending(self.app), 0)
            self.assertEqual(send.call_count, 1)
        with self.app._connect() as db:
            row = db.execute("SELECT * FROM requests").fetchone()
            self.assertIsNone(row["notified_at"])
            self.assertEqual(json.loads(row["payload"])["description"], self.payload["fields"]["description"])
            delivery = db.execute("SELECT * FROM notification_deliveries").fetchone()
            self.assertEqual(delivery["last_error"], "formsubmit_http_429")
            self.assertGreater(delivery["next_attempt_at"], __import__('time').time() + 170)
            db.execute("UPDATE notification_deliveries SET next_attempt_at=0")
        with patch.dict(os.environ, settings), patch("intake.post_formsubmit", return_value="accepted:NC-SYNTHETIC"):
            self.assertEqual(notify_pending(self.app), 1)

    def test_formsubmit_rejects_ambiguous_or_failed_provider_responses(self):
        self.call()
        with self.app._connect() as db:
            row = db.execute("SELECT * FROM requests").fetchone()
        for result in (["unexpected"], {}, {"success": False, "message": "private response"},
                       {"success": 1}, {"success": "false"}, {"success": "yes"}):
            response = MagicMock()
            response.__enter__.return_value.read.return_value = json.dumps(result).encode()
            with patch("intake.urlopen", return_value=response), self.assertRaises(NotificationError) as error:
                post_formsubmit("hello@nullcorp.dev", row)
            self.assertNotIn("private response", str(error.exception))
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"<html>Unexpected provider error</html>"
        with patch("intake.urlopen", return_value=response), self.assertRaises(NotificationError):
            post_formsubmit("hello@nullcorp.dev", row)

    def test_formsubmit_switch_preserves_prior_receipts_and_does_not_replay_sent_items(self):
        self.call()
        with patch.dict(os.environ, {"NULLCORP_NOTIFY_BACKEND": "slack", "NULLCORP_SLACK_CHANNEL": "C0CKZP8UG9X", "NULLCORP_SLACK_BOT_TOKEN": "synthetic"}), patch("intake.post_slack", return_value="1234567890.123456"):
            self.assertEqual(notify_pending(self.app), 1)
        self.payload["requestId"] = str(uuid4())
        new_reference = self.call()["json"]["reference"]
        with patch.dict(os.environ, {"NULLCORP_NOTIFY_BACKEND": "formsubmit", "NULLCORP_FORMSUBMIT_TO": "hello@nullcorp.dev"}), patch("intake.post_formsubmit", return_value="accepted:" + new_reference) as send:
            self.assertEqual(notify_pending(self.app), 1)
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[1]["reference"], new_reference)
        with self.app._connect() as db:
            self.assertEqual(db.execute("SELECT receipt FROM notification_deliveries WHERE backend='slack'").fetchone()[0], "1234567890.123456")

    def test_formsubmit_destination_must_be_one_server_configured_email(self):
        self.call()
        for recipient in ("", "one@example.com,two@example.com", "owner@example.com\r\nBcc: other@example.com", "https://untrusted.example"):
            with patch.dict(os.environ, {"NULLCORP_NOTIFY_BACKEND": "formsubmit", "NULLCORP_FORMSUBMIT_TO": recipient}), patch("intake.urlopen") as send:
                with self.assertRaises(ValueError):
                    notify_pending(self.app)
                send.assert_not_called()
        invalid = deepcopy(self.payload)
        invalid["fields"]["_cc"] = "other@example.com"
        self.assertEqual(self.call(invalid)["status"], 400)


if __name__ == "__main__":
    unittest.main()
