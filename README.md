# FPS Arena

**English** | [简体中文](readme_ZH.md)

A complete 3D first-person shooter built with **Python 3.10+**, **Pygame** and
**PyOpenGL**. No external assets: the arena, weapons, enemies and even the sound
effects are generated in code. Play solo against the arena AI or team up with
up to four players over your local network.

## Features

- **OpenGL 3D renderer** inside a Pygame window: perspective camera, depth
  buffering, fog, shaded box geometry, floor grid and a 3D weapon view-model
  with bob, recoil kick, muzzle flash and a modelled rear sight.
- **First-person controls** with WASD movement, sprint, jump, mouse look
  (pointer lock) and arrow keys as a keyboard look fallback.
- **LAN multiplayer (2–4 players)**: host or join a match on the same network
  in **either game mode**. The host runs the arena and enemy AI, while each
  client owns its movement, ammo and reloads. Includes a lobby with mode
  selection, built-in LAN discovery, manual IP entry, shared enemy health,
  synced player health and a combined kill leaderboard.
- **Collision detection** against walls and crates (circle vs. AABB, resolved
  per axis so you slide along walls instead of clipping through them).
- **10 named NPCs** (Viper, Rook, Ghost, Bishop, Havoc, Nyx, Talon, Cinder,
  Wraith, Kilo) with floating name plates. They patrol, spot targets with real
  line-of-sight ray casts, and fight in the selected mode, retaliating when
  shot. They also learn: every landed shot raises an NPC's marksmanship, so
  its chance of aiming for the head keeps growing. An NPC headshot is an
  instant kill on you or on a rival. Each NPC also banks **$60 per kill plus a
  $90 headshot bonus** and spends it in its own shop, upgrading step-by-step
  from a pistol to rifles, shotguns, sniper rifles and finally the minigun.
- **Two game modes**: **Free For All** (all ten NPCs hunt the player and each
  other) and **Team Battle** (you and five BLUE NPC allies against five RED
  NPCs; friendly fire is off, and team scores appear in the HUD and on the
  leaderboard).
- **Three difficulties**: **EASY**, **MEDIUM** and **HARD** scale NPC damage,
  accuracy, sight range, fire rate and how quickly they learn to go for
  headshots.
- **Player health** that regenerates out of combat, damage flash, elimination
  screen and automatic respawn at the safest spawn point.
- **10 weapons** with individual damage, fire rate, recoil, spread, magazine,
  reload time and price. Headshots are always lethal and pay a bounty.
- **Shop (`B`)** for buying and equipping weapons; purchases auto-equip and
  autosave, and purchases are rejected when funds are insufficient.
- **Kill leaderboard (`TAB`)** ranking every human player (including LAN
  teammates) against all ten NPCs, with kills, headshot counts and every NPC's
  bank balance (LAN teammates have no bank and show `—`).
- **Persistent progression**: money, unlocked weapons, equipped weapon, player
  level and XP are stored in a JSON profile. The profile autosaves every
  **5 seconds** during play, and also on exit, level-up and purchases; `F5`
  saves manually.
- **Continue or start over**: the main menu offers CONTINUE (loads the saved
  profile), NEW GAME (wipes progression and writes a fresh profile) and
  CLEAR SAVE (deletes `savegame.json`). New Game and Clear Save ask for
  confirmation first.
- **Procedural audio**: five synthesised gunshot voices shared across the
  arsenal (pistol, rifle, shotgun, sniper, minigun), plus hit/headshot pings,
  reload clicks, a jump whoosh and distance-attenuated enemy rifle fire, all
  synthesised at startup with `pygame.mixer`.
- **Main menu** with an orbiting arena backdrop (the brawl keeps running),
  clickable mode/difficulty selectors, CONTINUE / NEW GAME / ARMORY /
  CO-OP LAN / SETTINGS / CLEAR SAVE / QUIT, a bottom-left name button, and a
  pause menu.
- **English and Simplified Chinese UI**, switchable in Settings and remembered
  in `config.json`.
- **Custom player name**: choose a display name (up to 16 characters) in
  Settings. It appears in kill and death HUD messages, on the TAB leaderboard
  and death screen, and it is your identity in LAN matches. Stored in
  `config.json`, so New Game and Clear Save leave it alone.

## Requirements

| Component | Version |
|-----------|---------|
| Python | 3.10 or newer |
| Pygame | 2.5+ (`pygame-ce` is installed automatically on Python 3.14+) |
| PyOpenGL | 3.1.7+ |
| NumPy | 1.26+ (PyOpenGL array handling) |

