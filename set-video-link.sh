#!/usr/bin/env bash
# Sets the link shown in the "you've been pwned" login message. Takes effect on the next login, no restart needed.
#   bash /opt/honeypot/app/set-video-link.sh https://youtu.be/YOUR_VIDEO
set -euo pipefail
LINK="${1:?Usage: set-video-link.sh <link>}"
BASE=/opt/honeypot
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$BASE/honeyfs/etc"
python3 - "$DIR/pwned_motd.txt" "$BASE/honeyfs/etc/motd" "$LINK" <<'EOF'
import sys
src, dst, link = sys.argv[1:4]
text = open(src).read().replace("__VIDEO_LINK__", link.strip()[:120])
open(dst, "w").write(text.replace("[", "\x1b[").replace("\x1b\x1b[", "\x1b["))
EOF
chmod 755 "$BASE/honeyfs" "$BASE/honeyfs/etc"; chmod 644 "$BASE/honeyfs/etc/motd"
echo "Login message now links to: $LINK"
