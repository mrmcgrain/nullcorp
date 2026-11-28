# Project state

## Objective
NullCorp is a technology solutions company built around the owner's principle: humanity should never adapt to technology; technology should adapt to humanity. The website presents AI automation, voice agents, software and websites, hosting, security, integrations, and custom solutions. It welcomes businesses, startups, nonprofits, and anyone with a problem to solve.

## Architecture
Public website: static HTML/CSS/JavaScript -> GitHub Pages -> Cloudflare -> nullcorp.dev. The latest company site is published and live as of 2026-11-28. There is no package manifest or npm build. A separate Python WSGI form receiver has been added locally; it is not deployed and is excluded from the public artifact. It stores requests in a private SQLite database outside the repository and can send owner notifications through configured SMTP.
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
- intake.js: form submission, pending/error/confirmation states and Google booking embed. intake-config.js: public endpoint/booking settings only. The public Google booking URL is configured. intakeEndpoint remains blank, so public form submission stays disabled until its receiver is connected.
- server/intake.py: separate private WSGI receiver, local preview and owner inbox/SMTP commands. server/test_intake.py: eight receiver tests, including backup verification. server/README.md: configuration, deployment boundaries and owner access. Runtime database files must be outside this repository; no public request-reading endpoint exists.
- robots.txt: crawler access and sitemap location. sitemap.xml: the 15 canonical content URLs. llms.txt: a supplemental human-readable/plain-text company and page overview.
- CNAME and .github/workflows/pages.yml: custom domain and public-file allowlist. The new pages, intake browser scripts and discovery files are included; the receiver, tests, records, source metadata, outputs and HUB are excluded.
- CHANGELOG.md, logs/prompt-log.md, logs/conversation-log.md, dailyprompt.md, weeklyprompt.md and allPrompts.md: project records.

## Services and environment
- Authenticated GitHub commands in this session require GH_CONFIG_DIR=/home/null/.config/gh. XDG_CONFIG_HOME points to a separate migrated desktop configuration with no gh login. The successful push used a command-scoped gh credential helper; no global configuration or credential values were changed or recorded.
- CI/CD, verified 2026-11-28: .github/workflows/pages.yml runs on pushes to main or manual dispatch, packages the public allowlist in _site and deploys to GitHub Pages. It has no automated test or VPS deployment step. The Python intake receiver and Phoenix demo are outside this deployment. HUB is a separate Git repository with its own VPS release workflow; this inspection does not verify its production credentials or latest run.
Existing repository /mnt/dev/23/nullcorp, historically migrated from G:\23\nullcorp. GitHub mrmcgrain/nullcorp, main. Linux with Python and Node available. Temporary loopback previews serve the allowlisted _site artifact at http://127.0.0.1:4179/ and the functional intake preview at http://127.0.0.1:4180/. The browser is left on /project-brief/ on port 4180. These development servers may stop when their sessions end. The primary connected Google Calendar uses America/Phoenix. A public NullCorp consultation schedule is configured and loads successfully. No calendar appointment was created in this publication task.

## Decisions
- 2026-11-28: the owner explicitly authorized projects.nullcorp.dev/phoenix-heat-treating/, the old receptionist-link redirect and the company Projects entry. The card is built locally and five guarded migration files are staged on the VPS. VPS activation remains pending; the company listing is published. See docs/phoenix-projects-hosting.md.
- Keep both /projects/ and the homepage #projects section. They now contain the owner-requested Phoenix demo listing, explicitly described as synthetic sample data.
- Keep the company homepage at / with its anchor navigation. Add full pages and crawlable HTML links alongside the anchors, including links on service cards and in the footer.
- The owner requested the same information as the landing page for now. Expand individual page copy later when requested; do not invent capabilities, case studies, customers, ratings or certifications.
- Use NullCorp in company copy and NULLCORP. in the wordmark. The older product page retains its Null Corp presentation.
- Preserve the owner's human-centered philosophy, make-or-save-money business goal, inclusive audience and forward-deployed engineering approach.
- Contact choices now link to /book-consultation/, /request-quote/ and /project-brief/. Existing direct hello@nullcorp.dev email and Ava phone options remain. The forms confirm receipt only after the receiving server stores a request. Errors preserve entered details, and retries reuse a request ID to avoid duplicate leads.
- The receiving service was prepared locally while awaiting the owner's choice of live destination. GitHub Pages remains the public host and cannot run this receiver. Deployment requires a separately routed endpoint or another chosen form service, plus explicit CSP/origin configuration. No provider account, SMTP connection, external lead transmission or infrastructure change occurred.
- Booking uses a configured public Google appointment-schedule URL. The owner approved 30-minute Google Meet sessions, Monday-Friday 9am-5pm Phoenix time, with a 15-minute buffer in the recorded booking setup request. Public schedule HTTP 200 and title were verified; no appointment was created during this publication task.
- Each content page has a unique title, description, self-canonical URL and page-appropriate JSON-LD. Structured service descriptions match visible copy. JSON-LD scripts have explicit CSP SHA-256 hashes; no unsafe-inline policy was introduced.
- Use ordinary SEO foundations for AI search: textual content, internal links, accessible pages and matching structured data. llms.txt is supplemental, not a requirement or ranking guarantee. Guidance consulted: https://developers.google.com/search/docs/appearance/ai-features and the structured-data/sitemap documentation.
- Pages are authored static HTML and remain editable directly. The installed BeautifulSoup library was used once during authoring; it is not an application or CI dependency.
- The owner explicitly authorized committing and pushing all latest website work on 2026-11-28. Website commit 59074d2 and records commit 82fdd6d were pushed to main. GitHub Pages run 46175840338 succeeded. Unrelated Hub work, runtime data and local preview artifacts are excluded.

