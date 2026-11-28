# Live form connection

The company website stays on GitHub Pages. Its project-brief and quote forms send
JSON over HTTPS to `https://vps.nullcorp.dev/api/intake`.

The intended request path is:

1. `nullcorp.dev` checks the required fields in the browser.
2. Nginx on the VPS accepts the request through the existing HTTPS certificate
   and forwards only the intake route to Gunicorn on `127.0.0.1:8787`.
3. The receiver checks the origin, field limits and spam trap, then commits the
   request to `/var/lib/nullcorp-intake/requests.sqlite3`.
4. It returns a reference, which the form displays as confirmation. An identical
   retry returns the original reference instead of creating another request.

The database and its backups stay outside the public website and source release.
There is no public route for listing or reading submitted requests. The owner can
read the inbox over an authenticated VPS session with administrator access:

```bash
sudo -u nullcorp-intake env NULLCORP_INTAKE_DB=/var/lib/nullcorp-intake/requests.sqlite3 \
  /srv/apps/nullcorp-intake/venv/bin/python \
  /srv/apps/nullcorp-intake/current/server/intake.py list
```

Replace `list` with `show NC-REFERENCE` to read one request. The systemd backup
timer creates consistent, private SQLite snapshots. Records and backups are not
automatically expired by this setup.

Only `https://nullcorp.dev` is allowed by the receiver's browser origin policy.
Both forms' content security policies allow connections to the exact VPS origin.
The proxy trusts forwarded client addresses only when the connection comes from
Cloudflare's published proxy networks. Those ranges came from Cloudflare's
[IPv4](https://www.cloudflare.com/ips-v4) and
[IPv6](https://www.cloudflare.com/ips-v6) HTTPS endpoints on November 28, 2026.

Email notifications are separate from accepting a request. SMTP credentials
belong in `/etc/nullcorp-intake/mail.env`, readable only by the administrator.
The notification timer retries stored requests after SMTP is configured. A form
confirmation means its request was stored; it does not claim an email arrived.

## Activation order

The shared receiver setup is maintained in `server/deploy/bootstrap.py` and the
intake CI workflow. It uses the same service account, release directory and
database for initial installation and future deployments.

1. An administrator runs the reviewed, staged receiver setup on the VPS.
2. Deploy the committed receiver release through the intake workflow.
3. Verify public HTTPS readiness, the running revision and the form origin's
   CORS preflight.
4. Publish the prepared `intakeEndpoint`, form CSP changes and refreshed config
   asset references through GitHub Pages.
5. Submit one synthetic project brief and quote in a real browser and verify
   their receipt references. Do not use customer data for deployment checks.

The administrator setup and production receiver deployment completed on November
28, 2026. [Receiver run 46178746281](https://github.com/mrmcgrain/nullcorp/actions/runs/46178746281)
passed all 18 tests and the production smoke check, activated revision
`306ad5235511b26d59bd5e2b2dbe6399aa1108c4`, and verified public HTTPS readiness,
CORS and the running service/timers.

[Pages run 46178962950](https://github.com/mrmcgrain/nullcorp/actions/runs/46178962950)
published the frontend connection from commit
`261588838734c17535ca8eebe916738ce15491a0`. The live config matches that commit;
both form pages permit the VPS origin and load the refreshed config URL.

Both forms passed actual browser submissions using clearly marked synthetic
requests on November 28, 2026:

| Form | Response | Receipt |
| --- | --- | --- |
| Project brief | HTTP 201 | `NC-C55BE133035A635C` |
| Quote request | HTTP 201 | `NC-6B4CB4297EAD13B5` |

Both displayed and focused their confirmation, with zero browser errors or
warnings. Empty required fields correctly focused the missing name on the
project-brief form. Public inbox, database and server-source paths returned 404.
The receiver was active with zero restarts and both maintenance timers active.
SMTP remains unconfigured, so no notification mail was sent.

Browser receipt responses verify the receiver's storage-before-confirmation
contract. This SSH session did not independently query the production database.
The prior isolated VPS test independently verified both stored rows and a
consistent private backup. Local test evidence is saved under
`output/playwright/live-forms-f291-verification.json`; it is excluded from Pages.
