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

`index.html` uses the terminal artifact style (Ioskeley Mono, kitty palette), inlined by `~/.agents/skills/terminal-artifact-style/inline.py`. The theme picker (`[` / `]` to cycle, `?theme=<id>` to link one) embeds token sets made by `scripts/terminal_themes.py` from local kitty/alacritty/ghostty themes and a shortlist of the alacritty theme collection: `python3 scripts/terminal_themes.py > /tmp/themes.json`, then replace the `#themes` JSON in `index.html`.
