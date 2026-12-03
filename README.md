# thite.site

Static living index of public `thite.site` apps.

## Refresh locally

```sh
python3 scripts/scan_subdomains.py --domain thite.site --output data/subdomains.json
python3 -m http.server 8000
```

`data/manual-hosts.txt` pins DNS records that certificate transparency misses.
The GitHub Action refreshes `data/subdomains.json` once a day and commits changes.

## Status page

`/status` shows whether `towel` answers `tailscale ping`. `.github/workflows/tailnet-status.yml` runs every five minutes, joins the tailnet as an ephemeral `tag:status` node, runs `scripts/tailnet_status.py`, and force-pushes `status.json` to the one-commit `status` branch, which the page reads from raw.githubusercontent.com.

Setup: in Tailscale, give `tag:status` an owner in the policy file, then add a GitHub workload identity trust credential (subject `repo:anishthite/thite.site:ref:refs/heads/main`, scope `auth_keys` write, tag `tag:status`). Store its client ID and audience as the repo secrets `TS_OAUTH_CLIENT_ID` and `TS_AUDIENCE`. Add hosts with more `--host` flags in the workflow.
