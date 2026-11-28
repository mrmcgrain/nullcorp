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
| `NULLCORP_NOTIFY_BACKEND` | `formsubmit` for the owner's selected email delivery after private storage. `slack` and `smtp` remain available. Set only in the private notification worker. |
| `NULLCORP_FORMSUBMIT_TO` | One fixed owner email for FormSubmit delivery. The approved destination is `hello@nullcorp.dev`. It never comes from a visitor field. |
| `NULLCORP_SLACK_CHANNEL` | Fixed owner-approved Slack channel ID, never a visitor-supplied destination. |
| `NULLCORP_SLACK_BOT_TOKEN` | Optional dedicated posting token. The reviewed VPS setup instead loads the existing `HUB_SLACK_BOT_TOKEN` into only the notification worker, without copying its value. |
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

The owner selected FormSubmit notifications to `hello@nullcorp.dev` after private VPS storage. [FormSubmit setup and verification](../docs/intake-formsubmit-notifications.md) records recipient activation, the real VPS-to-mailbox test, and the guarded worker switch. Production now uses FormSubmit. The source deployment and administrator switch succeeded, and both live form types were independently matched to their email receipts. The earlier [Slack setup and verification](../docs/intake-slack-notifications.md) remains available as a rollback record.

With FormSubmit selected, `notify-pending` sends only committed inbox rows to `https://formsubmit.co/ajax/<configured-owner-email>`. It includes the form kind, stored reference, contact details and full request, with the visitor email as Reply-To. Recipient and provider options come from server settings. No SMTP account, mail password, visitor autoresponse or public frontend FormSubmit endpoint is introduced.

FormSubmit acknowledges receipt without a provider message ID. The worker records an `accepted:NC-...` acknowledgement only for an explicit success response. An activation-required response stays queued with a one-hour delay; transport failures and throttling also retain the original submission and a durable retry schedule. The real setup test was independently matched to its Gmail message. Provider acceptance alone does not prove arrival in the mailbox. Initial activation can release a previously held copy, and retrying it can send a duplicate email. Network interruptions can also cause duplicate notifications. The private inbox still contains one idempotent request.

The public forms continue posting to the VPS. A FormSubmit outage affects notification timing while the saved request remains available privately. Already-notified Slack requests are not replayed when switching delivery backends. The FormSubmit worker loads only receiver and notification settings, without the former Slack credential file.

`notify-pending` sends up to 50 queued requests to the selected backend. Slack messages include the form kind, receipt reference, contact details and all submitted request fields as plain text. Only the configured owner channel is used. Requests are marked notified only after Slack returns a receipt for that exact channel; receipts and retry state live in `notification_deliveries`. Failures retain the request, preserve order, honor Slack's Retry-After and back off between attempts. One worker holds the notification lock. Stable message IDs reduce duplicate retries, though a crash between remote acceptance and saving its receipt can still produce a duplicate.

With optional SMTP selected, the worker sends only to the configured owner address and uses the visitor email as Reply-To. It marks receipt only after SMTP accepts the message; the same crash/retry limitation applies. Local previews and automated tests never send real messages.

Review requests in the [private Hub Submissions page](https://hub.nullcorp.dev/todo/submissions/) using the existing Hub owner login. It lists project briefs and quote requests with search, type filters and complete request details. Hub reads a private copy refreshed every minute; this receiver's database remains authoritative and FormSubmit notifications continue independently. A timestamp and stale/unavailable warning prevent a failed refresh from appearing to be an empty inbox. Terminal access below remains available for administration; no unauthenticated request-reading route is exposed.

On the VPS, an administrator can inspect references without copying the inbox into the source tree:

```bash
sudo -u nullcorp-intake env NULLCORP_INTAKE_DB=/var/lib/nullcorp-intake/requests.sqlite3 /srv/apps/nullcorp-intake/venv/bin/python /srv/apps/nullcorp-intake/current/server/intake.py list
```

The daily backup timer creates integrity-checked private SQLite snapshots. Deployment also backs up existing data before switching code. Submissions and backups are retained until the owner chooses a deletion policy. Rollback changes application code and never overwrites accepted submissions with an older database. The Slack worker drop-in loads `/etc/nullcorp-intake/notifications.env` and the existing root-private Hub bot file. The public receiver never loads that credential. SMTP remains optional and disabled unless an administrator configures its separate mail settings. No notification credentials belong in GitHub Actions or Git.

## Checks

```bash
python -m unittest discover -s /mnt/dev/23/nullcorp/server -p 'test_*.py' -v
node --check /mnt/dev/23/nullcorp/intake.js
```
