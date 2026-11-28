# Private form receiver

The public site stays static. `intake.py` accepts project briefs and quote requests through `POST /api/intake` and stores them in a private SQLite inbox before confirming receipt. It has no public endpoint for reading requests. The GitHub Pages artifact excludes this directory, its tests, and all runtime data.

The chosen architecture keeps the website on GitHub Pages and runs this receiver at `https://vps.nullcorp.dev/api/intake`. The separate GitHub Actions pipeline and one-time VPS setup are documented in [intake CI/CD](../docs/intake-cicd.md). Public forms must be connected only after that receiver passes its live checks. The consultation embed uses the public Google appointment-schedule URL. Neither browser setting contains credentials.

## Local review

Use Python 3.10 or newer. The receiver uses the standard library and has no local installation step. Stage the public files with the allowlist in `.github/workflows/pages.yml`, then run:

```bash
NULLCORP_INTAKE_DB=/tmp/nullcorp-intake-review/requests.sqlite3 python /mnt/dev/23/nullcorp/server/intake.py preview
```

Open `http://127.0.0.1:4180/`. This loopback preview serves only `_site`, supplies a preview-only contact configuration, and enables the forms against the local receiver. It does not change the public integration settings or send mail. Use synthetic details for testing.

The development server is for local review. Use a production WSGI server and HTTPS reverse proxy for deployment. Production WSGI entry point: `server.intake:application`. Serve public files from `_site` and proxy only `/api/intake` and `/api/health` to the receiver. GitHub Pages cannot run this Python process. Keeping the static site on Pages requires a separately routed receiving endpoint and an explicit CSP `connect-src` addition for its exact origin.

## Production configuration

Keep environment settings in a private service configuration outside `_site` and Git. The receiver does not load a repository `.env` file.

| Variable | Purpose |
| --- | --- |
| `NULLCORP_INTAKE_DB` | Absolute path to the private inbox database, outside the public web root. Default is the service user's `~/.local/share/nullcorp-intake/requests.sqlite3`. |
| `NULLCORP_ALLOWED_ORIGINS` | Comma-separated exact frontend origins. Default is `https://nullcorp.dev`. |
| `NULLCORP_TRUST_LOCAL_PROXY` | Set to `1` only behind a loopback reverse proxy that overwrites `X-Real-IP` with the connection address. |
| `NULLCORP_SMTP_HOST`, `NULLCORP_SMTP_PORT` | SMTP-over-TLS server for owner notifications. Default port is 465. |
| `NULLCORP_SMTP_USER`, `NULLCORP_SMTP_PASSWORD` | Private notification-mail credentials. |
| `NULLCORP_NOTIFY_FROM`, `NULLCORP_NOTIFY_TO` | One sender and one owner inbox address. These are server settings, not visitor-supplied destinations. |

The database file is created with mode `0600` and a newly created data directory with mode `0700`. Keep backups private and outside the public artifact. No client IP or user-agent is stored with the lead. Requests are limited to 32 KiB, validated on the server, and restricted by origin. Ten attempts per hour are allowed per connection address, tracked in process memory. Use one process for that limit or enforce a shared limit at the proxy before scaling out. CORS is a browser restriction and is not a spam-authentication mechanism.

Production uses one Gunicorn process with four threads, a dedicated `nullcorp-intake` account, and `/var/lib/nullcorp-intake/requests.sqlite3`. Readiness opens the inbox and reports the active Git revision without exposing submission data. The proxy trusts client-IP headers only from Cloudflare's documented proxy ranges. Refresh those ranges when Cloudflare changes them.

The reverse proxy should enforce a 32 KiB body limit, a request-body timeout, request-rate limits, and HTTPS. Configure trusted proxy addresses before relying on visitor IP rate limits. Run the service as its own unprivileged user and configure database backups and a retention policy before launch.

The visitor's request ID makes retries idempotent. An identical retry returns the original reference; changed content with the same ID is rejected. A delivery error leaves the visitor's entered details intact. A successful response means the inbox has stored the request. It does not claim an email has arrived.

The browser sends JSON with `kind`, a version-4 UUID `requestId`, and `fields`. It expects a successful response containing `{"ok": true, "reference": "NC-..."}`. Choosing a hosted form provider instead of this receiver requires adapting that request/response contract in `intake.js`, as well as configuring its endpoint and CSP origin.

## Owner inbox and notifications

Set the same `NULLCORP_INTAKE_DB` path as the service, then use the local commands:

```bash
python /mnt/dev/23/nullcorp/server/intake.py list
python /mnt/dev/23/nullcorp/server/intake.py show NC-REFERENCE
python /mnt/dev/23/nullcorp/server/intake.py notify-pending
```

`notify-pending` sends up to 50 pending requests through the configured SMTP server. Schedule it with an owner-controlled service timer after the delivery choice is confirmed. It sends notifications only to the configured owner address. Visitor addresses are used only for `Reply-To`. The command marks a request notified after SMTP accepts the message. A crash between SMTP acceptance and marking can cause a duplicate notification on retry; the request reference stays the same. No email is sent by the local preview or tests.

Review the inbox locally over SSH or another authenticated owner connection. Do not add an unauthenticated web route that exposes submissions. A web inbox can be added to the existing private Hub as a separate integration if requested.

On the VPS, an administrator can inspect references without copying the inbox into the source tree:

```bash
sudo -u nullcorp-intake env NULLCORP_INTAKE_DB=/var/lib/nullcorp-intake/requests.sqlite3 /srv/apps/nullcorp-intake/venv/bin/python /srv/apps/nullcorp-intake/current/server/intake.py list
```

The daily backup timer creates integrity-checked private SQLite snapshots. Deployment also backs up existing data before switching code. Submissions and backups are retained until the owner chooses a deletion policy. Rollback changes application code and never overwrites accepted submissions with an older database. SMTP remains optional and disabled until an administrator creates `/etc/nullcorp-intake/mail.env` with the documented notification settings. No SMTP values belong in GitHub Actions or Git.

## Checks

```bash
python -m unittest discover -s /mnt/dev/23/nullcorp/server -p 'test_*.py' -v
node --check /mnt/dev/23/nullcorp/intake.js
```
