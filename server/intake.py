"""Private receiver for the two public NullCorp contact forms.

Run ``python server/intake.py preview`` for the local, unpublished preview.
Production WSGI entry point: ``server.intake:application``.
"""

from __future__ import annotations

import argparse
from collections import defaultdict, deque
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from email.message import EmailMessage
import fcntl
import hashlib
from http import HTTPStatus
import ipaddress
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import smtplib
import sqlite3
import ssl
import sys
import tempfile
import threading
import time
from urllib.parse import quote, unquote, urlsplit
from uuid import UUID, uuid5, NAMESPACE_URL
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from wsgiref.simple_server import make_server, WSGIRequestHandler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_BODY_BYTES = 32768
SERVICES = {
    "AI & workflow automation", "Voice agents", "Software & websites",
    "Hosting & infrastructure", "Security", "Integrations & custom solutions",
    "I’m not sure yet",
}
FIELD_LIMITS = {
    "name": 120, "email": 254, "organization": 160, "phone": 40,
    "title": 160, "description": 5000, "outcome": 3000,
    "current_setup": 3000, "website": 500, "budget": 120, "timeline": 1000,
}
REQUIRED = {"name", "email", "title", "description"}
EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+\Z"
)


class IntakeError(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code


class IntakeApp:
    def __init__(self, database: Path, origins: set[str], *, preview: bool = False,
                 booking_url: str = "", rate_limit: int = 10,
                 trust_local_proxy: bool = False):
        self.database = database.expanduser().resolve()
        if self.database.is_relative_to(PROJECT_ROOT):
            raise ValueError("The intake database must be outside the source repository and public site directory.")
        self.origins = origins
        self.preview = preview
        self.booking_url = booking_url
        self.rate_limit = rate_limit
        self.trust_local_proxy = trust_local_proxy
        self._attempts: dict[str, deque] = defaultdict(deque)
        self._rate_lock = threading.Lock()
        self._rate_salt = secrets.token_bytes(32)
        self._database_lock = threading.Lock()
        self._initialized = False

    @contextmanager
    def _connect(self):
        # Initialize only when needed. Importing the WSGI module never creates data.
        with self._database_lock:
            if not self._initialized:
                self.database.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                fd = os.open(self.database, os.O_CREAT | os.O_WRONLY, 0o600)
                os.close(fd)
                self.database.chmod(0o600)
                with closing(sqlite3.connect(self.database)) as db:
                    with db:
                        db.execute("""CREATE TABLE IF NOT EXISTS requests (
                            request_id TEXT PRIMARY KEY,
                            reference TEXT NOT NULL UNIQUE,
                            kind TEXT NOT NULL,
                            created_at TEXT NOT NULL,
                            payload TEXT NOT NULL,
                            notified_at TEXT
                        )""")
                        db.execute("""CREATE TABLE IF NOT EXISTS notification_deliveries (
                            request_id TEXT PRIMARY KEY,
                            backend TEXT NOT NULL,
                            attempts INTEGER NOT NULL DEFAULT 0,
                            next_attempt_at REAL NOT NULL DEFAULT 0,
                            last_error TEXT NOT NULL DEFAULT '',
                            receipt TEXT,
                            delivered_at TEXT
                        )""")
                self._initialized = True
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _client_key(self, environ):
        address = environ.get("REMOTE_ADDR", "unknown")
        if self.trust_local_proxy:
            try:
                if ipaddress.ip_address(address).is_loopback:
                    address = str(ipaddress.ip_address(environ.get("HTTP_X_REAL_IP", address)))
            except ValueError:
                pass
        return hashlib.sha256(self._rate_salt + address.encode()).hexdigest()

    def _limit(self, environ):
        now = time.monotonic()
        with self._rate_lock:
            # Expire inactive entries so arbitrary addresses cannot grow memory forever.
            for key in list(self._attempts):
                queue = self._attempts[key]
                while queue and queue[0] <= now - 3600:
                    queue.popleft()
                if not queue:
                    del self._attempts[key]
            key = self._client_key(environ)
            if key not in self._attempts and len(self._attempts) >= 10000:
                raise IntakeError(429, "rate_limited")
            attempts = self._attempts[key]
            if len(attempts) >= self.rate_limit:
                raise IntakeError(429, "rate_limited")
            attempts.append(now)

    @staticmethod
    def _validate(data):
        if not isinstance(data, dict) or set(data) != {"kind", "requestId", "fields"}:
            raise IntakeError(400, "invalid_fields")
        kind, request_id, fields = data["kind"], data["requestId"], data["fields"]
        if kind not in ("project_brief", "quote") or not isinstance(request_id, str):
            raise IntakeError(400, "invalid_fields")
        try:
            parsed_id = UUID(request_id)
            if parsed_id.version != 4 or str(parsed_id) != request_id:
                raise ValueError
        except (ValueError, AttributeError):
            raise IntakeError(400, "invalid_fields") from None
        if not isinstance(fields, dict) or set(fields) - (set(FIELD_LIMITS) | {"services", "company_website"}):
            raise IntakeError(400, "invalid_fields")
        if fields.get("company_website", "") != "":
            raise IntakeError(400, "invalid_fields")
        clean = {}
        for name, limit in FIELD_LIMITS.items():
            value = fields.get(name, "")
            if not isinstance(value, str) or len(value) > limit or "\x00" in value:
                raise IntakeError(400, "invalid_fields")
            value = value.strip()
            if name in REQUIRED and not value:
                raise IntakeError(400, "invalid_fields")
            clean[name] = value
        if not EMAIL_PATTERN.fullmatch(clean["email"]) or len(clean["description"]) < 20:
            raise IntakeError(400, "invalid_fields")
        if clean["website"]:
            try:
                url = urlsplit(clean["website"])
                if url.scheme not in ("https", "http") or not url.hostname or url.username or url.password:
                    raise ValueError
            except ValueError:
                raise IntakeError(400, "invalid_fields") from None
        services = fields.get("services", [])
        if (not isinstance(services, list) or len(services) > len(SERVICES)
                or any(not isinstance(item, str) or item not in SERVICES for item in services)):
            raise IntakeError(400, "invalid_fields")
        clean["services"] = sorted(set(services))
        return kind, request_id, json.dumps(clean, sort_keys=True, ensure_ascii=False)

    def _receive(self, environ):
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            raise IntakeError(415, "json_required")
        try:
            length = int(environ.get("CONTENT_LENGTH", ""))
        except (ValueError, TypeError):
            raise IntakeError(411, "length_required") from None
        if length < 1 or length > MAX_BODY_BYTES:
            raise IntakeError(413, "request_too_large")
        self._limit(environ)
        try:
            data = json.loads(environ["wsgi.input"].read(length))
        except (ValueError, UnicodeDecodeError):
            raise IntakeError(400, "invalid_json") from None
        kind, request_id, payload = self._validate(data)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM requests WHERE request_id = ?", (request_id,)).fetchone()
            if existing:
                if existing["kind"] != kind or existing["payload"] != payload:
                    raise IntakeError(409, "request_changed")
                return 200, {"ok": True, "reference": existing["reference"]}
            reference = "NC-" + secrets.token_hex(8).upper()
            db.execute("INSERT INTO requests VALUES (?, ?, ?, ?, ?, NULL)", (
                request_id, reference, kind, datetime.now(timezone.utc).isoformat(), payload,
            ))
        return 201, {"ok": True, "reference": reference}

    def _static(self, path):
        if path == "/intake-config.js":
            config = {"intakeEndpoint": "/api/intake", "googleBookingUrl": self.booking_url}
            return "application/javascript; charset=utf-8", (
                "window.NULLCORP_CONTACT = Object.freeze(" + json.dumps(config) + ");\n"
            ).encode()
        root = (PROJECT_ROOT / "_site").resolve()
        relative = unquote(path).lstrip("/")
        if any(part.startswith(".") for part in Path(relative).parts):
            raise IntakeError(404, "not_found")
        target = (root / relative).resolve()
        if not target.is_relative_to(root):
            raise IntakeError(404, "not_found")
        if target.is_dir():
            target = (target / "index.html").resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise IntakeError(404, "not_found")
        return mimetypes.guess_type(target.name)[0] or "application/octet-stream", target.read_bytes()

    def __call__(self, environ, start_response):
        method, path = environ.get("REQUEST_METHOD", "GET"), environ.get("PATH_INFO", "/")
        origin = environ.get("HTTP_ORIGIN", "")
        headers = [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")]
        if origin in self.origins:
            headers.extend([("Access-Control-Allow-Origin", origin), ("Vary", "Origin")])
        content_type = "application/json; charset=utf-8"
        try:
            if path == "/api/intake" and method in ("POST", "OPTIONS"):
                if origin not in self.origins:
                    raise IntakeError(403, "origin_not_allowed")
                if method == "OPTIONS":
                    headers.extend([("Access-Control-Allow-Methods", "POST, OPTIONS"),
                                    ("Access-Control-Allow-Headers", "Content-Type")])
                    status, body = 204, b""
                else:
                    status, result = self._receive(environ)
                    body = json.dumps(result).encode()
            elif path == "/api/health" and method == "GET":
                # Readiness must fail when the inbox cannot be opened.
                with self._connect() as db:
                    db.execute("SELECT COUNT(*) FROM requests").fetchone()
                status, body = 200, json.dumps({
                    "ok": True,
                    "revision": os.environ.get("NULLCORP_RELEASE_SHA", "local"),
                }).encode()
            elif self.preview and method in ("GET", "HEAD") and not path.startswith("/api/"):
                content_type, body = self._static(path)
                status = 200
            else:
                raise IntakeError(404, "not_found")
        except IntakeError as error:
            status, body = error.status, json.dumps({"ok": False, "error": error.code}).encode()
            if status == 429:
                headers.append(("Retry-After", "3600"))
        except Exception:
            # Never log a submitted payload, contact details, or SMTP credentials.
            print("Intake request failed. Check private storage and service configuration.", file=sys.stderr)
            status, body = 503, b'{"ok":false,"error":"temporarily_unavailable"}'
        headers.extend([("Content-Type", content_type), ("Content-Length", str(len(body)))])
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [b"" if method == "HEAD" else body]


def configured_app(**kwargs):
    database = Path(os.environ.get("NULLCORP_INTAKE_DB", Path.home() / ".local/share/nullcorp-intake/requests.sqlite3"))
    origins = {item.strip() for item in os.environ.get("NULLCORP_ALLOWED_ORIGINS", "https://nullcorp.dev").split(",") if item.strip()}
    return IntakeApp(database, origins, trust_local_proxy=os.environ.get("NULLCORP_TRUST_LOCAL_PROXY") == "1", **kwargs)


application = configured_app()


def notify_pending(app):
    # A timer and an owner command must not send the same queue simultaneously.
    with app._connect():
        pass
    lock_path = app.database.parent / "notifications.lock"
    with lock_path.open("a") as lock:
        lock_path.chmod(0o600)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        try:
            return _send_pending(app)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _send_pending(app):
    backend = os.environ.get("NULLCORP_NOTIFY_BACKEND", "smtp")
    if backend == "slack":
        return _send_slack_pending(app)
    if backend == "formsubmit":
        return _send_formsubmit_pending(app)
    if backend != "smtp":
        raise ValueError("Choose the formsubmit, slack or smtp notification backend.")
    return _send_smtp_pending(app)


class NotificationError(Exception):
    def __init__(self, code, retry_after=0):
        self.code = code if re.fullmatch(r"[a-z0-9_]{1,80}", code) else "slack_api_error"
        self.retry_after = max(0, min(int(retry_after), 86400))
        super().__init__(self.code)


def slack_settings():
    # The existing Hub credential is loaded into the worker only by systemd.
    token = os.environ.get("NULLCORP_SLACK_BOT_TOKEN") or os.environ.get("HUB_SLACK_BOT_TOKEN", "")
    channel = os.environ.get("NULLCORP_SLACK_CHANNEL", "")
    if not token or not re.fullmatch(r"[CG][A-Z0-9]{8,32}", channel):
        raise ValueError("Slack notification settings are incomplete. Nothing was sent.")
    return token, channel


def slack_message(row, channel):
    fields = json.loads(row["payload"])
    kind = "quote request" if row["kind"] == "quote" else "project brief"
    lines = [f"Website intake: new {kind}", f"Reference: {row['reference']}",
             f"Received: {row['created_at']}", "", "Submitted contact details and request:"]
    for key in ("name", "email", "organization", "phone", "title", "services", "description",
                "outcome", "current_setup", "website", "budget", "timeline"):
        value = fields.get(key)
        if value:
            lines.extend(["", key.replace("_", " ").capitalize() + ":",
                          ", ".join(value) if isinstance(value, list) else value])
    text = "\n".join(lines)
    # Plain-text blocks preserve the full validated request without interpreting
    # visitor text as mentions, Slack markup or instructions to an automation.
    blocks = [{"type": "section", "text": {"type": "plain_text", "text": text[i:i + 2800]}}
              for i in range(0, len(text), 2800)]
    return {"channel": channel, "text": text, "blocks": blocks, "mrkdwn": False,
            "parse": "none", "link_names": False, "unfurl_links": False, "unfurl_media": False,
            "client_msg_id": str(uuid5(NAMESPACE_URL, "https://nullcorp.dev/intake/" + row["request_id"]))}


def post_slack(token, channel, row):
    request = Request("https://slack.com/api/chat.postMessage",
                      data=json.dumps(slack_message(row, channel), ensure_ascii=False).encode(),
                      headers={"Authorization": "Bearer " + token,
                               "Content-Type": "application/json; charset=utf-8"})
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read(100000))
    except HTTPError as error:
        delay = error.headers.get("Retry-After", "0")
        error.close()
        raise NotificationError("slack_http_" + str(error.code), int(delay) if delay.isdigit() else 0) from None
    except (OSError, ValueError, URLError):
        raise NotificationError("slack_transport_error") from None
    if not isinstance(result, dict) or not result.get("ok"):
        code = str(result.get("error", "slack_api_error")) if isinstance(result, dict) else "slack_api_error"
        raise NotificationError(code)
    receipt = result.get("ts", "")
    if result.get("channel") != channel or not isinstance(receipt, str) or not re.fullmatch(r"[0-9]+\.[0-9]+", receipt):
        raise NotificationError("slack_missing_receipt")
    return receipt


def _send_slack_pending(app):
    token, channel = slack_settings()
    return _send_http_pending(app, "slack", lambda row: post_slack(token, channel, row))


def formsubmit_settings():
    recipient = os.environ.get("NULLCORP_FORMSUBMIT_TO", "")
    if not EMAIL_PATTERN.fullmatch(recipient):
        raise ValueError("Configure one valid owner email for FormSubmit notifications.")
    return recipient


def formsubmit_message(row):
    """Build notifications only from a request already read from the inbox."""
    fields = json.loads(row["payload"])
    kind = "quote request" if row["kind"] == "quote" else "project brief"
    page = "request-quote" if row["kind"] == "quote" else "project-brief"
    lines = [f"Reference: {row['reference']}", f"Received: {row['created_at']}",
             f"Submitted form: https://nullcorp.dev/{page}/", ""]
    for key in ("name", "email", "organization", "phone", "title", "services", "description",
                "outcome", "current_setup", "website", "budget", "timeline"):
        value = fields.get(key)
        if value:
            lines.extend([key.replace("_", " ").capitalize() + ":",
                          ", ".join(value) if isinstance(value, list) else value, ""])
    # Destination, subject and provider options are never visitor-supplied.
    # The worker uses the provider's supported AJAX interface. Spam validation
    # and rate limits run before a request reaches this private queue.
    return {"_subject": f"NullCorp {kind} {row['reference']}", "_template": "table",
            "_url": "https://nullcorp.dev/contact/", "_captcha": "false",
            "_replyto": fields["email"], "email": fields["email"],
            "name": fields["name"], "Request type": kind,
            "Reference": row["reference"], "message": "\n".join(lines)}


def post_formsubmit(recipient, row):
    if not EMAIL_PATTERN.fullmatch(recipient):
        raise ValueError("Configure one valid owner email for FormSubmit notifications.")
    request = Request("https://formsubmit.co/ajax/" + quote(recipient, safe="@."),
                      data=json.dumps(formsubmit_message(row), ensure_ascii=False).encode(),
                      headers={"Content-Type": "application/json; charset=utf-8",
                               "Accept": "application/json", "Origin": "https://nullcorp.dev",
                               "Referer": "https://nullcorp.dev/contact/",
                               "User-Agent": "NullCorpIntake/1.0 (+https://nullcorp.dev)"})
    try:
        with urlopen(request, timeout=20) as response:
            result = json.loads(response.read(100000))
    except HTTPError as error:
        delay = error.headers.get("Retry-After", "0")
        error.close()
        raise NotificationError("formsubmit_http_" + str(error.code), int(delay) if delay.isdigit() else 0) from None
    except (OSError, ValueError, URLError):
        raise NotificationError("formsubmit_transport_error") from None
    if not isinstance(result, dict):
        raise NotificationError("formsubmit_invalid_response")
    message = str(result.get("message", "")).lower()
    # First-use activation can arrive in an HTTP 200 response. Keep the item
    # pending until the recipient is activated rather than claim email delivery.
    if any(phrase in message for phrase in ("activat", "confirm your email", "verify your email")):
        raise NotificationError("formsubmit_activation_required", 3600)
    if result.get("success") is not True and result.get("success") != "true":
        raise NotificationError("formsubmit_not_accepted")
    # FormSubmit acknowledges acceptance without returning a provider message ID.
    # This records that acknowledgement, not proof of arrival in the mailbox.
    return "accepted:" + row["reference"]


def _send_formsubmit_pending(app):
    recipient = formsubmit_settings()
    return _send_http_pending(app, "formsubmit", lambda row: post_formsubmit(recipient, row))


def _send_http_pending(app, backend, sender):
    with app._connect() as db:
        rows = db.execute("""SELECT r.*, COALESCE(CASE WHEN d.backend=? THEN d.attempts END, 0) AS attempts,
                                    COALESCE(CASE WHEN d.backend=? THEN d.next_attempt_at END, 0) AS next_attempt_at
                             FROM requests r LEFT JOIN notification_deliveries d USING(request_id)
                             WHERE r.notified_at IS NULL ORDER BY r.created_at, r.request_id LIMIT 50""",
                          (backend, backend)).fetchall()
    sent = 0
    for row in rows:
        if row["next_attempt_at"] > time.time():
            break
        try:
            receipt = sender(row)
        except NotificationError as error:
            delay = max(error.retry_after, min(3600, 2 ** min(row["attempts"] + 1, 11)))
            with app._connect() as db:
                db.execute("""INSERT INTO notification_deliveries
                    (request_id, backend, attempts, next_attempt_at, last_error) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(request_id) DO UPDATE SET backend=excluded.backend, attempts=excluded.attempts,
                    next_attempt_at=excluded.next_attempt_at, last_error=excluded.last_error""",
                           (row["request_id"], backend, row["attempts"] + 1, time.time() + delay, error.code))
            raise
        delivered = datetime.now(timezone.utc).isoformat()
        with app._connect() as db:
            db.execute("""INSERT INTO notification_deliveries
                (request_id, backend, attempts, receipt, delivered_at) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET backend=excluded.backend, attempts=excluded.attempts,
                next_attempt_at=0, last_error='', receipt=excluded.receipt, delivered_at=excluded.delivered_at""",
                       (row["request_id"], backend, row["attempts"] + 1, receipt, delivered))
            db.execute("UPDATE requests SET notified_at = ? WHERE request_id = ?", (delivered, row["request_id"]))
        sent += 1
        if sent < len(rows):
            time.sleep(1)
    return sent


def _send_smtp_pending(app):
    """Send stored requests to the configured owner, never to arbitrary form recipients."""
    required = ["NULLCORP_SMTP_HOST", "NULLCORP_SMTP_USER", "NULLCORP_SMTP_PASSWORD",
                "NULLCORP_NOTIFY_FROM", "NULLCORP_NOTIFY_TO"]
    if any(not os.environ.get(name) for name in required):
        raise ValueError("SMTP notification settings are incomplete. No mail was sent.")
    sender, recipient = os.environ["NULLCORP_NOTIFY_FROM"], os.environ["NULLCORP_NOTIFY_TO"]
    if not EMAIL_PATTERN.fullmatch(sender) or not EMAIL_PATTERN.fullmatch(recipient):
        raise ValueError("Configure one valid notification sender and recipient.")
    sent = 0
    with app._connect() as db:
        rows = db.execute("SELECT * FROM requests WHERE notified_at IS NULL ORDER BY created_at LIMIT 50").fetchall()
    if not rows:
        return sent
    with smtplib.SMTP_SSL(os.environ["NULLCORP_SMTP_HOST"], int(os.environ.get("NULLCORP_SMTP_PORT", "465")),
                          timeout=20, context=ssl.create_default_context()) as smtp:
        smtp.login(os.environ["NULLCORP_SMTP_USER"], os.environ["NULLCORP_SMTP_PASSWORD"])
        for row in rows:
            fields = json.loads(row["payload"])
            message = EmailMessage()
            message["From"], message["To"] = sender, recipient
            message["Reply-To"] = fields["email"]
            message["Subject"] = f"NullCorp {'quote request' if row['kind'] == 'quote' else 'project brief'} {row['reference']}"
            message["Message-ID"] = f"<{row['reference']}@nullcorp.dev>"
            content = [f"Reference: {row['reference']}", f"Received: {row['created_at']}"]
            for key, value in fields.items():
                content.extend(["", key.replace("_", " ").capitalize() + ":", ", ".join(value) if isinstance(value, list) else value])
            message.set_content("\n".join(content))
            smtp.send_message(message)
            with app._connect() as db:
                db.execute("UPDATE requests SET notified_at = ? WHERE reference = ?", (datetime.now(timezone.utc).isoformat(), row["reference"]))
            sent += 1
    return sent


def backup_inbox(app):
    """Create a consistent, private owner backup without expiring submissions."""
    directory = app.database.parent / "backups"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    filename = datetime.now(timezone.utc).strftime("requests-%Y%m%dT%H%M%SZ-") + secrets.token_hex(4) + ".sqlite3"
    descriptor, temporary = tempfile.mkstemp(prefix=".backup-", dir=directory)
    os.close(descriptor)
    temporary_path = Path(temporary)
    try:
        with app._connect() as source, closing(sqlite3.connect(temporary_path)) as target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise RuntimeError("Inbox backup integrity check failed.")
        destination = directory / filename
        temporary_path.replace(destination)
        return destination
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


class QuietRequestHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        # Request paths can carry query strings. Keep them out of the intake log.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    preview = sub.add_parser("preview", help="Loopback-only local preview, including the public staged files")
    preview.add_argument("--port", type=int, default=4180)
    preview.add_argument("--booking-url", default="")
    sub.add_parser("list", help="List request references in the private owner inbox")
    show = sub.add_parser("show", help="Read a stored request locally")
    show.add_argument("reference")
    sub.add_parser("notify-pending", help="Deliver pending owner notifications through FormSubmit, Slack or SMTP")
    sub.add_parser("backup", help="Create a private, consistent inbox backup")
    sub.add_parser("status", help="Show private inbox counts and notification configuration status")
    args = parser.parse_args()
    if args.command == "preview":
        if not (PROJECT_ROOT / "_site/index.html").is_file():
            parser.error("Stage the public _site artifact before starting the preview.")
        app = configured_app(preview=True, booking_url=args.booking_url)
        app.origins = {f"http://127.0.0.1:{args.port}", f"http://localhost:{args.port}"}
        print(f"Local intake preview: http://127.0.0.1:{args.port}/", flush=True)
        print("This development server is not a production server.", flush=True)
        with make_server("127.0.0.1", args.port, app, handler_class=QuietRequestHandler) as server:
            server.serve_forever()
    elif args.command == "backup":
        print(backup_inbox(application))
    elif args.command == "status":
        with application._connect() as db:
            total = db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
            pending = db.execute("SELECT COUNT(*) FROM requests WHERE notified_at IS NULL").fetchone()[0]
        names = ["NULLCORP_SMTP_HOST", "NULLCORP_SMTP_USER", "NULLCORP_SMTP_PASSWORD", "NULLCORP_NOTIFY_FROM", "NULLCORP_NOTIFY_TO"]
        print(json.dumps({"requests": total, "pending_notifications": pending,
                          "notification_backend": os.environ.get("NULLCORP_NOTIFY_BACKEND", "smtp"),
                          "formsubmit_configured": bool(EMAIL_PATTERN.fullmatch(os.environ.get("NULLCORP_FORMSUBMIT_TO", ""))),
                          "slack_configured": bool((os.environ.get("NULLCORP_SLACK_BOT_TOKEN") or os.environ.get("HUB_SLACK_BOT_TOKEN"))
                                                   and os.environ.get("NULLCORP_SLACK_CHANNEL")),
                          "smtp_configured": all(os.environ.get(name) for name in names)}))
    elif args.command == "notify-pending":
        try:
            print(f"Sent {notify_pending(application)} owner notifications.")
        except Exception:
            print("Notifications failed. Requests remain in the private inbox for retry. Check the notification worker settings.", file=sys.stderr)
            return 1
    else:
        with application._connect() as db:
            if args.command == "list":
                for row in db.execute("SELECT reference, kind, created_at FROM requests ORDER BY created_at DESC"):
                    print(row["reference"], row["kind"], row["created_at"])
            else:
                row = db.execute("SELECT reference, kind, created_at, payload FROM requests WHERE reference = ?", (args.reference,)).fetchone()
                if row is None:
                    print("No request found with that reference.", file=sys.stderr)
                    return 1
                result = dict(row)
                result["fields"] = json.loads(result.pop("payload"))
                print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
