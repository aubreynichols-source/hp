"""Reads Cowrie + bait logs incrementally and turns them into stats.
Shared by dashboard.py (live) and report.py (final numbers)."""
import glob
import json
import os
import re
import time
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def defang(url):
    url = re.sub(r"^http", "hxxp", url, flags=re.I)
    return re.sub(r"\.(?=[^/]*(/|$))", "[.]", url, count=3)


BAIT_MARKERS = ("id.json", "keypair", "withdrawer", "hot-wallet", "recovery-phrase", ".env",
                "id_ed25519", "NOTES.txt", "/home/sol/keys")


class Geo:
    def __init__(self, path):
        self.db, self.cache = None, {}
        try:
            import maxminddb
            if path and os.path.exists(path):
                self.db = maxminddb.open_database(path)
        except Exception:
            self.db = None

    def cc(self, ip):
        if not self.db or not ip:
            return "??"
        if ip not in self.cache:
            try:
                rec = self.db.get(ip) or {}
                self.cache[ip] = (rec.get("country") or {}).get("iso_code") or "??"
            except Exception:
                self.cache[ip] = "??"
        return self.cache[ip]


class Honeypot:
    def __init__(self, base, until=None):
        self.base = base
        self.until = until
        self.log_globs = [os.path.join(base, "log", "cowrie.json*"),
                          os.path.join(base, "bait-log", "bait.json*")]
        self.geo = Geo(os.path.join(base, "geo.mmdb"))
        self.exclude = set()
        ex = os.path.join(base, "exclude_ips.txt")
        if os.path.exists(ex):
            self.exclude = {l.strip() for l in open(ex) if l.strip() and not l.startswith("#")}
        st = os.path.join(base, "START_TIME")
        self.start = parse_ts(open(st).read().strip()) if os.path.exists(st) else None
        self.offsets = {}  # (dev, inode) -> bytes consumed (survives log rotation renames)
        self.firsts = {}
        self.c = Counter()
        self.ips, self.ip_cc = set(), {}
        self.countries = Counter()
        self.usernames, self.passwords, self.combos = Counter(), Counter(), Counter()
        self.success_combos = Counter()
        self.commands, self.clients = Counter(), Counter()
        self.web_paths, self.rpc_methods = Counter(), Counter()
        self.bait_cmds = Counter()
        self.downloads = []
        self.hourly = defaultdict(Counter)
        self.feed = deque(maxlen=60)
        self.recent_attempts = deque()

    # ---------- reading ----------
    def refresh(self):
        files = []
        for g in self.log_globs:
            files += glob.glob(g)
        for path in sorted(files, key=lambda p: os.path.getmtime(p)):
            if path.endswith(".gz"):
                continue
            try:
                st = os.stat(path)
            except OSError:
                continue
            key = (st.st_dev, st.st_ino)
            off = self.offsets.get(key, 0)
            if st.st_size < off:
                off = 0
            if st.st_size == off:
                continue
            with open(path, "rb") as f:
                f.seek(off)
                chunk = f.read()
            end = chunk.rfind(b"\n")
            if end < 0:
                continue
            self.offsets[key] = off + end + 1
            for line in chunk[:end].splitlines():
                try:
                    self.handle(json.loads(line))
                except Exception:
                    continue

    def first(self, name, ts):
        if name not in self.firsts or ts < self.firsts[name]:
            self.firsts[name] = ts

    def handle(self, ev):
        eid, ip = ev.get("eventid", ""), ev.get("src_ip")
        if not eid or ip in self.exclude or "timestamp" not in ev:
            return
        ts = parse_ts(ev["timestamp"])
        if self.start and ts < self.start:
            return
        if self.until and ts > self.until:
            return
        hour = int((ts - self.start) // 3600) if self.start else 0
        cc = ev.get("demo_cc") or self.geo.cc(ip)  # demo_cc only exists in demo_feed.py data
        new_ip = ip and ip not in self.ips
        if new_ip:
            self.ips.add(ip)
            self.ip_cc[ip] = cc
            self.countries[cc] += 1
            self.hourly[hour]["new_ips"] += 1
            self.first("any_contact", ts)

        if eid == "cowrie.session.connect":
            self.c["connections"] += 1
            self.hourly[hour]["connections"] += 1
            self.first("connection", ts)
        elif eid in ("cowrie.login.failed", "cowrie.login.success"):
            ok = eid.endswith("success")
            u, p = str(ev.get("username", "")), str(ev.get("password", ""))
            self.c["attempts"] += 1
            self.c["success" if ok else "failed"] += 1
            self.usernames[u] += 1
            self.passwords[p] += 1
            self.combos[(u, p)] += 1
            if ok:
                self.success_combos[(u, p)] += 1
                self.first("break_in", ts)
            self.hourly[hour]["attempts"] += 1
            if ok:
                self.hourly[hour]["success"] += 1
            self.first("login_attempt", ts)
            self.recent_attempts.append(ts)
            self.feed.append({"t": ts, "cc": cc, "kind": "login", "ok": ok, "text": f"{u} / {p}"})
        elif eid == "cowrie.command.input":
            cmd = str(ev.get("input", ""))[:200]
            self.c["commands"] += 1
            self.commands[cmd] += 1
            self.hourly[hour]["commands"] += 1
            self.first("command", ts)
            if any(m in cmd for m in BAIT_MARKERS):
                self.c["bait"] += 1
                self.bait_cmds[cmd] += 1
                self.first("bait", ts)
                self.feed.append({"t": ts, "cc": cc, "kind": "bait", "text": "KEY GRAB $ " + cmd})
            else:
                self.feed.append({"t": ts, "cc": cc, "kind": "cmd", "text": "$ " + cmd})
        elif eid in ("cowrie.session.file_download", "cowrie.session.file_upload"):
            url = str(ev.get("url") or ev.get("filename") or "")
            self.c["downloads"] += 1
            self.downloads.append({"t": ts, "cc": cc, "url": defang(url), "sha256": ev.get("shasum", "")})
            self.first("malware", ts)
            self.feed.append({"t": ts, "cc": cc, "kind": "malware", "text": "⬇ " + defang(url)[:90]})
        elif eid == "cowrie.client.version":
            self.clients[str(ev.get("version", ""))[:80]] += 1
        elif eid == "bait.web":
            path = str(ev.get("path", ""))
            self.c["web_probes"] += 1
            self.web_paths[path.split("?")[0][:100]] += 1
            self.hourly[hour]["web_probes"] += 1
            self.first("web_probe", ts)
            self.feed.append({"t": ts, "cc": cc, "kind": "web", "text": f"{ev.get('method', '')} {path[:90]}"})
        elif eid == "bait.solana_rpc":
            m = str(ev.get("method", ""))
            self.c["solana_probes"] += 1
            self.rpc_methods[m] += 1
            self.hourly[hour]["solana_probes"] += 1
            self.first("solana_probe", ts)
            self.feed.append({"t": ts, "cc": cc, "kind": "solana", "text": f"◎ RPC {m}"})

    # ---------- output ----------
    def attempts_per_min(self, window=600):
        now = time.time()
        while self.recent_attempts and self.recent_attempts[0] < now - window:
            self.recent_attempts.popleft()
        return round(len(self.recent_attempts) / (window / 60), 1)

    def snapshot(self):
        top = lambda cnt, n: [[k, v] for k, v in cnt.most_common(n)]
        hours = max(self.hourly) + 1 if self.hourly else 0
        return {
            "start": self.start,
            "now": time.time(),
            "firsts": self.firsts,
            "totals": {
                "attempts": self.c["attempts"], "success": self.c["success"], "failed": self.c["failed"],
                "connections": self.c["connections"], "unique_ips": len(self.ips),
                "countries": len([c for c in self.countries if c != "??"]),
                "commands": self.c["commands"], "downloads": self.c["downloads"], "bait": self.c["bait"],
                "web_probes": self.c["web_probes"], "solana_probes": self.c["solana_probes"],
                "attempts_per_min": self.attempts_per_min(),
            },
            "top_passwords": top(self.passwords, 10),
            "top_usernames": top(self.usernames, 10),
            "top_countries": top(self.countries, 8),
            "countries_all": dict(self.countries),
            "top_commands": top(self.commands, 8),
            "top_web_paths": top(self.web_paths, 8),
            "top_rpc_methods": top(self.rpc_methods, 8),
            "hourly": [{"hour": h, **self.hourly.get(h, {})} for h in range(hours)],
            "feed": list(self.feed)[::-1],
            "downloads": self.downloads[-10:][::-1],
        }
