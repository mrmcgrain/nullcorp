# Phoenix project hosting

The owner authorized this move on November 28, 2026. The deployment and both portfolio links are live and verified.

## Live addresses

- Demo: https://projects.nullcorp.dev/phoenix-heat-treating/
- Legacy link: https://receptionist.nullcorp.dev/demos/phoenix-heat-treating/ permanently redirects to the new address. Asset suffixes, queries and hash views are preserved.
- Company portfolio: https://nullcorp.dev/projects/ now lists Phoenix. The homepage also contains its project card.
- Existing demo hub: https://mrmcgrain.github.io/WebsitesDemo/ points directly to the new address. Its existing portfolio hub URL did not change.

## Hosting and release

- VPS: srv1819908 at 2.24.215.188. Dedicated Nginx site: `/etc/nginx/sites-available/nullcorp-projects`.
- Static upstream: `http://127.0.0.1:8080/sites/phoenix-heat-treating/`, served from `/srv/apps/websitesdemo-ci/current/sites/phoenix-heat-treating`.
- Source release: `/srv/apps/websitesdemo-ci/releases/5818c40dd900058f8f6bd5e40d1e846f010d4c59/sites/phoenix-heat-treating`. All 11 public file hashes match the pre-migration deployed build. The newer local v0.3 prototype was not part of this move.
- Certificate: `/etc/letsencrypt/live/projects.nullcorp.dev/`, hostname verified directly at the VPS and through the public address. Observed expiration: February 26, 2027, 17:28:33 UTC.
- Certbot uses the webroot `/var/www/nullcorp-projects-acme` and the account from the working vps.nullcorp.dev renewal configuration. `certbot.timer` is active, and the existing executable global deploy hook `/etc/letsencrypt/renewal-hooks/deploy/osint-nginx-reload` includes Nginx reload. No live renewal was performed.
- Agent SSH uses the dedicated codex key. The historical root/vps alias is rejected on the rebuilt host. Administrator mmcgrain requires sudo authentication. No SSH or sudo policy was changed.

## Activation and fixes

The maintained helper is `/mnt/dev/23/phoenix-heat-treating-demo/deployment/migrate_projects_host.py`. The administrator successfully ran its reviewed staged copy `/srv/apps/phoenix-projects-migration/20261128T181349Z/apply-ready.py`, SHA-256 `7cce254001825799328d2174755e705c20f5a8108c5663a98c3ed5115b45ae5b`.

The first attempt required a choice between two restored ACME accounts. The helper now explicitly selects the working VPS account. The second attempt received HTTP 404 on a single immediate public probe. The final version checks the local origin first, uses a unique no-store probe and retries readiness after Nginx reload. Real HTTP 404/404/200 retry and standalone Nginx ACME-path checks passed before the successful production run. The exact cause of the transient public 404 was not independently established; Cloudflare reported DYNAMIC, so cached errors were not asserted as the cause.

The helper verifies HTTPS and referenced assets before replacing only the old Phoenix locations with redirects. It validates Nginx before reload and restores old routing on activation failure.

## Verification and publication

- Public HTTPS and all 11 demo file hashes pass. Four old-link forms pass permanent-redirect checks, including asset suffixes and queries. Browser navigation preserves `#orders` through the old link and reload.
- Public demo checks at 1440 and 390 pixels pass with no overflow or runtime errors. Public Projects checks at 1440, 768 and 390 pixels pass, and its Open demo button opens the intended public application.
- Receptionist sign-in and Black Pearl still return HTTP 200.
- The company Pages deployment succeeded: https://github.com/mrmcgrain/nullcorp/actions/runs/46175840338, source 82fdd6ddf30b7f14a69fa1438d6cee158b9e514c. The subsequent local/remote main e132b5c8fbb8e57599381c29c7bcf79cdcc82b23 contains the same public artifact plus records. Its reviewed artifact has 29 tracked public files and 15 canonical content pages. Untracked assets/index.html, server, Hub, Git and records are excluded from the public upload.
- Demo-hub source changed only index.html in commit 67abe85d7388c262d134f55af46f71bc2d103178. Pages run 46176408679 succeeded; public hub has the new URL once and the old URL zero times. The VPS hub received the same single-link update with a separate backup.
- Evidence: `output/phoenix-projects-publication/` here and `output/projects-host-migration/` in the Phoenix project. Synthetic demo state belongs to each browser origin.

## Recovery

Nginx backup: `/srv/apps/phoenix-projects-migration/20261128T181349Z/applied-20261128T182656Z/ai-receptionist.before.conf`. The current shared demo files were not moved or deleted.

To reverse the hostname move, inspect current configuration, restore only the Phoenix locations from the saved block, disable the dedicated projects site, run `nginx -t`, reload and verify the old route. Restore an entire saved configuration only after checking for intervening unrelated edits. Keep certificate material until recovery is verified.

VPS hub backup: `/srv/apps/phoenix-projects-migration/20261128T181349Z/hub-index.before-url-update.html`. Reverse only its Phoenix URL change. Revert the one-link GitHub hub commit on the latest branch if needed; preserve subsequent unrelated changes.
