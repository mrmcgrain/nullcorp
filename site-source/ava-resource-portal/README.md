# Ava Resource Portal source

This is the owner-approved public Git copy of the owner-only Ava Resource Portal
Site. The original Sites source commit was
`09333b0f36dcfcbdc97212969d1607880477f8f0`. The static page uses sample
resource listings and browser-only interactions; its voice service is not
connected. Do not present its examples as live availability or referrals.

GitHub Pages copies an explicit allowlist and does not include `site-source/`.
The original Site remains owner-only at its Sites URL until a protected
NullCorp-hosted copy is verified. The planned NullCorp address is
`https://projects.nullcorp.dev/ava-first-72/resource-portal/`, under the existing
Ava owner access rule. `install.py` pins the reviewed Site snapshot and current
Nginx configuration, backs up the host configuration, checks Nginx before reload,
and verifies anonymous denial. It needs administrator sudo authentication.
After installation, the owner should open the page with their existing Ava
access credentials before the public Projects link is switched. Credentials
do not belong in this repository or deployment logs.
