# ZombieFront

Hold the line. Every night the dead come in from the sea. Build defences and survive until dawn.

ZombieFront is the third game in the Moneyfront / Frontline family. It lives in this repo so it can reuse the server,
accounts, map maker and Steam build later. No real money, wallets or crypto anywhere in ZombieFront.

## Milestone 2: depth

Play: `npm start`, then http://localhost:3000/zombie. Pick a map on the start screen, or use `?map=normandy|kanto|alps|city|islands`.

- **Zombies:** Walker; Runner (2.2× speed, half HP); Brute (slow, 8× HP, 30 damage a second, so it breaks walls, and MG turrets aim at it first);
  Swimmer (starts out at sea and lands anywhere on the coast); Spitter (stops 4 tiles away and spits at turrets first, then anything);
  Horde Boss (last night only, one per spawn edge, 120× HP, HP bar). Each clump is one kind, so they come ashore together.
- **Wave table:** horde = 90 × 1.6^(night−1). Runners from night 2 (15%), brutes from night 3 (4%, +1% a night, each with a walker escort),
  swimmers from night 4 (8%), spitters from night 5 (5%), bosses on the last night. Dusk names the extra kinds coming.
- **Defences:** Wall 8 and Gate 20 (both drag-to-draw; gates let rail through), MG 150, Mortar 250 (range 16, not under 3, lobs a shell at the
  thickest crowd, 1.8-tile blast), Searchlight 100 (sweeps a cone toward the nearest zombie; lit zombies are 35% slower and 15% easier to hit),
  Barracks 200 (+40 troop cap), Depot 200 (70 gold a dawn; lays a right-angle rail line to the CP or onto existing rail; linked pays double,
  infection on the line cuts it), Harbour 180 (on your coast; a supply ship sails in from the map edge every 15 s of daylight and pays 50 on arrival).
