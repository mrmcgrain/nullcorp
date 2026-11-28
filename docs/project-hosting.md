# Projects host and legacy routing

Updated November 28, 2026. The owner explicitly requested moving the remaining demos and standalone apps off receptionist, and clarified that receptionist is for the main Ava/Frontdesk app, not Ava First 72.

## Canonical addresses

| Project | Current address | Old path on receptionist | Redirect |
|---|---|---|---|
| Black Pearl Massage | https://projects.nullcorp.dev/black-pearl-massage/ | /demos/black-pearl-massage/ | 301 |
| Item Value | https://projects.nullcorp.dev/item-value/ | /item-value/ | 308 |
| LeadDash | https://projects.nullcorp.dev/leads-dashboard/ | /leads-dashboard/ | 308 |
| Ava First 72 | https://projects.nullcorp.dev/ava-first-72/ | /ava-first-72/ | 308 |
| Standalone voice-agent preview | https://projects.nullcorp.dev/voice-agent/ | /newapp/ | 308 |

Phoenix remains at https://projects.nullcorp.dev/phoenix-heat-treating/. The main Ava application remains at https://receptionist.nullcorp.dev/app/. Old app paths, suffixes and queries redirect. The 308 responses preserve API request methods and bodies. Browser clients should open their new addresses and authenticate there.

The existing POST billing callback handler at https://receptionist.nullcorp.dev/newapp/api/billing/webhook retains a narrow compatibility proxy to its original handler. Browser requests to that old callback path redirect. No payment event was sent or changed. The unrelated Keyboard Rescue APK now uses the same /downloads/ filename under projects; its old link redirects. The main Ava marketing-video asset remains a main Ava asset.

## Runtime configuration

- Main Nginx files: /etc/nginx/sites-available/nullcorp-projects and /etc/nginx/sites-available/ai-receptionist. The main Ava proxy block and Phoenix route are preserved.
- First 72 retains the same HTTP Basic gate and htpasswd file through the existing /etc/nginx/snippets/ava-first-72.conf include, now used only in the projects HTTPS host.
- Public service settings are isolated from original credential files. /etc/nullcorp-projects/ava-first-72.env sets AVA_PUBLIC_ORIGIN; item-value-doc-app.env sets PUBLIC_BASE_URL; voice-agent.env sets DEMO_ORIGIN and BASE_PATH=/voice-agent. Each is appended through its service's 99-projects-host.conf drop-in.
- Only ava-first-72.service, item-value-doc-app.service and voice-agent.service were restarted. Black Pearl and LeadDash retain their existing upstream processes; no app source or database was migrated.
- Original environment files were unchanged. Source releases and model configuration were retained. API providers, live voice conversations, appraisals, lead searches, appointments and payments were not exercised by this change.

## Checked activation

Maintained source: deployment/migrate_project_hosts.py. Reviewed staged bundle: /srv/apps/nullcorp-project-hosts/20261128T185605Z/. apply.py SHA-256: 3f57b0a61fa175f43dff6b312f1d3fd73b7c8d66cbdddb6fb70e27441b14b890. plan.json SHA-256: be43d318a1b1b11faad07841dca2b01b3e26bd8ea7ac64a4ffd4bf828b1bb5a5.

The administrator ran the staged helper successfully. It checks the host identity and exact inspected Nginx inputs, backs up both configurations, installs new routes/origins, verifies destinations and private gates, then enables legacy redirects. The existing projects certificate was reused; no DNS or certificate issuance was needed. On failure it restores only its own configurations and origin drop-ins and restarts the affected apps.

Verification includes 26 isolated real-Nginx routing/auth/method/body checks, the existing Black Pearl static checks, Ava origin acceptance/rejection in an isolated app, ten VPS source/privacy/receiver tests, and production document/API/auth/redirect checks. Public verification covers Black Pearl's 22 files, 15 GET/HEAD redirect forms plus four POST method-preserving checks, and existing First 72 credentials at the new origin. LeadDash configuration and Python source still return 404; voice owner/API access and wrong-origin checks remain enforced.

The expected shared VPS deployment profile was absent on the rebuilt host, so no installed profile could be updated. Source deployment profiles and workflow health URLs are updated separately; this migration did not reconnect pre-existing CI SSH authorization. URL/config-only application metadata commits skip application redeployment after the checked administrator activation. Current deployed app revisions remain the prior working revisions.

Evidence: output/other-demos-migration/. The company Projects/homepage entry and existing demo hub are updated after target verification. Private apps retain their existing gates rather than being presented as publicly usable website demos.

## Recovery

Backup directory: /srv/apps/nullcorp-project-hosts/20261128T185605Z/applied-20261128T185846Z. It contains the pre-change Nginx files. Original credential files were not edited or copied into project records.

Before reversal, inspect for subsequent changes. Restore only the relevant old location blocks and remove only the matching 99-projects-host.conf drop-ins and public origin files introduced by this migration. Run systemctl daemon-reload, restart the same three services and validate Nginx before reload. Verify the old pages and gates. Preserve databases, uploads, runtime credentials, other routes and any later user edits.
