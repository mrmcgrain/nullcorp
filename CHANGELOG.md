# Changelog

## Unreleased

- 2026-11-28: Removed Black Pearl Massage from the homepage, Projects page and website discovery metadata.

- 2026-11-28: Documented browser access to saved website requests through the separate private Hub Submissions page. The Hub implementation is deployed in its own repository, with six preserved requests, a minute-refreshed private copy and existing owner authentication. Website intake storage and FormSubmit delivery remain independent.

- 2026-11-28: Added FormSubmit notifications after private VPS intake storage, with a fixed owner recipient, activation-aware retries, durable acknowledgement records and preservation of previously delivered requests. Activated hello@nullcorp.dev and verified a matching synthetic email from a separate private VPS validation inbox. Added a tested, guarded worker-switch helper and deployment guide; source is committed and deployed in b140939, the administrator worker switch succeeded, and both live form types were independently matched to FormSubmit emails in Inbox.
- 2026-11-28: Listed Item Value, LeadDash, Ava First 72 and Voice Agent Preview on the Projects page, with canonical Projects links, access labels, descriptions and matching discovery metadata.

- 2026-11-28: Added Slack intake alerts for quote requests and project briefs, using the existing Hub Alerts bot and owner-selected #nullcorp-forms channel. Added the bot to that channel and updated the staged worker setup; todo alerts remain in #hub-alerts. Added full plain-text request formatting, persistent Slack receipts/retry state, rate-limit backoff, worker locking tests and a scoped administrator configuration helper. The administrator enabled the worker, and fresh browser project-brief/quote submissions were independently confirmed in #nullcorp-forms with matching receipts. The minute timer and worker delivery result pass; SMTP is optional.

- 2026-11-28: Moved Black Pearl, Item Value, LeadDash, Ava First 72 and the standalone voice preview to projects.nullcorp.dev with permanent old-link redirects, matching public-origin settings and retained private access. Added Black Pearl to Projects and the homepage, plus a guarded migration helper and recovery mapping. Main Ava stays on receptionist; the registered billing callback remains compatible.

- 2026-11-28: Connected and published both website forms to the private VPS receiver, with scoped CSP and refreshed config URLs. Enabled the receiver deployment pipeline and verified real project-brief and quote submissions, HTTP 201 receipts, confirmation focus and browser validation. Daily backups are enabled; SMTP notifications remain unconfigured. Corrected the deployment guide's superseded pending-setup statement after activation.

- 2026-11-28: Added a separate tested intake-receiver VPS workflow while keeping the website on GitHub Pages. Added restricted source releases, inbox-preserving activation and code rollback, revision/storage readiness, dedicated service accounts and a verified one-time administrator setup bundle. Production activation remains gated until that setup completes. Added nine deployment tests and a production Gunicorn smoke check; receiver tests now total nine.

- 2026-11-28: Published the latest company website, service and Projects pages, public booking configuration and intake frontend through GitHub Pages. Verified all 15 public content pages and public assets; private receiver activation and Phoenix VPS migration remain separate.

- 2026-11-28: Added Phoenix Heat Treating to the local Projects page and homepage with an interactive-demo card, synthetic-data disclosure, workflow areas and the approved projects.nullcorp.dev destination. Updated listing metadata, structured data/CSP and responsive card styling. Prepared and verified the scoped VPS migration handoff; live activation and Pages publication await access.

- 2026-11-28: Configured the public Google consultation booking page. Added production receiver, notification and backup service templates; receiver deployment and email delivery remain separate from static Pages hosting.

- 2026-11-28: Added separate project-brief and quote forms and a consultation-booking page. Linked the contact choices across the company pages, added server-validated private SQLite intake with idempotent receipts, optional owner email notifications, and a working local form preview. Added a Google booking embed configuration and prepared an unsaved consultation schedule; live receiver selection and booking settings remain pending.
- 2026-11-28: Added a Projects page and homepage section with an explicit coming-soon state, linked them through navigation and footers, and included Projects in the sitemap, plain-text overview and Pages artifact.
- 2026-11-28: Added individual solutions, service, approach, about, and contact pages using the current homepage information. Preserved section anchors and added page links, breadcrumbs, unique search/social metadata, structured data, sitemap.xml, robots.txt, and a supplemental llms.txt overview. Expanded the Pages artifact to include the new public files and fixed mobile navigation between pages and narrow-pane sizing on the Ava page.
- 2026-11-28: Fixed company and voice-agent CSS/JavaScript URLs to resolve relative to each HTML file, supporting direct file previews as well as HTTP hosting. Adjusted narrow-pane sizing below 320px.
- 2026-11-28: Added the NullCorp company homepage with AI automation, voice agents, software and websites, hosting, security, and custom solutions. Added human-centered company philosophy, business-outcome messaging, forward-deployed engineering approach, and consultation, quote, and project-brief contact options. Moved the existing Frontdesk/Ava product page to /voiceagent/ and included both pages in the public Pages artifact.
- 2026-10-12: Prepared /response static redirect to the Overdose VPS domain and limited GitHub Pages artifact to public site assets.