## Known issues and limitations
- The company website is published; all 15 content pages return 200. Search Console submission, indexing and rankings were not verified.
- Direct-file CSS/script resolution is relative and checked on disk. Use the HTTP preview for full navigation. Browser automation rejects file:// URLs, so direct-file rendering itself was not browser-verified.
- Form email delivery and live receiver deployment are not configured. Optional SMTP behavior was tested with a mock transport only. Local browser submissions used synthetic data and sent no mail. Phone availability and existing voice-product backend capabilities were not tested.
- Public Google booking is now configured and its schedule loads. End-to-end appointment creation and interruption checks are outside this publication task.
- Pre-existing untracked HUB/, assets/index.html and output/ and earlier record edits were preserved. Whole-repository whitespace checks still flag historical transcript whitespace; scoped public-source checks pass.
- Latest separately recorded VPS inspection found respond TLS mismatch and Hub/OSINT/Receptionist showing Nginx welcome pages. Those services were not rechecked in this task and remain separate from public static site work.

## Current work
Phoenix host move: approved; local Projects/homepage card and migration helper prepared. Staged at /srv/apps/phoenix-projects-migration/20261128T181349Z with verified hashes. Local Nginx and browser checks pass. Public DNS now returns Cloudflare addresses, but the new demo returns 404. A root-owned applied-20261128T181520Z attempt directory appeared; current Nginx has no projects site and retains the exact original receptionist hash. The first user-run attempt failed because Certbot found two accounts; the second failed on an immediate public ACME probe with HTTP 404. The reviewed apply-ready.py now selects the working VPS account, checks the local origin and retries fresh probes after reload. It is staged with SHA-256 7cce254001825799328d2174755e705c20f5a8108c5663a98c3ed5115b45ae5b. Administrator rerun and DNS-only setup requested. The company listing is now published through GitHub Pages. VPS activation remains separate.

The website source and records are pushed to GitHub main, and Pages run 46175840338 successfully deployed revision 82fdd6ddf30b7f14a69fa1438d6cee158b9e514c. All 15 public pages and referenced public assets were checked. Cloudflare email obfuscation changes HTML bytes; decoding only that known transformation restores the committed DOM exactly. Public intakeEndpoint remains blank, and the separately migrated Phoenix address still returns 404.

## TODO
- Verify the Phoenix demo migration at projects.nullcorp.dev/phoenix-heat-treating/ and its old-link redirect; expand the portfolio with further approved work as requested.
- After publication, verify every live canonical URL and discovery file, then submit the sitemap through the owner's Search Console if requested.
- Expand individual service copy, case studies and evidence when the owner supplies or requests them.
- Complete the booking flow acceptance check if requested, without creating an unwanted calendar appointment. The public schedule URL is already configured.
- Confirm where live form requests should be received. Deploy/configure the chosen receiver or form provider, connect the exact allowed endpoint, and verify delivery before publication. If using the private receiver, configure owner access, SMTP notifications, a timer, backups and retention before launch.
- Keep private Hub and unrelated VPS service work in their owning projects.

## Last known working state

