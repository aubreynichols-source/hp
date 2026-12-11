#!/usr/bin/env python3
"""Turn the honeypot logs into numbers for your video.

  python3 report.py                 # full report so far  -> ./report/
  python3 report.py --at 6          # snapshot as of hour 6 (for the "hour 6 update" segment)

Writes report.md (script-ready numbers) plus CSVs you can drop into an editor or chart tool."""
import argparse
import csv
import os
from datetime import datetime, timezone

from honeylib import Honeypot

CHECKPOINTS = [1, 3, 6, 12, 18, 24]
FIRST_LABELS = [
    ("any_contact", "First contact from a bot"),
    ("login_attempt", "First password guess"),
    ("break_in", "First \"successful\" login"),
    ("command", "First command typed"),
    ("bait", "First bait key file opened"),
    ("solana_probe", "First Solana RPC probe"),
    ("web_probe", "First web exploit probe"),
    ("malware", "First malware download attempt"),
]


def dur(s):
    s = int(s)
    h, m, x = s // 3600, s % 3600 // 60, s % 60
    return f"{h}h {m:02d}m" if h else f"{m}m {x:02d}s" if m else f"{x}s"


def table(rows, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in r) + " |")
    return "\n".join(out)


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/opt/honeypot")
    ap.add_argument("--out", default="report")
    ap.add_argument("--at", type=float, help="only count the first N hours")
    a = ap.parse_args()

    probe = Honeypot(a.base)
    if not probe.start:
        raise SystemExit(f"No START_TIME in {a.base}. Is this the honeypot folder?")
    until = probe.start + a.at * 3600 if a.at else None
    hp = Honeypot(a.base, until=until)
    hp.refresh()
    s = hp.snapshot()
    t = s["totals"]
    os.makedirs(a.out, exist_ok=True)

    # cumulative checkpoints
    cum, rows, acc = {}, [], {"attempts": 0, "success": 0, "new_ips": 0, "commands": 0, "solana_probes": 0, "web_probes": 0}
    for h in s["hourly"]:
        for k in acc:
            acc[k] += h.get(k, 0)
        cum[h["hour"] + 1] = dict(acc)
    last = max(cum) if cum else 0
    for cp in CHECKPOINTS:
        if cp <= last:
            c = cum[cp]
            rows.append([f"Hour {cp}", c["attempts"], c["success"], c["new_ips"], c["commands"], c["solana_probes"], c["web_probes"]])

    started = datetime.fromtimestamp(hp.start, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    span = f"first {a.at:g} hours" if a.at else "so far"
    md = [f"# Honeypot report ({span})", f"Started: {started}\n", "## Headline numbers",
          table([["Login attempts", t["attempts"]], ["\"Successful\" logins (fake shell)", t["success"]],
                 ["Unique attacking IPs", t["unique_ips"]], ["Countries", t["countries"]],
                 ["Commands typed by attackers", t["commands"]], ["Bait key files opened", t["bait"]], ["Malware download attempts", t["downloads"]],
                 ["Solana RPC probes", t["solana_probes"]], ["Web exploit probes", t["web_probes"]]], ["Metric", "Count"]),
          "\n## How fast it happened",
          table([[label, dur(hp.firsts[k] - hp.start)] for k, label in FIRST_LABELS if k in hp.firsts], ["Event", "Time after going online"]),
          "\n## Checkpoints (cumulative, for your update segments)",
          table(rows, ["Checkpoint", "Login attempts", "Successful", "Unique IPs", "Commands", "Solana probes", "Web probes"]) if rows else "_not enough data yet_",
          "\n## Top 20 passwords", table([[i + 1, p or "(empty)", n] for i, (p, n) in enumerate(hp.passwords.most_common(20))], ["#", "Password", "Tries"]),
          "\n## Top 20 usernames", table([[i + 1, u or "(empty)", n] for i, (u, n) in enumerate(hp.usernames.most_common(20))], ["#", "Username", "Tries"]),
          "\n## Top countries (unique attacking IPs)", table([[c, n] for c, n in hp.countries.most_common(15)], ["Country", "Attackers"]),
          "\n## Solana RPC methods called", table(hp.rpc_methods.most_common(15), ["Method", "Calls"]),
          "\n## Most-probed web paths", table(hp.web_paths.most_common(20), ["Path", "Hits"]),
          "\n## Most common attacker commands", table([[f"`{c[:120]}`", n] for c, n in hp.commands.most_common(20)], ["Command", "Times"]),
          "\n## Bait file grabs (commands touching the planted keys)", table([[f"`{c[:120]}`", n] for c, n in hp.bait_cmds.most_common(20)], ["Command", "Times"]),
          "\n## Attack tools (SSH client versions)", table(hp.clients.most_common(10), ["Client", "Sessions"]),
          "\n## Malware download attempts (defanged, don't visit)", table([[d["url"], d["sha256"][:16]] for d in hp.downloads[-25:]], ["URL", "SHA-256 (first 16)"]),
          "\n> Attacker IPs are deliberately left out. Most are hacked machines owned by ordinary people. Blur any you show on screen."]
    with open(os.path.join(a.out, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    write_csv(os.path.join(a.out, "hourly.csv"), ["hour", "attempts", "success", "new_ips", "commands", "solana_probes", "web_probes"],
              [[h["hour"] + 1] + [h.get(k, 0) for k in ("attempts", "success", "new_ips", "commands", "solana_probes", "web_probes")] for h in s["hourly"]])
    write_csv(os.path.join(a.out, "passwords.csv"), ["password", "tries"], hp.passwords.most_common(200))
    write_csv(os.path.join(a.out, "usernames.csv"), ["username", "tries"], hp.usernames.most_common(200))
    write_csv(os.path.join(a.out, "countries.csv"), ["country", "attackers"], hp.countries.most_common())
    write_csv(os.path.join(a.out, "commands.csv"), ["command", "times"], hp.commands.most_common(200))
    write_csv(os.path.join(a.out, "solana_rpc.csv"), ["method", "calls"], hp.rpc_methods.most_common())
    write_csv(os.path.join(a.out, "web_paths.csv"), ["path", "hits"], hp.web_paths.most_common(200))
    print(f"Wrote {a.out}/report.md and CSVs: {t['attempts']:,} login attempts from {t['unique_ips']:,} IPs in {t['countries']} countries.")


if __name__ == "__main__":
    main()
