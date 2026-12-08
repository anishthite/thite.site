#!/usr/bin/env bash
# Push data/private-hosts.json (gitignored) to the two places that need it:
# the daily scan (GitHub secret) and the sign-in Worker (Cloudflare secret).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/scan_subdomains.py --check-private
gh secret set PRIVATE_HOSTS --repo anishthite/thite.site < data/private-hosts.json
npx --yes wrangler@4 secret put PRIVATE_HOSTS --config worker/wrangler.jsonc < data/private-hosts.json
