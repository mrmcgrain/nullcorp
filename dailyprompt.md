# Daily project recap

## 2026-10-12 in progress
Coverage begins with this route repair; earlier work is unavailable. No hours inferred.
- Investigated /response GitHub Pages 404; verified main Ava root HTTP 200 and distinct Overdose VPS target.
- Prepared redirect and Pages artifact scope, not published.
- Publication needs explicit commit authorization under global project instructions.
- [Exact available transcript](logs/prompt-log.md), [current state](logs/project-state.md).

- Completed with explicit user approval: committed/pushed 8002a88; Pages run 38317458078 succeeded. Live /response and /response/ serve redirect HTML with correct VPS target, project-state public path 404. Ava homepage preserved. VPS phone app cutover remains separate.



## 2026-11-21 in progress
Last updated: 2026-11-21T20:06:59-07:00. In progress. Coverage is limited to available recorded project turns; unavailable Hub history and hours worked are not inferred.
- Resolved the request for a Projects section by finding and verifying the existing private Hub screen and its dashboard link beside Tasks.
- Located the deployed application at /opt/nullcorp-todo/app.py on the VPS. The local HUB folder is empty.
- Read-only verification confirmed that Projects has no published report and shows its empty state. The live route requires sign-in. No app changes or production data writes were made.
- Project contents remain to be curated and published if requested. The separate Slack/Jen integration is outside this chat’s work.
- Sources: [exact transcript](logs/prompt-log.md), [investigation history](logs/conversation-log.md), [current state](logs/project-state.md).

## 2026-11-28 in progress

Last updated: 2026-11-28 12:07 -0700. In progress. Partial coverage based on available project records.

- Verified the public Frontdesk site at nullcorp.dev is served by GitHub Pages through Cloudflare. The www hostname redirects to the apex. Confirmed the repository CNAME and Pages workflow. No hosting or DNS changes were made.

- 2026-11-28 09:04 -0700. Confirmed public DNS returned NXDOMAIN for vps.nullcorp.dev. Documented a proposed DNS-only subdomain, dedicated Nginx site and Certbot checks. User directed keeping nullcorp.dev on GitHub Pages. DNS creation and HTTPS are pending.

- 2026-11-28 09:09 -0700. Verified vps.nullcorp.dev serves the Nginx welcome page through Cloudflare and directly at 2.24.215.188 with a valid TLS certificate. Both public DNS-over-HTTPS resolvers returned Cloudflare addresses, while direct UDP DNS queries in this environment returned inconsistent results. Verified nullcorp.dev still serves Frontdesk from GitHub Pages and www redirects to the apex. User reports Certbot renewal dry run passed.

- 2026-11-28 09:10 -0700. Verified HTTP apex returns 200 and HTTP www redirects to the HTTP apex. Public HTTPS works. Documented GitHub Pages HTTPS enforcement, scoped Cloudflare redirect fallback, and certificate options for VPS subdomains. No deployment or settings changes.

- 2026-11-28 09:12 -0700. GitHub Pages reported Enforce HTTPS unavailable. Public HTTPS through Cloudflare works, while a direct TLS check at 185.199.108.153 rejected the certificate for nullcorp.dev due to hostname mismatch. Provided scoped Cloudflare redirect settings; no DNS or rule changes made.

- 2026-11-28 09:14 -0700. User configured both Cloudflare redirects. Independently verified HTTP apex and www each return a direct 301 to the HTTPS apex and preserve the query string. HTTPS returns 200 with the Frontdesk page and a GitHub request ID. Repository CNAME still points to nullcorp.dev.

- 2026-11-28 09:16 -0700. Read-only check: respond DNS points to 2.24.215.188 and TLS fails. vps has the matching Certbot-managed certificate. Hub, OSINT and Receptionist show the Nginx welcome page through Cloudflare and receive the vps-only certificate on direct origin tests. None of those four app names has an enabled site in the readable sites-enabled directory. SSH as mmcgrain worked with the dedicated key; sudo requires a password. Complete proxy origin targets are unverified.

- 2026-11-28 09:34 -0700. Reviewed the live site and repository for a professional NullCorp company homepage. Recorded the owner's direction to place the current Ava/Frontdesk page at /voiceagent. Verified / returns 200 and /voiceagent/ returns 404. Proposed studio positioning and identified the owner inputs needed; implementation and deployment remain pending.

- 2026-11-28 09:34 -0700. Owner clarified that Ava remains a featured offering on the company homepage, linking to /voiceagent for full details. Captured this requirement; positioning, services, audience, contact action and visual direction remain open.

- 2026-11-28 09:52 -0700. Built the NullCorp company homepage locally with human-centered philosophy, a make-or-save-money goal, six service areas, forward-deployed engineering, featured Ava and consultation/quote/project-brief email choices. Preserved the original product page at /voiceagent/ and updated the Pages artifact. Browser checks passed across 320-1440px with no overflow or console errors; verified mobile focus/navigation, reduced motion, product theme and local route/assets. Project records stay outside the published artifact. Publication remains pending explicit commit/push authorization. Screenshots are under output/playwright/.

- 2026-11-28 09:59 -0700. Fixed missing styles in direct-file previews by making CSS/JavaScript URLs relative to each HTML page. Checked all five asset resolutions and HTTP responses; verified the styled homepage in the actual in-app browser. Adjusted sizing for its narrow pane and left the HTTP preview open. No publication.

