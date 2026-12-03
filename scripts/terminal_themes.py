#!/usr/bin/env python3
"""Turn local terminal color schemes into terminal-artifact-style token sets (JSON)."""
import json
import re
import sys
import tomllib
from pathlib import Path

HOME = Path.home()
ALA = HOME / ".config/alacritty"
KITTY = HOME / ".config/kitty/themes"
GHOSTTY = Path("/Applications/Ghostty.app/Contents/Resources/ghostty/themes")
NAMES = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]


def kitty(path):
    kv = dict(re.findall(r"^(\w+)\s+(#[0-9A-Fa-f]{6})", path.read_text(), re.M))
    c = [kv[f"color{i}"] for i in range(16)]
    return kv["background"], kv["foreground"], c[:8], c[8:]


def ghostty(path):
    text = path.read_text()
    pal = dict(re.findall(r"palette\s*=\s*(\d+)=(#[0-9a-fA-F]{6})", text))
    c = [pal[str(i)] for i in range(16)]
    bg = re.search(r"^background\s*=\s*(#\w{6})", text, re.M).group(1)
    fg = re.search(r"^foreground\s*=\s*(#\w{6})", text, re.M).group(1)
    return bg, fg, c[:8], c[8:]


def ala_toml(path):
    d = tomllib.loads(path.read_text())["colors"]
    return (d["primary"]["background"], d["primary"]["foreground"],
            [d["normal"][n] for n in NAMES], [d["bright"][n] for n in NAMES])


def ala_yml(path):
    """Tiny parser for the colors: primary/normal/bright blocks of old alacritty yml."""
    sec, out = None, {"primary": {}, "normal": {}, "bright": {}}
    for line in path.read_text().splitlines():
        m = re.match(r"^\s*(primary|normal|bright):\s*$", line)
        if m:
            sec = m.group(1)
            continue
        m = re.match(r"^\s*(\w+):\s*['\"]?(?:#|0x)([0-9A-Fa-f]{6})", line)
        if m and sec and m.group(1) not in out[sec]:
            out[sec][m.group(1)] = "#" + m.group(2)
        elif re.match(r"^\s{0,2}\w+:\s*$", line):
            sec = None
    p = out["primary"]
    return p["background"], p["foreground"], [out["normal"][n] for n in NAMES], [out["bright"][n] for n in NAMES]


def rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def hexc(c):
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in c)


def mix(a, b, t):  # t of a
    return hexc([x * t + y * (1 - t) for x, y in zip(rgb(a), rgb(b))])


def lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb(h))
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + .05) / (lb + .05)


def ink(color, bg, dark, target=4.5):
    """Push an accent toward the fg extreme until it reads as text on bg."""
    toward = "#FFFFFF" if dark else "#000000"
    c, t = color, 1.0
    while contrast(c, bg) < target and t > 0:
        t -= .04
        c = mix(color, toward, t)
    return c


def tokens(bg, fg, normal, bright):
    dark = lum(bg) < .2
    strong = mix(fg, "#FFFFFF" if dark else "#000000", .55)
    muted = ink(mix(fg, bg, .72), bg, dark, 4.6)
    acc = dict(zip(NAMES, normal))
    # a theme's normal "white"/"black" slots are useless as accents; the colored six are what we want
    t = {
        "bg": bg, "surface": mix(fg, bg, .05), "fg": fg, "strong": strong, "muted": muted,
        "faint": mix(fg, bg, .45), "line": mix(fg, bg, .13), "line-strong": mix(fg, bg, .26),
        "selection": mix(acc["blue"], bg, .28), "focus": acc["blue"],
    }
    for n in ["blue", "green", "yellow", "red", "magenta", "cyan"]:
        t[n] = acc[n]
        t[f"{n}-ink"] = ink(acc[n], bg, dark)
    return {"dark": dark, "tokens": t}


def ala_theme(name):
    return ala_toml(ALA / "themes/themes" / f"{name}.toml")


SOURCES = [
    # (id, label, origin, loader)
    ("kitty-deep", "kitty deep", "kitty themes/dark.conf.bak", lambda: kitty(KITTY / "dark.conf.bak")),
    ("github-dark", "github dark", "alacritty current_theme.yml", lambda: ala_yml(ALA / "current_theme.yml")),
    ("github-light", "github light", "alacritty theme.toml (active)", lambda: ala_toml(ALA / "theme.toml")),
    ("ayu-dark", "ayu dark", "alacritty current_theme.yml.old", lambda: ala_yml(ALA / "current_theme.yml.old")),
    ("ayu-light", "ayu light", "alacritty light.yml", lambda: ala_yml(ALA / "light.yml")),
    ("nerv-os", "nerv-os", "alacritty current_theme.yml.n", lambda: ala_yml(ALA / "current_theme.yml.n")),
    ("seti", "seti", "ghostty config (active)", lambda: ghostty(GHOSTTY / "Seti")),
]
for name in ["flexoki", "gruvbox_material_medium_dark", "gruvbox_material_medium_light", "rose_pine", "rose_pine_dawn",
             "kanagawa_wave", "everforest_dark", "everforest_light", "tokyo_night", "catppuccin_mocha",
             "catppuccin_latte", "nord", "solarized_light", "vesper", "oxocarbon", "alabaster", "papercolor_light"]:
    SOURCES.append((name.replace("_", "-"), name.replace("_", " ").replace(" medium", ""),
                    "alacritty themes collection", lambda n=name: ala_theme(n)))

out = {}
for tid, label, origin, load in SOURCES:
    try:
        t = tokens(*load())
    except Exception as e:  # noqa: BLE001
        print(f"skip {tid}: {e}", file=sys.stderr)
        continue
    out[tid] = {"label": label, "origin": origin, **t}
    print(f"{tid:30} {'dark ' if t['dark'] else 'light'} bg={t['tokens']['bg']} fg={t['tokens']['fg']}", file=sys.stderr)
json.dump(out, sys.stdout, separators=(",", ":"))
