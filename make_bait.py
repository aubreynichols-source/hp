#!/usr/bin/env python3
"""Creates the BAIT FILES that attackers find inside the fake shell.

All keys are freshly generated throwaways: they are not authorized anywhere and the wallets
hold 0 SOL. NEVER send funds to them. Their public addresses are saved to bait_wallets.txt so
you can watch them on a block explorer (any activity = someone stole and used them).

  python3 make_bait.py OUT_DIR WALLETS_FILE
"""
import json
import os
import random
import secrets
import subprocess
import sys
import tempfile
import uuid

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
WORDS = ("abandon ability absorb abstract acid acoustic adapt address adjust admit adult advance "
         "afraid again agent agree airport aisle alarm album alert alien almost alpha amazing anchor "
         "angle animal ankle answer antenna anxiety apart april arena armor arrow artist aspect auction "
         "august avocado awake badge bamboo banner barrel basket battle beach behave belt bicycle blanket "
         "blossom bounce bracket brave breeze bridge bronze bubble cabin cactus camera canal canyon cargo "
         "castle cement cherry choice cinnamon circle clever cliff coconut comet copper coral cousin cradle "
         "crystal cube dash dawn desert diamond dinosaur dolphin donkey dragon drift eagle echo eclipse "
         "elegant ember engine enrich falcon fiber flame fossil galaxy garlic glacier harbor hazard horizon "
         "island ivory jaguar jungle kernel kiwi lantern lava lemon lunar magnet maple meadow mercy").split()


def b58(data: bytes) -> str:
    n, out = int.from_bytes(data, "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out


def solana_keypair():
    """Real-format ed25519 Solana keypair via openssl. Returns (json_text, address)."""
    priv = subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-outform", "DER"],
                          capture_output=True, check=True).stdout
    pub = subprocess.run(["openssl", "pkey", "-inform", "DER", "-pubout", "-outform", "DER"],
                         input=priv, capture_output=True, check=True).stdout
    seed, pk = priv[-32:], pub[-32:]
    return json.dumps(list(seed + pk)), b58(pk)


def ssh_key(comment):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "k")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", comment, "-f", p], check=True)
        return open(p).read(), open(p + ".pub").read()


def put(root, path, text, mode=0o644):
    full = os.path.join(root, path.lstrip("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        f.write(text)
    os.chmod(full, mode)


def main():
    out, wallets_file = sys.argv[1], sys.argv[2]
    wallets = {}

    for path, label in [
        ("/root/.config/solana/id.json", "root default CLI wallet"),
        ("/home/sol/validator-keypair.json", "validator identity"),
        ("/home/sol/vote-account-keypair.json", "vote account"),
        ("/home/sol/keys/authorized-withdrawer-keypair.json", "WITHDRAW AUTHORITY (the jackpot file)"),
        ("/home/sol/keys/hot-wallet.json", "hot wallet"),
    ]:
        kp, addr = solana_keypair()
        put(out, path, kp + "\n", 0o600)
        wallets[path] = (label, addr)

    priv, pub = ssh_key("validator-admin@sol-validator-01")
    put(out, "/root/.ssh/id_ed25519", priv, 0o600)
    put(out, "/root/.ssh/id_ed25519.pub", pub)
    put(out, "/home/sol/.ssh/id_ed25519", priv, 0o600)

    phrase = " ".join(random.SystemRandom().sample(WORDS, 24))
    put(out, "/root/wallet-recovery-phrase.txt",
        "# Treasury wallet - DO NOT LOSE\n# moved here from laptop, TODO: put in cold storage\n\n" + phrase + "\n", 0o600)

    put(out, "/home/sol/.env",
        "# validator ops\n"
        f"RPC_URL=http://127.0.0.1:8899\n"
        f"HELIUS_API_KEY={uuid.uuid4()}\n"
        f"JITO_AUTH_KEYPAIR=/home/sol/keys/hot-wallet.json\n"
        f"BINANCE_API_KEY={secrets.token_hex(32)}\n"
        f"BINANCE_API_SECRET={secrets.token_hex(32)}\n"
        f"TELEGRAM_BOT_TOKEN={random.randint(10**9, 10**10)}:{secrets.token_urlsafe(26)}\n"
        f"DB_PASSWORD={secrets.token_urlsafe(12)}\n", 0o600)

    put(out, "/home/sol/NOTES.txt",
        "validator setup notes\n"
        "- identity:  ~/validator-keypair.json\n"
        "- vote acct: ~/vote-account-keypair.json\n"
        "- withdrawer is in ~/keys/  (FIXME: should NOT live on this box, move to hardware wallet)\n"
        "- stake: ~41,200 SOL delegated\n"
        "- exchange api keys in ~/.env\n")

    put(out, "/root/.bash_history",
        "solana-keygen new -o /home/sol/validator-keypair.json\n"
        "solana-keygen new -o /home/sol/keys/authorized-withdrawer-keypair.json\n"
        "solana balance /home/sol/keys/hot-wallet.json\n"
        "cat /root/wallet-recovery-phrase.txt\n"
        "nano /home/sol/.env\n"
        "systemctl restart sol\n")

    with open(wallets_file, "w") as f:
        f.write("# BAIT wallets: 0 SOL, never fund them. Watch them on https://solscan.io/account/<address>\n")
        for path, (label, addr) in wallets.items():
            f.write(f"{addr}  {label}  ({path})\n")
    print(f"Bait files written to {out}")


if __name__ == "__main__":
    main()
