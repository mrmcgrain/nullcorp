# Project state

## Objective
Public Null Corp website introducing Ava/Frontdesk. Existing repository at G:\23\nullcorp; logging initialized on 2026-10-12, no complete earlier history available.

## Architecture
Static HTML/CSS/JavaScript -> GitHub Pages -> Cloudflare custom domain nullcorp.dev. No application server in this repository.

## Important files
index.html, styles.css, script.js, theme-init.js, assets/: existing website. CNAME: nullcorp.dev. .github/workflows/pages.yml: Pages publication from main. response/index.html: prepared redirect to the separate Overdose VPS domain. logs/prompt-log.md: available exact turn transcript.

## Services and environment
GitHub mrmcgrain/nullcorp, public repository, main branch. Pages workflow publishing. Windows/PowerShell checkout inherited from another machine; use per-command safe.directory=G:/23/nullcorp after inspecting ownership and origin. No global trust entry changed.

## Decisions
Keep existing Ava root site. Route /response through a static redirect to https://respond.nullcorp.dev/. Stage only public site assets in Pages artifact so records/source metadata are not publicly hosted. No Overdose application or VPS secrets belong in this repo.

## Known issues
Live /response returned GitHub Pages 404 on 2026-10-12. Redirect prepared locally, not published. Target responds HTTP 200 with infrastructure/application-pending landing page; full phone application cutover is separate work. Existing untracked assets/index.html and output/ predate this turn and are preserved.

## Current work
Prepared redirect and Pages artifact scope. Publication needs explicit commit authorization under global AGENTS.md; no local AGENTS.md override found.

## TODO
Publish reviewed redirect when authorized; verify /response and /response/ on live custom domain. Complete Overdose public app cutover in its own project.

## Last known working state
Live nullcorp.dev root HTTP 200 with Ava site; existing main 62ade2776da354cca5afecf75ee1328d67bd82bb. Current route fix not committed or live.

## Records
Obsidian mirror F:\Obsidian\SecondBrain\01-Projects\nullcorp. Local records authoritative. Standard records and recaps hash-verified in the documented Obsidian mirror on 2026-10-12. No secrets recorded.