Works on macOS, Windows and Linux. Any GPU/driver that supports OpenGL 2.1 is
enough (the renderer uses the fixed-function pipeline, no shaders).

LAN co-op additionally requires all players to be on the same local network,
with **UDP port 7777** reachable between their machines. No extra Python
packages are needed; networking uses the standard library.

## Quick start

### macOS

Double-click **`start.command`** (or run `./start.command` in Terminal). It
finds a Python 3.10+ interpreter, creates a local `.venv`, installs
`requirements.txt`, then launches the game.

If macOS blocks the file the first time, run once:

```bash
chmod +x start.command
xattr -d com.apple.quarantine start.command
```

### Manual setup (all platforms)

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Controls

| Input | Action |
|-------|--------|
| `W A S D` | Move |
| Mouse | Look (pointer is locked while playing) |
| Left mouse | Fire (hold for automatic weapons) |
| `Space` | Jump |
| `Shift` | Sprint |
| `R` | Reload |
| `1` … `9`, `0` | Equip weapon slot 1–10 (unlocked weapons only) |
| `TAB` | Toggle the kill leaderboard |
| `B` | Open / close the armory shop |
| `F5` | Save game |
| `ESC` | Pause (also closes the shop/menu panels) |
| `M` | Main menu (from the pause screen) |
| `S` | Settings (from the pause screen) |
| `Q` | Quit and save (from the pause screen) |
| `Enter` / `Space` | Continue the saved game (or start a new one when no save exists); on the death screen, respawn immediately |
| `B` (main menu) | Open the armory without starting a match |
| `L` (main menu) | Open the LAN co-op menu |
| `L` / `M` (settings) | Switch language / toggle mute |
| Name field (settings) | Click to edit, type, then `Enter` / `Esc` / click away to save |

Arrow keys also turn and pitch the camera, which is useful if the mouse grab is
unavailable.

## Player name

Click the **NAME** button at the bottom-left of the main menu, or open
**SETTINGS** from the main menu or pause screen and click the **PLAYER NAME**
field. Type up to 16 characters, then press `Enter`, press `Esc`
or click elsewhere to save; `Backspace` deletes, and an empty or overlong name
falls back to `PLAYER`. The name is stored in `config.json`, so it survives New
Game and Clear Save.

Your name is used in the HUD: kills read `Nova eliminated Viper` (or
`Nova headshot Viper  +$150`), and deaths read `VIPER  >  NOVA`. It also appears
on the TAB leaderboard, on the death screen, and as your name in LAN lobbies.

## Language

The interface is available in English and Simplified Chinese. Open
**SETTINGS** from the main menu or the pause screen and click the language
button to switch; the choice is stored in `config.json` and restored on the
next launch.

Chinese text uses a system CJK font. The game tries PingFang SC, Hiragino Sans
GB, Heiti SC, STHeiti, Microsoft YaHei, SimHei, Noto Sans CJK SC, Source Han
Sans SC, WenQuanYi Micro Hei and Arial Unicode MS in that order. On minimal
Linux installations, install one of those fonts (for example `fonts-noto-cjk`)
if Chinese appears as empty boxes. English keeps the original Avenir/Helvetica
font stack.

## LAN menus

The same actions are available as clickable buttons on every LAN screen.

| Input | Screen | Action |
|-------|--------|--------|
| `H` | LAN menu | Host a game |
| `J` | LAN menu | Join a game (type the host IP) |
| `Tab` | Join screen | Scan the LAN for a hosted game |
| `Enter` | Join screen | Connect to the typed IP |
| `Enter` | Host lobby | Start the match |
| `M` | Host lobby | Switch between Free For All and Team Battle |
| `Esc` | LAN screens | Back / stop hosting / cancel / leave the lobby |

## LAN co-op

All players must be on the same local network (the same Wi-Fi/router or wired
switch). One player hosts and runs the arena; everyone else joins. Up to
**four players** can play together.

### Host

1. On the main menu, click **CO-OP LAN** or press `L`.
2. Press `H` or click **HOST A GAME**. The screen shows your LAN IP address.
3. Wait for the other players to appear in the lobby.
4. Pick the mode with `M` / the **MODE** button. The lobby starts with the
   mode selected on the main menu.
5. Press `Enter` or click **START MATCH**.

### Join

