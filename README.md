# thite.site

Static living index of public `thite.site` apps.

## Refresh locally

```sh
python3 scripts/scan_subdomains.py --domain thite.site --output data/subdomains.json
python3 -m http.server 8000
```

`data/manual-hosts.txt` pins DNS records that certificate transparency misses.
The GitHub Action refreshes `data/subdomains.json` once a day and commits changes.

## Look

`index.html` uses the terminal artifact style (Ioskeley Mono, kitty palette, light/dark from the system), inlined by `~/.agents/skills/terminal-artifact-style/inline.py`.

## Categories

Hosts are grouped by the `groups` list at the top of the script in `index.html` (fun, serious, private, other, people). A host whose prefix isn't listed shows under "other" until it's added to a group.

## Private hosts

A private host keeps its place in its group but shows as `*****` until you sign in with Cloudflare Access. This repo is public, so the names never go in it:

- `data/private-hosts.json` (gitignored) is the list: `[{ "host": "x.thite.site", "group": "fun", "note": "…", "locked": true }]`. `group` is a group id from `index.html`; `locked` adds the lock icon.
- The scan drops those hosts from `data/subdomains.json` and writes only a count per group. It refuses to run without the list.
- `worker/` serves `library.thite.site/api/thite-index/*`, which returns the list to signed-in visitors. It shares the library’s Access application, so anyone allowed into the library sees the private names.

After editing the list, run `scripts/sync_private_hosts.sh` (updates the GitHub and Worker secrets), then rescan. Don't also name the host in `index.html` or `data/manual-hosts.txt`.

Deploy the Worker with `npx wrangler@4 deploy --config worker/wrangler.jsonc`.

Tests: `node --test worker/test/*.test.js` and `python3 scripts/scan_subdomains.py --self-test`.

## Pages projects

`pages-domains/` is a small Worker that serves a Cloudflare Pages project at `<project>.thite.site`. Add a route to its `wrangler.jsonc`, then deploy with `npx wrangler@4 deploy --config pages-domains/wrangler.jsonc`.