- 2026-11-28 10:11 -0700. Added nine static section/service pages while retaining homepage anchors and the existing Ava page. Added unique search/social metadata, matching structured data, breadcrumbs, a sitemap of 11 pages, robots.txt and a supplemental llms.txt overview. Reused current landing copy and linked all pages through cards, section links and the footer. Static/HTTP/browser checks passed after fixing mobile page navigation and narrow Ava sizing. Publication and indexing remain pending.

- 2026-11-28 10:15 -0700. Added the public Projects page and homepage #projects section with an explicit coming-soon state. Linked Projects throughout navigation/footers and added its metadata, sitemap/plain-text overview entry and publication scope. No project entries were invented. Static checks passed for all 12 pages; homepage/Projects layouts and mobile anchor focus/menu behavior passed. Ready locally for later content, still unpublished.

- 2026-11-28 10:36 -0700. Added project-brief and quote forms and a prepared consultation-booking page, linked throughout the company contact choices. Built a separate private Python/SQLite receiver and local intake preview at port 4180. Verified two synthetic browser submissions with stored references, required/error/retry/focus behavior, 15-page static checks, mobile layouts and seven receiver tests. No email, public deployment or calendar event was sent/created. Prepared an unsaved Google consultation schedule; booking availability and live request destination remain awaiting owner choices. Public integration settings stay blank until connected.

- 2026-11-28 11:00 -0700. Reviewed Phoenix demo placement and proposed projects.nullcorp.dev/phoenix-heat-treating/ for the app, linked from the company Projects page. Direct HTTPS checks confirmed the old Phoenix URL returns 200 with its app title and the company /projects/ URL returns 404. Recommendation only; DNS/TLS, migration, redirects, portfolio links and publication remain pending. [Exact discussion](logs/prompt-log.md).

- 2026-11-28 11:06 -0700. Confirmed this workspace is /mnt/dev/23/nullcorp and its Git origin is https://github.com/mrmcgrain/nullcorp.git. [Exact request and answer](logs/prompt-log.md).

- 2026-11-28 11:08 -0700. Compared the latest local work with GitHub directly. Both main and local HEAD remain at 8002a88 from October 12; the new website pages and intake source are uncommitted locally and not pushed. GitHub connector was disconnected; read-only git ls-remote succeeded. [Exact status answer](logs/prompt-log.md).

- 2026-11-28 11:13 -0700. Prepared the authorized website commit/push. Eight receiver tests, JavaScript syntax, staged static pages and artifact-scope checks passed. Included the newest public booking and Phoenix portfolio source; publishing and production checks remain in progress. [Exact turn](logs/prompt-log.md).

- 2026-11-28 11:14 -0700. Verified the website CI/CD publishes public static files to GitHub Pages on main pushes or manual dispatch. It has no automated test or VPS deployment step. Distinguished the separate Hub VPS release workflow. No deployment settings changed. [Exact explanation](logs/prompt-log.md).

- 2026-11-28 11:15 -0700. Created website commit 59074d2 locally. Push failed because GitHub HTTPS credentials are missing and the existing SSH key was rejected. User authentication is required; publication has not occurred. [Exact turn](logs/prompt-log.md).

- 2026-11-28 11:17 -0700. Finalized this publication attempt with website commit 59074d2 preserved locally and GitHub authentication still required. No push/deployment completed. The separate Phoenix migration handoff is documented; its new public address still returned 404. [Exact response](logs/prompt-log.md).

- 2026-11-28 11:29 -0700. Pushed the reviewed website commits to GitHub main and verified successful Pages run 46175840338. All 15 live content pages, public assets and private-file exclusions passed HTTP/content checks. Resolved the CLI configuration-path mismatch without exposing credentials. Intake endpoint connection and the Phoenix VPS migration remain separate unfinished work. [Exact publication response](logs/prompt-log.md).

- 2026-11-28 11:36 -0700. Completed the approved Phoenix hostname move and old-link 301 at projects.nullcorp.dev/phoenix-heat-treating/. Published the company Projects/homepage card and updated both existing demo-hub links. Resolved explicit ACME account selection and probe-readiness failures. Verified trusted HTTPS, all 11 file hashes, four redirects, browser hash reload, desktop/mobile layouts and the live portfolio button; both Pages deployments succeeded. Current synthetic deployed build preserved. Scoped recovery and evidence recorded in [the exact transcript](logs/prompt-log.md) and project deployment documents.

- 2026-11-28 11:49 -0700. Prepared the live form endpoint/CSP/cache updates and verified both request types through isolated VPS Nginx/Gunicorn, private SQLite storage and backups. Adopted the shared intake CI/CD deployment and verified nine deployment tests. Live cutover awaits its one-time sudo installation; frontend changes remain unpushed. [Exact turn](logs/prompt-log.md), [connection notes](docs/live-form-connection.md).

- 2026-11-28 11:50 -0700. Built and pushed separate intake VPS CI/CD, fixed-command deployment access, inbox backups/preservation and code rollback while keeping GitHub Pages. All 18 tests, production Gunicorn smoke, workflow lint, isolated Nginx and package checks pass; receiver Actions run 46177915476 and Pages run 46177915540 succeeded. Production is intentionally gated pending the staged administrator sudo command; published forms remain disconnected and SMTP is unconfigured. [Setup and next steps](docs/intake-cicd.md), [exact transcript](logs/prompt-log.md).

- 2026-11-28 12:07 -0700. Completed production receiver activation and live form connection. Receiver run 46178746281 and Pages run 46178962950 succeeded. Both real browser submissions returned HTTP 201 with distinct receipt references, visible/focused confirmations and no console errors/warnings. Required-field validation passed; service and backup timers are active. SMTP remains unconfigured. [Exact turn](logs/prompt-log.md), [connection and acceptance details](docs/live-form-connection.md).
