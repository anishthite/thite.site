#!/usr/bin/env python3
"""Ping hosts on the tailnet and fold the result into a rolling status file.

Runs on a GitHub Actions runner that has just joined the tailnet as an
ephemeral node (see .github/workflows/tailnet-status.yml).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

HISTORY_LIMIT = 2016  # one week of 5-minute checks
PONG_RE = re.compile(r"pong from \S+ \(([^)]+)\) via (.+?) in ([\d.]+)ms")


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def tailscale(*args: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["tailscale", *args], capture_output=True, text=True, timeout=timeout)


def find_peer(status: dict[str, Any], host: str) -> dict[str, Any] | None:
    for peer in (status.get("Peer") or {}).values():
        names = {peer.get("HostName", "").lower(), peer.get("DNSName", "").split(".")[0].lower()}
        if host.lower() in names:
            return peer
    return None


def parse_pong(output: str) -> dict[str, Any] | None:
    match = PONG_RE.search(output)
    if not match:
        return None
    via = match.group(2)
    relay = via.startswith("DERP")
    return {
        "ip": match.group(1),
        "route": "relay" if relay else "direct",
        # A direct route's endpoint is towel's public IP; the status file is public, so keep only relay names.
        "via": via if relay else "",
        "ms": round(float(match.group(3)), 1),
    }


def ping(target: str, budget: float) -> tuple[dict[str, Any] | None, int, str]:
    """Ping until a pong or the budget runs out.

    A freshly joined node is invisible to its peers for a few seconds, so the
    first pings can fail even when the host is fine: keep trying.
    """
    deadline = time.monotonic() + budget
    attempts, last = 0, ""
    while True:
        attempts += 1
        try:
            result = tailscale("ping", "-c", "1", "--timeout", "5s", target, timeout=15)
            last = (result.stdout + result.stderr).strip()
            pong = parse_pong(result.stdout)
            if pong:
                return pong, attempts, ""
        except subprocess.TimeoutExpired:
            last = "tailscale ping timed out"
        if time.monotonic() >= deadline:
            return None, attempts, last.splitlines()[-1] if last else "no pong"
        time.sleep(3)


def check(host: str, budget: float) -> dict[str, Any]:
    checked_at = now_iso()
    try:
        status = json.loads(tailscale("status", "--json").stdout)
    except Exception as exc:  # the probe itself broke: say so, don't call the host down
        return {"t": checked_at, "state": "unknown", "error": f"tailscale status: {type(exc).__name__}: {exc}"}

    peer = find_peer(status, host)
    if peer is None:
        return {"t": checked_at, "state": "unknown", "error": f"{host} is not in this node's netmap"}

    ips = peer.get("TailscaleIPs") or []
    pong, attempts, error = ping(ips[0] if ips else host, budget)
    row: dict[str, Any] = {
        "t": checked_at,
        "state": "up" if pong else "down",
        "control_online": bool(peer.get("Online")),
        "last_seen": peer.get("LastSeen") if not peer.get("Online") else None,
        "os": peer.get("OS", ""),
        "attempts": attempts,
    }
    if pong:
        row.update(ms=pong["ms"], route=pong["route"], via=pong["via"])
    else:
        row["error"] = error
    return row


def merge(previous: dict[str, Any], host: str, row: dict[str, Any], run_url: str) -> dict[str, Any]:
    hosts = previous.get("hosts") or {}
    entry = hosts.get(host) or {}
    history = (entry.get("history") or []) + [
        {k: row[k] for k in ("t", "state", "ms", "route") if k in row}
    ]
    hosts[host] = {"current": row, "history": history[-HISTORY_LIMIT:]}
    return {"generated_at": row["t"], "run_url": run_url, "hosts": hosts}


def self_test() -> None:
    assert parse_pong("pong from towel (100.109.180.24) via DERP(sfo) in 21ms") == {
        "ip": "100.109.180.24", "route": "relay", "via": "DERP(sfo)", "ms": 21.0,
    }
    assert parse_pong("pong from towel (100.1.2.3) via 73.1.2.3:41641 in 4.5ms") == {
        "ip": "100.1.2.3", "route": "direct", "via": "", "ms": 4.5,
    }
    assert parse_pong("timeout waiting for pong") is None
    peer = {"HostName": "Towel", "DNSName": "towel.tail1.ts.net."}
    assert find_peer({"Peer": {"k": peer}}, "towel") is peer
    merged = merge({}, "towel", {"t": "x", "state": "up", "ms": 3, "route": "direct", "os": "linux"}, "u")
    assert merged["hosts"]["towel"]["history"] == [{"t": "x", "state": "up", "ms": 3, "route": "direct"}]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", action="append", default=[], help="tailnet host name; repeat for more")
    parser.add_argument("--file", type=Path, default=Path("status.json"))
    parser.add_argument("--budget", type=float, default=75, help="seconds to keep pinging each host")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        print("self-test ok")
        return 0

    try:
        data = json.loads(args.file.read_text())
    except Exception:
        data = {}
    for host in args.host or ["towel"]:
        row = check(host, args.budget)
        data = merge(data, host, row, args.run_url)
        print(f"{host}: {json.dumps(row)}")
    args.file.write_text(json.dumps(data, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
