# MoneyFront

A browser territory-conquest strategy game (inspired by OpenFront.io) with SOL buy-ins, a cosmetics shop (the Hideout), and a real-world map maker.

> **Prototype.** Devnet only, not accepting real funds. Purchases in the Hideout use a test balance stored in the browser. Real payments, accounts and multiplayer need the backend.

## Run it locally

```
npm install
npm start
```

Open http://localhost:3000. `/game` is single-player, `/game?mp` joins the open multiplayer lobby,
and `/game?room=ANYCODE` is a private room you can share as a link.

`npm run dev` also turns on a testing shortcut that lets a client give itself gold. Never use it in production.

## Multiplayer

- `server.js` serves the site and runs matches over WebSockets (Socket.IO).
- `server/sim.js` loads the match rules straight out of `public/game.html` and runs them headless,
  so single-player and multiplayer always play by the same rules. `server/bridge.js` is the server's handle on a match.
- The server is the only authority: browsers send clicks as commands and draw what the server reports
  (5 updates a second, interpolated on screen). Commands are validated and rate-limited; names are sanitised.
- A lobby starts 20 s after a second player joins, or when the host presses Start. Players get 15 s to pick a start.
  A match ends at 80% of the land, last player standing, or the time limit.
- Reloading the page during a match puts you back in your seat.

Settings (environment variables): `PORT`, `MATCH_MINUTES` (15), `MAX_PLAYERS` (20), `MAX_ROOMS` (40),
`ALLOWED_ORIGINS` (comma-separated, only needed when the pages are served from another address).

Load test: `npm run loadtest -- 20 60 http://localhost:3000` (20 fake players for 60 s).
Last measured on one core: 20 players in one room, 5.6 ms per tick on average (budget 100 ms),
about 47 KB/s of updates per player before compression.

No money is handled anywhere in this code. Matches are free.

## Accounts and progress (server)

The server owns every player's progress: Credits, test SOL, owned cosmetics, what they wear, hideout levels and XP.
Pages keep a copy only for drawing; anything changed in the browser is overwritten from the server on the next load.

- Storage: SQLite, built into Node 22.13+ (`node:sqlite`, no install). File: `DATA_DIR/frontline.db` (default `./data`).
  **On Render's free plan the disk is wiped on every deploy**, so attach a persistent disk and set `DATA_DIR` to it before real players arrive.
- Sign-in: every browser gets a guest account automatically. Privy sign-in (`POST /api/auth/privy`) links to it and keeps the progress;
  set `PRIVY_APP_ID` and `PRIVY_VERIFICATION_KEY` (the public key from the Privy dashboard). Steam sign-in is not wired yet.
- The shop and hideout rules run from the same `tools/pages/skins.js` the pages use, so prices and payouts can't drift apart.
- Every Credits/SOL/XP change is written to a ledger table.
- Multiplayer rewards are worked out by the server from its own result, once per player per match. Single-player matches run in the
  browser, so the server pays them but caps them (20 a day, one per 90 seconds, at least a minute long).
- In multiplayer, what a player wears comes from their account, so nobody can show a skin they don't own.
- `ALLOW_TEST_SOL=1` lets web accounts add pretend SOL for testing. Leave it off in production.
- With no server reachable (a static host alone, or a preview), pages fall back to saving on the device and say so.

Tests: `node tests/api.test.js` (33 checks against a throwaway database).

## Provably fair

- When a lobby opens the server picks a secret seed and shows its SHA-256 hash (the "fairness lock").
- Each browser adds its own seed. Match seed = SHA-256(server secret + ":" + player seeds). It picks the map and seeds every random roll in the match.
- At the end the server publishes the secret and the full command log at `/api/match/CODE`.
- `/fair` checks the secret against the lock in the browser. `npm run verify -- https://your-server/api/match/CODE` replays the whole match and compares the final state.
- Records are saved in the SQLite database, so they survive restarts.