1. On the main menu, click **CO-OP LAN** or press `L`.
2. Press `J` or click **JOIN A GAME**.
3. Type the host's IP address (shown on the host's screen) and press `Enter`.
   If discovery works, `Tab` / **FIND LAN GAME** can locate the host instead.
4. Wait in the lobby until the host starts the match.

The game uses **UDP port 7777**. Allow Python/the game through your firewall
and, on macOS, grant Local Network access when prompted. Manual IP entry is the
fallback when LAN discovery is blocked.

### How LAN matches work

- **Host-authoritative**: the host runs the NPC AI, damage, respawns and the
  leaderboard. Clients send their movement/look state and shot rays; the host
  resolves hits and sends back hit markers and damage events.
- **Game modes**: LAN uses the host's selected mode, and the choice can be
  changed in the lobby before the match starts.
  - **Free For All**: every NPC is hostile to all human players and to the
    other NPCs.
  - **Team Battle**: all human players fight for **BLUE** alongside the BLUE
    NPCs against the RED NPCs. Friendly fire is off.
  - Human players cannot damage each other in either mode.
- **Difficulty** is selected by the host and shared with every client.
- **Your gear**: each player keeps their own locally equipped weapon and
  unlocked arsenal. The armory is disabled in LAN matches, and ammo is
  refilled when the match starts.
- **Session-only progression**: LAN kills never change money, XP, level or
  saved unlocks, and autosaves are suspended during the match.
- **Pausing** opens the pause menu but does not stop the world, so a LAN match
  keeps running while you are paused.
- **Disconnects**: if the host leaves, clients return to the main menu. If a
  client leaves, its player is removed and the match continues.

## Gameplay

Headshots pay **$150** and kill instantly; body shots deal weapon damage and
kill when the target's 100 HP runs out. Every kill earns XP — **30 for a
headshot kill, 15 for a body kill** — and XP fills the level bar
(`100 + 60 × (level − 1)` XP per level). Money is spent in the armory; levels
and money are saved between sessions.

NPCs aim in two stages: first the shot has to hit at all (distance-based
accuracy), then a marksmanship roll decides whether it was aimed at the head.
The headshot chance starts at 3% and rises with every landed shot — **+0.36
points for a body hit, +0.9 points for a headshot**, both scaled by the
difficulty's headshot-learning multiplier — up to a 33% ceiling, so a long
firefight gets steadily more dangerous. An NPC headshot ignores your brief
damage invulnerability, kills instantly, and the death screen names the
shooter (`HEADSHOT BY Viper`). Marksmanship resets when a new match starts.

NPCs run their own economy alongside yours. Every kill pays the shooter **$60**
and a headshot kill pays a further **$90**. When an NPC has enough cash it buys
the next weapon in the list it does not already own — one upgrade per kill —
permanently auto-equipping it for that match: its damage scales with the gun
(35% of the player value, capped at 45 before the difficulty multiplier), it
fires slightly faster with higher tiers, and the model on its back grows from a
pistol to a scoped rifle or bulky minigun. The gun name appears under the
floating name plate, and the `BANK` column on the leaderboard shows who is
saving up. NPC money, arsenal and marksmanship reset with each new match.

NPC kills — on each other or on you — are tracked on the leaderboard and count
towards their team's score in Team Battle; only your own headshot kills pay you
cash.

### Modes and difficulty

Both are chosen with the clickable rows on the main menu and are stored in the
save profile, so CONTINUE resumes the last selection.

- **Free For All** — all ten NPCs are hostile to you and to each other.
- **Team Battle** — six BLUE fighters (you plus five NPC allies) against five
  **RED** NPCs. Teammates never target each other, your shots pass through
  allies (no friendly fire), and team kill totals appear in the top-right HUD
  panel and on the TAB leaderboard.
