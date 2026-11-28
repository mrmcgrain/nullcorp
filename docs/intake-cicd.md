# Intake CI/CD

The public site stays on GitHub Pages. The private Python receiver runs on the existing VPS at `https://vps.nullcorp.dev/api/intake`. This avoids a website migration and uses the VPS's existing certificate. If the static files later move to Hostinger under the same `nullcorp.dev` origin, the receiver URL and CORS configuration can stay the same. Hostinger's current [language support documentation](https://www.hostinger.com/support/which-programming-languages-and-frameworks-are-supported-at-hostinger/) places Python applications on VPS hosting.

## Workflows

- `.github/workflows/pages.yml` continues publishing the public allowlist to GitHub Pages. It excludes server code, records, databases and Hub.
- `.github/workflows/intake-vps.yml` runs receiver tests, deployment tests and a real Gunicorn smoke test on relevant pull requests and main pushes. The smoke test uses a disposable synthetic inbox and sends no email.
- Successful checks on `main` can deploy the receiver through the `intake-production` environment. That environment admits only the `main` branch. Manual dispatch is also supported. Pull requests never receive deployment access.
- `INTAKE_DEPLOY_ENABLED` must be `true` to enable production deployment. It was enabled after the administrator completed setup on November 28, 2026.

The runner packages only the committed `server/intake.py`, `server/gunicorn.conf.py` and `server/requirements.lock`, with a revision and SHA-256 manifest. The fixed server-side entry point rejects paths outside that list, links, duplicates, mismatched hashes and dependency changes that an administrator has not installed. A release key cannot change service units, Nginx settings, secret files or arbitrary server paths.

Published in commit `5b3f833ccfb8e443bf14c181bc6fcfd8ddb45721`. The [first GitHub Actions run](https://github.com/mrmcgrain/nullcorp/actions/runs/46177799262) passed all checks; its production deployment job was intentionally skipped while `INTAKE_DEPLOY_ENABLED=false`. The [Pages run](https://github.com/mrmcgrain/nullcorp/actions/runs/46177799199) also succeeded. Eighteen local tests, real Gunicorn smoke, actionlint, isolated Nginx validation and committed-release packaging/extraction passed. That initial run established CI readiness before server setup. The successful production deployment and live form acceptance are recorded below.

Deployment stops the receiver and its maintenance jobs, backs up the private SQLite inbox, switches the current-code symlink, starts the receiver, and checks readiness and existing-row preservation. It then starts the maintenance timers. GitHub also verifies public HTTPS, the exact running revision, CORS and the service process. Failure restores the previous code while retaining the current inbox. If the first deployment fails public verification, it stops the new service because there is no previous code to restore.

## One-time administrator setup

The SSH account available to Codex is `mmcgrain`; sudo requires interactive authentication. The tested setup bundle must be run by the administrator once. It includes the reviewed bootstrap, service units, deployment entry point, public deployment key and hash-pinned Gunicorn wheel. It verifies the inspected machine identity and every bundle file before changing the server. The setup record lists its exact staged path and SHA-256.

Staged on 2026-11-28 at `/home/mmcgrain/nullcorp-intake-setup/20261128T184637Z-05f3b67f/`. The upload's 11 files passed SHA-256 comparison. Bootstrap SHA-256: `d5d24b33544564b4a9e1ec9ca74662406d115e0c9ad5b2ce627eccf7cba144a5`. The administrator completed this setup successfully on November 28, 2026:

```bash
sudo python3 /home/mmcgrain/nullcorp-intake-setup/20261128T184637Z-05f3b67f/server/deploy/bootstrap.py --public-key /home/mmcgrain/nullcorp-intake-setup/20261128T184637Z-05f3b67f/deploy_key.pub
```

The bootstrap creates dedicated runtime and deployment accounts, installs root-owned code-release tooling, installs the pinned runtime without external downloads, and adds only the receiver locations to the existing `vps.nullcorp.dev` TLS server. It validates Nginx and sudoers before reload and preserves setup backups. It does not change DNS, the SSH daemon or any other application's routes.

The CI key is restricted to the fixed receiver deploy/status/rollback command. Its dedicated account has a sudo rule for that root-owned entry point only. The normal administrator's sudo policy remains unchanged. The runtime account has no login shell and cannot modify code, the virtual environment or server settings.

GitHub Actions secrets are `INTAKE_VPS_DEPLOY_KEY` and `INTAKE_VPS_KNOWN_HOSTS`. The host key is taken through an already authenticated SSH session and matched against local known_hosts. Private key material stays outside the repository. No password or mail credential is needed in CI.

Production was enabled and receiver run [46178746281](https://github.com/mrmcgrain/nullcorp/actions/runs/46178746281) successfully deployed revision `306ad5235511b26d59bd5e2b2dbe6399aa1108c4`, including public HTTPS/CORS and running-process/timer verification. The commands for enabling and manually dispatching the workflow are:

```bash
GH_CONFIG_DIR=/home/null/.config/gh gh variable set INTAKE_DEPLOY_ENABLED --repo mrmcgrain/nullcorp --body true
GH_CONFIG_DIR=/home/null/.config/gh gh workflow run intake-vps.yml --repo mrmcgrain/nullcorp --ref main
```

That production run completed successfully. Frontend commit `2615888` then connected the verified endpoint and the two form CSPs; Pages run 46178962950 succeeded. Both public forms subsequently returned HTTP 201 and confirmation references in real browser tests. Future rollout changes must continue verifying the receiver before enabling frontend traffic. The public site remains on Pages.

## Service layout

| Path | Purpose |
| --- | --- |
| `/srv/apps/nullcorp-intake/releases/<commit>/` | Versioned runtime source |
| `/srv/apps/nullcorp-intake/current` | Current runtime source symlink |
| `/srv/apps/nullcorp-intake/venv/` | Administrator-installed pinned runtime |
| `/srv/apps/nullcorp-intake/backups/` | Private pre-deployment SQLite backups |
| `/srv/apps/nullcorp-intake/setup-backups/` | Private server-configuration backups |
| `/etc/nullcorp-intake/receiver.env` | Root-private receiver settings |
| `/etc/nullcorp-intake/deployment.json` | Administrator-approved dependency hash |
| `/etc/nullcorp-intake/mail.env` | Optional root-private SMTP settings, absent by default |
| `/var/lib/nullcorp-intake/requests.sqlite3` | Durable private submission inbox |
| `/var/lib/nullcorp-intake/backups/` | Daily integrity-checked backups |
| `/usr/local/libexec/nullcorp-intake-release` | Root-owned restricted deployment entry point |

The receiver listens only at `127.0.0.1:8787`. Nginx exposes `/api/intake` and `/api/intake/health`, with body/time/rate limits and no request access log. The public health response contains only success and the active revision. The source, database and inbox-reading commands have no public routes.

SMTP notifications remain disabled until the owner configures mail delivery. Accepted requests remain in the private inbox. Daily backups and submissions currently have no automatic deletion policy. New Python dependencies require an administrator to review and re-run setup before CI will accept the new dependency lock hash.
