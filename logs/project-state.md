# Project state

## Objective
NullCorp is a technology solutions company built around the owner's principle: humanity should never adapt to technology; technology should adapt to humanity. The website presents AI automation, voice agents, software and websites, hosting, security, integrations, and custom solutions. It welcomes businesses, startups, nonprofits, and anyone with a problem to solve.

## Architecture
Public website: static HTML/CSS/JavaScript -> GitHub Pages -> Cloudflare -> nullcorp.dev. The latest company site is published and live as of 2026-11-28. There is no package manifest or npm build. A separate Python WSGI form receiver is deployed privately on the VPS at https://vps.nullcorp.dev/api/intake and remains excluded from the public Pages artifact. It stores requests in a private SQLite database outside the repository and can send owner notifications through configured SMTP.
- /: company homepage, headed "Technology. On human terms." Its section anchors remain #solutions, #approach, #ava, #company and #contact, with #projects added.
- /solutions/: service directory.
- /ai-automation/, /software-development/, /hosting/, /security/, /custom-solutions/: individual service pages.
- /voiceagent/: full existing Frontdesk/Ava product page.
- /approach/, /about/, /contact/: pages for the other main company sections.
- /projects/: public project collection with a Phoenix Heat Treating demo card using synthetic sample data and linking to https://projects.nullcorp.dev/phoenix-heat-treating/.
- /project-brief/ and /request-quote/: separate intake forms with required name, email, title and description, plus optional service choices, organization, phone, existing tools, budget and timeline. Project brief also asks about the desired outcome.
- /book-consultation/: configured public Google appointment-schedule embed, direct booking link and email fallback. The public schedule loaded successfully during publication review.
- /response/: existing static redirect to https://respond.nullcorp.dev/; excluded from the content sitemap because it is a redirect.
- The private Hub workspace and its records are under HUB/ and excluded from the public artifact. Current Hub facts are owned by HUB/logs/project-state.md.

## Important files
- index.html: company homepage, service-page links, section-page links, existing anchors, full public footer directory and site/service structured data.
- Each public page folder above contains an independently editable static index.html. Initial company/service copy was reused from the homepage as requested; there is no generator or client-side rendering requirement for these pages.
- company.css and company.js: shared company/interior-page design, responsive layout, mobile menu and anchor focus. The mobile handler accepts both fragment links and page links.
- voiceagent/index.html, styles.css, script.js and theme-init.js: existing product page and assets. New visible breadcrumbs, company links and search metadata were added. Product logic is preserved. styles.css also permits a 280px minimum width for the narrow app pane.
- intake.js: form submission, pending/error/confirmation states and Google booking embed. intake-config.js: public endpoint/booking settings only. The public Google booking URL is configured. intakeEndpoint is live at https://vps.nullcorp.dev/api/intake. Both forms allow that exact origin in CSP, use refreshed config URLs and passed actual browser submissions with stored-receipt responses.
- server/intake.py: separate private WSGI receiver, local preview and owner inbox/SMTP commands. server/test_intake.py: nine receiver tests, including backup and readiness verification. server/README.md: configuration, deployment boundaries and owner access. Runtime database files must be outside this repository; no public request-reading endpoint exists.
- robots.txt: crawler access and sitemap location. sitemap.xml: the 15 canonical content URLs. llms.txt: a supplemental human-readable/plain-text company and page overview.
- CNAME and .github/workflows/pages.yml: custom domain and public-file allowlist. The new pages, intake browser scripts and discovery files are included; the receiver, tests, records, source metadata, outputs and HUB are excluded.
- CHANGELOG.md, logs/prompt-log.md, logs/conversation-log.md, dailyprompt.md, weeklyprompt.md and allPrompts.md: project records.