2026-11-28 11:29 -0700: pushed 59074d2 and 82fdd6d to GitHub main. Pages run 46175840338 completed successfully. Verified 15 content pages, ten byte-matching assets/discovery files, and robots.txt with its original content preserved after Cloudflare-managed additions. All live HTML matches the committed DOM after reversing Cloudflare email protection; its decoder returns 200. Private logs, server source, HUB and .git/config return 404. The separate projects.nullcorp.dev Phoenix demo still returns 404.

2026-11-28T11:17:49-07:00: Phoenix migration preparation passes Python syntax/root refusal, local Nginx configuration and redirect/11-file hash checks. Projects browser layouts pass at 1440/768/390/304px with no overflow, and the staged current demo renders at 1440/390px without runtime exceptions. Old public Phoenix remains HTTP 200; new target and public company Projects return 404. No completed production cutover or Git publication.

2026-11-28 11:00 -0700: a scoped live HTTPS check returned 200 and title "Phoenix | Operations workspace" at https://receptionist.nullcorp.dev/demos/phoenix-heat-treating/. The public https://nullcorp.dev/projects/ returned 404; its Projects placeholder exists in local source. No browser workflow or deployed-build version check was performed.

2026-11-28: the published artifact contains 29 public files and 15 canonical content pages. Static validation found no missing resources/anchors, duplicate metadata or mismatched CSP hashes. The receiver, tests and records remain outside the public artifact. Intake pages fit 1440, 768 and 304px with no overflow. A final styled project-brief review at 1280px also passed.

The local preview at port 4180 supplied a preview-only same-origin receiving endpoint. Required-field validation passed. One project brief and one quote were submitted with synthetic details and independently verified in /tmp/nullcorp-intake-preview-31d3e745/requests.sqlite3, each with a distinct NC reference. A rejected website value preserved the quote fields and re-enabled retry; the corrected request succeeded and focused its confirmation. The database contains exactly two accepted synthetic requests and zero notified records. Public requests for /api/requests, /server/intake.py, /logs/prompt-log.md and /.git/config returned 404. Seven receiver tests passed for storage, concurrent idempotent retries, invalid/spam data, origin/rate controls, storage failure, private database paths and notification retry behavior. node --check intake.js and scoped source whitespace checks passed.

The initial static preview process had stopped and was restarted. A stale error tab was replaced with a healthy review tab. A one-off label check initially assumed every label used a for attribute; the existing product page uses valid wrapping labels. Corrected the check to inspect the new intake forms without changing the product fields. An initial browser test looked for a quote button named "Request a quote"; the visible button is "Send quote request", and the corrected submission flow passed.

Static checks verified 15 unique titles and descriptions, self-canonical URLs, exactly one h1 per page, valid JSON-LD and matching CSP hashes, no duplicate IDs, no missing local resources or fragment targets, labeled intake fields, sitemap coverage and source/staged equality. This static frontend has no npm lint/build/test scripts. Earlier company.js syntax and navigation checks passed.

Earlier service-page in-app browser checks visited the existing 11 pages at 1440, 768 and 304px. No layout overflow remained after reducing the old product page's minimum width to 280px and rechecking it at 304px. Rendered font/margin checks confirmed styles on all pages; console warnings/errors were empty. Verified homepage -> service, service mobile menu -> solutions, and homepage mobile anchor navigation with menu close and section focus. Homepage anchors remain intact. Temporary viewport overrides were reset and the solutions tab was marked as the deliverable at that stage; the current review tab is Projects.

An initial browser style metric used link.sheet, which returned false even on visibly styled pages in the tool's read-only DOM scope. Replaced that metric with rendered font/margin evidence and screenshots. It was a verification issue, not a page stylesheet failure. Prior screenshots under output/playwright/ belong to earlier homepage work; current service layouts were reviewed in the in-app browser without saving new screenshot files.

## Records
Local files are authoritative. Persistent logging began 2026-10-12; earlier complete history is unavailable. Canonical exact transcript: logs/prompt-log.md, linked from allPrompts.md. Recaps use Phoenix dates and Monday-Sunday weeks. Mirror: /mnt/data/Obsidian/SecondBrain/01-Projects/nullcorp, equivalent to the historical F:\Obsidian\SecondBrain\01-Projects\nullcorp mapping. Standard records and recaps use the installed SHA-256-verifying sync helpers with conflict protection. Private Hub records have a separate mirror. No credentials belong in these files.
