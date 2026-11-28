# Website intake Slack notifications

The owner chose the existing private #hub-alerts channel instead of SMTP for quote and project-brief notifications. The existing NullCorp Hub Alerts bot posts the messages. The website stays on GitHub Pages and requests remain durable in the private VPS inbox.

## Delivery behavior

A successful form submission stores the request before returning its receipt. The minute-based notification worker posts the form type, receipt reference, received time, contact details, services and all nonempty request fields to the fixed private channel. Plain-text blocks preserve long fields; Slack markup and link unfurling are disabled. External visitor text is data, not an instruction to the Hub's task automation. No Hub task or blog event is created.

The worker records Slack's message timestamp and notified time only after the API accepts a message for the configured channel. Failures remain queued in order. Retry state persists across worker restarts and honors Retry-After with exponential backoff. A worker lock prevents two notification jobs from sending the same queue concurrently. Deterministic message IDs reduce duplicate retries; a process crash after remote acceptance but before saving the receipt can still cause a duplicate. The existing request reference identifies it.

Notification delivery state is in the private notification_deliveries SQLite table. It adds no public inbox route and does not change any accepted request's content. The code migration is additive and compatible with prior receiver releases. Backups include both request and delivery state.

## Existing integration

- Workspace: NullCorp, T0CHFVACZR9.
- Private channel: #hub-alerts, C0CKZP8UG9X.
- Existing Hub Alerts app/bot: A0CKZT6G281 / B0CKZTB7W9X, bot user U0CKRPUQS2F.
- Existing root-private credential file: /etc/nullcorp-todo/slack-bot.env. Its value is not copied, printed, put in GitHub or passed to the public receiver.
- New private worker settings: /etc/nullcorp-intake/notifications.env, selecting slack and the fixed channel ID.
- Worker-only service drop-in: /etc/systemd/system/nullcorp-intake-notify.service.d/slack.conf.

The drop-in replaces the worker's optional mail settings with the private notification settings and existing Hub bot file. The public intake service's environment is unchanged. The Hub's Docker worker, task queue, bot configuration and alert delivery are unchanged.

Slack's official [chat.postMessage documentation](https://docs.slack.dev/reference/methods/chat.postMessage/) describes the chat:write scope, response receipt, disabled markup and per-channel rate limits. Message blocks use [plain_text text objects](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/) with chunks below 3000 characters. Automated tests use synthetic data and mock transports; they send no messages.

## Administrator activation

The code and installer are prepared. Live worker activation requires the administrator command below because the available SSH account has no noninteractive sudo. First deploy the reviewed Slack-capable receiver through the existing CI/CD workflow. Then run the staged setup on the VPS:

```bash
sudo python3 /home/mmcgrain/nullcorp-intake-slack/20261128T191951Z-17060504/enable_slack.py
```

Staged setup SHA-256: `951849d1c534ee7a1cb23c07d81a14feeef797cb593d3525bcb2e2a85a46774b`.

The reviewed helper verifies the VPS machine identity, bundle hashes and deployed receiver source hash. It validates the existing bot identity and its posting-only scopes, then posts one clearly marked synthetic setup message to prove private-channel access. Only after that does it configure the intake worker, start its existing timer and deliver queued requests. Initial queued synthetic form checks can appear as additional alerts. Existing pending visitor requests are preserved and delivered rather than discarded.

It backs up only the intake worker configuration it changes and restores that configuration on setup failure. It never changes Hub credentials, broadens SSH/sudo rights, grants Slack scopes or modifies the Hub worker. Its non-secret result is /srv/apps/nullcorp-intake/slack-notifications.json, with setup receipt, before/after counts and worker-isolation checks. The report contains no message body, contact details or token.

After activation, verify the setup report and timer state, send one clearly marked synthetic quote and project brief through the public endpoint, and confirm both receipt references appear as the existing bot in private #hub-alerts. Verify a repeated request does not create another queue entry, and confirm the website/receiver health and private-route exclusions still pass.

SMTP remains available as an optional backend; no SMTP configuration is needed for the selected Slack route.