## Services and environment
- Authenticated GitHub commands in this session require GH_CONFIG_DIR=/home/null/.config/gh. XDG_CONFIG_HOME points to a separate migrated desktop configuration with no gh login. The successful push used a command-scoped gh credential helper; no global configuration or credential values were changed or recorded.
- CI/CD: .github/workflows/pages.yml continues publishing the static public allowlist to GitHub Pages. The new .github/workflows/intake-vps.yml separately tests and deploys the receiver on relevant main pushes or manual dispatch. Production is enabled with INTAKE_DEPLOY_ENABLED=true. The administrator completed the one-time VPS setup, and receiver run 46178746281 successfully deployed revision 306ad5235511b26d59bd5e2b2dbe6399aa1108c4. Dedicated deployment/host-key secrets are stored in GitHub, and the intake-production environment admits only main. See docs/intake-cicd.md for the exact staged command, verified bootstrap hash, rollback and service layout. HUB remains a separate repository and workflow.
Existing repository /mnt/dev/23/nullcorp, historically migrated from G:\23\nullcorp. GitHub mrmcgrain/nullcorp, main. Linux with Python and Node available. Temporary loopback previews serve the allowlisted _site artifact at http://127.0.0.1:4179/ and the functional intake preview at http://127.0.0.1:4180/. The browser is left on /project-brief/ on port 4180. These development servers may stop when their sessions end. The primary connected Google Calendar uses America/Phoenix. A public NullCorp consultation schedule is configured and loads successfully. No calendar appointment was created in this publication task.

## Decisions
- 2026-11-28: the owner authorized and completed the Phoenix move to projects.nullcorp.dev/phoenix-heat-treating/, the scoped receptionist 301 and the company Projects entry. Public HTTPS, browser behavior and both portfolio links are verified. See docs/phoenix-projects-hosting.md.
- Keep both /projects/ and the homepage #projects section. They now contain the owner-requested Phoenix demo listing, explicitly described as synthetic sample data.
- Keep the company homepage at / with its anchor navigation. Add full pages and crawlable HTML links alongside the anchors, including links on service cards and in the footer.
- The owner requested the same information as the landing page for now. Expand individual page copy later when requested; do not invent capabilities, case studies, customers, ratings or certifications.
- Use NullCorp in company copy and NULLCORP. in the wordmark. The older product page retains its Null Corp presentation.
- Preserve the owner's human-centered philosophy, make-or-save-money business goal, inclusive audience and forward-deployed engineering approach.
- Contact choices now link to /book-consultation/, /request-quote/ and /project-brief/. Existing direct hello@nullcorp.dev email and Ava phone options remain. The forms confirm receipt only after the receiving server stores a request. Errors preserve entered details, and retries reuse a request ID to avoid duplicate leads.
- The owner chose the existing VPS for private intake on 2026-11-28, keeping the static site on GitHub Pages. Receiver CI/CD is pushed and its checks pass. The administrator setup and first production receiver deployment are complete. The frontend endpoint/CSP connection is published and both live browser tests passed. SMTP is not configured.
- Booking uses a configured public Google appointment-schedule URL. The owner approved 30-minute Google Meet sessions, Monday-Friday 9am-5pm Phoenix time, with a 15-minute buffer in the recorded booking setup request. Public schedule HTTP 200 and title were verified; no appointment was created during this publication task.
- Each content page has a unique title, description, self-canonical URL and page-appropriate JSON-LD. Structured service descriptions match visible copy. JSON-LD scripts have explicit CSP SHA-256 hashes; no unsafe-inline policy was introduced.
- Use ordinary SEO foundations for AI search: textual content, internal links, accessible pages and matching structured data. llms.txt is supplemental, not a requirement or ranking guarantee. Guidance consulted: https://developers.google.com/search/docs/appearance/ai-features and the structured-data/sitemap documentation.
- Pages are authored static HTML and remain editable directly. The installed BeautifulSoup library was used once during authoring; it is not an application or CI dependency.
- The owner explicitly authorized committing and pushing all latest website work on 2026-11-28. Website commit 59074d2 and records commit 82fdd6d were pushed to main. GitHub Pages run 46175840338 succeeded. Unrelated Hub work, runtime data and local preview artifacts are excluded.