## Two editions: web and Steam

One codebase, one switch. `public/config.js` sets `MF_EDITION` to `'web'` or `'steam'`.

- **web**: SOL is the premium currency in the Hideout; wallet and deposit pages exist (all prototype, no real money moves).
- **steam**: the game is called **Frontline** there (set `GAME_NAME` to change it). No SOL, no wallet, no deposit or sign-in pages, no bounty copy. Cosmetics, bundles and the pass cost Credits only, earned from matches and the hideout.

```
node tools/build-steam.js https://your-multiplayer-server   # writes dist-steam/
cd steam && npm install && npm start                         # opens it as a desktop app (Electron)
```

`cd steam && npm run dist` then builds `steam/release/win-unpacked/`, the folder (with `Moneyfront.exe`) that gets uploaded to Steam.

Tested on Linux: the wrapper runs from source and as a packaged build, and loads the home page, a match and the hideout with no SOL anywhere.
The Windows build has to be made on a Windows PC; the `.exe` has not been run yet. It is not wired to Steamworks (needs a Steam app id).
Every game feature added to `public/` reaches the Steam edition on the next build.

## Deploy

Multiplayer needs a server that stays running and accepts WebSockets. **Vercel cannot run it**
(it only serves the static pages), so host the whole thing as one Node service:

- **Render**: New > Blueprint > pick this repo. `render.yaml` sets everything up.
- **Railway / Fly.io / any VPS**: use the `Dockerfile`, or run `npm ci --omit=dev && node server.js`.

Run a single instance: rooms live in memory, so several instances behind a load balancer would split players up.

If you keep the pages on Vercel anyway, single-player works there as is. For multiplayer, put the server's
address in `public/config.js` and set `ALLOWED_ORIGINS` on the server to the Vercel address.

## Pages

| URL | File | What it is |
|---|---|---|
| `/` | `public/index.html` | Home page |
| `/game` | `public/game.html` | The game (single file: map, AI, economy, military) |
| `/hideout` | `public/hideout.html` | Cosmetics shop, bundles, weekly shelf, season pass |
| `/create` | `public/create.html` | Map maker (real-world places, PNG upload, painting) |
| `/lobby`, `/leaderboard`, `/results`, `/profile`, `/withdraw`, `/deposit`, `/login`, `/settings`, `/creator`, `/admin`, `/terms`, `/math` | `public/*.html` | Site pages (some show labelled sample data) |

Handy game links: `/game?watch` runs a 3-minute AI-only war. `/game?battle` runs a 30-player bot battle where every bot builds cities, rails, ports, launchers and SAM sites and fires missiles. `/game?test` gives unlimited gold for testing (**remove before launch**).

## Source for the site pages

The site pages (everything except `game.html`, `index.html`, `login.html` and `math.html`) are generated from `tools/pages/`:

```bash
cd tools/pages
python3 p_hideout.py      # writes build/moneyfront-hideout.html
```

Copy the result to `public/<name>.html`. `skins.js` (cosmetics catalogue, prices, ownership, season pass) is shared by the Hideout page and the game; if you change it, paste the same code into `public/game.html` too.

## Private access (PIN)

Every page shows a PIN screen first (PIN `12345`, set in `tools/pages/gate.html` and at the top of the hand-made pages). The browser remembers it after one entry. It keeps casual visitors and scanners out; it is not real security, because the PIN is in the page. Search engines are told not to index the site (`noindex`).

## Before launch

- Remove the `?test` unlimited-gold shortcut.
- Move balances, purchases and pass XP to the server (they live in `localStorage` today).
- Never commit secrets (Privy app secret, API keys). Only the public Privy app ID belongs in front-end code.
- Multiplayer has no accounts yet: a player is whoever holds the browser tab. Tie seats to real logins before any money is involved.
- Real-money matches need escrow for buy-ins, server-side payouts, and a legal review of where paid matches can be offered.
