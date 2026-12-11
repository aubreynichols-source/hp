#!/usr/bin/env bash
# =====================================================================================
#  24-hour honeypot experiment: one-shot setup for a FRESH Ubuntu 22.04 / 24.04 VPS
#
#  What bots will see (all FAKE, nothing real can be taken over):
#    port 22   SSH     -> Cowrie fake shell, accepts the most common leaked passwords
#    port 23   Telnet  -> Cowrie (IoT/router botnets love telnet)
#    port 80   HTTP    -> fake web server that logs exploit probes
#    port 8899 RPC     -> fake Solana validator JSON-RPC
#  Your REAL ssh moves to port $ADMIN_PORT (default 22222).
#
#  Usage:   sudo bash setup.sh
# =====================================================================================
set -euo pipefail
ADMIN_PORT="${ADMIN_PORT:-22222}"
BASE=/opt/honeypot
APP=$BASE/app
KIT="$(cd "$(dirname "$0")" && pwd)"
c(){ printf "\n\033[1;35m==> %s\033[0m\n" "$*"; }
die(){ printf "\n\033[1;31mERROR: %s\033[0m\n" "$*"; exit 1; }

[[ $EUID -eq 0 ]] || die "Run as root:  sudo bash setup.sh"
grep -qi ubuntu /etc/os-release || echo "Warning: tested on Ubuntu only."
[[ -f "$KIT/userdb.txt" && -f "$KIT/dashboard.py" ]] || die "Run this from inside the honeypot-kit folder."

c "1/7  Installing packages (docker, python)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq docker.io python3 python3-maxminddb curl ca-certificates gzip openssl openssh-client >/dev/null
systemctl enable --now docker >/dev/null

c "2/7  Opening firewall ports (if ufw is on)"
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  for p in "$ADMIN_PORT" 22 23 80 8899; do ufw allow "$p/tcp" >/dev/null; done
  echo "ufw: allowed $ADMIN_PORT, 22, 23, 80, 8899"
else
  echo "ufw not active. Also check your VPS provider's cloud firewall allows: $ADMIN_PORT 22 23 80 8899"
fi