## Known issues and limitations
- The company website is published; all 15 content pages return 200. Search Console submission, indexing and rankings were not verified.
- Direct-file CSS/script resolution is relative and checked on disk. Use the HTTP preview for full navigation. Browser automation rejects file:// URLs, so direct-file rendering itself was not browser-verified.
- The private receiver is deployed and healthy. SMTP email delivery remains unconfigured; stored requests and form receipts do not depend on email. Phone availability and existing voice-product backend capabilities were not tested.
- Public Google booking is now configured and its schedule loads. End-to-end appointment creation and interruption checks are outside this publication task.
- Pre-existing untracked HUB/, assets/index.html and output/ and earlier record edits were preserved. Whole-repository whitespace checks still flag historical transcript whitespace; scoped public-source checks pass.
- Latest separately recorded VPS inspection found respond TLS mismatch and Hub/OSINT/Receptionist showing Nginx welcome pages. Those services were not rechecked in this task and remain separate from public static site work.

## Current work
Intake is live and accepted both synthetic browser submissions. Receiver revision 306ad5235511b26d59bd5e2b2dbe6399aa1108c4 deployed through Actions run 46178746281; frontend commit 261588838734c17535ca8eebe916738ce15491a0 published through Pages run 46178962950. Project-brief receipt NC-C55BE133035A635C and quote receipt NC-6B4CB4297EAD13B5 each came from HTTP 201, with visible/focused confirmations and zero browser errors/warnings. Required name validation passed on the project-brief form. Service is active/running with zero restarts; backup and notification timers are active, but notification service is skipped because SMTP configuration is absent. Verification evidence: output/playwright/live-forms-f291-verification.json.

Phoenix is live at https://projects.nullcorp.dev/phoenix-heat-treating/. The old receptionist URL permanently redirects, preserving asset paths, queries and Work orders hash views. Company Projects/homepage cards and the existing GitHub/VPS demo-hub links point to it. Public HTTPS, all 11 file hashes, four legacy redirect forms, desktop/mobile render and the live Projects button pass. Pages runs 46175840338 and 46176408679 succeeded. The two root-run preparation failures are resolved; rollback details are in docs/phoenix-projects-hosting.md.

The website source and records are pushed to GitHub main, and Pages run 46175840338 successfully deployed revision 82fdd6ddf30b7f14a69fa1438d6cee158b9e514c. All 15 public pages and referenced public assets were checked. Cloudflare email obfuscation changes HTML bytes; decoding only that known transformation restores the committed DOM exactly. The published frontend uses the verified VPS endpoint, and both live form submissions pass. The Phoenix address and its old-link redirect are now independently verified live.

## TODO
- Expand the portfolio with further approved work as requested. The Phoenix migration and old-link redirect are complete.
- After publication, verify every live canonical URL and discovery file, then submit the sitemap through the owner's Search Console if requested.
- Expand individual service copy, case studies and evidence when the owner supplies or requests them.
- Complete the booking flow acceptance check if requested, without creating an unwanted calendar appointment. The public schedule URL is already configured.
- Configure SMTP notifications when the owner supplies private settings. The receiver and both forms are live. Preserve submissions and backups until the owner chooses a retention policy.
- Keep private Hub and unrelated VPS service work in their owning projects.

## Last known working state

2026-11-28 12:07 -0700: receiver run 46178746281 and Pages run 46178962950 succeeded. Both real browser submissions returned 201 with distinct receipt references, confirmation focus and no console errors/warnings. Live configuration matches frontend commit 2615888; receiver health reports 306ad52. Public inbox/source paths return 404. Runtime and both timers are active. SMTP is absent and no notification email was sent.

2026-11-28 12:01 -0700: receiver run 46178746281 completed successfully, with check and deploy jobs both successful. Independently verified public readiness at revision 306ad5235511b26d59bd5e2b2dbe6399aa1108c4 and the website CORS preflight. Frontend connection publication is next.

2026-11-28 11:50 -0700: receiver CI/CD and docs pushed in 5b3f833 and 306ad52. Latest receiver Actions run 46177915476 passes checks with production intentionally skipped; Pages run 46177915540 succeeds. Eighteen tests, real Gunicorn smoke, actionlint, isolated Nginx validation and committed release packaging pass. The company site is HTTP 200 and its published endpoint remains blank. The receiver health route remains 404 and root bootstrap is not installed. One-time sudo command and exact verified bundle/hash are in docs/intake-cicd.md. No production intake data or SMTP messages were created.

