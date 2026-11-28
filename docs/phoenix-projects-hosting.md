# Phoenix project hosting

The owner authorized this move on November 28, 2026.

- Target demo: https://projects.nullcorp.dev/phoenix-heat-treating/
- Existing demo: https://receptionist.nullcorp.dev/demos/phoenix-heat-treating/
- Company listing: https://nullcorp.dev/projects/

## Prepared, awaiting access

The local Projects page and homepage contain a Phoenix card with an Open demo link, a workflow description and an explicit synthetic-data disclosure. Search metadata and structured data describe the actual demo.

The migration is staged on the VPS at `/srv/apps/phoenix-projects-migration/20261128T181349Z/`. Its five files were transferred and hash-verified. The reviewed source is `/mnt/dev/23/phoenix-heat-treating-demo/deployment/migrate_projects_host.py`. The staged `apply.py` SHA-256 is `629d60800a549c3df1866033bcec6629b010aecad91098538b4e8f84d6bf4c60`.

No production route, certificate or DNS change has been applied. The new hostname returned NXDOMAIN during preparation. GitHub's connector and local CLI were not authenticated, so the company listing is not published.

## Activation

1. Add a Cloudflare A record named `projects`, pointing to `2.24.215.188`. Use DNS only while the origin certificate is obtained.
2. On the VPS, run the staged, reviewed helper with administrator privileges:

   ```bash
   sudo python3 /srv/apps/phoenix-projects-migration/20261128T181349Z/apply.py
   ```

3. The helper checks the rebuilt host's machine ID and the inspected receptionist configuration hash. It creates a dedicated projects Nginx site, verifies the public ACME webroot, requests a certificate using the existing Certbot installation/account, verifies the new HTTPS demo and referenced assets, then replaces only the two old Phoenix locations with permanent redirects. Asset suffixes and query strings are preserved.
4. The existing WebsitesDemo service remains the static upstream. This move preserves the deployed November 21 Phoenix build from the restored WebsitesDemo release. It does not publish the newer local v0.3 application.
5. Authenticate GitHub on the Linux workstation with `gh auth login`, then publish the intended company listing and its dependencies through the existing Pages workflow. Verify the new demo before publishing its portfolio link. The fetched GitHub main still has the original Frontdesk homepage; preserve unrelated uncommitted company/intake work and coordinate the public page's navigation dependencies before committing.

The helper changes no SSH authorization or sudo policy. Current agent access uses the dedicated `codex` key; the historical `vps` root alias is rejected on the rebuilt host. Administrator `mmcgrain` requires a sudo password.

## Verification performed

- The existing live 11-file demo was copied for verification; its current release is `/srv/apps/websitesdemo-ci/releases/5818c40dd900058f8f6bd5e40d1e846f010d4c59/sites/phoenix-heat-treating`.
- A standalone local Nginx instance passed configuration validation and served all 11 public files with matching hashes through `/phoenix-heat-treating/`.
- Four old-link variants passed 301 Location checks, including trailing-slash handling, asset suffixes and query strings. The new slash redirect also preserved its query. Unknown/private routes returned 404.
- Projects markup, local resources, structured data and CSP hashes passed. Browser layout checks passed at 1440, 768, 390 and 304 pixels, including the homepage-to-Projects link.
- These are local/staged checks. Production DNS, new-host HTTPS, the live old-link redirect and Pages publication are pending.

Evidence is under `output/phoenix-projects-review/` in this project and `output/projects-host-migration/` in the Phoenix project.

## Recovery

The helper saves the prior receptionist configuration in its timestamped `applied-*` directory. It validates Nginx before each reload and restores the old Phoenix locations if activation fails. It removes only its own new site when rolling back and retains certificate material for inspection. Shared static demo files are not moved or deleted.

After a successful activation, reverse only the Phoenix redirect locations using the saved block, disable the dedicated projects site, run `nginx -t`, reload and verify the old demo. Inspect any intervening changes before restoring an entire saved configuration.