- **Specials:** Flare (free, 30 s recharge, slows everything in 6 tiles by 45% for 8 s), Airstrike (200 gold, 45 s recharge, lands after 1.5 s, 40 damage in 4 tiles).
- **Troops** (Moneyfront's attack slider): pick Troops, set the share, tap infected land to win it back (1 troop a tile) or land next to yours to claim it (2 a tile).
  Troops refill 3 a second by day, 1 at night. Dawn still reclaims the 120 infected tiles nearest the CP for free.
- **Dawn upgrades:** pick one of three from 12 (fire rate, range, accuracy, tougher walls, cheaper walls, mortar blast, +120 gold a dawn,
  depot pay, CP health, special recharge, troop cap, searchlight slow). If you don't pick in 15 s, the first is taken.
- **Maps** (hand-laid from the real geography; the map maker import comes later):
  Normandy Coast (five beaches, bluffs with gaps), Japanese Coast (bay, harbour city blocks and streets, beaches plus an inland edge),
  Mountain Pass (one valley through the Alps with three narrow gaps, hordes from high cols and an old tunnel),
  City Siege (street grid, blocks are walls, a canal with three bridges, hordes from all four edges),
  Islands (main island plus four neighbours joined by shallows; only swimmers can reach the outer rocks).

Tests (all run): `node tests/zombie-depth.test.js` (98 checks) and `node tests/zombie-depth-browser.test.js` (45 checks), plus the Milestone 1 suites (46 + 45).
3,000 mixed zombies round 41 firing turrets, mortars and searchlights: about 2 ms per sim tick in Node.

Balance has only been checked with a scripted bot: a ring of MG turrets holds 3 nights on every map and usually all 7; no defences falls by night 2.
It needs people to play it.

Not done yet in Milestone 2: the map maker's spawn-edge tool and real-world import for these maps, and co-op sharing (Milestone 3).

## Milestone 1: solo prototype (this branch)

Play it: `npm start`, then open http://localhost:3000/zombie (`?seed=N` for a fixed run, `?nights=N` for a shorter one).

- **Map:** Normandy Coast, 240×150 tiles. Channel to the north, the Cotentin peninsula to the west, the Vire bay,
  bluffs with five draws (gaps) behind the central beaches, dunes, hedgerows inland and the Orne estuary to the east.
  Five beach sectors: Quinéville, Grandcamp, Vierville, Arromanches, Ouistreham. Hand-laid from the real coastline for now;
  Milestone 2 swaps in the map maker's Natural Earth import.
- **Your land** is the blue fill inland. Walkers infect the tiles they cross (sick green with dark-red cores); infected land
  pays no income and can't be built on. At dawn your troops win back the 200 infected tiles nearest the Command Post.
- **Day** (60 s on day 1, then 45 s): build. **Dusk** (10 s): red rings and arrows mark tonight's beaches with a rough horde size.
  **Night** (100 s, +8 s a night): walkers come ashore in clumps during the first 55% and walk inland. **Dawn** (4 s): the rest burn off in the sun,
  you get income (250 + 1 per 40 clean tiles) and the Command Post repairs 25%.
- **Walkers:** 80 on night 1, ×1.55 a night (about 1,100 on night 7), 3 HP rising to 6. They follow a flow field
  (distance from the Command Post over walkable tiles), recomputed only when something is built or destroyed. Walls cost
  extra on the field, so hordes go round a wall if there is a way and chew through it if there is not.
- **Wall** 8 gold, drag to draw a line (preview shows tiles and cost). **MG turret** 150 gold, range 7, 6 shots a second, aims at the nearest walker.
  **Sell** gives half back (less if damaged). Walkers damage anything blocking them at 5 HP a second.
- **Win:** survive night 7. **Lose:** the Command Post falls.
- **Controls:** drag to pan, wheel or pinch to zoom; 1 wall, 2 turret, 3 sell, Esc pan, P pause; speed 1×/2×/4×.

### Files

| File | What |
|---|---|
| `public/zf/rules.js` | All game rules, no DOM. Loads in the browser and in Node (tests now, the multiplayer server in Milestone 3). Seeded RNG and a fixed 30 Hz tick, so a seed plus the same commands gives the same run. Zombies are typed arrays (`Float32Array` positions, `Uint16Array` HP). |
| `public/zombie.html` | The page: canvas renderer, camera, HUD, dock, overlays. Family branding (colours, Barlow Condensed / DM Sans / JetBrains Mono / Rajdhani, lime Z badge). |
| `tests/zombie-rules.test.js` | 46 headless checks: map, flow field, building, walls, day/night, walkers, turrets, win/lose, determinism, performance. |
| `tests/zombie-browser.test.js` | 44 Playwright checks in Chromium: start screen, HUD, click-to-build, drag walls, sell, pause/speed, dusk warning, night, lose, win, 3,000 walkers on screen, phone width. |
| `tests/zombie-depth.test.js`, `tests/zombie-depth-browser.test.js` | Milestone 2 checks (headless and Playwright). |
| `tests/zf-serve.js` | Small static server the browser test starts for itself. |

### Tests

```
node tests/zombie-rules.test.js
node tests/zombie-browser.test.js     # needs Playwright with Chromium installed
```

Last run (Linux, headless Chromium with a software canvas): rules 46/46, browser 44/44.
3,000 walkers: 0.4 ms per sim tick in Node, even packed round 40 firing turrets; in the page, 60 fps with about 7 ms to draw a frame.

### Not in Milestone 1

Other zombie types, mortars, searchlights, gates, depots and rail, harbours, specials, dawn upgrade picks, troops and the
attack slider, other maps, co-op, Credits, the bunker hideout, cosmetics, map maker spawn-edge tool, Steam build.
Balance has only been checked with a scripted defence (a tight turret ring wins all 7 nights; no defence falls on night 1), not with people.

## The line (after Milestone 2)

- Big maps play at half size by default (`ZF.CONFIG.scale`, page `?full=1` for full size).
- Route maps (`ZF.ROUTES`, built by `routeMap`) are a road in a line, west to east, cut by barriers (ridge, river, woods).
  The only ways through are 3-tile tunnels, bridges and cuttings: the choke points. You own the whole road, so you can
  build at every one. The dead only come in at the west end.
- Each barrier, and the town, is a line (`g.fronts`). A line falls when `RULES.breach` zombies are past it at once.
  Lines that hold all night pay `RULES.lineBonus` gold at dawn. All lines are manned again each day.
- Campaign (`ZF.CAMPAIGN`, now "The Road West", see below): eight stops, three levels (3/4/5 nights),
  three modes. Medals are for the share of line-nights held (gold 60%, silver 30%, bronze for surviving).
  Progress is kept by the page in localStorage for now; no Credits are involved. The server takes it over in Milestone 4.
- The page lists all eight stops but only the first is playable until the bridge and city maps exist; the rest say
  "Soon". `?all=1` opens them all for testing. `?map=<id>&level=1` opens any map directly.
- Tests: `node tests/zombie-half.test.js`, `node tests/zombie-line.test.js`, `node tests/zombie-line-browser.test.js`.
- Balance is bot-tested only. Level 3 Nightmare has not been beaten by the bot.

## Waves, civilians and stars (2026-12-08, after the first playtest)

No day and night any more: one run in daylight, wave after wave. Inside the rules the phases keep their old names
(`day` = the build gap before a wave, `dusk` = incoming, `night` = the wave, `dawn` = cleared: income and an upgrade pick).

- **Waves** (`RULES.horde` = 80 × 1.42^(wave−1), walkers 2 HP rising by one every three waves): a crowd, not a handful.
  The build gap is 45 s before wave 1, then 25 s; the **Send** button (N) brings the wave now. The top bar shows where
  the next wave lands the whole gap. A wave ends as soon as the last of them is down (`RULES.waveMinMs`); if it runs out of
  time (`RULES.nightMs`, a cap) whoever is still walking stays on the map, nothing burns off. The upgrade pick pauses the
  game in the page until you choose (the rules still take the first after 15 s, for the bots).
- **Civilians** (`g.civs`, 100 a map): every zombie that gets past the town line (`g.townX`; on maps without one, at the
  Command Post) takes one, once (`g.zin`). The page flashes the counter and says how many are left. None left is a fail
  (`g.lostWhy = 'civs'`), as is the Command Post falling (`'cp'`).
- **Pass or fail, stars** (`ZF.stars`, `ZF.civsSaved`): three stars for 90% of the civilians protected, two for 60%, one for
  any pass, none for a fail. Progress is `{ stars, civs }` per map, level and mode; stars show on the road screen.
  Levels are 5, 7 and 9 waves. The Horde Boss is 40× walker HP and comes on every other beach of the last wave.
- **The Command Post shoots back** (`g.cpGun`, garrison rifles), so stragglers that reach it die instead of chewing on it.
- **Lines** count only the dead `RULES.breachPast` (8) tiles past them, so a horde dying at the tunnel mouth is not a breach.
- Route maps: zombies walk 1.4× (`map.zspeed`), the hordes land in the first quarter of the wave.
- Page: the whole map fits between the top bar and the dock at zoom 1 (a fly over the war); guns and dots read at that zoom.
- Bot balance (tests/zombie-line.test.js, a bot that reads where the wave lands and guns those tunnels): Coast Road level 1
  normal 2–3 stars, hard 2–3, level 2 normal passes on most seeds, nightmare and level 3 are not beaten by the bot.

Tests (all run, 2026-12-08 16:05 UTC): rules 52, depth 109, half 34, line 142, browser 45, depth-browser 47, line-browser 49.

## Look, art and powerups (2026-12-08)

- No blocks: `bakeTerrain` in `public/zombie.html` draws every kind of ground as a soft mask, so the tile grid the rules
  run on never shows. Walls are thick round lines. Zombies are round dots.
- Coast Road is organic and has a long landing beach: 120x72, four tracks that wind (`map.trackY(k, x)`), barrier edges
  that wander, town streets that bend. Lines are shown as a ring on every way through.
- Garrison (`BUILD.garrison`): cheap, very tough, short-range rifles. It does not take the turret upgrades.
- Custom art: `public/zf/img/turret.png`, `mortar.png`, `garrison.png` (see the README there). Replace the files to
  change the pictures. The single-file build inlines them as `window.ZF_ART`.
- Flare and Airstrike are off the bar in the campaign. Powerups are handed out by the level (`CAMPAIGN.levels[n].powerups`)
  and are all you get: level 1 one helicopter, level 2 adds a fire bomb, level 3 adds an airstrike. Skirmish maps keep
  the old gold-and-cooldown flare and airstrike.
- Routes: all walkable land is yours from the start, beach included, and you can build on land the dead have taken.
  There it takes `RULES.buildMsTaken` (8 s), starts at half strength, and guns are silent until done (`g.sites`).
  Rock, water, woods and rooftops answer "terrain". Skirmish maps keep the old land rules.

## Units, skills and the third front end (2026-12-09)

The page was rebuilt from scratch (`public/zombie.html`): one quiet top bar, one dock with every unit and skill a tap away,
no build menu, no slider, no walls, no grid. Any drag looks around, a tap uses the tool, Escape puts it down.

- **Placeable units** (`ZF.MENU`): Turret (150, rapid fire, short reach), Mortar (250), MLRS (400, a salvo of rockets
  scattered over the thickest crowd, far off, `BUILD.mlrs`) and Garrison (200, a strongpoint that releases troops). Each
  placed unit has **its own level** (1–3): the Upgrade tool (U) on a unit costs 0.8× then 1.2× its price (`RULES.upMul`)
  and is paid from the gold passed waves earn. `ZF.upgrade(g, tile)`, `ZF.upgradeCost`, `ZF.upgradeText`. Effects per
  level: turret +30% rate and +0.75 reach, mortar reloads faster and blasts wider, MLRS +2 rockets, garrison releases more
  and keeps more alive (`RULES.garrisonSquad(lv)` = 1 + lv every 12 s, `garrisonHold(lv)` = 4 × (1 + lv)). Walls, gates,
  searchlights, barracks, depots and harbours are `off` on route maps (`canBuild` says `unknown`); skirmish maps keep them
  in the rules for the old tests.
- **Troops are units on the map** (`g.units`, `ZF.TROOP`): blue dots in the same style as the dead. A squad lands where you
  tap (`ZF.drop(g, x, y, n)`, 8 out of the troop pool), fights what it sees (`sight` 10, `range` 4), wins back the ground it
  stands on, and when nothing is in sight walks to the nearest of the dead anywhere on the map. The dead bite whoever they
  walk into. Garrisons release squads of their own (`unit.home` = the garrison tile). `ZF.clear(g, tile)` still works and
  drops a squad there.
- **Skills** (`ZF.SPECIALS`, `ZF.SKILL_IDS`, cooldowns in `g.special`, unlocked per level in `CAMPAIGN.levels[].skills`,
  all six on skirmish maps): Paratroops (15 s, costs troops), Helicopter (90 s; it stays up for the whole run, `dur` 0, up to three,
  and flies from crowd to crowd, `speed` 7, `sight` 18), Fire bomb (45 s), Airstrike (60 s, free), Tank column (90 s; rolls out of the Command Post toward
  the spot, then hunts for 45 s with a cannon and a hull MG, `g.tanks`), Gunboat (75 s; appears on the water nearest the
  spot and shells the thickest crowd for 30 s, `g.boats`; "no water" if none within 30). Level 1: paratroops and
  helicopter; level 2 adds fire bomb and airstrike; level 3 the tank and the boat. The flare is gone (`off`).
- **Look**: units are drawn as simple marks (`glyph()` in the page), the same on the dock; a PNG listed in
  `public/zf/img/art.json` replaces one. The Command Post yard is round. Taken ground is a soft blurred stain, not tiles.
- Dawn picks lost Concrete and Salvage and gained Drill (troops +50% damage) and Reserves (garrisons release 2 more).

Tests after this: zombie-rules 52, zombie-depth 116, zombie-half 34, zombie-line 145, zombie-browser 47,
zombie-depth-browser 45, zombie-line-browser 48 (487, all passing 2026-12-09).

## Beachfront (2026-12-09, replaces Coast Road as stop 1)

The first stop is a beachfront now, since stop 2 will be a bridge and stop 3 a city: sea, a long beach, **the seawall**
(four ramps up), the promenade, **the seafront row** of hotels (three streets through), the avenue, **the blocks** (two
avenues through), a park of palms, then the town. New route segment types in `routeMap`: `seawall` (bluff), `row` and
`blocks` (buildings), `park` (scattered woods); built things wander less than banks (`edge(..., urban)`). On a route every
walkable tile is yours, pockets the road cannot reach included. Map id is still `route`.

## Map styles and the main menu (2026-12-09)

The main menu is a screen of its own (`#start` is full-bleed, not a box over the game). It has a **Map style** row:
Field map, Tactical, Survey paper, Satellite (`STYLES` in the page; `?style=` or `localStorage zf.style`). A style is a
palette for the same terrain bake (ground, sand, water tiers, bluff, woods, building, road, rooftops, plus optional roof
shadows and outlines); picking one rebakes the map.

## The road west and the globe menu (2026-12-09)

- Story: the dead came ashore on the Atlantic and are walking west toward something they call a utopia. The campaign
  is now `The Road West` (`ZF.CAMPAIGN.name`, `.story`), eight stops east to west: Virginia Beach, VA (Beachfront) >
  Louisville, KY (bridge, `bigriver`) > St. Louis, MO (city, `tworivers` for now) > Wichita, KS > Albuquerque, NM >
  Flagstaff, AZ > Barstow, CA > Santa Monica, CA (`lakeshore`, renamed "The Last Shore": the utopia). Each stop has a
  `kind` label. Map geometry is unchanged: the dead still enter at the left edge and the town is on the right; the
  compass is only on the globe. Stop 2 is to become a bridge map and stop 3 a city map.
- Main menu in the style the user picked (dark navy, chunky pixel buttons, Silkscreen from Google Fonts): panels
  `#pHome` (Campaign / Free play / How to play / Settings), `#pCamp` (the list: place, kind, size, one dot per level
  coloured by stars), `#pDetail` (stop or skirmish page with levels, modes and `#go` Hold the line), `#pFree`
  (`#maps`), `#pSet` (`#styles` map style + reset progress), `#pHow`. `show(id)` switches panels; `zf.panel` and
  `zf.show` are on the test handle. `?map=` opens `#pDetail` directly; otherwise the page opens on `#pHome`.
- The globe (`#globe`): orthographic wireframe earth drawn on a canvas every frame while the menu is up. Land is
  Natural Earth 1:110m from the `world-atlas` npm package, simplified to 1,102 points (Douglas-Peucker 0.6°) and
  inlined as `LAND`. Points behind the globe are pushed to the limb so the fills keep their shape. The road is drawn
  stop to stop, lit as far as it is cleared; the current stop pulses; the two ends are labelled.
- Default map style is now `tactical` (user's pick). The SVG US map (`#usmap`) and the `#skirmish` details are gone.
- Version string `VERSION` (0.4.0) sits top right.
- Tests after this: zombie-rules 52, zombie-depth 116, zombie-half 34, zombie-line 147, zombie-browser 47,
  zombie-depth-browser 47, zombie-line-browser 51 (494). Browser tests go Campaign > stop before Hold the line.

## Bare beach, dugouts, the map title and the menu in our own colours (2026-12-09)

- User: "the beach will have nothing on it, some dugouts, but not buildings or anything else." Beachfront is now sea,
  a long bare beach (`beach: 42`, the dead land within `spawnX: 12` of the water), eight dugouts (`dugouts` on the
  route, 3x2 pits of the new terrain `T.DUGOUT` = 10, walkable like sand), then the dunes (`ridge` 46-52, four ways
  through), scrub, town. Two lines: The dunes and Town limits. The seawall, seafront row and blocks are gone from
  the map (their barrier types stay in `BARRIER` for later maps).
- Cover: `COVER` = 0.5. A unit built on a dugout has twice the health (`maxHp(g, type, i)`); troops standing in one
  take half the bites. The page paints dugouts as a dark pit with a lip of piled sand (`STYLES[*].dugout`).
- Top bar shows where you are: `#mapName` = stop place (or map name) + map, level and mode (skirmish: waves).
- User: "menu needs to be in your colour and have uniqueness so it's not a copy." The menu now uses the game's own
  palette and type: near-black with lime, Barlow Condensed, the skewed Z tile, buttons cut at an angle with a lime
  edge, numbered skewed tiles on the campaign rows, the globe in dark green. Silkscreen is gone.
- Tests: zombie-rules 52, zombie-depth 118, zombie-half 34, zombie-line 143, zombie-browser 47, zombie-depth-browser
  47, zombie-line-browser 51 (492). Bot balance on the bare beach: L1 hard and nightmare 2 stars, L3 normal 2 stars,
  L3 nightmare fell on wave 9.
