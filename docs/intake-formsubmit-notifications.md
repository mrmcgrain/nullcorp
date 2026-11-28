# FormSubmit notifications after private intake storage

The owner selected FormSubmit delivery to `hello@nullcorp.dev` on November 28, 2026. Both public forms continue posting to the existing private VPS receiver. The receiver commits the request and returns its reference; the separate notification worker later sends the stored request through FormSubmit.

The reviewed source is deployed at `b140939f0f1e1b72d06724badca8749a0daa4d50`, and the administrator switch succeeded. Production FormSubmit notifications to `hello@nullcorp.dev` are active and independently verified for both form types. This change does not modify the booking schedule, public form destinations, frontend CSP, DNS, Hub application, or Hub's notification worker.

## Verified preparation

- The recipient was activated using the FormSubmit confirmation email sent to `hello@nullcorp.dev`. The activation URL is a private one-time link and is excluded from source, evidence and records.
- A synthetic project brief was stored in a separate private VPS validation inbox before contacting FormSubmit. Its reference is `NC-F76EF15D94770C40`. The production intake inbox was not used or changed by this validation.
- FormSubmit first returned an activation-required response. The queue retained the request and left its notification status pending. After activation, the same stored request was accepted with acknowledgement `accepted:NC-F76EF15D94770C40`.
- Gmail independently received the matching subject, recipient, reference and synthetic request content. Verified message ID: `1a223ce7cebaa9a6`. The provider's DKIM/DMARC authentication passed. The setup produced a held copy on activation and an explicit retry copy. Both were synthetic.
- Gmail initially classified the two test copies as Spam. They were moved to Inbox without adding a global spam filter or changing account protections. Future mailbox classification is not guaranteed.
- Receiver and setup tests cover failed/ambiguous responses, activation backoff, HTTP rate limits, fixed owner destinations, prior-receipt preservation, bundle validation and mailbox-proof requirements. A real Gunicorn smoke test verifies storage, receipts, retries, CORS, private routes and backups.

The local nonsecret staging record is `output/formsubmit-setup-20261128T201518Z-7cad9292/`. The three uploaded activation files passed SHA-256 comparison. The setup script hash is `0d756c0af23b451e9f58515f61cf5010fd28615ff2bb3a93172fba6b41c55cc9`. Its initial non-mutating VPS check passed before source publication; the post-deployment check now confirms the reviewed FormSubmit receiver is active, with no settings changed by the check. Runtime validation data remains outside Git under the administrator's private data directory on the VPS. No customer data, mail password, API token or one-time confirmation link is packaged.

## Production acceptance

Verified November 28, 2026, after the administrator ran the staged switch:

| Form type | Production receipt | Verified email |
| --- | --- | --- |
| Project brief | `NC-CE32445B3DEAAC7B` | Gmail message `1a223e325c6589c0`, received in Inbox at 20:40:10 UTC |
| Quote request | `NC-DED023AFEE8F7E1C` | Gmail message `1a223e31de89c1b6`, received in Inbox at 20:40:13 UTC |

Both actual production API submissions returned HTTP 201 with the correct website CORS origin. The independently read email bodies matched their references, form kinds and verification tag `fs-live-1fa7846d`. These are synthetic verification records, not customer requests. The production tests reached Inbox without another label change.

The administrator report confirms the four existing requests were preserved when switching the worker. Configuration and a consistent SQLite backup are at `/srv/apps/nullcorp-intake/setup-backups/formsubmit-20261128T203755Z`. The receiver is active; the notification worker reports success/exit 0 with its condition passing, and the minute timer is active. Its environment-file bindings include only receiver and notification settings, without Slack or SMTP credential files. The evidence is `output/formsubmit-setup-20261128T201518Z-7cad9292/production-acceptance.json`.

## Production settings

The worker needs these private server settings:

```ini
NULLCORP_NOTIFY_BACKEND=formsubmit
NULLCORP_FORMSUBMIT_TO=hello@nullcorp.dev
```

The runtime supports Slack and SMTP for rollback. The FormSubmit configuration replaces the intake worker's Slack drop-in with `server/ops/nullcorp-intake-notify-formsubmit.conf`. It resets worker environment-file bindings to the receiver and notification settings only. The public receiver never loads notification credentials. Existing Hub bot credentials are neither copied nor changed.

FormSubmit accepts only a server-configured destination. Visitor fields cannot supply `_cc`, a webhook, alternate recipients or provider settings. Notifications use FormSubmit's supported AJAX interface, a fixed contact-page identity and a plain request summary. The queue has no interactive CAPTCHA; the existing receiver validates input, origins, honeypots, body size and rate limits before saving it. If the provider refuses a request, the worker retains it and backs off.

## Reviewed rollout

Source publication is complete in [commit b140939](https://github.com/mrmcgrain/nullcorp/commit/b140939f0f1e1b72d06724badca8749a0daa4d50). The [receiver run](https://github.com/mrmcgrain/nullcorp/actions/runs/46186659949) and [Pages run](https://github.com/mrmcgrain/nullcorp/actions/runs/46186660235) succeeded. Public readiness and the staged source-hash check both confirm the new receiver is active.

1. Commit and push the scoped FormSubmit source changes when explicitly authorized. The existing intake workflow tests and deploys the new receiver while preserving the private inbox. Its currently configured Slack backend remains working during that code deployment.
2. Run the staged, hash-verified `enable_formsubmit.py --apply` as the VPS administrator after the reviewed source is active. The exact staged path and hashes are in the local staging record. The helper's default invocation checks the bundle without changing settings.
3. The helper checks the VPS identity, immutable source hash, activated recipient proof and existing worker configuration. It backs up the current settings and a consistent SQLite copy before stopping the notification jobs. It changes only the intake notification worker, starts it and its timer, and confirms that every prior request's immutable fields remain unchanged. A failure restores the previous worker settings without rolling back the inbox.
4. Production acceptance is complete as recorded above: both form types were submitted through the live receiver, and their stored receipt references were independently matched to their actual emails. No frontend code changed in this backend integration; the existing public form UI was preserved.

The operator SSH connection is `mmcgrain@2.24.215.188` with the existing dedicated key and pinned host verification. Sudo requires interactive administrator authentication. No SSH authorization, sudo policy or application access permission needs to change. Production activation requires the existing restricted deployment workflow followed by this one-time administrator configuration step.

After the reviewed source deployment passes, the prepared administrator command is:

```bash
sudo python3 /home/mmcgrain/nullcorp-intake-formsubmit-setup/20261128T201518Z-7cad9292/activation/enable_formsubmit.py --apply
```

Running it before the reviewed source is deployed refuses the switch without changing worker settings. The helper checks the installed Slack drop-in against the reviewed repository template before replacing it. The normal operator could not read that administrator-protected drop-in directly; no permission bypass was attempted. The administrator helper performs the actual byte comparison under the deployment lock.

The setup retains all prior submissions and delivery receipts. Existing already-notified Slack requests are not resent as email. Backups and submissions keep the current no-automatic-deletion policy.

## Provider behavior

[FormSubmit's documentation](https://formsubmit.co/documentation) describes AJAX submissions and the supported subject, reply-to, template and source-URL fields. Its [activation help](https://formsubmit.co/help) explains recipient confirmation and held submissions. FormSubmit may retain submitted notification copies in its own archive for 30 days. The private VPS inbox remains the company's durable record.

Notification retries have at-least-once semantics. FormSubmit has no idempotency receipt API in this integration, so an interruption after remote acceptance can produce a duplicate email. References make those copies identifiable. A customer request is never removed or overwritten because an email attempt fails.