c "3/7  Moving YOUR real SSH to port $ADMIN_PORT"
HAS_KEY=0
for f in /root/.ssh/authorized_keys /home/*/.ssh/authorized_keys; do [[ -s "$f" ]] && HAS_KEY=1; done
sed -i -E 's/^[[:space:]]*Port[[:space:]]+/#&/' /etc/ssh/sshd_config
{
  echo "# added by honeypot setup"
  echo "Port $ADMIN_PORT"
  if [[ $HAS_KEY == 1 ]]; then
    echo "PasswordAuthentication no"
    echo "KbdInteractiveAuthentication no"
  fi
} > /etc/ssh/sshd_config.d/00-honeypot-admin.conf
[[ $HAS_KEY == 1 ]] && echo "SSH key found -> password login disabled on your real SSH." \
                    || echo "WARNING: no SSH key found, so your real SSH still allows passwords. Use a STRONG one, or add a key and re-run."
# Ubuntu 22.10+ uses socket activation, which ignores 'Port'. Switch to the classic service.
if systemctl is-enabled ssh.socket >/dev/null 2>&1; then
  systemctl disable --now ssh.socket >/dev/null 2>&1 || true
  systemctl enable ssh.service >/dev/null 2>&1 || true
fi
sshd -t || die "sshd config test failed. Nothing restarted."
systemctl restart ssh
sleep 2
ss -tln | grep -q ":$ADMIN_PORT " || die "SSH is not listening on $ADMIN_PORT. Stopping before touching port 22."
if ss -tlnp | grep -E ":22 " | grep -q sshd; then die "Real sshd still holds port 22. Check /etc/ssh/sshd_config."; fi
echo "Real SSH now on port $ADMIN_PORT. Existing sessions stay connected."

c "4/7  Preparing folders"
mkdir -p "$BASE"/{log,downloads,tty} "$APP"
chown -R 999:999 "$BASE"/{log,downloads,tty}   # 999 = cowrie user inside the container
chmod 755 "$BASE"/{log,downloads,tty}
cp "$KIT"/{userdb.txt,honeylib.py,dashboard.py,dashboard.html,report.py,bait_services.py,pwned_motd.txt,set-video-link.sh,make_bait.py} "$APP"/
# "you've been pwned" message shown after a successful fake login (change the link any time)
bash "$APP/set-video-link.sh" "${VIDEO_URL:-Video coming soon - stay tuned}"
# keep your own IP out of the stats
MYIP="${SSH_CLIENT%% *}"
{ echo "# IPs ignored by dashboard/report (yours)"; [[ -n "$MYIP" ]] && echo "$MYIP"; } > "$BASE/exclude_ips.txt"
[[ -n "$MYIP" ]] && echo "Excluding your IP ($MYIP) from stats. Add more to $BASE/exclude_ips.txt"

c "5/7  Downloading free GeoIP country database (DB-IP Lite, CC-BY 4.0)"
for M in "$(date -u +%Y-%m)" "$(date -u -d "$(date -u +%Y-%m-01) -1 month" +%Y-%m)"; do
  if curl -fsSL "https://download.db-ip.com/free/dbip-country-lite-$M.mmdb.gz" | gunzip > "$BASE/geo.mmdb.tmp" 2>/dev/null \
     && [[ -s "$BASE/geo.mmdb.tmp" ]]; then mv "$BASE/geo.mmdb.tmp" "$BASE/geo.mmdb"; echo "GeoIP: $M"; break; fi
done
[[ -f "$BASE/geo.mmdb" ]] || echo "GeoIP download failed. Countries will show as '??' (everything else works)."

c "6/7  Starting the fake services"
# Bait files inside the fake shell: throwaway Solana keypairs (0 SOL), SSH key, seed phrase, .env
docker pull -q cowrie/cowrie:latest >/dev/null
rm -rf "$BASE/bait-files" && install -d -m 700 "$BASE/bait-files" "$BASE/fs"
python3 "$APP/make_bait.py" "$BASE/bait-files" "$BASE/bait_wallets.txt"
docker run --rm --user 0 -v "$BASE/bait-files":/bait:ro -v "$BASE/fs":/fs cowrie/cowrie:latest -c "import cowrie, os, shutil; from cowrie.scripts.fsctl import fseditCmd; shutil.copy(os.path.join(os.path.dirname(cowrie.__file__), 'data', 'fs.pickle'), '/fs/custom.pickle'); ed = fseditCmd('/fs/custom.pickle'); [ed.onecmd('touch %s %d' % (os.path.join(r, f)[5:], os.path.getsize(os.path.join(r, f)))) for r, _, fs in os.walk('/bait') for f in fs]; ed.onecmd('embed /bait')" \
  | grep -E "Embedded" || die "Could not add bait files to the fake filesystem"
chmod 755 "$BASE/fs"; chmod 644 "$BASE/fs/custom.pickle"
echo "Bait wallets (0 SOL, never fund them) saved in $BASE/bait_wallets.txt"

# Cowrie (SSH + Telnet), sandboxed in Docker with memory/process limits
docker rm -f cowrie >/dev/null 2>&1 || true
docker run -d --name cowrie --restart unless-stopped \
  -p 22:2222 -p 23:2223 \
  -e COWRIE_TELNET_ENABLED=yes \
  -e COWRIE_HONEYPOT_HOSTNAME=sol-validator-01 \
  -e COWRIE_HONEYPOT_CONTENTS_PATH=/honeyfs-custom \
  -e COWRIE_SHELL_FILESYSTEM=/fs/custom.pickle \
  -v "$BASE/fs":/fs:ro \
  -v "$BASE/honeyfs":/honeyfs-custom:ro \
  -v "$BASE/log":/cowrie/cowrie-git/var/log/cowrie \
  -v "$BASE/downloads":/cowrie/cowrie-git/var/lib/cowrie/downloads \
  -v "$BASE/tty":/cowrie/cowrie-git/var/lib/cowrie/tty \
  -v "$APP/userdb.txt":/cowrie/cowrie-git/etc/userdb.txt:ro \
  --memory 512m --pids-limit 256 --security-opt no-new-privileges \
  cowrie/cowrie:latest >/dev/null

# Bait web + Solana RPC, as a locked-down unprivileged system service
id honeybait >/dev/null 2>&1 || useradd -r -s /usr/sbin/nologin honeybait
cat > /etc/systemd/system/honeypot-bait.service <<EOF
[Unit]
Description=Honeypot bait services (fake web :80 + fake Solana RPC :8899)
After=network-online.target
[Service]
User=honeybait
ExecStart=/usr/bin/python3 $APP/bait_services.py --log-dir /var/log/honeypot-bait
LogsDirectory=honeypot-bait
LogsDirectoryMode=0755
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
MemoryMax=256M
TasksMax=200
Restart=always
[Install]
WantedBy=multi-user.target
EOF
ln -sfn /var/log/honeypot-bait "$BASE/bait-log"

# Dashboard (localhost only, reach it through an SSH tunnel)
cat > /etc/systemd/system/honeypot-dashboard.service <<EOF
[Unit]
Description=Honeypot live dashboard (127.0.0.1:8080)
After=docker.service
[Service]
WorkingDirectory=$APP
ExecStart=/usr/bin/python3 $APP/dashboard.py --base $BASE --host 127.0.0.1 --port 8080
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
Restart=always
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now honeypot-bait honeypot-dashboard >/dev/null

c "7/7  Starting the 24-hour clock"
sleep 3
docker ps --filter name=cowrie --format '{{.Status}}' | grep -q Up || die "Cowrie container failed. Run: docker logs cowrie"
date -u +%Y-%m-%dT%H:%M:%SZ > "$BASE/START_TIME"
systemctl restart honeypot-dashboard
IP=$(curl -fsS4 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')

cat <<EOF

=====================================================================
  HONEYPOT IS LIVE. Clock started: $(cat "$BASE/START_TIME")
=====================================================================
 1) BEFORE closing this window, open a NEW terminal and test:
        ssh -p $ADMIN_PORT $(logname 2>/dev/null || echo root)@$IP

 2) Watch the dashboard (run on YOUR computer, keep it open):
        ssh -p $ADMIN_PORT -L 8080:localhost:8080 $(logname 2>/dev/null || echo root)@$IP
    then open  http://localhost:8080  (full-screen it and record)

 3) B-roll of "being the hacker" (your IP is excluded from stats):
        ssh root@$IP          password: 123456   (fake shell!)

 4) Numbers for each update segment:
        cd $APP && python3 report.py --base $BASE --at 6 --out ~/report-h6

 5) Once your video is posted, update the "you've been pwned" link:
        bash $APP/set-video-link.sh https://youtu.be/YOUR_VIDEO

 6) Watch the bait wallets on solscan.io (activity = someone stole a key and used it):
        cat $BASE/bait_wallets.txt

 7) Replay a bot's session like a movie:
        ls $BASE/tty | head
        docker exec -it cowrie /cowrie/cowrie-env/bin/playlog var/lib/cowrie/tty/<FILE>

 When done (after 24h): copy the logs/reports, then DESTROY the VPS.
=====================================================================
EOF