- **LAN multiplayer** — uses the host's selected mode. In Free For All the
  humans co-operate against the NPC brawl; in Team Battle every human joins
  BLUE against RED. See [LAN co-op](#lan-co-op).

| Difficulty | NPC damage | Hit chance | Fire cooldown | Sight range | Headshot learning |
|------------|------------|------------|---------------|-------------|-------------------|
| EASY | ×0.60 | −10 pts | ×1.35 (slower) | ×0.85 | ×0.60 |
| MEDIUM | ×1.00 | baseline | ×1.00 | ×1.00 | ×1.00 |
| HARD | ×1.40 | +8 pts | ×0.72 (faster) | ×1.15 | ×1.35 |

The multipliers are defined in `DIFFICULTY_SETTINGS` near the top of `main.py`.

### Weapons

| # | Weapon | Damage | Rate (1/s) | Recoil | Mag | Price | Mode |
|---|--------|--------|------------|--------|-----|-------|------|
| 1 | P-9 Sidearm | 26 | 4.5 | 0.9 | 12 | $0 | Semi |
| 2 | Rhino .357 | 62 | 2.0 | 2.6 | 6 | $350 | Semi |
| 3 | Vector SMG | 18 | 12.0 | 0.6 | 30 | $800 | Auto |
| 4 | AK-47 | 33 | 8.5 | 1.6 | 30 | $1,500 | Auto |
| 5 | M4 Carbine | 29 | 10.0 | 1.1 | 30 | $2,200 | Auto |
| 6 | SPAS-12 | 17 ×8 | 1.2 | 4.5 | 8 | $3,000 | Semi |
| 7 | M249 LMG | 30 | 11.0 | 1.9 | 100 | $4,000 | Auto |
| 8 | AWM Sniper | 140 | 1.0 | 6.0 | 5 | $5,500 | Semi |
| 9 | SCAR-H DMR | 58 | 3.2 | 2.2 | 20 | $7,000 | Semi |
| 10 | Vulcan Minigun | 22 | 22.0 | 1.4 | 150 | $9,000 | Auto |

## Project structure

```
.
├── main.py          # the entire game: engine, world, AI, weapons, HUD, audio,
│                    # LAN UI and host/client match logic
├── netplay.py       # UDP transport, LAN discovery and networking defaults
├── config.py        # config.json loader/saver (language, volume, mute, player name)
├── strings.py       # English/Chinese UI text
├── requirements.txt # Pygame + PyOpenGL + NumPy
├── start.command    # executable macOS launcher (Python check, venv, pip, run)
├── config.json      # UI language, volume, mute and player name (created on first run)
├── README.md        # English documentation (this file)
├── readme_ZH.md     # Simplified Chinese documentation
└── savegame.json    # created on first save (money, unlocks, level, XP,
                     # mode, difficulty)
```

`main.py` is organised in labelled sections: configuration, weapons, math
helpers, save system, world, enemies, procedural audio, the `Game` class and
its rendering/UI methods.

## Save data

`savegame.json` lives next to `main.py` and is written atomically:

```json
{
  "version": 1,
  "money": 1250,
  "unlocked": [0, 1, 3],
  "equipped": 3,
  "level": 4,
  "xp": 80,
  "mode": "team",
  "difficulty": "hard"
}
```

- The profile is autosaved every **5 seconds** while playing (and on the death
  screen), plus on exit, level-up and weapon purchases.
- LAN co-op matches are session-only: autosaves are suspended during a match,
  and LAN kills do not change money, XP, level or unlocks.
- `mode` (`"ffa"` or `"team"`) and `difficulty` (`"easy"`, `"medium"` or
  `"hard"`) are saved with the profile and preselected on the main menu.
- **CONTINUE** restores money, unlocks, equipped weapon, level and XP, then
  starts a fresh match. Enemy AI, NPC banks and match stats reset per match.
- **NEW GAME** wipes the old progression and immediately writes a default
  profile before starting.
- **CLEAR SAVE** deletes `savegame.json` and resets the in-memory profile; it
  is not recreated if you quit straight from the menu afterwards.
- Corrupted or unreadable files are renamed to `savegame.corrupt.json` and the
  game starts from a clean profile instead of crashing.
- Missing fields (for example saves from older versions) fall back to safe
  defaults; XP stored beyond a level threshold is rolled into levels on load.
- The player name is **not** part of this profile: `config.json` stores it
  separately, so New Game and Clear Save do not reset it.

## Customising

Everything is data-driven near the top of `main.py`:

- `WEAPONS` — add or rebalance guns (name, damage, fire rate, recoil, magazine,
  price, automatic, spread, pellets, reload, range, colour, model).
- `ENEMY_NAMES`, `ENEMY_COLORS`, `ENEMY_COUNT`, `ENEMY_SIGHT_RANGE`,
  `NPC_KILL_REWARD`, `NPC_HEADSHOT_BONUS`, `NPC_DAMAGE_SCALE` — the opposition
  and its economy.
- `MODE_LABELS`, `TEAM_COLORS`, `DIFFICULTY_SETTINGS`, `DIFFICULTY_COLORS` —
  internal mode ids, team colours and difficulty tuning.
- `strings.py` — English/Chinese UI text. Add a key to `_STRINGS` and call
  `self.tx("key")` (with optional `{placeholders}`) to use it.
- `PLAYER_MAX_HEALTH`, `WALK_SPEED`, `JUMP_SPEED`, `GRAVITY`, `REGEN_*`,
  `HEADSHOT_REWARD` — player feel and economy.
- `LAN_PORT`, `LAN_MAX_PLAYERS`, `LAN_SNAPSHOT_RATE`, `LAN_STATE_RATE`,
  `LAN_PLAYER_TIMEOUT`, `LAN_SPAWNS` — co-op networking, player limit and spawn
  points. The UDP transport and discovery defaults live in `netplay.py`;
  change `DEFAULT_PORT` there (and open the same port in your firewall) if
  7777 is unavailable.
- `AUTOSAVE_INTERVAL` — seconds between background saves while playing.
- `World._build_arena()` — walls and crates; `ARENA_HALF` and `WALL_HEIGHT`
  control the arena size.

## Troubleshooting

**Clicking does not fire / the mouse is not captured.** The game re-captures
the pointer when you click inside the arena and shows a `CLICK TO CAPTURE
MOUSE` hint if the grab was lost. If mouse look still refuses to engage, macOS
may require granting the terminal (or Python) Accessibility permission in
System Settings → Privacy & Security → Accessibility. Arrow keys always work
for looking around.

**No sound.** The game prints `[FPS Arena] Sound disabled: …` and continues
silently if no audio device is available. Check the system output device and
that nothing else has exclusive access to it.

**`ModuleNotFoundError: pygame` / `OpenGL`.** Run the game through
`start.command`, or install the dependencies into the active interpreter with
`pip install -r requirements.txt`.

**Python 3.9 or older.** The launcher requires Python 3.10+. Install a newer
Python (python.org or `brew install python`) and run `start.command` again.

**Classic `pygame` will not install on very new Python versions.** It has no
wheels for Python 3.14+, so `requirements.txt` selects `pygame-ce` there. Both
provide the same `import pygame` module.

**LAN discovery does not find the host.** Make sure both machines are on the
same network/subnet — guest Wi-Fi and many corporate networks isolate clients.
Allow Python through the firewall and, on macOS, grant Local Network access in
System Settings → Privacy & Security → Local Network. Typing the host's IP
address manually always works as a fallback.

**`Could not host on port 7777`.** Another program or a second copy of the game
is already bound to that port. Stop it, or change `DEFAULT_PORT` in
`netplay.py` on every machine. Two copies on one computer can still play: host
in one and join `127.0.0.1` in the other.

## Notes and limitations

- **LAN co-op only**: players must share a local network. There is no internet
  matchmaking, NAT traversal, dedicated server or account system. UDP port 7777
  must be reachable between the machines.
- LAN matches are host-authoritative and synchronised at 20 snapshots per
  second. A slow or lossy link can make remote players and NPCs stutter; there
  is no lag compensation or rollback.
- LAN play is session-only: the shop is disabled and kills never change saved
  money, XP, level or unlocks.
- Single-player remains fully offline.
- Enemies use simple waypoint patrols and stand-and-shoot combat rather than
  pathfinding.
- All geometry is axis-aligned boxes by design; there are no textures or model
  files.
- NPC accuracy is probabilistic rather than simulated ballistics; they do not
  lead moving targets.
- Progress is stored locally; deleting `savegame.json` resets money, weapons,
  level and XP.

---

## NOTICE: This Project Is AI-Generated

> ### Everything here that is not an *idea* was written by an AI.
>
> **This project is AI-generated.** The source code, the procedural audio, the
> UI strings and both READMEs were produced by an AI assistant.
>
> **Only the underlying ideas were human-made** — the concept of a Python 3D
> FPS arena, the feature wish-list, the gameplay direction and the feedback
> that drove each revision. No human hand-wrote or hand-edited the
> implementation.

| Human-made | AI-generated |
|------------|--------------|
| The idea of a 3D FPS arena written in Python | Every line of `main.py`, `netplay.py`, `strings.py` and `config.py` |
| The feature list and gameplay goals | Procedural audio synthesis, HUD, shop, NPC AI, LAN netcode |
| Feedback and direction during development | This README, `readme_ZH.md` and all in-game text |

Treat the code as an **AI-authored starting point**, not as a human-reviewed
production codebase.
