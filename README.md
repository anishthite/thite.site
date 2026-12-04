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

Hosts are grouped by the `groups` list at the top of the script in `index.html` (people, games, toys, gifts, old models, reading & study, tools, home). A host whose prefix isn't listed shows under "other" until it's added to a group.