2026-11-28T11:35:13-07:00: Phoenix is live at https://projects.nullcorp.dev/phoenix-heat-treating/. The old receptionist URL permanently redirects, preserving asset paths, queries and Work orders hash views. Company Projects/homepage cards and the existing GitHub/VPS demo-hub links point to it. Public HTTPS, all 11 file hashes, four legacy redirect forms, desktop/mobile render and the live Projects button pass. Pages runs 46175840338 and 46176408679 succeeded. The two root-run preparation failures are resolved; rollback details are in docs/phoenix-projects-hosting.md. Committed public artifact review passed for 29 files and 15 canonical pages, excluding private/untracked files.

2026-11-28 11:29 -0700: pushed 59074d2 and 82fdd6d to GitHub main. Pages run 46175840338 completed successfully. Verified 15 content pages, ten byte-matching assets/discovery files, and robots.txt with its original content preserved after Cloudflare-managed additions. All live HTML matches the committed DOM after reversing Cloudflare email protection; its decoder returns 200. Private logs, server source, HUB and .git/config return 404. The later Phoenix migration is now verified complete at the current working state above.

2026-11-28: the published artifact contains 29 public files and 15 canonical content pages. Static validation found no missing resources/anchors, duplicate metadata or mismatched CSP hashes. The receiver, tests and records remain outside the public artifact. Intake pages fit 1440, 768 and 304px with no overflow. A final styled project-brief review at 1280px also passed.

The local preview at port 4180 supplied a preview-only same-origin receiving endpoint. Required-field validation passed. One project brief and one quote were submitted with synthetic details and independently verified in /tmp/nullcorp-intake-preview-31d3e745/requests.sqlite3, each with a distinct NC reference. A rejected website value preserved the quote fields and re-enabled retry; the corrected request succeeded and focused its confirmation. The database contains exactly two accepted synthetic requests and zero notified records. Public requests for /api/requests, /server/intake.py, /logs/prompt-log.md and /.git/config returned 404. Seven receiver tests passed for storage, concurrent idempotent retries, invalid/spam data, origin/rate controls, storage failure, private database paths and notification retry behavior. node --check intake.js and scoped source whitespace checks passed.

The initial static preview process had stopped and was restarted. A stale error tab was replaced with a healthy review tab. A one-off label check initially assumed every label used a for attribute; the existing product page uses valid wrapping labels. Corrected the check to inspect the new intake forms without changing the product fields. An initial browser test looked for a quote button named "Request a quote"; the visible button is "Send quote request", and the corrected submission flow passed.

Static checks verified 15 unique titles and descriptions, self-canonical URLs, exactly one h1 per page, valid JSON-LD and matching CSP hashes, no duplicate IDs, no missing local resources or fragment targets, labeled intake fields, sitemap coverage and source/staged equality. This static frontend has no npm lint/build/test scripts. Earlier company.js syntax and navigation checks passed.

Earlier service-page in-app browser checks visited the existing 11 pages at 1440, 768 and 304px. No layout overflow remained after reducing the old product page's minimum width to 280px and rechecking it at 304px. Rendered font/margin checks confirmed styles on all pages; console warnings/errors were empty. Verified homepage -> service, service mobile menu -> solutions, and homepage mobile anchor navigation with menu close and section focus. Homepage anchors remain intact. Temporary viewport overrides were reset and the solutions tab was marked as the deliverable at that stage; the current review tab is Projects.

An initial browser style metric used link.sheet, which returned false even on visibly styled pages in the tool's read-only DOM scope. Replaced that metric with rendered font/margin evidence and screenshots. It was a verification issue, not a page stylesheet failure. Prior screenshots under output/playwright/ belong to earlier homepage work; current service layouts were reviewed in the in-app browser without saving new screenshot files.

## Records
Local files are authoritative. Persistent logging began 2026-10-12; earlier complete history is unavailable. Canonical exact transcript: logs/prompt-log.md, linked from allPrompts.md. Recaps use Phoenix dates and Monday-Sunday weeks. Mirror: /mnt/data/Obsidian/SecondBrain/01-Projects/nullcorp, equivalent to the historical F:\Obsidian\SecondBrain\01-Projects\nullcorp mapping. Standard records and recaps use the installed SHA-256-verifying sync helpers with conflict protection. Private Hub records have a separate mirror. No credentials belong in these files.
