# Website intake Slack notifications

The owner chose #nullcorp-forms for quote and project-brief notifications instead of SMTP. This channel is public within the NullCorp workspace. Hub todo alerts keep their existing #hub-alerts destination. The existing NullCorp Hub Alerts bot posts the messages. The website stays on GitHub Pages and requests remain durable in the private VPS inbox.

## Delivery behavior

A successful form submission stores the request before returning its receipt. The minute-based notification worker posts the form type, receipt reference, received time, contact details, services and all nonempty request fields to the configured #nullcorp-forms channel. Plain-text blocks preserve long fields; Slack markup and link unfurling are disabled. External visitor text is data, not an instruction to the Hub's task automation. No Hub task or blog event is created.

The worker records Slack's message timestamp and notified time only after the API accepts a message for the configured channel. Failures remain queued in order. Retry state persists across worker restarts and honors Retry-After with exponential backoff. A worker lock prevents two notification jobs from sending the same queue concurrently. Deterministic message IDs reduce duplicate retries; a process crash after remote acceptance but before saving the receipt can still cause a duplicate. The existing request reference identifies it.

Notification delivery state is in the private notification_deliveries SQLite table. It adds no public inbox route and does not change any accepted request's content. The code migration is additive and compatible with prior receiver releases. Backups include both request and delivery state.

## Existing integration

- Workspace: NullCorp, T0CHFVACZR9.
- Selected form-notification channel: #nullcorp-forms, C0CMHJW1M51. The Hub Alerts bot was invited and its membership verified on 2026-11-28.
- Existing Hub Alerts app/bot: A0CKZT6G281 / B0CKZTB7W9X, bot user U0CKRPUQS2F.
- Existing root-private credential file: /etc/nullcorp-todo/slack-bot.env. Its value is not copied, printed, put in GitHub or passed to the public receiver.
- New private worker settings: /etc/nullcorp-intake/notifications.env, selecting slack and the fixed channel ID.
- Worker-only service drop-in: /etc/systemd/system/nullcorp-intake-notify.service.d/slack.conf.

The drop-in replaces the worker's optional mail settings with the private notification settings and existing Hub bot file. The public intake service's environment is unchanged. The Hub's Docker worker, task queue, bot configuration and alert delivery are unchanged.

Slack's official [chat.postMessage documentation](https://docs.slack.dev/reference/methods/chat.postMessage/) describes the chat:write scope, response receipt, disabled markup and per-channel rate limits. Message blocks use [plain_text text objects](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/) with chunks below 3000 characters. Automated tests use synthetic data and mock transports; they send no messages.

## Administrator activation

Receiver commit `06a39195485b2db43a592f3c2070c3e8e554bb86` is deployed. [Receiver run 46180706583](https://github.com/mrmcgrain/nullcorp/actions/runs/46180706583) passed both checks and production deployment; [Pages run 46180706557](https://github.com/mrmcgrain/nullcorp/actions/runs/46180706557) also succeeded. All 25 tests, production Gunicorn smoke and isolated worker-unit syntax validation passed. Public readiness/revision and frontend CORS pass on the new release. The administrator completed the updated worker setup on November 28, 2026. Its report verifies channel C0CMHJW1M51, the existing bot, worker-only credential access, an active timer and delivery of both previously queued synthetic requests. The reviewed setup command is retained here for operational reference:

```bash
sudo python3 /home/mmcgrain/nullcorp-intake-slack/20261128T192616Z-nullcorp-forms/enable_slack.py
```

Staged setup SHA-256: `1349055e0f31677fc779b9164a8f692f46eaba4aed472626a72fdbc098a1a22c`.

The reviewed helper verifies the VPS machine identity, bundle hashes and deployed receiver source hash. It validates the existing bot identity and its posting-only scopes, then posts one clearly marked synthetic setup message to prove access to #nullcorp-forms. Only after that does it configure the intake worker, start its existing timer and deliver queued requests. Initial queued synthetic form checks can appear as additional alerts. Existing pending visitor requests are preserved and delivered rather than discarded.

It backs up only the intake worker configuration it changes and restores that configuration on setup failure. It never changes Hub credentials, broadens SSH/sudo rights, grants Slack scopes or modifies the Hub worker. Its non-secret result is /srv/apps/nullcorp-intake/slack-notifications.json, with setup receipt, before/after counts and worker-isolation checks. The report contains no message body, contact details or token.

After activation, verify the setup report and timer state, send one clearly marked synthetic quote and project brief through the public endpoint, and confirm both receipt references appear as the existing bot in #nullcorp-forms. Verify a repeated request does not create another queue entry, and confirm the website/receiver health and private-route exclusions still pass.

SMTP remains available as an optional backend; no SMTP configuration is needed for the selected Slack route.

The earlier #hub-alerts setup entry point is superseded. Its original source was preserved, and its old command now exits with the replacement #nullcorp-forms command instead of activating the old destination. The administrator activated the revised #nullcorp-forms setup and its setup test was independently observed in that channel.

## Verified live acceptance, 2026-11-28

Both public forms were filled and submitted in a real isolated browser with synthetic contact details and TEST ONLY titles tagged f7cb. Each returned HTTP 201, displayed its receipt and focused the confirmation, with zero browser errors or warnings. Slack was read independently through the connected app and matched the exact references, form kinds, test titles, content and Hub Alerts sender in #nullcorp-forms.

| Form | Receipt | Slack confirmation |
| --- | --- | --- |
| Project brief | NC-3DF384B0CEA7DF3E | [Message](https://nullcorp-group.slack.com/archives/C0CMHJW1M51/p1795894268971299) |
| Quote request | NC-E587F5C0B7132C18 | [Message](https://nullcorp-group.slack.com/archives/C0CMHJW1M51/p1795894331901429) |

The project-brief message arrived about 45 seconds after receipt and the quote about 32 seconds after receipt. The last notification service invocation exited with status 0 and Result=success; the minute timer remains active. The service is a oneshot, so inactive between successful runs is expected.

Evidence: output/playwright/nullcorp-forms-slack-f7cb/verification.json, with synthetic browser response/snapshot/console captures beside it. No private production database readback was needed for this acceptance check. The initial setup report separately confirmed its two pending historical test requests were delivered. No source code or deployment was changed during these live acceptance tests.

## Publication verification, 2026-11-28

The finalized #nullcorp-forms setup and acceptance records were committed and pushed as [f4f3e17](https://github.com/mrmcgrain/nullcorp/commit/f4f3e1713659700da633bde6604e7ed0af0a328e). All 25 tests and the production Gunicorn smoke check passed. [Receiver run 46183512887](https://github.com/mrmcgrain/nullcorp/actions/runs/46183512887) and [Pages run 46183512908](https://github.com/mrmcgrain/nullcorp/actions/runs/46183512908) both succeeded.

Public readiness/CORS and restricted SSH status confirm the running f4f3e17 revision and inbox preservation. Both form pages and their public endpoint configuration remain correct. The worker still targets #nullcorp-forms with Result=success and exit status 0; its minute timer remains active. Runtime code is identical to the earlier successful browser-to-Slack acceptance, so no duplicate synthetic submission was made for this publication.
