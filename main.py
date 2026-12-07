#!/usr/bin/env python3
"""
FPS Arena
=========

A small but complete 3D first-person shooter written in Python with Pygame and
PyOpenGL (OpenGL 2.1 fixed-function pipeline, so it runs on macOS, Windows and
Linux without shader setup).

Features
--------
* Main menu with an orbiting arena backdrop and CONTINUE / NEW GAME /
  ARMORY / CLEAR SAVE / QUIT; destructive actions ask for confirmation.
* First-person camera with WASD movement, sprint, jump, mouse look (pointer
  lock) and a keyboard fallback for looking around.
* 3D arena rendered with OpenGL: floor grid, walls, crates, fog and a simple
  shaded-box art style.
* 10 AI enemies that patrol the arena, shoulder rifles and fire tracers.
  In Free For All each NPC attacks the nearest visible target, player or rival
  NPC alike, and shoots back when provoked; in Team Battle they fight for
  BLUE or RED and never target teammates. The player has health that
  regenerates out of combat and respawns after being eliminated.
  NPCs learn to aim for the head as they land shots: a headshot from an NPC
  instantly kills the player or a rival NPC, and the shooter's proficiency
  (shown as HS on the leaderboard) grows with every hit. They also earn money
  from kills and spend it on progressively better weapons (visible on their
  gun, name plate and bank balance in the leaderboard).
* Named NPCs (Viper, Rook, Ghost, ...) with floating name plates, a TAB kill
  leaderboard that ranks the player against all ten of them, and a persistent
  player level/XP track that rises with every kill and is stored in the save.
* Two game modes selected on the main menu: FREE FOR ALL (every NPC is
  hostile) and TEAM BATTLE (5v5 BLUE vs RED; the player leads BLUE with five
  NPC allies, and friendly fire is off). Three difficulties - EASY, MEDIUM and
  HARD - scale NPC damage, accuracy, fire rate, sight range and marksmanship
  growth.
* 10 unique weapons (pistol -> minigun) with damage, fire rate, recoil,
  magazine capacity, spread, reload time and price.
* Shop UI (B) for buying and equipping weapons with earned money.
* HUD with money, health, ammo, weapon name, crosshair, hit markers and
  notifications.
* Fully procedural audio (pygame.mixer): gunshots per weapon family, hit and
  headshot pings, reload clicks, a jump whoosh and distance-attenuated enemy
  rifle fire - synthesised at startup, no external sound files.
* Persistent JSON save file (total money, unlocked weapons, equipped weapon,
  level, XP, mode and difficulty) with a background save every 5 seconds,
  autosave on exit, manual save (F5) and corrupted-file recovery.

Controls
--------
Main menu ........ click CONTINUE / NEW GAME / ARMORY / CLEAR SAVE / QUIT,
                   click the mode and difficulty rows, or press ENTER to play
                   (ENTER continues an existing save, otherwise starts anew)
WASD / arrows .... move (arrows also look, see below)
Mouse ............ look (pointer is locked while playing)
Left mouse ....... fire
Space ............ jump
Shift ............ sprint
R ................ reload
1-9, 0 ........... switch to weapon slot 1-10 (unlocked weapons only)
B ................ open / close the armoury shop
F5 ............... save game
ESC .............. pause menu (also closes the shop)
M ................ back to the main menu from the pause screen
Q ................ quit from the pause menu (progress is saved)

Enemies now carry rifles: they spot the player, fire tracers and deal
damage. Health regenerates after a few seconds without being hit, and the
player respawns a couple of seconds after being eliminated.

The game is intentionally dependency-light: Pygame for the window/input/2D UI
and PyOpenGL for the 3D scene. There are no external asset files.
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
import threading
import time
import traceback
from array import array
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Sequence

# Keep the pygame banner out of the terminal output.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective, gluProject

import netplay
import config as cfg
import strings as i18n

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

GAME_DIR = Path(__file__).resolve().parent
SAVE_FILE = GAME_DIR / "savegame.json"
AUTOSAVE_INTERVAL = 5.0   # seconds of play between quiet background saves

# LAN co-op: the host runs the NPC simulation; every player's machine owns its
# own movement, ammo and reload state. See netplay.py for the UDP transport.
LAN_PORT = netplay.DEFAULT_PORT
LAN_MAX_PLAYERS = netplay.MAX_PLAYERS
LAN_SNAPSHOT_RATE = 20.0       # host -> clients (players + NPCs)
LAN_STATE_RATE = 20.0          # client -> host (local player state)
LAN_PLAYER_TIMEOUT = 6.0       # seconds without packets before dropping a peer
LAN_START_RETRY = 0.45         # seconds between start-message retries
PLAYER_COLORS: tuple[tuple[float, float, float], ...] = (
    (0.93, 0.72, 0.26),
    (0.34, 0.74, 0.96),
    (0.72, 0.52, 0.96),
    (0.42, 0.86, 0.56),
)
LAN_SPAWNS: tuple[tuple[float, float, float], ...] = (
    (0.0, 16.0, 0.0),
    (-8.0, 16.0, 0.0),
    (8.0, 16.0, 0.0),
    (0.0, 20.0, 0.0),
)

WINDOW_TITLE = "FPS Arena - Python / Pygame / PyOpenGL"
WINDOW_SIZE = (1280, 720)

FOV_Y = 72.0
NEAR_PLANE = 0.05
FAR_PLANE = 260.0

EYE_HEIGHT = 1.62
PLAYER_RADIUS = 0.38
WALK_SPEED = 5.4
SPRINT_MULTIPLIER = 1.6

JUMP_SPEED = 5.6
GRAVITY = 18.0

PLAYER_MAX_HEALTH = 100.0
REGEN_DELAY = 5.0
REGEN_RATE = 12.0
DEATH_RESPAWN_DELAY = 2.5

ENEMY_SIGHT_RANGE = 26.0
ENEMY_FIRE_MIN = 1.4
ENEMY_FIRE_MAX = 2.4

# NPC economy: every kill pays the shooter, who then buys better guns.
NPC_KILL_REWARD = 60
NPC_HEADSHOT_BONUS = 90
NPC_DAMAGE_SCALE = 0.35
MOUSE_SENSITIVITY = 0.11      # degrees per pixel of mouse movement
MAX_PITCH = 89.0
MAX_MOUSE_DELTA = 200         # clamp huge pointer jumps

ARENA_HALF = 24.0
WALL_HEIGHT = 4.0

ENEMY_COUNT = 10
ENEMY_MAX_HEALTH = 100.0
BODY_HALF_WIDTH = 0.36
BODY_HEIGHT = 1.62
HEAD_HEIGHT = 1.88
HEAD_RADIUS = 0.26
HEADSHOT_REWARD = 150
RESPAWN_DELAY = 4.0

# --- game modes -------------------------------------------------------------
MODE_FFA = "ffa"
MODE_TEAM = "team"
MODE_LABELS = {MODE_FFA: "Free For All", MODE_TEAM: "Team Battle"}
MODE_MENU_COLORS = {MODE_FFA: (120, 175, 230), MODE_TEAM: (120, 210, 150)}

# Team Battle: the player joins BLUE; five NPCs are allies and five are RED.
TEAM_BLUE = 0
TEAM_RED = 1
TEAM_COLORS = {
    TEAM_BLUE: (0.33, 0.58, 0.95),
    TEAM_RED: (0.92, 0.34, 0.31),
}

# --- difficulty -------------------------------------------------------------
DIFFICULTY_COLORS = {
    "easy": (105, 205, 135),
    "medium": (235, 200, 95),
    "hard": (235, 105, 95),
}
# Multipliers applied to NPC combat. `head_gain` scales how quickly marksmanship
# (and therefore the headshot chance) improves after each landed shot.
DIFFICULTY_SETTINGS = {
    "easy": {"damage": 0.60, "accuracy": -0.10, "fire_delay": 1.35,
             "head_gain": 0.60, "sight": 0.85},
    "medium": {"damage": 1.00, "accuracy": 0.00, "fire_delay": 1.00,
               "head_gain": 1.00, "sight": 1.00},
    "hard": {"damage": 1.40, "accuracy": 0.08, "fire_delay": 0.72,
             "head_gain": 1.35, "sight": 1.15},
}

SKY_COLOR = (0.055, 0.065, 0.085)
FOG_COLOR = (0.075, 0.085, 0.105)
FLOOR_COLOR = (0.145, 0.155, 0.175)
GRID_COLOR = (0.22, 0.235, 0.26)
WALL_COLOR = (0.36, 0.39, 0.44)
WALL_ACCENT = (0.42, 0.33, 0.26)

TAU = math.pi * 2.0

# Procedural audio: every sound is synthesised into raw 16-bit mono samples at
# startup, so the game never needs to ship a single .wav/.ogg file.
AUDIO_SAMPLE_RATE = 44100
MASTER_VOLUME = 0.55
GUNSHOT_SOUNDS = {
    "pistol": "shot_pistol",
    "revolver": "shot_pistol",
    "smg": "shot_rifle",
    "rifle": "shot_rifle",
    "shotgun": "shot_shotgun",
    "lmg": "shot_rifle",
    "sniper": "shot_sniper",
    "dmr": "shot_sniper",
    "minigun": "shot_minigun",
}
GUNSHOT_VOLUMES = {
    "shot_pistol": 0.85,
    "shot_rifle": 0.62,
    "shot_shotgun": 1.0,
    "shot_sniper": 1.0,
    "shot_minigun": 0.45,
}

FONT_STACK = "Avenir Next,Helvetica Neue,Helvetica,Arial,DejaVu Sans"
# Pygame uses one font face per surface (no per-glyph fallback), so Chinese
# needs a CJK-capable face. These are common on macOS, Windows and Linux.
FONT_STACK_ZH = ("PingFang SC,Hiragino Sans GB,Heiti SC,STHeiti,"
                 "Microsoft YaHei,SimHei,Noto Sans CJK SC,Source Han Sans SC,"
                 "WenQuanYi Micro Hei,Arial Unicode MS")

ENEMY_NAMES: tuple[str, ...] = (
    "Viper", "Rook", "Ghost", "Bishop", "Havoc",
    "Nyx", "Talon", "Cinder", "Wraith", "Kilo",
)

ENEMY_COLORS: tuple[tuple[float, float, float], ...] = (
    (0.82, 0.26, 0.26),
    (0.85, 0.49, 0.20),
    (0.55, 0.36, 0.85),
    (0.24, 0.68, 0.55),
    (0.80, 0.72, 0.22),
    (0.30, 0.55, 0.88),
    (0.78, 0.35, 0.62),
    (0.55, 0.60, 0.25),
    (0.34, 0.72, 0.78),
    (0.74, 0.54, 0.32),
)


# ---------------------------------------------------------------------------
# Weapons
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Weapon:
    """Immutable description of one gun.

    Attributes are deliberately data-only so balancing is a one-line edit.
    """

    name: str
    damage: float          # damage per bullet/pellet
    fire_rate: float       # shots per second
    recoil: float          # camera kick in degrees per shot
    magazine: int          # rounds per magazine
    price: int             # shop price in dollars
    automatic: bool        # hold-to-fire?
    spread: float          # cone half-angle in degrees
    pellets: int           # projectiles per shot (shotguns > 1)
    reload_time: float     # seconds
    max_range: float       # metres
    color: tuple[float, float, float]  # view-model tint
    model: str             # view-model shape key


WEAPONS: list[Weapon] = [
    # Slot 1 - free sidearm, always unlocked.
    Weapon("P-9 Sidearm", 26, 4.5, 0.9, 12, 0, False, 0.9, 1, 1.1, 90,
           (0.55, 0.57, 0.62), "pistol"),
    # Slot 2 - heavy revolver, high damage, slow.
    Weapon("Rhino .357", 62, 2.0, 2.6, 6, 350, False, 0.5, 1, 1.7, 120,
           (0.62, 0.60, 0.58), "revolver"),
    # Slot 3 - fast bullet hose, cheap entry into automatics.
    Weapon("Vector SMG", 18, 12.0, 0.6, 30, 800, True, 1.8, 1, 1.4, 70,
           (0.30, 0.32, 0.36), "smg"),
    # Slot 4 - reliable assault rifle.
    Weapon("AK-47", 33, 8.5, 1.6, 30, 1500, True, 1.2, 1, 1.8, 120,
           (0.48, 0.34, 0.22), "rifle"),
    # Slot 5 - accurate carbine.
    Weapon("M4 Carbine", 29, 10.0, 1.1, 30, 2200, True, 0.8, 1, 1.6, 135,
           (0.24, 0.26, 0.28), "rifle"),
    # Slot 6 - shotgun, 8 pellets with a wide cone.
    Weapon("SPAS-12", 17, 1.2, 4.5, 8, 3000, False, 5.5, 8, 2.4, 45,
           (0.34, 0.30, 0.26), "shotgun"),
    # Slot 7 - 100-round light machine gun.
    Weapon("M249 LMG", 30, 11.0, 1.9, 100, 4000, True, 2.2, 1, 3.0, 110,
           (0.34, 0.36, 0.30), "lmg"),
    # Slot 8 - bolt-action sniper, one-shot body kills.
    Weapon("AWM Sniper", 140, 1.0, 6.0, 5, 5500, False, 0.12, 1, 2.6, 220,
           (0.22, 0.30, 0.24), "sniper"),
    # Slot 9 - semi-auto marksman rifle.
    Weapon("SCAR-H DMR", 58, 3.2, 2.2, 20, 7000, False, 0.45, 1, 2.0, 170,
           (0.30, 0.31, 0.33), "dmr"),
    # Slot 10 - the endgame minigun.
    Weapon("Vulcan Minigun", 22, 22.0, 1.4, 150, 9000, True, 2.6, 1, 4.5, 100,
           (0.40, 0.41, 0.43), "minigun"),
]

LEO_MINIGUN_INDEX = len(WEAPONS) - 1
LEO_MINIGUN = Weapon(
    "Vulcan Minigun MK-II", 44, 32.0, 0.45, 9999, 0, True, 0.6, 1, 0.0, 140,
    (0.95, 0.72, 0.25), "minigun")

# View-model proportions per weapon family (world units, camera space).
GUN_MODELS: dict[str, dict[str, float]] = {
    "pistol":   {"len": 0.26, "height": 0.125, "width": 0.100, "barrel": 0.10, "mag": 0.12, "scope": 0.0},
    "revolver": {"len": 0.30, "height": 0.140, "width": 0.110, "barrel": 0.16, "mag": 0.00, "scope": 0.0},
    "smg":      {"len": 0.42, "height": 0.150, "width": 0.110, "barrel": 0.14, "mag": 0.22, "scope": 0.0},
    "rifle":    {"len": 0.58, "height": 0.150, "width": 0.110, "barrel": 0.26, "mag": 0.20, "scope": 0.0},
    "shotgun":  {"len": 0.62, "height": 0.160, "width": 0.130, "barrel": 0.30, "mag": 0.00, "scope": 0.0},
    "lmg":      {"len": 0.66, "height": 0.190, "width": 0.150, "barrel": 0.28, "mag": 0.26, "scope": 0.0},
    "sniper":   {"len": 0.72, "height": 0.150, "width": 0.120, "barrel": 0.34, "mag": 0.10, "scope": 1.0},
    "dmr":      {"len": 0.64, "height": 0.160, "width": 0.120, "barrel": 0.30, "mag": 0.18, "scope": 1.0},
    "minigun":  {"len": 0.60, "height": 0.260, "width": 0.260, "barrel": 0.34, "mag": 0.30, "scope": 0.0},
}


# ---------------------------------------------------------------------------
# Small math helpers
# ---------------------------------------------------------------------------

def clamp(value: float, low: float, high: float) -> float:
    """Clamp *value* into the inclusive [low, high] range."""
    return max(low, min(high, value))


def xp_required(level: int) -> int:
    """XP needed to advance from *level* to the next one."""
    return 100 + max(0, level - 1) * 60


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation from a to b by factor t."""
    return a + (b - a) * t


def mix(color: Sequence[float], factor: float) -> tuple[float, float, float]:
    """Return *color* multiplied by *factor* and clamped to [0, 1]."""
    return (
        clamp(color[0] * factor, 0.0, 1.0),
        clamp(color[1] * factor, 0.0, 1.0),
        clamp(color[2] * factor, 0.0, 1.0),
    )


def team_rgb(team: int) -> tuple[int, int, int]:
    """8-bit colour for a team index (grey for the no-team/FFA case)."""
    color = TEAM_COLORS.get(team, (0.70, 0.72, 0.76))
    return (int(color[0] * 255), int(color[1] * 255), int(color[2] * 255))


def normalize(vec: Sequence[float]) -> tuple[float, float, float]:
    """Return the unit vector of *vec* (safe for zero-length input)."""
    length = math.sqrt(vec[0] * vec[0] + vec[1] * vec[1] + vec[2] * vec[2])
    if length < 1e-9:
        return (0.0, 0.0, -1.0)
    return (vec[0] / length, vec[1] / length, vec[2] / length)


def ray_sphere(origin: Sequence[float], direction: Sequence[float],
               center: Sequence[float], radius: float) -> float | None:
    """Ray/sphere intersection; returns distance along the ray or None.

    *direction* must be normalized.
    """
    ox = origin[0] - center[0]
    oy = origin[1] - center[1]
    oz = origin[2] - center[2]
    b = ox * direction[0] + oy * direction[1] + oz * direction[2]
    c = ox * ox + oy * oy + oz * oz - radius * radius
    disc = b * b - c
    if disc < 0.0:
        return None
    root = math.sqrt(disc)
    t0 = -b - root
    t1 = -b + root
    if t0 >= 0.0:
        return t0
    if t1 >= 0.0:
        return t1
    return None


def ray_aabb(origin: Sequence[float], direction: Sequence[float],
             box_min: Sequence[float], box_max: Sequence[float]) -> float | None:
    """Ray/axis-aligned-box intersection (slab method).

    Returns the entry distance or None. *direction* must be normalized.
    """
    t_min = 0.0
    t_max = float("inf")
    for axis in range(3):
        o = origin[axis]
        d = direction[axis]
        lo = box_min[axis]
        hi = box_max[axis]
        if abs(d) < 1e-9:
            if o < lo or o > hi:
                return None
            continue
        inv = 1.0 / d
        t1 = (lo - o) * inv
        t2 = (hi - o) * inv
        if t1 > t2:
            t1, t2 = t2, t1
        t_min = max(t_min, t1)
        t_max = min(t_max, t2)
        if t_min > t_max:
            return None
    return t_min


# ---------------------------------------------------------------------------
# Save system
# ---------------------------------------------------------------------------

class SaveManager:
    """Loads and stores the player profile as JSON.

    Any error (missing file, invalid JSON, wrong types) falls back to a fresh
    profile. Corrupted files are renamed to ``savegame.corrupt.json`` so the
    player can inspect them, and the next save starts clean.
    """

    VERSION = 1

    def __init__(self, path: Path) -> None:
        self.path = path
        self.last_error: str | None = None

    @staticmethod
    def default_data() -> dict[str, object]:
        return {"version": SaveManager.VERSION, "money": 0, "unlocked": [0],
                "equipped": 0, "level": 1, "xp": 0,
                "mode": MODE_FFA, "difficulty": "medium"}

    def _sanitize(self, raw: object) -> dict[str, object]:
        """Validate and repair a loaded payload, raising ValueError if unusable."""
        if not isinstance(raw, dict):
            raise ValueError("save data is not a JSON object")

        money_raw = raw.get("money", 0)
        if isinstance(money_raw, bool) or not isinstance(money_raw, (int, float)):
            raise ValueError("money is not a number")
        money = int(clamp(float(money_raw), 0, 999_999_999))

        unlocked_raw = raw.get("unlocked", [0])
        if not isinstance(unlocked_raw, list):
            raise ValueError("unlocked weapons are not a list")

        unlocked: set[int] = {0}
        for item in unlocked_raw:
            if isinstance(item, bool) or not isinstance(item, int):
                continue
            if 0 <= item < len(WEAPONS):
                unlocked.add(item)

        equipped_raw = raw.get("equipped", 0)
        if isinstance(equipped_raw, bool) or not isinstance(equipped_raw, int):
            equipped = 0
        else:
            equipped = equipped_raw
        if equipped not in unlocked:
            equipped = 0

        level_raw = raw.get("level", 1)
        if isinstance(level_raw, bool) or not isinstance(level_raw, int):
            level = 1
        else:
            level = int(clamp(level_raw, 1, 999))

        xp_raw = raw.get("xp", 0)
        if isinstance(xp_raw, bool) or not isinstance(xp_raw, (int, float)):
            xp = 0
        else:
            xp = int(clamp(float(xp_raw), 0, 10_000_000))

        # Roll over any XP that was stored past the current level threshold.
        while xp >= xp_required(level):
            xp -= xp_required(level)
            level += 1

        mode_raw = raw.get("mode", MODE_FFA)
        mode = (mode_raw if isinstance(mode_raw, str) and mode_raw in MODE_LABELS
                else MODE_FFA)

        difficulty_raw = raw.get("difficulty", "medium")
        difficulty = (difficulty_raw
                      if isinstance(difficulty_raw, str)
                      and difficulty_raw in DIFFICULTY_SETTINGS else "medium")

        return {
            "version": self.VERSION,
            "money": money,
            "unlocked": sorted(unlocked),
            "equipped": equipped,
            "level": level,
            "xp": xp,
            "mode": mode,
            "difficulty": difficulty,
        }

    def load(self) -> dict[str, object]:
        """Read the profile; never raises, always returns a usable dict."""
        self.last_error = None
        if not self.path.exists():
            return self.default_data()
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                raw = json.load(handle)
            return self._sanitize(raw)
        except Exception as exc:  # corrupted / unreadable / invalid payload
            self.last_error = str(exc)
            try:
                backup = self.path.with_name("savegame.corrupt.json")
                os.replace(self.path, backup)
            except Exception:
                pass
            return self.default_data()

    def save(self, data: dict[str, object]) -> tuple[bool, str]:
        """Atomically write *data*; returns (success, error message)."""
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.write("\n")
            os.replace(tmp, self.path)
            return True, ""
        except Exception as exc:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            return False, str(exc)

    def delete(self) -> tuple[bool, str]:
        """Remove the profile and any half-written temp file.

        Returns (success, error message). A missing file counts as success so
        "clear save" is safe to press twice.
        """
        try:
            self.path.unlink(missing_ok=True)
            self.path.with_name(self.path.name + ".tmp").unlink(missing_ok=True)
            return True, ""
        except Exception as exc:
            return False, str(exc)


# ---------------------------------------------------------------------------
# World
# ---------------------------------------------------------------------------

@dataclass
class Wall:
    """Axis-aligned box used for both collision and rendering."""

    cx: float
    cz: float
    hx: float
    hz: float
    height: float
    color: tuple[float, float, float]


class World:
    """The static arena: walls, obstacles, collision queries and ray casts."""

    def __init__(self) -> None:
        self.walls: list[Wall] = []
        self._build_arena()

    def _add(self, cx: float, cz: float, hx: float, hz: float,
             height: float, color: tuple[float, float, float]) -> None:
        self.walls.append(Wall(cx, cz, hx, hz, height, color))

    def _build_arena(self) -> None:
        b = ARENA_HALF
        h = WALL_HEIGHT

        # Outer boundary walls (thickness 1).
        self._add(0.0, -b - 0.5, b + 1.0, 0.5, h, WALL_COLOR)
        self._add(0.0, b + 0.5, b + 1.0, 0.5, h, WALL_COLOR)
        self._add(-b - 0.5, 0.0, 0.5, b + 1.0, h, WALL_COLOR)
        self._add(b + 0.5, 0.0, 0.5, b + 1.0, h, WALL_COLOR)

        # Central tower.
        self._add(0.0, 0.0, 1.8, 1.8, 4.5, WALL_COLOR)

        # Cover walls arranged around the tower.
        self._add(-10.0, -6.0, 0.4, 4.0, 2.6, WALL_COLOR)
        self._add(10.0, -6.0, 0.4, 4.0, 2.6, WALL_COLOR)
        self._add(-6.0, 10.0, 4.0, 0.4, 2.6, WALL_COLOR)
        self._add(7.0, 9.0, 4.0, 0.4, 2.6, WALL_COLOR)
        self._add(-16.0, 12.0, 3.0, 0.4, 2.2, WALL_COLOR)
        self._add(16.0, -13.0, 3.0, 0.4, 2.2, WALL_COLOR)

        # Crates.
        self._add(-14.0, 2.0, 1.0, 1.0, 1.2, WALL_ACCENT)
        self._add(-14.0, 4.2, 1.0, 1.0, 1.9, WALL_ACCENT)
        self._add(14.5, -1.0, 1.0, 1.0, 1.2, WALL_ACCENT)
        self._add(15.0, 0.8, 1.0, 1.0, 2.3, WALL_ACCENT)
        self._add(-3.0, -14.0, 2.0, 0.8, 1.6, WALL_ACCENT)
        self._add(11.0, 14.0, 1.6, 1.6, 2.4, WALL_ACCENT)
        self._add(-18.0, -18.0, 1.4, 1.4, 3.0, WALL_ACCENT)
        self._add(19.0, 17.0, 1.2, 1.2, 1.4, WALL_ACCENT)

    # -- collision ---------------------------------------------------------

    def collides(self, x: float, z: float, radius: float) -> bool:
        """True if a circle of *radius* at (x, z) overlaps any wall."""
        for wall in self.walls:
            if (abs(x - wall.cx) < wall.hx + radius and
                    abs(z - wall.cz) < wall.hz + radius):
                return True
        return False

    def random_spawn(self, rng: random.Random, avoid: Sequence[float] | None = None,
                     min_distance: float = 0.0, radius: float = 0.6,
                     attempts: int = 250) -> tuple[float, float]:
        """Find a random walkable point, optionally away from *avoid*."""
        limit = ARENA_HALF - 2.0
        for _ in range(attempts):
            x = rng.uniform(-limit, limit)
            z = rng.uniform(-limit, limit)
            if self.collides(x, z, radius):
                continue
            if avoid is not None:
                dx = x - avoid[0]
                dz = z - avoid[2]
                if math.hypot(dx, dz) < min_distance:
                    continue
            return x, z
        return (0.0, -6.0)

    # -- ray casting -------------------------------------------------------

    def raycast_walls(self, origin: Sequence[float], direction: Sequence[float],
                      max_distance: float) -> float:
        """Distance to the nearest wall along the ray (or max_distance)."""
        best = max_distance
        for wall in self.walls:
            box_min = (wall.cx - wall.hx, 0.0, wall.cz - wall.hz)
            box_max = (wall.cx + wall.hx, wall.height, wall.cz + wall.hz)
            hit = ray_aabb(origin, direction, box_min, box_max)
            if hit is not None and 0.001 < hit < best:
                best = hit
        return best


# ---------------------------------------------------------------------------
# Enemies
# ---------------------------------------------------------------------------

class Enemy:
    """A wandering target that can be damaged and killed."""

    def __init__(self, x: float, z: float, rng: random.Random, name: str) -> None:
        self.x = x
        self.z = z
        self.name = name
        self.kills = 0          # leaderboard score (NPC kills, not deaths)
        self.dirx = 0.0
        self.dirz = -1.0
        self.speed = rng.uniform(1.2, 2.4)
        self.health = ENEMY_MAX_HEALTH
        self.alive = True
        self.color = rng.choice(ENEMY_COLORS)
        self.team = -1          # -1 in FFA, TEAM_BLUE / TEAM_RED in Team Battle
        self.target: tuple[float, float] | None = None
        self.walk_phase = rng.uniform(0.0, TAU)
        self.flash = 0.0
        self.pause_timer = 0.0
        self.respawn_timer = 0.0

        # Enemy rifle state.
        self.muzzle_timer = 0.0
        self.fire_cooldown = rng.uniform(1.0, 2.5)
        self.engaged = False
        self.alert_timer = 0.0   # recently shot by the player -> retaliate
        self.target_enemy: Enemy | None = None

        # Marksmanship: grows with every landed shot, so NPCs gradually learn
        # to aim for the head. Reset at the start of each match.
        self.proficiency = 0.0
        self.headshots = 0

        # Economy: NPCs bank kill money and buy their way up the weapon list.
        self.money = 0
        self.owned_weapons: set[int] = {0}
        self.weapon_index = 0

    # -- hit boxes ---------------------------------------------------------

    def head_center(self) -> tuple[float, float, float]:
        return (self.x, HEAD_HEIGHT, self.z)

    def body_min(self) -> tuple[float, float, float]:
        return (self.x - BODY_HALF_WIDTH, 0.0, self.z - BODY_HALF_WIDTH)

    def body_max(self) -> tuple[float, float, float]:
        return (self.x + BODY_HALF_WIDTH, BODY_HEIGHT, self.z + BODY_HALF_WIDTH)

    # -- behaviour ---------------------------------------------------------

    def update(self, dt: float, world: World, rng: random.Random,
               target_pos: Sequence[float] | None = None) -> None:
        """Wander the arena, or hold ground and face the player in combat."""
        self.flash = max(0.0, self.flash - dt)
        self.muzzle_timer = max(0.0, self.muzzle_timer - dt)
        self.alert_timer = max(0.0, self.alert_timer - dt)

        if target_pos is not None:
            dx = target_pos[0] - self.x
            dz = target_pos[2] - self.z
            distance = math.hypot(dx, dz)
            if distance > 1e-6:
                self.dirx, self.dirz = dx / distance, dz / distance
            self.target = None
            self.walk_phase += dt * 3.0
            return

        if self.pause_timer > 0.0:
            self.pause_timer -= dt
            self.walk_phase += dt * 1.5
            return

        if self.target is None:
            self.target = world.random_spawn(rng, None, 0.0, 0.55)

        tx, tz = self.target
        dx = tx - self.x
        dz = tz - self.z
        distance = math.hypot(dx, dz)

        if distance < 0.8:
            self.target = None
            self.pause_timer = rng.uniform(0.0, 1.2)
            return

        dirx = dx / distance
        dirz = dz / distance
        self.dirx, self.dirz = dirx, dirz

        step = self.speed * dt
        nx = self.x + dirx * step
        nz = self.z + dirz * step

        if not world.collides(nx, nz, 0.45):
            self.x, self.z = nx, nz
        elif not world.collides(nx, self.z, 0.45):
            self.x = nx
        elif not world.collides(self.x, nz, 0.45):
            self.z = nz
        else:
            self.target = None

        self.walk_phase += dt * self.speed * 4.0

    # -- combat ------------------------------------------------------------

    def take_damage(self, amount: float) -> bool:
        """Apply damage; returns True if this hit killed the enemy."""
        if not self.alive:
            return False
        self.health -= amount
        self.flash = 0.12
        if self.health <= 0.0:
            self.health = 0.0
            self.alive = False
            return True
        return False


# ---------------------------------------------------------------------------
# Remote human players (LAN co-op)
# ---------------------------------------------------------------------------

class RemotePlayer:
    """A human player owned by another machine.

    Host: positions/health arrive in client state packets.
    Client: the same fields arrive in host snapshots (plus kills/headshots).
    This class only stores state and animation timers; the owning machine is
    responsible for movement, ammo and hit registration.
    """

    def __init__(self, player_id: int, name: str,
                 color: tuple[float, float, float]) -> None:
        self.id = player_id
        self.name = name
        self.color = color
        self.team = -1          # -1 in FFA, TEAM_BLUE in LAN Team Battle
        self.x = 0.0
        self.z = 15.0
        self.jump_offset = 0.0
        self.yaw = 0.0
        self.pitch = 0.0
        self.weapon_index = 0
        self.health = PLAYER_MAX_HEALTH
        self.alive = True
        self.paused = False
        self.kills = 0
        self.headshots = 0
        self.muzzle_timer = 0.0
        self.flash = 0.0
        self.walk_phase = 0.0
        self.move_amount = 0.0
        self.last_seen = time.monotonic()

    def _move_to(self, x: float, z: float) -> None:
        distance = math.hypot(x - self.x, z - self.z)
        if distance > 0.015 and self.alive:
            self.walk_phase += distance * 5.5
            self.move_amount = 1.0
        self.x, self.z = x, z

    def apply_client_state(self, data: dict[str, object]) -> None:
        """Host side: unpack a 'st' packet from the owning client."""
        self._move_to(float(data.get("x", self.x)), float(data.get("z", self.z)))
        self.jump_offset = float(data.get("j", 0.0))
        self.yaw = float(data.get("yaw", 0.0))
        self.pitch = clamp(float(data.get("pitch", 0.0)), -MAX_PITCH, MAX_PITCH)
        self.weapon_index = int(clamp(int(data.get("w", 0)), 0, len(WEAPONS) - 1))
        self.health = clamp(float(data.get("hp", self.health)),
                            0.0, PLAYER_MAX_HEALTH)
        self.alive = bool(data.get("alive", True))
        self.paused = bool(data.get("paused", False))
        self.last_seen = time.monotonic()

    def apply_snapshot(self, entry: Sequence[object]) -> None:
        """Client side: unpack one host player-snapshot row."""
        self._move_to(float(entry[1]), float(entry[2]))
        self.jump_offset = float(entry[3])
        self.yaw = float(entry[4])
        self.pitch = float(entry[5])
        self.weapon_index = int(clamp(int(entry[6]), 0, len(WEAPONS) - 1))
        self.health = clamp(float(entry[7]), 0.0, PLAYER_MAX_HEALTH)
        self.alive = bool(entry[8])
        self.paused = bool(entry[9])
        self.muzzle_timer = max(self.muzzle_timer, float(entry[10]))
        self.kills = int(entry[11])
        self.headshots = int(entry[12])
        if entry[13]:
            self.name = str(entry[13])
        self.last_seen = time.monotonic()

    def tick(self, dt: float) -> None:
        self.muzzle_timer = max(0.0, self.muzzle_timer - dt)
        self.flash = max(0.0, self.flash - dt)
        if self.move_amount > 0.0:
            self.move_amount = max(0.0, self.move_amount - dt * 5.0)
        else:
            self.walk_phase += dt * 0.6


# ---------------------------------------------------------------------------
# 2D text helpers
# ---------------------------------------------------------------------------

class FontBook:
    """Caches pygame fonts and rendered text surfaces for HUD performance."""

    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self._fonts: dict[tuple[int, bool], pygame.font.Font] = {}
        self._text_cache: dict[tuple[str, int, tuple[int, ...], bool], pygame.Surface] = {}

    def set_language(self, lang: str) -> None:
        """Switch font faces and drop cached text when the UI language changes."""
        if lang == self.lang:
            return
        self.lang = lang
        self._fonts.clear()
        self._text_cache.clear()

    def font(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        font = self._fonts.get(key)
        if font is None:
            stack = FONT_STACK_ZH if self.lang == "zh" else FONT_STACK
            try:
                font = pygame.font.SysFont(stack, size, bold=bold)
            except Exception:
                font = pygame.font.Font(None, size)
            self._fonts[key] = font
        return font

    def text(self, text: str, size: int, color: Sequence[int],
             bold: bool = False) -> pygame.Surface:
        key = (text, size, tuple(color), bold)
        surface = self._text_cache.get(key)
        if surface is None:
            surface = self.font(size, bold).render(text, True, color)
            if len(self._text_cache) > 600:
                self._text_cache.clear()
            self._text_cache[key] = surface
        return surface


# ---------------------------------------------------------------------------
# OpenGL drawing helpers
# ---------------------------------------------------------------------------

def draw_box(cx: float, cy: float, cz: float,
             sx: float, sy: float, sz: float,
             color: Sequence[float], yaw_deg: float = 0.0) -> None:
    """Draw a flat-shaded box centred at (cx, cy, cz) with the given size."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    r, g, b = color[0], color[1], color[2]

    glPushMatrix()
    glTranslatef(cx, cy, cz)
    if yaw_deg:
        glRotatef(yaw_deg, 0.0, 1.0, 0.0)

    def quad(vertices: Sequence[Sequence[float]], shade: float) -> None:
        glColor3f(clamp(r * shade, 0.0, 1.0),
                  clamp(g * shade, 0.0, 1.0),
                  clamp(b * shade, 0.0, 1.0))
        glBegin(GL_QUADS)
        for vx, vy, vz in vertices:
            glVertex3f(vx, vy, vz)
        glEnd()

    quad(((-hx, hy, -hz), (hx, hy, -hz), (hx, hy, hz), (-hx, hy, hz)), 1.16)      # top
    quad(((-hx, -hy, -hz), (-hx, -hy, hz), (hx, -hy, hz), (hx, -hy, -hz)), 0.50)  # bottom
    quad(((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz)), 0.80)  # -Z
    quad(((hx, -hy, hz), (-hx, -hy, hz), (-hx, hy, hz), (hx, hy, hz)), 0.70)      # +Z
    quad(((-hx, -hy, hz), (-hx, -hy, -hz), (-hx, hy, -hz), (-hx, hy, hz)), 0.62)  # -X
    quad(((hx, -hy, -hz), (hx, -hy, hz), (hx, hy, hz), (hx, hy, -hz)), 0.74)      # +X

    glPopMatrix()


def draw_floor() -> None:
    """Arena floor plus a subtle grid."""
    h = ARENA_HALF
    glDisable(GL_FOG)
    glColor3f(*FLOOR_COLOR)
    glBegin(GL_QUADS)
    glVertex3f(-h, 0.0, -h)
    glVertex3f(-h, 0.0, h)
    glVertex3f(h, 0.0, h)
    glVertex3f(h, 0.0, -h)
    glEnd()

    glColor3f(*GRID_COLOR)
    glBegin(GL_LINES)
    step = 2.0
    x = -h
    while x <= h + 0.001:
        glVertex3f(x, 0.002, -h)
        glVertex3f(x, 0.002, h)
        glVertex3f(-h, 0.002, x)
        glVertex3f(h, 0.002, x)
        x += step
    glEnd()
    glEnable(GL_FOG)


# ---------------------------------------------------------------------------
# Procedural audio
# ---------------------------------------------------------------------------

def _tone(duration: float, freq_start: float, freq_end: float, decay: float,
          gain: float, attack: float = 0.002) -> list[int]:
    """Sine sweep with an exponential decay envelope, as 16-bit samples."""
    count = max(1, int(AUDIO_SAMPLE_RATE * duration))
    samples: list[int] = []
    phase = 0.0
    for index in range(count):
        t = index / AUDIO_SAMPLE_RATE
        ratio = index / (count - 1)
        frequency = freq_start + (freq_end - freq_start) * ratio
        phase += TAU * frequency / AUDIO_SAMPLE_RATE
        envelope = math.exp(-t / decay)
        if t < attack:
            envelope *= t / attack
        samples.append(int(clamp(math.sin(phase) * envelope * gain, -1.0, 1.0) * 32767))
    return samples


def _noise_burst(duration: float, decay: float, lowpass: float, gain: float,
                 attack: float = 0.001, seed: int = 7) -> list[int]:
    """Filtered white noise with an exponential decay envelope."""
    count = max(1, int(AUDIO_SAMPLE_RATE * duration))
    rng = random.Random(seed)
    samples: list[int] = []
    filtered = 0.0
    for index in range(count):
        t = index / AUDIO_SAMPLE_RATE
        envelope = math.exp(-t / decay)
        if t < attack:
            envelope *= t / attack
        white = rng.random() * 2.0 - 1.0
        if lowpass >= 1.0:
            value = white
        else:
            filtered += (white - filtered) * lowpass
            value = filtered
        samples.append(int(clamp(value * envelope * gain, -1.0, 1.0) * 32767))
    return samples


def _mix_tracks(*tracks: Sequence[int]) -> list[int]:
    """Mix sample tracks together (summing, with hard clipping)."""
    length = max((len(track) for track in tracks), default=0)
    mixed = [0] * length
    for track in tracks:
        for index, value in enumerate(track):
            mixed[index] += value
    return [int(clamp(value, -32768, 32767)) for value in mixed]


def _delayed(samples: Sequence[int], delay: float) -> list[int]:
    """Prepend silence so a sample can be layered as a later click."""
    return [0] * int(AUDIO_SAMPLE_RATE * delay) + list(samples)


class AudioEngine:
    """Synthesises and plays sound effects without any external asset files."""

    def __init__(self) -> None:
        self.enabled = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.master_volume = MASTER_VOLUME
        self.muted = False
        try:
            pygame.mixer.quit()
            pygame.mixer.init(frequency=AUDIO_SAMPLE_RATE, size=-16,
                              channels=1, buffer=512)
            pygame.mixer.set_num_channels(32)
            self.enabled = True
        except Exception as exc:  # no audio device / driver
            print("[FPS Arena] Sound disabled:", exc)
            return

        try:
            self._build_sounds()
        except Exception as exc:
            print("[FPS Arena] Sound generation failed:", exc)
            self.enabled = False

    # -- construction ------------------------------------------------------

    @staticmethod
    def _sound(samples: Sequence[int]) -> pygame.mixer.Sound:
        # Normalise only if the mix would clip, keeping relative loudness.
        peak = max((abs(value) for value in samples), default=0)
        if peak > 32000:
            scale = 32000 / peak
            samples = [int(value * scale) for value in samples]
        return pygame.mixer.Sound(buffer=array("h", samples).tobytes())

    def _build_sounds(self) -> None:
        # Handgun: short, bright crack over a small low thump.
        self.sounds["shot_pistol"] = self._sound(_mix_tracks(
            _noise_burst(0.22, 0.045, 0.55, 0.85, seed=11),
            _tone(0.16, 200.0, 70.0, 0.050, 0.75),
            _noise_burst(0.05, 0.010, 0.95, 0.55, seed=12),
        ))

        # Rifle: heavier body, slightly longer tail.
        self.sounds["shot_rifle"] = self._sound(_mix_tracks(
            _noise_burst(0.30, 0.060, 0.45, 0.90, seed=21),
            _tone(0.22, 165.0, 58.0, 0.070, 0.85),
            _noise_burst(0.07, 0.014, 0.90, 0.45, seed=22),
        ))

        # Shotgun: broad boom with a long, low tail.
        self.sounds["shot_shotgun"] = self._sound(_mix_tracks(
            _noise_burst(0.50, 0.100, 0.30, 1.00, seed=31),
            _tone(0.36, 130.0, 42.0, 0.110, 0.95),
            _noise_burst(0.09, 0.018, 0.85, 0.50, seed=32),
        ))

        # Sniper: deep, echoing boom.
        self.sounds["shot_sniper"] = self._sound(_mix_tracks(
            _noise_burst(0.70, 0.150, 0.22, 1.00, seed=41),
            _tone(0.55, 110.0, 34.0, 0.160, 0.95),
            _delayed(_noise_burst(0.40, 0.120, 0.25, 0.35, seed=42), 0.09),
        ))

        # Minigun: very short, dry punch (fires 22 times per second).
        self.sounds["shot_minigun"] = self._sound(_mix_tracks(
            _noise_burst(0.13, 0.030, 0.60, 0.80, seed=51),
            _tone(0.10, 240.0, 90.0, 0.030, 0.65),
        ))

        # Hit marker: dry mid-frequency click.
        self.sounds["hit"] = self._sound(_mix_tracks(
            _tone(0.07, 900.0, 420.0, 0.020, 0.55),
            _noise_burst(0.03, 0.006, 0.90, 0.35, seed=61),
        ))

        # Headshot: bright two-note confirmation.
        self.sounds["headshot"] = self._sound(_mix_tracks(
            _tone(0.10, 1500.0, 900.0, 0.035, 0.55),
            _delayed(_tone(0.14, 1900.0, 1400.0, 0.050, 0.45), 0.055),
        ))

        # Reload: magazine out, magazine in, bolt.
        self.sounds["reload"] = self._sound(_mix_tracks(
            _noise_burst(0.05, 0.008, 0.90, 0.70, seed=71),
            _delayed(_noise_burst(0.06, 0.010, 0.80, 0.75, seed=72), 0.16),
            _delayed(_tone(0.05, 620.0, 380.0, 0.012, 0.35), 0.17),
            _delayed(_noise_burst(0.05, 0.008, 0.95, 0.55, seed=73), 0.30),
        ))

        # Jump: soft rising whoosh.
        self.sounds["jump"] = self._sound(_mix_tracks(
            _tone(0.20, 210.0, 430.0, 0.070, 0.32, attack=0.010),
            _noise_burst(0.14, 0.045, 0.14, 0.22, attack=0.020, seed=81),
        ))

    # -- playback ----------------------------------------------------------

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.enabled:
            return
        if self.muted:
            return
        sound = self.sounds.get(name)
        if sound is None:
            return
        try:
            channel = sound.play()
            if channel is not None:
                channel.set_volume(clamp(volume * self.master_volume, 0.0, 1.0))
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------

class Game:
    """Owns the window, the OpenGL context, game state and the main loop."""

    def __init__(self) -> None:
        pygame.init()

        # Ask for a depth buffer before creating the GL window.
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
        pygame.display.gl_set_attribute(pygame.GL_STENCIL_SIZE, 8)

        self.window = pygame.display.set_mode(
            WINDOW_SIZE, pygame.OPENGL | pygame.DOUBLEBUF
        )
        pygame.display.set_caption(WINDOW_TITLE)

        self.win_w, self.win_h = self.window.get_size()
        viewport = glGetIntegerv(GL_VIEWPORT)
        self.fb_w = int(viewport[2]) or self.win_w
        self.fb_h = int(viewport[3]) or self.win_h
        self.aspect = self.fb_w / max(1, self.fb_h)

        self.clock = pygame.time.Clock()
        self.running = True
        self._shutdown_done = False
        self.game_time = 0.0
        self.help_timer = 16.0

        # ---- application config (language, volume, mute) ---------------
        self.config = cfg.ConfigManager()
        self.lang = self.config.language
        self.player_name = self.config.player_name
        self.vip_minigun = self.player_name.lower() == "leo111"

        # ---- persistent profile -----------------------------------------
        self.save_manager = SaveManager(SAVE_FILE)
        profile = self.save_manager.load()
        # A save file on disk means CONTINUE can resume this profile.
        self.has_save = SAVE_FILE.exists()
        self.money = int(profile["money"])
        self.unlocked: set[int] = set(int(i) for i in profile["unlocked"])  # type: ignore[arg-type]
        self.equipped = int(profile["equipped"])  # type: ignore[arg-type]
        if self.equipped not in self.unlocked:
            self.equipped = 0
        self.level = int(profile.get("level", 1))
        self.xp = int(profile.get("xp", 0))
        self.game_mode = str(profile.get("mode", MODE_FFA))
        if self.game_mode not in MODE_LABELS:
            self.game_mode = MODE_FFA
        self.difficulty = str(profile.get("difficulty", "medium"))
        if self.difficulty not in DIFFICULTY_SETTINGS:
            self.difficulty = "medium"
        self.ammo: dict[int, int] = {i: spec.magazine for i, spec in enumerate(WEAPONS)}
        self.apply_name_perks()

        # ---- session state ----------------------------------------------
        self.rng = random.Random()
        self.pos: list[float] = [0.0, EYE_HEIGHT, 15.0]
        self.yaw = 0.0          # degrees, 0 looks down -Z
        self.pitch = 0.0        # degrees, positive looks up
        self.recoil_pitch = 0.0
        self.recoil_yaw = 0.0
        self.walk_time = 0.0
        self.move_amount = 0.0

        # Jump / vertical movement.
        self.jump_offset = 0.0
        self.vertical_speed = 0.0
        self.on_ground = True

        # Health and damage feedback.
        self.health = PLAYER_MAX_HEALTH
        self.damage_flash = 0.0
        self.last_damage_time = -10.0
        self.invuln_until = 0.0
        self.death_timer = 0.0
        self.last_killer = ""
        self.last_death_headshot = False
        self.tracers: list[dict[str, object]] = []

        # Main menu state.
        self.menu_time = 0.0
        self.menu_buttons: list[tuple[pygame.Rect, str]] = []
        self.menu_mode_buttons: list[tuple[pygame.Rect, str]] = []
        self.menu_difficulty_buttons: list[tuple[pygame.Rect, str]] = []
        self.menu_message = ""
        self.menu_message_color = (200, 215, 235)
        self.menu_message_timer = 0.0
        # Modal confirmation: None | "new_game" | "clear_save"
        self.confirm_action: str | None = None
        self.confirm_buttons: list[tuple[pygame.Rect, str]] = []
        self.autosave_timer = 0.0

        self.next_fire_time = 0.0
        self.reloading = False
        self.reload_end = 0.0
        self.reload_total = 1.0
        self.muzzle_timer = 0.0
        self.gun_kick = 0.0
        self.hitmarker_timer = 0.0
        self.trigger_held = False

        self.notifications: list[dict[str, object]] = []
        self.stats = {"headshots": 0, "kills": 0}

        # "menu" | "play" | "shop" | "paused" | "dead" | "settings"
        self.ui_state = "menu"
        self.shop_return_state = "play"
        self.settings_return_state = "menu"
        self.show_leaderboard = False
        self.pointer_locked = False
        self.shop_rows: list[tuple[pygame.Rect, int]] = []

        # ---- settings panel state ----------------------------------------
        self.settings_buttons: list[tuple[pygame.Rect, str]] = []
        self.settings_volume_rect: pygame.Rect | None = None
        self.settings_name_rect: pygame.Rect | None = None
        self.settings_dragging = False
        self.name_editing = False
        self.name_buffer = ""

        # ---- LAN co-op ---------------------------------------------------
        self.net: netplay.UDPTransport | None = None
        self.net_role: str | None = None      # None | "host" | "client"
        self.net_id = 0
        self.net_name = self.config.player_name
        self.net_color: tuple[float, float, float] = PLAYER_COLORS[0]
        self.lan_session = False
        self.lan_mode = "menu"   # menu | host | join | connecting | lobby | play
        self.lan_message = ""
        self.lan_message_color = (200, 215, 235)
        self.lan_buttons: list[tuple[pygame.Rect, str]] = []
        self.lan_ip = netplay.local_ip()
        self.lan_ip_text = "127.0.0.1"
        self.lan_ip_fresh = True
        self.lan_clients: dict[tuple[str, int], dict[str, object]] = {}
        self.remotes: dict[int, RemotePlayer] = {}
        self.lan_roster: list[dict[str, object]] = []
        self.lan_start_packet: dict[str, object] | None = None
        self.lan_start_retry_timer = 0.0
        self.lan_snapshot_timer = 0.0
        self.lan_state_timer = 0.0
        self.lan_hello_timer = 0.0
        self.lan_connecting_since = 0.0
        self.lan_last_packet = 0.0
        self.lan_previous_mode: str | None = None
        self.lan_room_mode = MODE_FFA
        self.lan_room_difficulty = "medium"
        self.lan_lobby_timer = 0.0
        self.lan_scan_thread: threading.Thread | None = None
        self.lan_scan_results: list[tuple[str, str, str, str]] | None = None

        # ---- world & enemies --------------------------------------------
        self.world = World()
        self.enemies: list[Enemy] = []
        for index in range(ENEMY_COUNT):
            x, z = self.world.random_spawn(self.rng, self.pos, 9.0, 0.6)
            name = ENEMY_NAMES[index % len(ENEMY_NAMES)]
            self.enemies.append(Enemy(x, z, self.rng, name))
        self.assign_teams()

        # ---- audio & 2D overlay ------------------------------------------
        self.audio = AudioEngine()
        self.audio.master_volume = self.config.volume
        self.audio.muted = self.config.muted
        self._shot_hit_played = False

        self.fonts = FontBook(self.lang)
        self.hud_surface = pygame.Surface((self.win_w, self.win_h), pygame.SRCALPHA)
        self.hud_texture = self._create_hud_texture()

        self._setup_gl()
        self.set_pointer_lock(False)

        if self.save_manager.last_error:
            self.set_menu_message(self.tx("save_corrupted"),
                                  (1.0, 0.45, 0.4), 8.0)

    # -- setup -------------------------------------------------------------

    def _setup_gl(self) -> None:
        glViewport(0, 0, self.fb_w, self.fb_h)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(FOV_Y, self.aspect, NEAR_PLANE, FAR_PLANE)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glClearColor(SKY_COLOR[0], SKY_COLOR[1], SKY_COLOR[2], 1.0)

        glEnable(GL_FOG)
        glFogi(GL_FOG_MODE, GL_LINEAR)
        glFogf(GL_FOG_START, 24.0)
        glFogf(GL_FOG_END, 96.0)
        glFogfv(GL_FOG_COLOR, (FOG_COLOR[0], FOG_COLOR[1], FOG_COLOR[2], 1.0))
        glHint(GL_FOG_HINT, GL_NICEST)
        glShadeModel(GL_FLAT)

        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)

    def _create_hud_texture(self) -> int:
        texture = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, texture)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.win_w, self.win_h, 0,
                     GL_RGBA, GL_UNSIGNED_BYTE, None)
        return int(texture)

    # -- helpers -----------------------------------------------------------

    def tx(self, key: str, **kwargs: object) -> str:
        """Shorthand for i18n.t(key, self.lang, **kwargs)."""
        return i18n.t(key, self.lang, **kwargs)

    def mode_name(self, mode: str) -> str:
        """Localised display name for a game mode."""
        return self.tx("mode_team" if mode == MODE_TEAM else "mode_ffa").title()

    def difficulty_name(self, difficulty: str) -> str:
        """Localised display name for a difficulty."""
        key = {"easy": "diff_easy", "hard": "diff_hard"}.get(
            difficulty, "diff_medium")
        return self.tx(key)

    def apply_name_perks(self) -> None:
        """Refresh any traits tied to the chosen display name."""
        self.vip_minigun = self.player_name.lower() == "leo111"
        if self.vip_minigun:
            self.unlocked = set(range(len(WEAPONS)))
            self.equipped = LEO_MINIGUN_INDEX
            self.ammo[LEO_MINIGUN_INDEX] = LEO_MINIGUN.magazine
            self.reloading = False

    def current_weapon(self) -> Weapon:
        if self.vip_minigun and self.equipped == LEO_MINIGUN_INDEX:
            return LEO_MINIGUN
        return WEAPONS[self.equipped]

    def set_pointer_lock(self, locked: bool) -> None:
        """Grab or release the mouse cursor."""
        self.pointer_locked = locked
        try:
            pygame.event.set_grab(locked)
        except Exception:
            pass
        pygame.mouse.set_visible(not locked)
        if locked:
            pygame.mouse.get_rel()  # discard accumulated motion

    def notify(self, text: str, color: Sequence[float] = (1.0, 1.0, 1.0),
               life: float = 2.2) -> None:
        """Add a fading HUD message."""
        rgb = (int(clamp(color[0], 0, 1) * 255),
               int(clamp(color[1], 0, 1) * 255),
               int(clamp(color[2], 0, 1) * 255))
        self.notifications.append({"text": text, "color": rgb, "age": 0.0, "life": life})
        if len(self.notifications) > 6:
            self.notifications.pop(0)

    def save_game(self, quiet: bool = False) -> None:
        # LAN matches are session-only: kills never touch money/XP and the
        # selected mode is restored when the match ends.
        if self.lan_session:
            return
        data: dict[str, object] = {
            "version": SaveManager.VERSION,
            "money": self.money,
            "unlocked": sorted(self.unlocked),
            "equipped": self.equipped,
            "level": self.level,
            "xp": self.xp,
            "mode": self.game_mode,
            "difficulty": self.difficulty,
        }
        ok, error = self.save_manager.save(data)
        if ok:
            self.has_save = True
            if not quiet:
                self.notify(self.tx("ntf_saved"), (0.6, 1.0, 0.7))
        else:
            self.notify(self.tx("ntf_save_failed", error=error), (1.0, 0.4, 0.4), 3.5)

    def autosave_tick(self, dt: float) -> None:
        """Persist progression every AUTOSAVE_INTERVAL seconds of play."""
        if self.lan_session:
            return
        if self.ui_state not in ("play", "dead"):
            return
        self.autosave_timer += dt
        if self.autosave_timer >= AUTOSAVE_INTERVAL:
            self.autosave_timer = 0.0
            self.save_game(quiet=True)

    def reset_profile(self) -> None:
        """Restore the default profile in memory (money, arsenal, level, XP)."""
        self.money = 0
        self.unlocked = {0}
        self.equipped = 0
        self.level = 1
        self.xp = 0
        self.ammo = {i: spec.magazine for i, spec in enumerate(WEAPONS)}
        self.stats = {"headshots": 0, "kills": 0}
        self.reloading = False
        self.recoil_pitch = 0.0
        self.recoil_yaw = 0.0
        self.apply_name_perks()

    def assign_teams(self) -> None:
        """Split the NPCs into BLUE/RED teams (or clear teams in FFA)."""
        if self.game_mode == MODE_TEAM:
            for index, enemy in enumerate(self.enemies):
                enemy.team = TEAM_BLUE if index % 2 == 0 else TEAM_RED
                enemy.color = TEAM_COLORS[enemy.team]
        else:
            for enemy in self.enemies:
                enemy.team = -1
                enemy.color = self.rng.choice(ENEMY_COLORS)
        # Every human fights for BLUE in Team Battle, matching single-player.
        for remote in self.remotes.values():
            remote.team = TEAM_BLUE if self.game_mode == MODE_TEAM else -1

    def team_scores(self) -> tuple[int, int]:
        """(BLUE, RED) kill totals. Every human fights for BLUE."""
        if self.game_mode != MODE_TEAM:
            return (int(self.stats["kills"]), 0)
        blue = int(self.stats["kills"])
        red = 0
        for enemy in self.enemies:
            if enemy.team == TEAM_BLUE:
                blue += enemy.kills
            elif enemy.team == TEAM_RED:
                red += enemy.kills
        for remote in self.remotes.values():
            blue += remote.kills
        return blue, red

    def select_game_mode(self, mode: str) -> None:
        """Pick a mode from the main menu (also refreshes the backdrop brawl)."""
        if mode not in MODE_LABELS or mode == self.game_mode:
            return
        self.game_mode = mode
        self.assign_teams()
        self.set_menu_message(self.tx("mode_message", mode=self.mode_name(mode)),
                              (0.75, 0.9, 1.0))
        if self.has_save:
            self.save_game(quiet=True)

    def select_difficulty(self, difficulty: str) -> None:
        """Pick a difficulty from the main menu."""
        if difficulty not in DIFFICULTY_SETTINGS or difficulty == self.difficulty:
            return
        self.difficulty = difficulty
        color = DIFFICULTY_COLORS[difficulty]
        self.set_menu_message(
            self.tx("difficulty_message",
                    difficulty=self.difficulty_name(difficulty)),
            (color[0] / 255.0, color[1] / 255.0, color[2] / 255.0))
        if self.has_save:
            self.save_game(quiet=True)

    def set_menu_message(self, text: str, color: Sequence[float] = (0.85, 0.9, 1.0),
                         life: float = 5.0) -> None:
        """Show a short status line under the main-menu buttons."""
        self.menu_message = text
        self.menu_message_color = (int(clamp(color[0], 0, 1) * 255),
                                   int(clamp(color[1], 0, 1) * 255),
                                   int(clamp(color[2], 0, 1) * 255))
        self.menu_message_timer = life

    def new_game(self) -> None:
        """Erase progression, write a fresh profile and start a clean run."""
        self.reset_profile()
        self.has_save = False
        self.save_game(quiet=True)   # overwrite the old profile with defaults
        saved_ok = self.has_save
        self.start_game()
        if not saved_ok:
            # start_game clears the HUD queue, so report the failure after it.
            self.notify(self.tx("ntf_save_no_persist"), (1.0, 0.4, 0.4), 4.0)

    def clear_save(self) -> None:
        """Delete savegame.json and reset the in-memory profile."""
        ok, error = self.save_manager.delete()
        if not ok:
            self.set_menu_message(self.tx("clear_save_err", error=error), (1.0, 0.45, 0.4), 6.0)
            return
        self.reset_profile()
        self.game_mode = MODE_FFA
        self.difficulty = "medium"
        self.assign_teams()
        self.has_save = False
        self.autosave_timer = 0.0
        self.set_menu_message(self.tx("save_cleared"),
                              (0.7, 1.0, 0.75), 6.0)

    def award_xp(self, amount: int) -> None:
        """Grant XP for a kill and level the player up when the bar fills."""
        self.xp += amount
        while self.xp >= xp_required(self.level):
            self.xp -= xp_required(self.level)
            self.level += 1
            self.notify(self.tx("ntf_level_up", level=self.level),
                        (1.0, 0.9, 0.35), 3.0)
            self.audio.play("headshot", 0.9)
            self.save_game(quiet=True)

    # -- UI state transitions ---------------------------------------------

    def open_shop(self, return_state: str | None = None) -> None:
        """Open the armoury and remember where to return to."""
        if return_state is not None:
            self.shop_return_state = return_state
        elif self.ui_state in ("play", "menu", "paused"):
            self.shop_return_state = self.ui_state
        self.ui_state = "shop"
        self.set_pointer_lock(False)
        self.shop_rows = []

    def close_shop(self) -> None:
        target = self.shop_return_state
        self.ui_state = target
        self.shop_rows = []
        self.trigger_held = bool(pygame.mouse.get_pressed()[0])
        self.set_pointer_lock(target == "play")

    def start_game(self) -> None:
        """Leave the main menu and drop into the arena."""
        self.confirm_action = None
        self.confirm_buttons = []
        self.menu_message_timer = 0.0
        self.autosave_timer = 0.0
        if self.ui_state == "menu":
            # Do not treat the click that started the game as a trigger pull.
            self.trigger_held = bool(pygame.mouse.get_pressed()[0])
            self.health = PLAYER_MAX_HEALTH
            self.jump_offset = 0.0
            self.vertical_speed = 0.0
            self.on_ground = True
            self.pos[0], self.pos[1], self.pos[2] = 0.0, EYE_HEIGHT, 15.0
            self.yaw, self.pitch = 0.0, 0.0
            self.help_timer = 12.0
            self.notifications.clear()
            self.show_leaderboard = False
            self.stats = {"headshots": 0, "kills": 0}
            # Fresh match: revive the whole brawl away from the player and
            # wipe the scoreboard (the player's level is kept).
            self.assign_teams()
            for enemy in self.enemies:
                enemy.kills = 0
                enemy.headshots = 0
                enemy.proficiency = 0.0
                enemy.money = 0
                enemy.owned_weapons = {0}
                enemy.weapon_index = 0
                self.respawn_enemy(enemy)
            self.notify(self.tx("ntf_welcome"), (0.75, 0.85, 1.0), 2.6)
            self.notify(f"{self.mode_name(self.game_mode)} - "
                        f"{self.difficulty_name(self.difficulty)}",
                        (0.9, 0.9, 0.9), 3.0)
        self.ui_state = "play"
        self.set_pointer_lock(True)
        self.save_game(quiet=True)   # remember the selected mode/difficulty

    def go_to_menu(self) -> None:
        self.abort_net()
        self.save_game(quiet=True)
        self.ui_state = "menu"
        self.set_pointer_lock(False)
        self.shop_rows = []
        self.menu_buttons = []
        self.confirm_action = None
        self.confirm_buttons = []

    def pause(self) -> None:
        self.ui_state = "paused"
        self.set_pointer_lock(False)

    def resume(self) -> None:
        self.ui_state = "play"
        self.trigger_held = bool(pygame.mouse.get_pressed()[0])
        self.set_pointer_lock(True)

    # -- settings panel ----------------------------------------------------

    def open_settings(self) -> None:
        """Open the settings overlay, remembering where to return to."""
        self.settings_return_state = self.ui_state
        self.ui_state = "settings"
        self.set_pointer_lock(False)
        self.settings_dragging = False
        self.name_editing = False

    def close_settings(self) -> None:
        self.commit_player_name()
        target = self.settings_return_state
        if target == "play":
            self.ui_state = "play"
            self.trigger_held = bool(pygame.mouse.get_pressed()[0])
            self.set_pointer_lock(True)
        else:
            self.ui_state = target
            self.set_pointer_lock(False)
        self.settings_dragging = False
        self.name_editing = False

    def commit_player_name(self) -> None:
        """End name editing and persist the buffered display name."""
        if not self.name_editing:
            return
        self.name_editing = False
        self.config.set_player_name(self.name_buffer)
        self.player_name = self.config.player_name
        self.net_name = self.player_name
        self.apply_name_perks()
        if self.vip_minigun:
            self.notify(self.tx("ntf_equipped", weapon=LEO_MINIGUN.name),
                        (1.0, 0.85, 0.35), 2.4)

    def handle_name_key(self, event: pygame.event.Event) -> None:
        """Type into the player-name field (Enter/Escape commits)."""
        key = event.key
        if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.commit_player_name()
        elif key == pygame.K_BACKSPACE:
            self.name_buffer = self.name_buffer[:-1]
        else:
            char = event.unicode
            if (char and char.isprintable() and char not in "\r\n\t" and
                    len(self.name_buffer) < cfg.PLAYER_NAME_MAX_LENGTH):
                self.name_buffer += char

    def toggle_language(self) -> None:
        new_lang = "zh" if self.lang == "en" else "en"
        self.lang = new_lang
        self.fonts.set_language(new_lang)
        self.config.set_language(new_lang)

    def toggle_mute(self) -> None:
        muted = self.config.toggle_muted()
        self.audio.muted = muted

    def set_volume(self, value: float) -> None:
        vol = max(0.0, min(1.0, value))
        self.config.set_volume(vol)
        self.audio.master_volume = vol
        if vol > 0.0 and self.config.muted:
            self.config.set_muted(False)
            self.audio.muted = False

    def handle_settings_click(self, pos: tuple[int, int], button: int = 1,
                              motion: bool = False) -> None:
        """Handle mouse interaction inside the settings panel."""
        # Volume slider drag.
        if self.settings_volume_rect is not None:
            rect = self.settings_volume_rect
            if motion and self.settings_dragging:
                ratio = clamp((pos[0] - rect.x) / max(1, rect.width), 0.0, 1.0)
                self.set_volume(ratio)
                return
            if not motion and rect.collidepoint(pos) and button == 1:
                self.commit_player_name()
                self.settings_dragging = True
                ratio = clamp((pos[0] - rect.x) / max(1, rect.width), 0.0, 1.0)
                self.set_volume(ratio)
                return

        if motion:
            return
        name_rect = self.settings_name_rect
        if self.name_editing and not (name_rect is not None and
                                      name_rect.collidepoint(pos)):
            self.commit_player_name()

        for rect, action in self.settings_buttons:
            if rect.collidepoint(pos):
                if action == "name":
                    if not self.name_editing:
                        self.name_buffer = self.player_name
                        self.name_editing = True
                    return
                self.commit_player_name()
                if action == "lang":
                    self.toggle_language()
                elif action == "mute":
                    self.toggle_mute()
                elif action == "back":
                    self.close_settings()
                return

    # -- LAN co-op: lifecycle ----------------------------------------------

    def open_lan_menu(self) -> None:
        self.ui_state = "lan"
        self.lan_mode = "menu"
        self.lan_message = ""
        self.lan_buttons = []
        self.set_pointer_lock(False)

    def lan_set_message(self, text: str,
                        color: Sequence[float] = (0.8, 0.88, 1.0)) -> None:
        self.lan_message = text
        self.lan_message_color = (int(clamp(color[0], 0, 1) * 255),
                                  int(clamp(color[1], 0, 1) * 255),
                                  int(clamp(color[2], 0, 1) * 255))

    def abort_net(self) -> None:
        """Close the socket, tell peers, and restore the menu mode."""
        net = self.net
        if net is not None:
            if self.net_role == "host":
                for addr in list(self.lan_clients):
                    net.send({"t": "host_bye"}, addr)
            elif self.net_role == "client":
                net.send({"t": "bye"})
            net.close()
        self.net = None
        self.net_role = None
        self.net_id = 0
        self.net_name = self.config.player_name
        self.net_color = PLAYER_COLORS[0]
        self.lan_clients.clear()
        self.remotes.clear()
        self.lan_roster = []
        self.lan_start_packet = None
        self.lan_snapshot_timer = 0.0
        self.lan_state_timer = 0.0
        if self.lan_previous_mode in MODE_LABELS:
            self.game_mode = self.lan_previous_mode
            self.assign_teams()
        self.lan_previous_mode = None
        self.lan_session = False

    def leave_lan_to_menu(self, message: str = "") -> None:
        self.abort_net()
        self.ui_state = "menu"
        self.lan_mode = "menu"
        self.set_pointer_lock(False)
        self.lan_buttons = []
        if message:
            self.set_menu_message(message, (0.95, 0.65, 0.55), 6.0)

    def host_lan(self) -> None:
        self.abort_net()
        transport = netplay.UDPTransport()
        if not transport.bind(LAN_PORT):
            self.lan_set_message(
                self.tx("lan_host_error", port=LAN_PORT, error=transport.error),
                (1.0, 0.45, 0.4))
            return
        self.net = transport
        self.net_role = "host"
        self.net_id = 0
        self.net_name = self.config.player_name
        self.net_color = PLAYER_COLORS[0]
        self.lan_mode = "host"
        self.lan_message = ""
        self.lan_previous_mode = self.game_mode
        self.lan_room_mode = self.game_mode
        self.lan_room_difficulty = self.difficulty
        self.lan_clients.clear()
        self.remotes.clear()
        self.lan_message = self.tx("lan_hosting_on", ip=self.lan_ip,
                                   port=LAN_PORT)
        self.lan_roster = self.lan_roster_entries()
        self.lan_set_message(self.lan_message, (0.6, 1.0, 0.7))

    def toggle_lan_mode(self) -> None:
        """Host lobby: switch modes before the match starts."""
        if self.net_role != "host" or self.lan_session:
            return
        self.game_mode = (MODE_TEAM if self.game_mode == MODE_FFA
                          else MODE_FFA)
        self.lan_room_mode = self.game_mode
        self.assign_teams()
        self.lan_send_lobby()
        self.lan_set_message(
            self.tx("mode_message", mode=self.mode_name(self.game_mode)),
            (0.75, 0.9, 1.0))
        if self.has_save:
            self.save_game(quiet=True)

    def join_lan(self, host: str) -> None:
        host = host.strip()
        if not host:
            self.lan_set_message(self.tx("lan_enter_ip_msg"), (1.0, 0.6, 0.4))
            return
        self.abort_net()
        transport = netplay.UDPTransport()
        if not transport.connect(host, LAN_PORT):
            self.lan_set_message(
                self.tx("lan_connect_error", error=transport.error),
                (1.0, 0.45, 0.4))
            return
        self.net = transport
        self.net_role = "client"
        self.lan_previous_mode = self.game_mode
        self.lan_mode = "connecting"
        self.lan_connecting_since = time.monotonic()
        self.lan_hello_timer = 0.0
        self.lan_set_message(
            self.tx("lan_connecting_to", host=host, port=LAN_PORT),
            (0.7, 0.9, 1.0))
        self.send_hello()

    def send_hello(self) -> None:
        if self.net is not None and self.net_role == "client":
            self.net.send({"t": "hello"})

    def scan_lan(self) -> None:
        if self.lan_scan_thread is not None and self.lan_scan_thread.is_alive():
            return
        self.lan_scan_results = None
        self.lan_set_message(self.tx("lan_searching"), (0.7, 0.9, 1.0))

        def work() -> None:
            self.lan_scan_results = netplay.discover_hosts(LAN_PORT, 1.4)

        self.lan_scan_thread = threading.Thread(
            target=work, name="fps-lan-discovery", daemon=True
        )
        self.lan_scan_thread.start()

    def poll_lan_scan(self) -> None:
        thread = self.lan_scan_thread
        if thread is None or thread.is_alive():
            return
        self.lan_scan_thread = None
        results = self.lan_scan_results or []
        if results:
            ip, name, mode, difficulty = results[0]
            self.lan_ip_text = ip
            self.lan_ip_fresh = False
            self.lan_set_message(
                self.tx("lan_found", name=name, ip=ip,
                        mode=self.mode_name(mode),
                        difficulty=self.difficulty_name(difficulty)),
                (0.55, 1.0, 0.7))
        else:
            self.lan_set_message(self.tx("lan_no_host"), (1.0, 0.7, 0.45))

    # -- LAN co-op: roster and messages ------------------------------------

    def lan_roster_entries(self) -> list[dict[str, object]]:
        roster: list[dict[str, object]] = [{
            "id": 0, "name": self.net_name, "color": list(PLAYER_COLORS[0]),
        }]
        for client in self.lan_clients.values():
            roster.append({
                "id": client["id"],
                "name": client["name"],
                "color": list(client["color"]),
            })
        return roster

    def lan_broadcast(self, message: dict[str, object],
                      exclude: tuple[str, int] | None = None) -> None:
        if self.net is None or self.net_role != "host":
            return
        for addr in list(self.lan_clients):
            if addr != exclude:
                self.net.send(message, addr)

    def lan_send_lobby(self) -> None:
        self.lan_roster = self.lan_roster_entries()
        self.lan_broadcast({
            "t": "lobby",
            "players": self.lan_roster,
            "started": self.lan_session,
            "mode": self.game_mode,
            "difficulty": self.difficulty,
        })

    def lan_send_welcome(self, addr: tuple[str, int], client: dict[str, object]) -> None:
        if self.net is None:
            return
        self.net.send({
            "t": "welcome",
            "id": client["id"],
            "name": client["name"],
            "color": list(client["color"]),
            "players": self.lan_roster_entries(),
            "mode": self.game_mode,
            "difficulty": self.difficulty,
        }, addr)

    def drop_lan_client(self, addr: tuple[str, int], reason: str = "") -> None:
        client = self.lan_clients.pop(addr, None)
        if client is None:
            return
        player_id = int(client["id"])
        self.remotes.pop(player_id, None)
        name = str(client["name"])
        self.lan_broadcast({"t": "fx", "k": "left", "id": player_id})
        if self.lan_session:
            self.notify(self.tx("ntf_disconnected", name=name), (1.0, 0.55, 0.4), 3.0)
        elif self.lan_mode == "host":
            self.lan_set_message(self.tx("lan_player_left", name=name),
                                 (1.0, 0.75, 0.45))
        if not self.lan_session:
            self.lan_send_lobby()

    def host_accept_hello(self, addr: tuple[str, int]) -> None:
        if self.lan_session:
            if self.net is not None:
                self.net.send({"t": "denied",
                               "reason": "The match has already started"}, addr)
            return
        existing = self.lan_clients.get(addr)
        if existing is not None:
            self.lan_send_welcome(addr, existing)
            return
        if len(self.lan_clients) + 1 >= LAN_MAX_PLAYERS:
            if self.net is not None:
                self.net.send({"t": "denied", "reason": "The lobby is full"}, addr)
            return
        used = {int(c["id"]) for c in self.lan_clients.values()}
        player_id = next(i for i in range(1, LAN_MAX_PLAYERS) if i not in used)
        name = f"{self.tx('lan_player_default')} {player_id + 1}"
        color = PLAYER_COLORS[player_id % len(PLAYER_COLORS)]
        remote = RemotePlayer(player_id, name, color)
        self.remotes[player_id] = remote
        client: dict[str, object] = {
            "id": player_id,
            "name": name,
            "color": color,
            "last_seen": time.monotonic(),
            "acked": False,
            "remote": remote,
        }
        self.lan_clients[addr] = client
        self.lan_send_welcome(addr, client)
        self.lan_send_lobby()
        self.lan_set_message(
            self.tx("lan_player_joined", name=name,
                    n=len(self.lan_clients) + 1),
            (0.55, 1.0, 0.7))

    def host_start_match(self) -> None:
        """Host: reset the arena, place every human and tell the clients."""
        if self.net_role != "host" or self.lan_session:
            return
        if self.lan_previous_mode is None:
            self.lan_previous_mode = self.game_mode
        self.assign_teams()
        self.stats = {"headshots": 0, "kills": 0}
        self.health = PLAYER_MAX_HEALTH
        self.jump_offset = 0.0
        self.vertical_speed = 0.0
        self.on_ground = True
        self.reloading = False
        self.recoil_pitch = 0.0
        self.recoil_yaw = 0.0
        self.ammo = {i: spec.magazine for i, spec in enumerate(WEAPONS)}
        self.tracers.clear()
        self.notifications.clear()
        self.show_leaderboard = False
        self.help_timer = 12.0
        spawn = LAN_SPAWNS[0]
        self.pos[0], self.pos[2] = spawn[0], spawn[1]
        self.pos[1] = EYE_HEIGHT
        self.yaw, self.pitch = spawn[2], 0.0

        for index, enemy in enumerate(self.enemies):
            enemy.kills = 0
            enemy.headshots = 0
            enemy.proficiency = 0.0
            enemy.money = 0
            enemy.owned_weapons = {0}
            enemy.weapon_index = 0
            self.respawn_enemy(enemy)

        for addr, client in self.lan_clients.items():
            remote = self.remotes.get(int(client["id"]))
            if remote is None:
                continue
            remote.health = PLAYER_MAX_HEALTH
            remote.alive = True
            remote.paused = False
            remote.kills = 0
            remote.headshots = 0
            remote.muzzle_timer = 0.0
            remote.flash = 0.0
            remote.weapon_index = 0
            spawn = LAN_SPAWNS[int(client["id"]) % len(LAN_SPAWNS)]
            remote.x, remote.z = spawn[0], spawn[1]
            remote.yaw = spawn[2]
            client["last_seen"] = time.monotonic()
            client["acked"] = False

        self.lan_session = True
        self.ui_state = "play"
        self.lan_mode = "play"
        self.lan_roster = self.lan_roster_entries()
        spawns: dict[str, list[float]] = {"0": list(LAN_SPAWNS[0])}
        for client in self.lan_clients.values():
            player_id = int(client["id"])
            spawns[str(player_id)] = list(LAN_SPAWNS[player_id % len(LAN_SPAWNS)])
        self.lan_start_packet = {
            "t": "start",
            "mode": self.game_mode,
            "difficulty": self.difficulty,
            "players": self.lan_roster,
            "spawns": spawns,
            "enemies": [
                {"name": e.name, "color": list(e.color),
                 "x": round(e.x, 3), "z": round(e.z, 3)}
                for e in self.enemies
            ],
        }
        self.lan_start_retry_timer = time.monotonic() + LAN_START_RETRY
        self.lan_broadcast(self.lan_start_packet)
        self.set_pointer_lock(True)
        mode_label = self.mode_name(self.game_mode).upper()
        self.notify(self.tx("lan_started", mode=mode_label), (0.65, 1.0, 0.75), 3.0)
        self.notify(self.tx("lan_players_in", n=len(self.lan_clients) + 1),
                    (0.8, 0.9, 1.0), 3.0)

    def client_apply_start(self, message: dict[str, object]) -> None:
        if self.net_role != "client":
            return
        if self.lan_session:
            self.net_send_started()
            return
        if self.lan_previous_mode is None:
            self.lan_previous_mode = self.game_mode
        roster = message.get("players", [])
        self.lan_roster = [dict(entry) for entry in roster
                           if isinstance(entry, dict)]  # type: ignore[arg-type]
        spawns = message.get("spawns", {})
        if not isinstance(spawns, dict):
            spawns = {}

        # Build/refresh the remote human roster from the host's start packet.
        self.remotes.clear()
        for entry in self.lan_roster:
            player_id = int(entry.get("id", 0))
            if player_id == self.net_id:
                continue
            color = tuple(entry.get("color", PLAYER_COLORS[player_id % 4]))
            remote = RemotePlayer(player_id, str(entry.get("name", "PLAYER")),
                                  color)  # type: ignore[arg-type]
            spawn = spawns.get(str(player_id), LAN_SPAWNS[player_id % len(LAN_SPAWNS)])
            remote.x, remote.z = float(spawn[0]), float(spawn[1])
            remote.yaw = float(spawn[2])
            self.remotes[player_id] = remote

        enemy_info = message.get("enemies", [])
        for index, enemy in enumerate(self.enemies):
            info: dict[str, object] = {}
            if isinstance(enemy_info, list) and index < len(enemy_info):
                raw = enemy_info[index]
                if isinstance(raw, dict):
                    info = raw
            if info:
                enemy.name = str(info.get("name", enemy.name))
                color = info.get("color", enemy.color)
                enemy.color = tuple(color)  # type: ignore[arg-type]
                enemy.x = float(info.get("x", enemy.x))
                enemy.z = float(info.get("z", enemy.z))
            enemy.team = -1
            enemy.health = ENEMY_MAX_HEALTH
            enemy.alive = True
            enemy.kills = 0
            enemy.headshots = 0
            enemy.proficiency = 0.0
            enemy.money = 0
            enemy.owned_weapons = {0}
            enemy.weapon_index = 0
            enemy.muzzle_timer = 0.0
            enemy.flash = 0.0
            enemy.target = None
            enemy.target_enemy = None
            enemy.engaged = False

        spawn = spawns.get(str(self.net_id), LAN_SPAWNS[self.net_id % len(LAN_SPAWNS)])
        self.pos[0], self.pos[2] = float(spawn[0]), float(spawn[1])
        self.pos[1] = EYE_HEIGHT
        self.yaw, self.pitch = float(spawn[2]), 0.0
        self.jump_offset = 0.0
        self.vertical_speed = 0.0
        self.on_ground = True
        self.health = PLAYER_MAX_HEALTH
        self.stats = {"headshots": 0, "kills": 0}
        self.ammo = {i: spec.magazine for i, spec in enumerate(WEAPONS)}
        self.reloading = False
        self.recoil_pitch = 0.0
        self.recoil_yaw = 0.0
        self.tracers.clear()
        self.notifications.clear()
        self.show_leaderboard = False
        self.help_timer = 12.0
        mode = str(message.get("mode", MODE_FFA))
        if mode in MODE_LABELS:
            self.game_mode = mode
            self.lan_room_mode = mode
        difficulty = str(message.get("difficulty", self.difficulty))
        if difficulty in DIFFICULTY_SETTINGS:
            self.difficulty = difficulty
            self.lan_room_difficulty = difficulty
        self.assign_teams()
        self.lan_session = True
        self.ui_state = "play"
        self.lan_mode = "play"
        self.set_pointer_lock(True)
        mode_label = self.mode_name(self.game_mode).upper()
        self.notify(self.tx("lan_joined", mode=mode_label), (0.65, 1.0, 0.75), 3.0)
        self.notify(self.tx("lan_players_in", n=len(self.lan_roster)),
                    (0.8, 0.9, 1.0), 3.0)
        self.net_send_started()

    def net_send_started(self) -> None:
        if self.net is not None and self.net_role == "client":
            self.net.send({"t": "started"})

    # -- LAN co-op: per-frame networking -----------------------------------

    def lan_tick(self, dt: float) -> None:
        self.poll_lan_scan()
        net = self.net
        if net is None:
            return

        for message, addr in net.poll():
            if self.net_role == "host":
                self.host_handle_message(message, addr)
            elif self.net_role == "client":
                self.client_handle_message(message, addr)

        now = time.monotonic()
        if self.net_role == "host":
            for addr, client in list(self.lan_clients.items()):
                if now - float(client["last_seen"]) > LAN_PLAYER_TIMEOUT:
                    self.drop_lan_client(addr, "timed out")
            if (self.lan_start_packet is not None and
                    now >= self.lan_start_retry_timer):
                self.lan_start_retry_timer = now + LAN_START_RETRY
                for addr, client in list(self.lan_clients.items()):
                    if not client.get("acked"):
                        net.send(self.lan_start_packet, addr)
            for remote in self.remotes.values():
                remote.tick(dt)
            if self.lan_session:
                self.lan_snapshot_timer += dt
                if self.lan_snapshot_timer >= 1.0 / LAN_SNAPSHOT_RATE:
                    self.lan_snapshot_timer = 0.0
                    self.send_snapshot()
            else:
                self.lan_lobby_timer += dt
                if self.lan_lobby_timer >= 1.0:
                    self.lan_lobby_timer = 0.0
                    self.lan_broadcast({"t": "ping"})
        elif self.net_role == "client":
            if self.lan_mode == "connecting":
                if now - self.lan_connecting_since > 5.0:
                    self.abort_net()
                    self.lan_mode = "join"
                    self.lan_set_message(self.tx("lan_no_answer"),
                                         (1.0, 0.5, 0.45))
                else:
                    self.lan_hello_timer -= dt
                    if self.lan_hello_timer <= 0.0:
                        self.lan_hello_timer = 0.5
                        self.send_hello()
            elif now - self.lan_last_packet > LAN_PLAYER_TIMEOUT:
                self.abort_net()
                self.ui_state = "menu"
                self.lan_mode = "menu"
                self.set_pointer_lock(False)
                self.set_menu_message(self.tx("lan_connection_lost"),
                                      (1.0, 0.55, 0.45), 6.0)
            if self.lan_session:
                self.lan_state_timer += dt
                if self.lan_state_timer >= 1.0 / LAN_STATE_RATE:
                    self.lan_state_timer = 0.0
                    self.send_client_state()
            for remote in self.remotes.values():
                remote.tick(dt)

    def host_handle_message(self, message: dict[str, object],
                            addr: tuple[str, int]) -> None:
        kind = message.get("t")
        if kind == "discover":
            if self.net is not None:
                self.net.send({"t": "host_here", "name": "FPS ARENA",
                               "port": LAN_PORT, "mode": self.game_mode,
                               "difficulty": self.difficulty}, addr)
            return
        if kind == "hello":
            self.host_accept_hello(addr)
            return
        client = self.lan_clients.get(addr)
        if client is None:
            return
        client["last_seen"] = time.monotonic()
        if kind == "st":
            remote = self.remotes.get(int(client["id"]))
            if remote is not None:
                remote.apply_client_state(message)
                client["remote"] = remote
        elif kind == "shot":
            self.host_handle_shot(message, addr)
        elif kind == "started":
            client["acked"] = True
        elif kind == "bye":
            self.drop_lan_client(addr)

    def client_handle_message(self, message: dict[str, object],
                              addr: tuple[str, int]) -> None:
        kind = message.get("t")
        self.lan_last_packet = time.monotonic()
        if kind == "welcome":
            self.net_id = int(message.get("id", 0))
            self.net_name = str(message.get("name", "PLAYER"))
            color = message.get("color", list(PLAYER_COLORS[self.net_id % 4]))
            self.net_color = tuple(color)  # type: ignore[assignment]
            roster = message.get("players", [])
            self.lan_roster = [dict(entry) for entry in roster
                               if isinstance(entry, dict)]  # type: ignore[arg-type]
            mode = str(message.get("mode", self.lan_room_mode))
            if mode in MODE_LABELS:
                self.lan_room_mode = mode
            difficulty = str(message.get("difficulty", self.lan_room_difficulty))
            if difficulty in DIFFICULTY_SETTINGS:
                self.lan_room_difficulty = difficulty
            if self.lan_mode == "connecting":
                self.lan_mode = "lobby"
                self.lan_set_message(self.tx("lan_connected_wait"),
                                     (0.55, 1.0, 0.7))
        elif kind == "lobby":
            roster = message.get("players", [])
            self.lan_roster = [dict(entry) for entry in roster
                               if isinstance(entry, dict)]  # type: ignore[arg-type]
            mode = str(message.get("mode", self.lan_room_mode))
            if mode in MODE_LABELS:
                self.lan_room_mode = mode
            difficulty = str(message.get("difficulty", self.lan_room_difficulty))
            if difficulty in DIFFICULTY_SETTINGS:
                self.lan_room_difficulty = difficulty
        elif kind == "denied":
            reason = str(message.get("reason", ""))
            reason = {
                "The match has already started": self.tx("lan_match_started"),
                "The lobby is full": self.tx("lan_lobby_full"),
            }.get(reason, reason or self.tx("lan_refused"))
            self.abort_net()
            self.lan_mode = "join"
            self.lan_set_message(reason, (1.0, 0.5, 0.45))
        elif kind == "start":
            self.client_apply_start(message)
        elif kind == "sp":
            self.apply_player_snapshot(message.get("p", []))
        elif kind == "se":
            self.apply_enemy_snapshot(message.get("e", []))
        elif kind == "fx":
            self.handle_lan_fx(message)
        elif kind == "host_bye":
            self.abort_net()
            self.ui_state = "menu"
            self.lan_mode = "menu"
            self.set_pointer_lock(False)
            self.set_menu_message(self.tx("lan_host_ended"),
                                  (0.95, 0.7, 0.5), 6.0)

    def send_client_state(self) -> None:
        if self.net is None or self.net_role != "client":
            return
        alive = (self.ui_state in ("play", "paused") and self.health > 0.0)
        self.net.send({
            "t": "st",
            "x": round(self.pos[0], 3),
            "z": round(self.pos[2], 3),
            "j": round(self.jump_offset, 3),
            "yaw": round(self.yaw, 2),
            "pitch": round(self.pitch, 2),
            "w": self.equipped,
            "hp": round(self.health, 1),
            "alive": alive,
            "paused": self.ui_state == "paused",
        })

    def send_snapshot(self) -> None:
        if self.net is None or self.net_role != "host":
            return
        if not self.lan_clients:
            return
        host_alive = (self.ui_state in ("play", "paused") and
                      self.health > 0.0)
        players: list[list[object]] = [[
            0, round(self.pos[0], 2), round(self.pos[2], 2),
            round(self.jump_offset, 2), round(self.yaw, 1),
            round(self.pitch, 1), self.equipped, round(self.health, 1),
            1 if host_alive else 0, 1 if self.ui_state == "paused" else 0,
            round(self.muzzle_timer, 2), int(self.stats["kills"]),
            int(self.stats["headshots"]), self.net_name,
        ]]
        for client in self.lan_clients.values():
            remote = self.remotes.get(int(client["id"]))
            if remote is None:
                continue
            players.append([
                remote.id, round(remote.x, 2), round(remote.z, 2),
                round(remote.jump_offset, 2), round(remote.yaw, 1),
                round(remote.pitch, 1), remote.weapon_index,
                round(remote.health, 1), 1 if remote.alive else 0,
                1 if remote.paused else 0, round(remote.muzzle_timer, 2),
                remote.kills, remote.headshots, remote.name,
            ])
        enemies: list[list[object]] = []
        for index, enemy in enumerate(self.enemies):
            enemies.append([
                index, round(enemy.x, 2), round(enemy.z, 2),
                round(enemy.dirx, 3), round(enemy.dirz, 3),
                1 if enemy.alive else 0, round(enemy.health, 1),
                round(enemy.muzzle_timer, 2), enemy.weapon_index,
                round(enemy.walk_phase, 2), 1 if enemy.flash > 0.0 else 0,
                enemy.kills, enemy.headshots, enemy.money,
            ])
        packet_players: dict[str, object] = {"t": "sp", "p": players}
        packet_enemies: dict[str, object] = {"t": "se", "e": enemies}
        for addr in list(self.lan_clients):
            self.net.send(packet_players, addr)
            self.net.send(packet_enemies, addr)

    def apply_player_snapshot(self, rows: object) -> None:
        if not self.lan_session or not isinstance(rows, list):
            return
        seen: set[int] = set()
        for raw in rows:
            if not isinstance(raw, list) or len(raw) < 13:
                continue
            player_id = int(raw[0])
            seen.add(player_id)
            if player_id == self.net_id:
                self.stats["kills"] = int(raw[11])
                self.stats["headshots"] = int(raw[12])
                continue
            remote = self.remotes.get(player_id)
            if remote is None:
                color = PLAYER_COLORS[player_id % len(PLAYER_COLORS)]
                name = (str(raw[13]) if len(raw) > 13
                        else f"{self.tx('lan_player_default')} {player_id + 1}")
                remote = RemotePlayer(player_id, name, color)
                remote.team = TEAM_BLUE if self.game_mode == MODE_TEAM else -1
                self.remotes[player_id] = remote
            remote.apply_snapshot(raw)
        for player_id in list(self.remotes):
            if player_id not in seen:
                self.remotes.pop(player_id, None)

    def apply_enemy_snapshot(self, rows: object) -> None:
        if not self.lan_session or not isinstance(rows, list):
            return
        for raw in rows:
            if not isinstance(raw, list) or len(raw) < 10:
                continue
            index = int(raw[0])
            if not 0 <= index < len(self.enemies):
                continue
            enemy = self.enemies[index]
            enemy.x = float(raw[1])
            enemy.z = float(raw[2])
            enemy.dirx = float(raw[3])
            enemy.dirz = float(raw[4])
            enemy.alive = bool(raw[5])
            enemy.health = float(raw[6])
            enemy.muzzle_timer = float(raw[7])
            enemy.weapon_index = int(clamp(int(raw[8]), 0, len(WEAPONS) - 1))
            enemy.walk_phase = float(raw[9])
            if len(raw) > 10:
                enemy.flash = 0.12 if bool(raw[10]) else 0.0
            if len(raw) > 11:
                enemy.kills = int(raw[11])
            if len(raw) > 12:
                enemy.headshots = int(raw[12])
            if len(raw) > 13:
                enemy.money = int(raw[13])
            if not enemy.alive:
                enemy.engaged = False
                enemy.target_enemy = None

    def handle_lan_fx(self, message: dict[str, object]) -> None:
        kind = str(message.get("k", ""))
        if kind == "left":
            player_id = int(message.get("id", -1))
            remote = self.remotes.pop(player_id, None)
            if remote is not None:
                self.notify(self.tx("ntf_disconnected", name=remote.name), (1.0, 0.55, 0.4), 3.0)
            return
        if kind in ("shot", "tracer"):
            start = message.get("s")
            end = message.get("e")
            if (not isinstance(start, list) or not isinstance(end, list) or
                    len(start) < 3 or len(end) < 3):
                return
            shooter_id = int(message.get("id", -1))
            if shooter_id == self.net_id:
                return
            remote_shooter = self.remotes.get(shooter_id)
            if remote_shooter is not None:
                remote_shooter.muzzle_timer = 0.08
            self.tracers.append({
                "start": (float(start[0]), float(start[1]), float(start[2])),
                "end": (float(end[0]), float(end[1]), float(end[2])),
                "age": 0.0, "life": 0.09,
            })
            weapon_index = int(message.get("w", 0))
            if 0 <= weapon_index < len(WEAPONS):
                sound = GUNSHOT_SOUNDS.get(WEAPONS[weapon_index].model, "shot_rifle")
            else:
                sound = "shot_rifle"
            distance = math.hypot(float(start[0]) - self.pos[0],
                                  float(start[2]) - self.pos[2])
            self.audio.play(sound, clamp(1.0 - distance / 42.0, 0.06, 0.8))
            return
        if kind == "hurt" and int(message.get("to", -1)) == self.net_id:
            amount = float(message.get("amount", 0.0))
            killer = str(message.get("killer", ""))
            if bool(message.get("head", False)):
                self.player_headshot(killer)
            else:
                self.damage_player(amount, killer=killer)
            return
        if kind == "hit" and int(message.get("to", -1)) == self.net_id:
            head = bool(message.get("head", False))
            kill = bool(message.get("kill", False))
            self.hitmarker_timer = 0.16 if head else 0.10
            if head:
                self.audio.play("headshot", 1.0)
                self.notify(self.tx("ntf_headshot"), (1.0, 0.83, 0.25), 1.8)
            elif kill:
                self.audio.play("hit", 0.9)
                self.notify(self.tx("ntf_target_down"), (0.85, 0.9, 0.95), 1.4)
            else:
                self.audio.play("hit", 0.8)

    # -- input -------------------------------------------------------------

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.handle_keydown(event)
            elif event.type == pygame.MOUSEMOTION:
                if self.ui_state == "settings":
                    if self.settings_dragging:
                        self.handle_settings_click(event.pos, motion=True)
                elif self.ui_state == "play" and self.pointer_locked:
                    dx = clamp(event.rel[0], -MAX_MOUSE_DELTA, MAX_MOUSE_DELTA)
                    dy = clamp(event.rel[1], -MAX_MOUSE_DELTA, MAX_MOUSE_DELTA)
                    self.yaw -= dx * MOUSE_SENSITIVITY
                    self.pitch = clamp(self.pitch - dy * MOUSE_SENSITIVITY,
                                       -MAX_PITCH, MAX_PITCH)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.ui_state == "shop":
                    self.handle_shop_click(event.pos)
                elif self.ui_state == "menu":
                    self.handle_menu_click(event.pos)
                elif self.ui_state == "lan":
                    self.handle_lan_click(event.pos)
                elif self.ui_state == "settings":
                    self.handle_settings_click(event.pos, event.button)
                elif self.ui_state == "play":
                    # If the pointer grab was lost (alt-tab, focus change),
                    # re-acquire it on the first click inside the arena.
                    if not self.pointer_locked:
                        self.set_pointer_lock(True)
                    self.try_fire()
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.ui_state == "settings":
                    self.settings_dragging = False
            elif event.type == pygame.WINDOWFOCUSGAINED:
                if self.ui_state == "play" and not self.pointer_locked:
                    self.set_pointer_lock(True)
            elif event.type == pygame.WINDOWFOCUSLOST:
                if self.pointer_locked:
                    self.set_pointer_lock(False)

    def handle_keydown(self, event: pygame.event.Event) -> None:
        key = event.key

        if self.ui_state == "lan":
            self.handle_lan_key(event)
            return

        if self.ui_state == "settings":
            if self.name_editing:
                self.handle_name_key(event)
            elif key == pygame.K_ESCAPE:
                self.close_settings()
            elif key == pygame.K_l:
                self.toggle_language()
            elif key == pygame.K_m:
                self.toggle_mute()
            return

        if self.ui_state == "menu":
            if self.confirm_action is not None:
                if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    self.confirm_pending()
                elif key == pygame.K_ESCAPE:
                    self.cancel_confirm()
                return
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if self.has_save:
                    self.start_game()   # continue the saved profile
                else:
                    self.new_game()     # nothing to lose, skip confirmation
            elif key == pygame.K_b:
                self.open_shop("menu")
            elif key == pygame.K_l:
                self.open_lan_menu()
            return

        if key == pygame.K_ESCAPE:
            if self.ui_state == "shop":
                self.close_shop()
            elif self.ui_state == "paused":
                self.resume()
            elif self.ui_state == "play":
                self.pause()
            return

        if key == pygame.K_b:
            if self.lan_session:
                self.notify(self.tx("ntf_lan_disabled"),
                            (1.0, 0.8, 0.4), 2.0)
                return
            if self.ui_state == "shop":
                self.close_shop()
            elif self.ui_state == "paused":
                self.resume()
                self.open_shop("play")
            elif self.ui_state == "play":
                self.open_shop("play")
            return

        if self.ui_state == "paused":
            if key == pygame.K_q:
                self.running = False
            elif key == pygame.K_m:
                self.go_to_menu()
            elif key == pygame.K_s:
                self.open_settings()
            return

        if self.ui_state == "shop":
            return

        if self.ui_state == "dead":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.death_timer = 0.0
            return

        # --- gameplay keys ---
        if key == pygame.K_r:
            self.start_reload()
        elif key == pygame.K_F5:
            self.save_game()
        elif key == pygame.K_TAB:
            self.show_leaderboard = not self.show_leaderboard
        elif pygame.K_1 <= key <= pygame.K_9:
            self.switch_weapon(key - pygame.K_1)
        elif key == pygame.K_0:
            self.switch_weapon(9)

    def handle_menu_click(self, pos: tuple[int, int]) -> None:
        if self.confirm_action is not None:
            self.handle_confirm_click(pos)
            return

        for rect, mode in self.menu_mode_buttons:
            if rect.collidepoint(pos):
                self.select_game_mode(mode)
                return
        for rect, difficulty in self.menu_difficulty_buttons:
            if rect.collidepoint(pos):
                self.select_difficulty(difficulty)
                return

        for rect, action in self.menu_buttons:
            if rect.collidepoint(pos):
                if action == "continue":
                    if self.has_save:
                        self.start_game()
                    else:
                        self.set_menu_message(self.tx("no_saved_game"),
                                              (0.85, 0.88, 0.95))
                elif action == "new":
                    self.request_new_game()
                elif action == "name":
                    self.open_settings()
                    self.name_buffer = self.player_name
                    self.name_editing = True
                elif action == "shop":
                    self.open_shop("menu")
                elif action == "lan":
                    self.open_lan_menu()
                elif action == "settings":
                    self.open_settings()
                elif action == "clear":
                    self.request_clear_save()
                elif action == "quit":
                    self.running = False
                return

    def handle_lan_key(self, event: pygame.event.Event) -> None:
        key = event.key
        if self.lan_mode == "menu":
            if key == pygame.K_h:
                self.host_lan()
            elif key == pygame.K_j:
                self.lan_mode = "join"
                self.lan_ip_fresh = True
                self.lan_set_message(self.tx("lan_enter_ip"),
                                     (0.75, 0.88, 1.0))
            elif key == pygame.K_ESCAPE:
                self.leave_lan_to_menu()
            return
        if self.lan_mode == "host":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.host_start_match()
            elif key == pygame.K_m:
                self.toggle_lan_mode()
            elif key == pygame.K_ESCAPE:
                self.abort_net()
                self.lan_mode = "menu"
                self.lan_set_message(self.tx("lan_host_stopped"),
                                     (1.0, 0.75, 0.45))
            return
        if self.lan_mode == "join":
            if key == pygame.K_ESCAPE:
                self.lan_mode = "menu"
                self.lan_set_message("")
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.join_lan(self.lan_ip_text)
            elif key == pygame.K_TAB:
                self.scan_lan()
            elif key == pygame.K_BACKSPACE:
                self.lan_ip_fresh = False
                self.lan_ip_text = self.lan_ip_text[:-1]
            else:
                char = event.unicode
                if (char and char.isprintable() and char != " " and
                        all(c.isalnum() or c in ".-:" for c in char) and
                        len(self.lan_ip_text) < 40):
                    if self.lan_ip_fresh:
                        self.lan_ip_text = ""
                        self.lan_ip_fresh = False
                    self.lan_ip_text += char
            return
        if self.lan_mode == "connecting":
            if key == pygame.K_ESCAPE:
                self.abort_net()
                self.lan_mode = "join"
                self.lan_set_message(self.tx("lan_cancelled"),
                                     (1.0, 0.75, 0.45))
            return
        if self.lan_mode == "lobby":
            if key == pygame.K_ESCAPE:
                self.abort_net()
                self.lan_mode = "menu"
                self.lan_set_message(self.tx("lan_left_lobby"),
                                     (1.0, 0.75, 0.45))
            return

    def handle_lan_click(self, pos: tuple[int, int]) -> None:
        for rect, action in self.lan_buttons:
            if not rect.collidepoint(pos):
                continue
            if action == "back":
                if self.lan_mode == "menu":
                    self.leave_lan_to_menu()
                elif self.lan_mode == "host":
                    self.abort_net()
                    self.lan_mode = "menu"
                    self.lan_set_message(self.tx("lan_host_stopped"),
                                     (1.0, 0.75, 0.45))
                else:
                    self.lan_mode = "menu"
                    self.lan_set_message("")
            elif action == "host":
                self.host_lan()
            elif action == "join":
                self.lan_mode = "join"
                self.lan_ip_fresh = True
                self.lan_set_message(self.tx("lan_enter_ip"),
                                     (0.75, 0.88, 1.0))
            elif action == "connect":
                ip = self.lan_ip_text.strip()
                if not ip and self.lan_scan_results:
                    ip = self.lan_scan_results[0][0]
                self.join_lan(ip if ip else "")
            elif action == "find":
                self.scan_lan()
            elif action == "start":
                self.host_start_match()
            elif action == "mode":
                self.toggle_lan_mode()
            elif action == "cancel":
                self.abort_net()
                self.lan_mode = "join"
                self.lan_set_message(self.tx("lan_cancelled"),
                                     (1.0, 0.75, 0.45))
            elif action == "leave":
                self.abort_net()
                self.lan_mode = "menu"
                self.lan_set_message(self.tx("lan_left_lobby"),
                                     (1.0, 0.75, 0.45))
            return

    def request_new_game(self) -> None:
        """Ask before overwriting an existing profile."""
        if self.has_save:
            self.confirm_action = "new_game"
            self.confirm_buttons = []
        else:
            self.new_game()

    def request_clear_save(self) -> None:
        """Ask before deleting the profile on disk."""
        if self.has_save:
            self.confirm_action = "clear_save"
            self.confirm_buttons = []
        else:
            self.set_menu_message(self.tx("no_save_clear"), (0.8, 0.84, 0.9))

    def cancel_confirm(self) -> None:
        self.confirm_action = None
        self.confirm_buttons = []

    def confirm_pending(self) -> None:
        action = self.confirm_action
        self.confirm_action = None
        self.confirm_buttons = []
        if action == "new_game":
            self.new_game()
        elif action == "clear_save":
            self.clear_save()

    def handle_confirm_click(self, pos: tuple[int, int]) -> None:
        for rect, action in self.confirm_buttons:
            if rect.collidepoint(pos):
                if action == "confirm":
                    self.confirm_pending()
                else:
                    self.cancel_confirm()
                return

    def handle_shop_click(self, pos: tuple[int, int]) -> None:
        for rect, index in self.shop_rows:
            if rect.collidepoint(pos):
                self.shop_action(index)
                return

    def shop_action(self, index: int) -> None:
        """Buy (if needed) and equip the weapon in *index*."""
        spec = WEAPONS[index]
        if index in self.unlocked:
            self.equipped = index
            self.reloading = False
            self.notify(self.tx("ntf_equipped", weapon=spec.name), (0.65, 0.9, 1.0))
            return

        if self.money < spec.price:
            self.notify(self.tx("ntf_not_enough", weapon=spec.name), (1.0, 0.45, 0.4))
            return

        self.money -= spec.price
        self.unlocked.add(index)
        self.equipped = index
        self.reloading = False
        self.ammo[index] = spec.magazine
        self.notify(self.tx("ntf_purchased", weapon=spec.name, price=f"{spec.price:,}"), (0.55, 1.0, 0.65), 2.6)
        self.save_game(quiet=True)

    # -- weapons -----------------------------------------------------------

    def switch_weapon(self, index: int) -> None:
        if not (0 <= index < len(WEAPONS)):
            return
        if index not in self.unlocked:
            self.notify(self.tx("ntf_weapon_locked"), (1.0, 0.8, 0.4), 1.8)
            return
        if index == self.equipped:
            return
        self.equipped = index
        self.reloading = False
        self.next_fire_time = self.game_time + 0.15
        self.gun_kick = 0.6
        self.notify(f"{WEAPONS[index].name}", (0.85, 0.9, 1.0), 1.2)

    def start_reload(self) -> None:
        spec = self.current_weapon()
        if self.vip_minigun and self.equipped == LEO_MINIGUN_INDEX:
            return
        if self.reloading:
            return
        if self.ammo[self.equipped] >= spec.magazine:
            return
        self.reloading = True
        self.reload_total = spec.reload_time
        self.reload_end = self.game_time + spec.reload_time
        self.audio.play("reload", 0.8)

    def aim_vectors(self) -> tuple[tuple[float, float, float],
                                   tuple[float, float, float],
                                   tuple[float, float, float]]:
        """Return (forward, right, up) unit vectors matching the camera."""
        pitch = math.radians(clamp(self.pitch + self.recoil_pitch, -MAX_PITCH, MAX_PITCH))
        yaw = math.radians(self.yaw + self.recoil_yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cy, sy = math.cos(yaw), math.sin(yaw)
        forward = (-cp * sy, sp, -cp * cy)
        right = (cy, 0.0, -sy)
        up = (sp * sy, cp, sp * cy)
        return forward, right, up

    def shot_direction(self, spread_deg: float) -> tuple[float, float, float]:
        forward, right, up = self.aim_vectors()
        if spread_deg <= 0.0:
            return forward
        tan_a = math.tan(math.radians(self.rng.uniform(-spread_deg, spread_deg)))
        tan_b = math.tan(math.radians(self.rng.uniform(-spread_deg, spread_deg)))
        jittered = (
            forward[0] + right[0] * tan_a + up[0] * tan_b,
            forward[1] + right[1] * tan_a + up[1] * tan_b,
            forward[2] + right[2] * tan_a + up[2] * tan_b,
        )
        return normalize(jittered)

    def camera_position(self) -> tuple[float, float, float]:
        return (self.pos[0], self.pos[1], self.pos[2])

    def try_fire(self) -> None:
        if self.ui_state != "play":
            return
        spec = self.current_weapon()
        if self.reloading:
            return
        if self.game_time < self.next_fire_time:
            return

        bottomless = self.vip_minigun and self.equipped == LEO_MINIGUN_INDEX
        if not bottomless:
            if self.ammo[self.equipped] <= 0:
                self.start_reload()
                return
            self.ammo[self.equipped] -= 1
        self.next_fire_time = self.game_time + 1.0 / spec.fire_rate
        self._shot_hit_played = False

        shot_sound = GUNSHOT_SOUNDS.get(spec.model, "shot_rifle")
        self.audio.play(shot_sound, GUNSHOT_VOLUMES.get(shot_sound, 0.8))

        # Feedback + recoil.
        self.muzzle_timer = 0.055
        self.gun_kick = min(1.0, self.gun_kick + 0.45 + spec.recoil * 0.05)
        self.recoil_pitch += spec.recoil * self.rng.uniform(0.85, 1.2)
        self.recoil_yaw += self.rng.uniform(-1.0, 1.0) * spec.recoil * 0.35
        self.recoil_pitch = clamp(self.recoil_pitch, -2.5, 14.0)

        origin = self.camera_position()
        directions = [self.shot_direction(spec.spread)
                      for _ in range(spec.pellets)]

        if self.lan_session and self.net_role == "client":
            # Clients do not resolve damage locally: the host owns the NPCs.
            if self.net is not None:
                self.net.send({
                    "t": "shot",
                    "o": [round(origin[0], 3), round(origin[1], 3),
                          round(origin[2], 3)],
                    "d": [[round(v[0], 4), round(v[1], 4), round(v[2], 4)]
                          for v in directions],
                    "w": self.equipped,
                })
        else:
            for direction in directions:
                self.resolve_shot(origin, direction, spec)
            if self.lan_session and self.net_role == "host":
                self.host_broadcast_shot(0, origin, directions, self.equipped)

        if self.ammo[self.equipped] <= 0:
            self.start_reload()

    def raycast_enemy(self, origin: Sequence[float],
                      direction: Sequence[float],
                      max_range: float) -> tuple[Enemy | None, bool, float]:
        """Nearest enemy hit along a ray plus the wall-limited distance."""
        nearest = self.world.raycast_walls(origin, direction, max_range)
        target: Enemy | None = None
        target_head = False
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if self.game_mode == MODE_TEAM and enemy.team == TEAM_BLUE:
                continue
            head_t = ray_sphere(origin, direction, enemy.head_center(), HEAD_RADIUS)
            body_t = ray_aabb(origin, direction, enemy.body_min(), enemy.body_max())
            if head_t is not None and (body_t is None or head_t <= body_t + 0.05):
                hit_t, is_head = head_t, True
            elif body_t is not None:
                hit_t, is_head = body_t, False
            else:
                continue
            if hit_t < nearest:
                nearest = hit_t
                target = enemy
                target_head = is_head
        return target, target_head, nearest

    def resolve_shot(self, origin: Sequence[float], direction: Sequence[float],
                     spec: Weapon) -> None:
        """Ray-cast one projectile against walls and enemies."""
        target, target_head, _distance = self.raycast_enemy(
            origin, direction, spec.max_range
        )
        if target is None:
            return

        if target_head:
            # Headshots are always lethal and always pay out.
            self.audio.play("headshot", 1.0)
            self._shot_hit_played = True
            target.alert_timer = 4.0
            target.alive = False
            target.health = 0.0
            target.respawn_timer = RESPAWN_DELAY
            self.stats["headshots"] += 1
            self.stats["kills"] += 1
            self.hitmarker_timer = 0.16
            if self.lan_session:
                self.notify(self.tx("ntf_you_headshot_lan", name=self.player_name,
                                    target=target.name), (1.0, 0.83, 0.25), 2.0)
            else:
                self.money += HEADSHOT_REWARD
                self.award_xp(30)
                self.notify(self.tx("ntf_you_headshot", name=self.player_name,
                                    target=target.name, reward=HEADSHOT_REWARD),
                            (1.0, 0.83, 0.25), 2.0)
            return

        self.hitmarker_timer = 0.10
        target.alert_timer = 4.0
        if not self._shot_hit_played:
            self.audio.play("hit", 0.9)
            self._shot_hit_played = True
        if target.take_damage(spec.damage):
            target.respawn_timer = RESPAWN_DELAY
            self.stats["kills"] += 1
            if not self.lan_session:
                self.award_xp(15)
            self.notify(self.tx("ntf_you_killed", name=self.player_name,
                                target=target.name), (0.85, 0.9, 0.95), 1.4)

    def host_broadcast_shot(self, player_id: int, origin: Sequence[float],
                            directions: Sequence[Sequence[float]],
                            weapon_index: int) -> None:
        if self.net is None or not self.lan_clients or not directions:
            return
        spec = WEAPONS[weapon_index]
        _target, _head, distance = self.raycast_enemy(
            origin, directions[0], spec.max_range
        )
        end = (origin[0] + directions[0][0] * distance,
               origin[1] + directions[0][1] * distance,
               origin[2] + directions[0][2] * distance)
        self.lan_broadcast({
            "t": "fx", "k": "shot", "id": player_id,
            "s": [round(v, 3) for v in origin],
            "e": [round(v, 3) for v in end],
            "w": weapon_index,
        })

    def host_handle_shot(self, message: dict[str, object],
                         addr: tuple[str, int]) -> None:
        client = self.lan_clients.get(addr)
        if client is None or self.net is None:
            return
        remote = self.remotes.get(int(client["id"]))
        if remote is None:
            return
        origin = message.get("o")
        directions = message.get("d")
        if (not isinstance(origin, list) or len(origin) < 3 or
                not isinstance(directions, list) or not directions):
            return
        weapon_index = int(clamp(int(message.get("w", 0)), 0, len(WEAPONS) - 1))
        spec = WEAPONS[weapon_index]
        remote.weapon_index = weapon_index
        remote.muzzle_timer = 0.08
        parsed_origin = (float(origin[0]), float(origin[1]), float(origin[2]))
        first_end: tuple[float, float, float] | None = None
        for raw in directions[:16]:
            if not isinstance(raw, list) or len(raw) < 3:
                continue
            direction = (float(raw[0]), float(raw[1]), float(raw[2]))
            endpoint = self.remote_resolve_ray(remote, parsed_origin,
                                               direction, spec)
            if first_end is None:
                first_end = endpoint
        if first_end is not None:
            self.tracers.append({"start": parsed_origin, "end": first_end,
                                 "age": 0.0, "life": 0.09})
            sound = GUNSHOT_SOUNDS.get(spec.model, "shot_rifle")
            self.audio.play(sound, 0.55)
            self.lan_broadcast({
                "t": "fx", "k": "shot", "id": remote.id,
                "s": [round(v, 3) for v in parsed_origin],
                "e": [round(v, 3) for v in first_end],
                "w": weapon_index,
            }, exclude=addr)

    def remote_resolve_ray(self, remote: RemotePlayer,
                           origin: Sequence[float],
                           direction: Sequence[float],
                           spec: Weapon) -> tuple[float, float, float]:
        """Host-side hit registration for a remote player's bullet."""
        target, target_head, distance = self.raycast_enemy(
            origin, direction, spec.max_range
        )
        end = (origin[0] + direction[0] * distance,
               origin[1] + direction[1] * distance,
               origin[2] + direction[2] * distance)
        if target is None:
            return end
        target.alert_timer = 4.0
        if target_head:
            target.alive = False
            target.health = 0.0
            target.respawn_timer = RESPAWN_DELAY
            remote.kills += 1
            remote.headshots += 1
            self.lan_send_hit(remote.id, head=True, kill=True)
            return end
        if target.take_damage(spec.damage):
            target.respawn_timer = RESPAWN_DELAY
            remote.kills += 1
            self.lan_send_hit(remote.id, head=False, kill=True)
        else:
            self.lan_send_hit(remote.id, head=False, kill=False)
        return end

    def lan_send_hit(self, player_id: int, head: bool, kill: bool) -> None:
        if self.net is None:
            return
        for addr, client in self.lan_clients.items():
            if int(client["id"]) == player_id:
                self.net.send({"t": "fx", "k": "hit", "to": player_id,
                               "head": head, "kill": kill}, addr)
                return

    # -- simulation --------------------------------------------------------

    def update(self, dt: float) -> None:
        self.lan_tick(dt)
        self.help_timer = max(0.0, self.help_timer - dt)
        self.menu_message_timer = max(0.0, self.menu_message_timer - dt)
        self.autosave_tick(dt)

        if self.ui_state == "menu":
            self.menu_time += dt
            # Let the brawl continue behind the title screen.
            self.update_enemies(dt, allow_combat=True)
            self.decay_effects(dt)
            return

        if self.ui_state == "lan":
            self.menu_time += dt
            self.decay_effects(dt)
            return

        if self.ui_state == "dead":
            self.death_timer -= dt
            if not (self.lan_session and self.net_role == "client"):
                self.update_enemies(dt, allow_combat=True)
            self.decay_effects(dt)
            if self.death_timer <= 0.0:
                self.respawn_player()
            return

        if self.ui_state != "play":
            if self.lan_session:
                # Online matches keep simulating while a pause overlay is up.
                if self.net_role == "host":
                    self.update_enemies(dt, allow_combat=True)
                self.decay_effects(dt)
                return
            self.decay_effects(dt)
            return

        self.game_time += dt
        self.update_player(dt)
        if not (self.lan_session and self.net_role == "client"):
            self.update_enemies(dt, allow_combat=True)
        self.decay_effects(dt)

        if self.reloading and self.game_time >= self.reload_end:
            self.reloading = False
            self.ammo[self.equipped] = self.current_weapon().magazine
            self.notify(self.tx("ntf_reloaded"), (0.7, 0.85, 1.0), 1.0)

    def update_player(self, dt: float) -> None:
        keys = pygame.key.get_pressed()

        # --- jump / gravity -------------------------------------------------
        if keys[pygame.K_SPACE] and self.on_ground:
            self.vertical_speed = JUMP_SPEED
            self.on_ground = False
            self.audio.play("jump", 0.7)

        if not self.on_ground:
            self.vertical_speed -= GRAVITY * dt
            self.jump_offset += self.vertical_speed * dt
            if self.jump_offset <= 0.0:
                self.jump_offset = 0.0
                self.vertical_speed = 0.0
                self.on_ground = True
        self.pos[1] = EYE_HEIGHT + self.jump_offset

        # --- health regeneration -------------------------------------------
        if (self.health < PLAYER_MAX_HEALTH and
                self.game_time - self.last_damage_time > REGEN_DELAY):
            self.health = min(PLAYER_MAX_HEALTH, self.health + REGEN_RATE * dt)

        # Keyboard look fallback (also handy on laptops without a mouse).
        look_speed = 115.0 * dt
        self.yaw += (int(keys[pygame.K_LEFT]) - int(keys[pygame.K_RIGHT])) * look_speed
        self.pitch = clamp(
            self.pitch + (int(keys[pygame.K_UP]) - int(keys[pygame.K_DOWN])) * look_speed,
            -MAX_PITCH, MAX_PITCH,
        )

        forward_input = int(keys[pygame.K_w]) - int(keys[pygame.K_s])
        strafe_input = int(keys[pygame.K_d]) - int(keys[pygame.K_a])
        sprinting = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        speed = WALK_SPEED * (SPRINT_MULTIPLIER if sprinting else 1.0)

        if forward_input or strafe_input:
            yaw = math.radians(self.yaw)
            fx, fz = -math.sin(yaw), -math.cos(yaw)
            rx, rz = math.cos(yaw), -math.sin(yaw)

            dx = fx * forward_input + rx * strafe_input
            dz = fz * forward_input + rz * strafe_input
            length = math.hypot(dx, dz)
            if length > 1e-6:
                dx /= length
                dz /= length

            step = speed * dt
            self.move_with_collision(dx * step, dz * step)

            self.walk_time += dt * (speed / WALK_SPEED)
            self.move_amount = min(1.0, self.move_amount + dt * 6.0)
        else:
            self.move_amount = max(0.0, self.move_amount - dt * 6.0)
            self.walk_time += dt * 0.5

        # Trigger polling: every weapon fires on press, automatics keep firing
        # while held. Polling instead of relying only on MOUSEBUTTONDOWN keeps
        # shooting reliable when a click is swallowed while the window is
        # regaining focus or the pointer lock is being re-established.
        mouse_down = bool(pygame.mouse.get_pressed()[0])
        if mouse_down and (not self.trigger_held or self.current_weapon().automatic):
            self.try_fire()
        self.trigger_held = mouse_down

        # Reload automatically when the magazine runs dry.
        if (self.ammo[self.equipped] <= 0 and not self.reloading and
                not (self.vip_minigun and self.equipped == LEO_MINIGUN_INDEX)):
            self.start_reload()

    def move_with_collision(self, dx: float, dz: float) -> None:
        """Slide along walls by resolving each axis independently."""
        x, z = self.pos[0], self.pos[2]

        if not self.world.collides(x + dx, z, PLAYER_RADIUS):
            x += dx
        if not self.world.collides(x, z + dz, PLAYER_RADIUS):
            z += dz

        limit = ARENA_HALF - PLAYER_RADIUS
        self.pos[0] = clamp(x, -limit, limit)
        self.pos[2] = clamp(z, -limit, limit)

    def human_targets(self) -> list[tuple[int, float, float, float]]:
        """Host-side list of (player_id, x, y, z) humans NPCs may attack.

        The host is -1; remote players use their LAN id. Paused, dead and
        menu/death-screen players are left out, matching single-player.
        """
        targets: list[tuple[int, float, float, float]] = []
        if self.ui_state == "play" and self.health > 0.0:
            targets.append((-1, self.pos[0], self.pos[1], self.pos[2]))
        if self.lan_session:
            for remote in self.remotes.values():
                if remote.alive and not remote.paused:
                    targets.append((remote.id, remote.x,
                                    EYE_HEIGHT + remote.jump_offset, remote.z))
        return targets

    def update_enemies(self, dt: float, allow_combat: bool = True) -> None:
        """Let every NPC pick the nearest visible hostile combatant.

        Free For All: every NPC attacks every human and each other. Team
        Battle: BLUE NPCs are the player's allies and only shoot RED NPCs,
        while RED NPCs shoot the player or any BLUE NPC.
        """
        settings = DIFFICULTY_SETTINGS[self.difficulty]
        sight_range = ENEMY_SIGHT_RANGE * settings["sight"]
        humans = self.human_targets() if allow_combat else []

        for enemy in self.enemies:
            if not enemy.alive:
                enemy.respawn_timer -= dt
                if enemy.respawn_timer <= 0.0:
                    self.respawn_enemy(enemy)
                continue

            target_point: tuple[float, float, float] | None = None
            target_enemy: Enemy | None = None
            target_human_id: int | None = None
            target_distance = 0.0

            if allow_combat:
                origin = (enemy.x, 1.5, enemy.z)
                best_score = float("inf")

                # Pick the nearest visible human. The host is -1, clients use
                # their LAN id. In Team Battle every human is BLUE, so BLUE
                # NPCs treat all of them as allies.
                for player_id, hx, hy, hz in humans:
                    if (self.game_mode == MODE_TEAM and
                            enemy.team == TEAM_BLUE):
                        continue
                    distance = math.hypot(hx - enemy.x, hz - enemy.z)
                    if distance >= sight_range:
                        continue
                    if not self.has_line_of_sight(origin, (hx, hy, hz)):
                        continue
                    score = distance * 0.8
                    if score < best_score:
                        best_score = score
                        target_point = (hx, 1.2, hz)
                        target_distance = distance
                        target_human_id = player_id

                # An enemy that was just shot stays focused on the human it
                # can see; otherwise rival NPCs may steal its attention.
                if not (target_human_id is not None and enemy.alert_timer > 0.0):
                    for other in self.enemies:
                        if other is enemy or not other.alive:
                            continue
                        if (self.game_mode == MODE_TEAM and
                                other.team == enemy.team):
                            continue
                        distance = math.hypot(other.x - enemy.x,
                                              other.z - enemy.z)
                        if distance >= sight_range or distance >= best_score:
                            continue
                        if not self.has_line_of_sight(
                                origin, (other.x, 1.15, other.z)):
                            continue
                        best_score = distance
                        target_point = (other.x, 1.15, other.z)
                        target_enemy = other
                        target_human_id = None
                        target_distance = distance

            enemy.engaged = target_point is not None
            enemy.target_enemy = target_enemy
            enemy.update(dt, self.world, self.rng, target_point)

            if target_point is not None:
                enemy.fire_cooldown -= dt
                if enemy.fire_cooldown <= 0.0:
                    base_cooldown = self.rng.uniform(ENEMY_FIRE_MIN, ENEMY_FIRE_MAX)
                    # Difficulty tunes reaction time; better guns cycle a bit
                    # faster too, capped at ~30% quicker.
                    enemy.fire_cooldown = (base_cooldown * settings["fire_delay"] *
                                           (1.0 - 0.035 * enemy.weapon_index))
                    self.enemy_shoot(enemy, target_distance, target_enemy,
                                     target_human_id)

    def has_line_of_sight(self, origin: Sequence[float],
                          target: Sequence[float]) -> bool:
        """True if the straight line between two points clears the walls."""
        dx = target[0] - origin[0]
        dy = target[1] - origin[1]
        dz = target[2] - origin[2]
        distance = math.sqrt(dx * dx + dy * dy + dz * dz)
        if distance < 1e-6:
            return True
        direction = (dx / distance, dy / distance, dz / distance)
        wall = self.world.raycast_walls(origin, direction, distance)
        return wall >= distance - 0.2

    def enemy_sees_player(self, enemy: Enemy) -> bool:
        return self.has_line_of_sight((enemy.x, 1.5, enemy.z),
                                      (self.pos[0], self.pos[1], self.pos[2]))

    def enemy_shoot(self, enemy: Enemy, distance: float,
                    target_enemy: Enemy | None = None,
                    target_human_id: int | None = None) -> None:
        """Fire a tracer at the chosen target with distance-based accuracy.

        Aiming is two-stage: first the shot must hit at all, then a
        proficiency-driven roll decides whether it was aimed at the head. Any
        headshot (on a human or on a rival NPC) is an instant kill, and
        landing shots teaches the shooter to go for the head more often.
        Damage, accuracy and marksmanship growth are scaled by difficulty.
        """
        settings = DIFFICULTY_SETTINGS[self.difficulty]
        enemy.muzzle_timer = 0.08
        start = (enemy.x + enemy.dirx * 0.55, 1.22, enemy.z + enemy.dirz * 0.55)

        # The NPC's bought weapon sets its punch (kept well below player values).
        npc_spec = WEAPONS[enemy.weapon_index]
        base_damage = clamp(npc_spec.damage * NPC_DAMAGE_SCALE, 5.0, 45.0)
        npc_damage = clamp(base_damage * settings["damage"], 4.0, 60.0)

        head_chance = clamp(0.03 + enemy.proficiency * 0.30, 0.03, 0.33)
        aim_head = self.rng.random() < head_chance

        remote_target: RemotePlayer | None = None
        if target_human_id is not None and target_human_id >= 0:
            remote_target = self.remotes.get(target_human_id)
            if remote_target is None or not remote_target.alive:
                return
            human_x = remote_target.x
            human_y = EYE_HEIGHT + remote_target.jump_offset
            human_z = remote_target.z
        else:
            human_x, human_y, human_z = self.pos[0], self.pos[1], self.pos[2]

        if target_enemy is not None:
            aim = (target_enemy.x,
                   HEAD_HEIGHT if aim_head else 1.15,
                   target_enemy.z)
        else:
            aim = (human_x,
                   human_y + (HEAD_HEIGHT - EYE_HEIGHT) if aim_head
                   else human_y - 0.20,
                   human_z)
        direction = normalize((aim[0] - start[0], aim[1] - start[1],
                               aim[2] - start[2]))

        accuracy = clamp(0.78 - distance * 0.02 + settings["accuracy"],
                         0.12, 0.86)
        if self.rng.random() < accuracy:
            end = aim
            gain = (0.03 if aim_head else 0.012) * settings["head_gain"]
            enemy.proficiency = min(1.0, enemy.proficiency + gain)

            if target_enemy is not None:
                if aim_head:
                    # NPC headshot on a rival: instant kill, no player bounty.
                    target_enemy.health = 0.0
                    target_enemy.alive = False
                    target_enemy.respawn_timer = RESPAWN_DELAY
                    target_enemy.alert_timer = 0.0
                    enemy.kills += 1
                    enemy.headshots += 1
                    enemy.money += NPC_KILL_REWARD + NPC_HEADSHOT_BONUS
                    self.npc_shop(enemy)
                    self.audio.play("headshot", 0.5)
                    self.notify(self.tx("ntf_npc_headshot", shooter=enemy.name, target=target_enemy.name),
                                (1.0, 0.75, 0.35), 1.6)
                elif target_enemy.take_damage(npc_damage):
                    target_enemy.respawn_timer = RESPAWN_DELAY
                    target_enemy.alert_timer = 0.0
                    enemy.kills += 1   # leaderboard credit for the NPC
                    enemy.money += NPC_KILL_REWARD
                    self.npc_shop(enemy)
            elif remote_target is not None:
                lethal = self.damage_remote(remote_target, npc_damage,
                                            killer=enemy.name,
                                            headshot=aim_head)
                if lethal:
                    enemy.kills += 1
                    enemy.money += NPC_KILL_REWARD
                    if aim_head:
                        enemy.headshots += 1
                        enemy.money += NPC_HEADSHOT_BONUS
                    self.npc_shop(enemy)
            else:
                if aim_head:
                    enemy.kills += 1       # credit the kill on the scoreboard
                    enemy.headshots += 1
                    enemy.money += NPC_KILL_REWARD + NPC_HEADSHOT_BONUS
                    self.npc_shop(enemy)
                    self.audio.play("headshot", 0.6)
                    self.player_headshot(enemy.name)
                elif self.damage_player(npc_damage, killer=enemy.name):
                    enemy.kills += 1       # credit the kill on the scoreboard
                    enemy.money += NPC_KILL_REWARD
                    self.npc_shop(enemy)
        else:
            side = (-direction[2], 0.0, direction[0])
            offset = self.rng.uniform(-1.4, 1.4)
            end = (aim[0] + side[0] * offset,
                   aim[1] + self.rng.uniform(-0.7, 1.0),
                   aim[2] + side[2] * offset)

        self.tracers.append({"start": start, "end": end, "age": 0.0, "life": 0.09})
        if self.lan_session and self.net_role == "host":
            self.lan_broadcast({
                "t": "fx", "k": "shot", "id": -1,
                "s": [round(v, 3) for v in start],
                "e": [round(v, 3) for v in end],
                "w": enemy.weapon_index,
            })

        # Enemy rifles use the same synth voice, attenuated by distance.
        self.audio.play("shot_rifle", clamp(1.0 - distance / 40.0, 0.08, 0.9) * 0.6)

    def damage_remote(self, remote: RemotePlayer, amount: float,
                      killer: str = "", headshot: bool = False) -> bool:
        """Host-side damage to a remote human; returns True if lethal."""
        if not remote.alive or remote.paused:
            return False
        if headshot:
            remote.health = 0.0
            remote.alive = False
        else:
            remote.health = max(0.0, remote.health - amount)
            if remote.health <= 0.0:
                remote.alive = False
        if self.net is not None:
            for addr, client in self.lan_clients.items():
                if int(client["id"]) == remote.id:
                    self.net.send({
                        "t": "fx", "k": "hurt", "to": remote.id,
                        "amount": round(amount, 2), "killer": killer,
                        "head": headshot,
                    }, addr)
                    break
        return remote.health <= 0.0

    def damage_player(self, amount: float, killer: str = "") -> bool:
        """Apply damage to the player; returns True if this hit was lethal."""
        if self.ui_state != "play":
            return False
        if self.game_time < self.invuln_until:
            return False  # brief invulnerability stops 10 enemies hitting in one frame
        self.invuln_until = self.game_time + 0.12
        self.health -= amount
        self.damage_flash = min(0.6, self.damage_flash + 0.35)
        self.last_damage_time = self.game_time
        if self.health <= 0.0:
            self.health = 0.0
            self.die(killer)
            return True
        return False

    def npc_shop(self, enemy: Enemy) -> None:
        """Spend an NPC's kill money on the next weapon it can afford.

        NPCs walk the weapon list in order, so their arsenal escalates from
        pistols to rifles, shotguns, snipers and eventually the minigun. Each
        visit buys at most one upgrade, so a rich NPC still climbs the tiers
        one kill at a time.
        """
        bought: list[str] = []
        for index in range(1, len(WEAPONS)):
            if index in enemy.owned_weapons:
                continue
            spec = WEAPONS[index]
            if enemy.money < spec.price:
                continue
            enemy.money -= spec.price
            enemy.owned_weapons.add(index)
            enemy.weapon_index = index
            bought.append(spec.name)
            break   # one upgrade per visit, so progression stays gradual

        if bought:
            self.notify(self.tx("ntf_npc_bought", name=enemy.name, weapon=WEAPONS[enemy.weapon_index].name),
                        (1.0, 0.85, 0.45), 1.8)

    def player_headshot(self, killer: str) -> None:
        """NPC headshots are instant kills and ignore the damage i-frames."""
        if self.ui_state != "play":
            return
        self.health = 0.0
        self.damage_flash = 0.6
        self.die(killer, headshot=True)

    def die(self, killer: str = "", headshot: bool = False) -> None:
        self.ui_state = "dead"
        self.death_timer = DEATH_RESPAWN_DELAY
        self.reloading = False
        self.last_killer = killer
        self.last_death_headshot = headshot
        self.set_pointer_lock(False)
        if killer and headshot:
            self.notify(self.tx("ntf_headshot_by", killer=killer.upper(),
                                victim=self.player_name.upper()),
                        (1.0, 0.45, 0.4), 2.6)
        elif killer:
            self.notify(self.tx("ntf_eliminated_by", killer=killer.upper(),
                                victim=self.player_name.upper()),
                        (1.0, 0.45, 0.4), 2.6)
        else:
            self.notify(self.tx("ntf_you_eliminated"), (1.0, 0.45, 0.4), 2.0)

    def respawn_player(self) -> None:
        x, z = self.pick_player_spawn()
        self.pos[0], self.pos[1], self.pos[2] = x, EYE_HEIGHT, z
        self.health = PLAYER_MAX_HEALTH
        self.jump_offset = 0.0
        self.vertical_speed = 0.0
        self.on_ground = True
        self.yaw = self.rng.uniform(-180.0, 180.0)
        self.pitch = 0.0
        self.recoil_pitch = 0.0
        self.recoil_yaw = 0.0
        self.ammo[self.equipped] = self.current_weapon().magazine
        self.ui_state = "play"
        self.set_pointer_lock(True)
        self.notify(self.tx("ntf_respawned"), (0.6, 0.9, 1.0), 1.4)

    def pick_player_spawn(self) -> tuple[float, float]:
        """Pick the walkable point furthest from the living enemies."""
        best = (0.0, 15.0)
        best_distance = -1.0
        for _ in range(40):
            x, z = self.world.random_spawn(self.rng, None, 0.0, PLAYER_RADIUS)
            nearest = min(
                (math.hypot(x - e.x, z - e.z) for e in self.enemies if e.alive),
                default=99.0,
            )
            if nearest > best_distance:
                best_distance = nearest
                best = (x, z)
            if nearest > 12.0:
                break
        return best

    def respawn_enemy(self, enemy: Enemy) -> None:
        x, z = self.world.random_spawn(self.rng, self.pos, 10.0, 0.6)
        enemy.x, enemy.z = x, z
        enemy.health = ENEMY_MAX_HEALTH
        enemy.alive = True
        enemy.flash = 0.0
        enemy.target = None
        enemy.pause_timer = 0.0
        enemy.respawn_timer = 0.0
        enemy.alert_timer = 0.0
        enemy.engaged = False
        enemy.target_enemy = None
        enemy.muzzle_timer = 0.0
        enemy.fire_cooldown = self.rng.uniform(1.0, 2.5)
        enemy.speed = self.rng.uniform(1.2, 2.4)
        if self.game_mode == MODE_TEAM and enemy.team in TEAM_COLORS:
            enemy.color = TEAM_COLORS[enemy.team]
        else:
            enemy.color = self.rng.choice(ENEMY_COLORS)

    def decay_effects(self, dt: float) -> None:
        self.recoil_pitch = lerp(self.recoil_pitch, 0.0, min(1.0, dt * 10.0))
        self.recoil_yaw = lerp(self.recoil_yaw, 0.0, min(1.0, dt * 8.0))
        self.muzzle_timer = max(0.0, self.muzzle_timer - dt)
        self.hitmarker_timer = max(0.0, self.hitmarker_timer - dt)
        self.gun_kick = max(0.0, self.gun_kick - dt * 6.0)
        self.damage_flash = max(0.0, self.damage_flash - dt)

        for tracer in self.tracers:
            tracer["age"] = float(tracer["age"]) + dt  # type: ignore[arg-type]
        self.tracers = [t for t in self.tracers
                        if float(t["age"]) < float(t["life"])]  # type: ignore[arg-type]

        for note in self.notifications:
            note["age"] = float(note["age"]) + dt  # type: ignore[arg-type]
        self.notifications = [n for n in self.notifications
                              if float(n["age"]) < float(n["life"])]  # type: ignore[arg-type]

    # -- rendering: 3D -----------------------------------------------------

    def apply_camera(self) -> None:
        if self.ui_state in ("menu", "lan"):
            # Slow orbit around the arena as the menu backdrop.
            yaw = self.menu_time * 7.0
            radians = math.radians(yaw)
            glRotatef(10.0, 1.0, 0.0, 0.0)      # look slightly down
            glRotatef(-yaw, 0.0, 1.0, 0.0)
            glTranslatef(-18.0 * math.sin(radians), -5.0,
                         -18.0 * math.cos(radians))
            return

        pitch = clamp(self.pitch + self.recoil_pitch, -MAX_PITCH, MAX_PITCH)
        yaw = self.yaw + self.recoil_yaw
        glRotatef(-pitch, 1.0, 0.0, 0.0)
        glRotatef(-yaw, 0.0, 1.0, 0.0)
        glTranslatef(-self.pos[0], -self.pos[1], -self.pos[2])

    def render(self) -> None:
        glClearColor(SKY_COLOR[0], SKY_COLOR[1], SKY_COLOR[2], 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(FOV_Y, self.aspect, NEAR_PLANE, FAR_PLANE)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

        glEnable(GL_DEPTH_TEST)
        glEnable(GL_FOG)
        self.apply_camera()

        draw_floor()
        for wall in self.world.walls:
            draw_box(wall.cx, wall.height * 0.5, wall.cz,
                     wall.hx * 2.0, wall.height, wall.hz * 2.0, wall.color)

        self.draw_enemies()
        self.draw_remotes()
        self.draw_tracers()

        # View model: clear depth so the gun never clips into walls.
        glClear(GL_DEPTH_BUFFER_BIT)
        glDisable(GL_FOG)
        if self.ui_state not in ("menu", "lan"):
            self.draw_weapon_model()

        glDisable(GL_DEPTH_TEST)
        self.draw_hud()
        glEnable(GL_DEPTH_TEST)

    def draw_enemies(self) -> None:
        for enemy in self.enemies:
            if enemy.alive:
                self.draw_enemy(enemy)

    def draw_tracers(self) -> None:
        """Bullet tracers fired by enemies (short-lived glowing lines)."""
        if not self.tracers:
            return
        glLineWidth(2.0)
        glBegin(GL_LINES)
        for tracer in self.tracers:
            life = max(0.001, float(tracer["life"]))       # type: ignore[arg-type]
            age = float(tracer["age"])                     # type: ignore[arg-type]
            alpha = clamp(1.0 - age / life, 0.0, 1.0)
            glColor4f(1.0, 0.85, 0.35, alpha)
            start = tracer["start"]
            end = tracer["end"]
            glVertex3f(start[0], start[1], start[2])       # type: ignore[index]
            glVertex3f(end[0], end[1], end[2])             # type: ignore[index]
        glEnd()
        glLineWidth(1.0)
        glColor4f(1.0, 1.0, 1.0, 1.0)

    def draw_enemy(self, enemy: Enemy) -> None:
        base = enemy.color
        if enemy.flash > 0.0:
            base = (1.0, 0.32, 0.28)

        fx, fz = enemy.dirx, enemy.dirz
        rx, rz = -fz, fx  # right-hand vector in the ground plane
        swing = math.sin(enemy.walk_phase) * 0.10

        uniform = mix(base, 0.85)
        dark = mix(base, 0.58)
        helmet = (0.18, 0.19, 0.23)

        # Legs (alternating stride).
        for side in (1, -1):
            ox = rx * 0.16 * side + fx * swing * side
            oz = rz * 0.16 * side + fz * swing * side
            draw_box(enemy.x + ox, 0.35, enemy.z + oz, 0.24, 0.70, 0.24, dark)

        # Torso and hips.
        draw_box(enemy.x, 1.05, enemy.z, 0.68, 0.82, 0.42, uniform)
        draw_box(enemy.x, 0.60, enemy.z, 0.52, 0.24, 0.36, dark)

        # Arms.
        for side in (1, -1):
            ox = rx * 0.44 * side
            oz = rz * 0.44 * side
            draw_box(enemy.x + ox, 1.06, enemy.z + oz, 0.18, 0.66, 0.20, dark)

        # Enemy rifle, carried at chest height and aimed where the enemy looks.
        # Its silhouette grows with the gun the NPC has bought for itself.
        weapon_spec = WEAPONS[enemy.weapon_index]
        profile = GUN_MODELS.get(weapon_spec.model, GUN_MODELS["rifle"])
        gun_len = clamp(profile["len"] * 1.15, 0.45, 0.95)
        gun_color = mix(weapon_spec.color, 0.9)
        gun_yaw = math.degrees(math.atan2(-fx, -fz))
        gun_x = enemy.x + fx * (0.30 + gun_len * 0.18)
        gun_z = enemy.z + fz * (0.30 + gun_len * 0.18)
        draw_box(gun_x, 1.18, gun_z, 0.10, 0.12, gun_len, gun_color, gun_yaw)
        draw_box(gun_x, 1.02, gun_z, 0.07, 0.18, 0.10, gun_color, gun_yaw)
        if profile["scope"] > 0.0:
            draw_box(gun_x, 1.27, gun_z, 0.06, 0.05, gun_len * 0.35,
                     (0.06, 0.07, 0.09), gun_yaw)
        if enemy.muzzle_timer > 0.0:
            flash = clamp(enemy.muzzle_timer / 0.08, 0.0, 1.0)
            tip = 0.30 + gun_len * 0.18 + gun_len * 0.55
            draw_box(enemy.x + fx * tip, 1.19, enemy.z + fz * tip,
                     0.16 * flash, 0.16 * flash, 0.16 * flash, (1.0, 0.88, 0.4))

        # Head + glowing visor (the head is the insta-kill hit box).
        draw_box(enemy.x, HEAD_HEIGHT, enemy.z, 0.42, 0.42, 0.42, helmet)
        draw_box(enemy.x + fx * 0.20, HEAD_HEIGHT + 0.02, enemy.z + fz * 0.20,
                 0.16, 0.10, 0.10, (1.0, 0.28, 0.16))

    def draw_remotes(self) -> None:
        for remote in self.remotes.values():
            if remote.alive:
                self.draw_remote_player(remote)

    def draw_remote_player(self, player: RemotePlayer) -> None:
        """Third-person box model for another human player."""
        base = player.color
        if player.flash > 0.0:
            base = (1.0, 0.32, 0.28)
        yoff = player.jump_offset
        radians = math.radians(player.yaw)
        fx, fz = -math.sin(radians), -math.cos(radians)
        rx, rz = math.cos(radians), -math.sin(radians)
        swing = math.sin(player.walk_phase) * 0.10 * player.move_amount

        uniform = mix(base, 0.88)
        dark = mix(base, 0.58)
        helmet = (0.20, 0.22, 0.27)

        for side in (1, -1):
            ox = rx * 0.16 * side + fx * swing * side
            oz = rz * 0.16 * side + fz * swing * side
            draw_box(player.x + ox, 0.35 + yoff, player.z + oz,
                     0.24, 0.70, 0.24, dark)

        draw_box(player.x, 1.05 + yoff, player.z, 0.68, 0.82, 0.42, uniform)
        draw_box(player.x, 0.60 + yoff, player.z, 0.52, 0.24, 0.36, dark)

        for side in (1, -1):
            ox = rx * 0.44 * side
            oz = rz * 0.44 * side
            draw_box(player.x + ox, 1.06 + yoff, player.z + oz,
                     0.18, 0.66, 0.20, dark)

        spec = WEAPONS[player.weapon_index]
        profile = GUN_MODELS.get(spec.model, GUN_MODELS["rifle"])
        gun_len = clamp(profile["len"] * 1.15, 0.45, 0.95)
        gun_color = mix(spec.color, 0.9)
        gun_yaw = math.degrees(math.atan2(-fx, -fz))
        gun_x = player.x + fx * (0.30 + gun_len * 0.18)
        gun_z = player.z + fz * (0.30 + gun_len * 0.18)
        draw_box(gun_x, 1.18 + yoff, gun_z, 0.10, 0.12, gun_len,
                 gun_color, gun_yaw)
        draw_box(gun_x, 1.02 + yoff, gun_z, 0.07, 0.18, 0.10,
                 gun_color, gun_yaw)
        if profile["scope"] > 0.0:
            draw_box(gun_x, 1.27 + yoff, gun_z, 0.06, 0.05, gun_len * 0.35,
                     (0.06, 0.07, 0.09), gun_yaw)
        if player.muzzle_timer > 0.0:
            flash = clamp(player.muzzle_timer / 0.08, 0.0, 1.0)
            tip = 0.30 + gun_len * 0.18 + gun_len * 0.55
            draw_box(player.x + fx * tip, 1.19 + yoff, player.z + fz * tip,
                     0.16 * flash, 0.16 * flash, 0.16 * flash,
                     (1.0, 0.88, 0.4))

        draw_box(player.x, HEAD_HEIGHT + yoff, player.z,
                 0.42, 0.42, 0.42, helmet)
        draw_box(player.x + fx * 0.20, HEAD_HEIGHT + 0.02 + yoff,
                 player.z + fz * 0.20, 0.16, 0.10, 0.10,
                 (0.55, 0.85, 1.0))

    def draw_weapon_model(self) -> None:
        spec = self.current_weapon()
        profile = GUN_MODELS.get(spec.model, GUN_MODELS["rifle"])

        bob = math.sin(self.walk_time * 9.0) * 0.010 * self.move_amount
        sway = math.cos(self.walk_time * 4.5) * 0.008 * self.move_amount
        kick = self.gun_kick

        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        gluPerspective(58.0, self.aspect, 0.01, 12.0)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glTranslatef(0.19 + sway, -0.28 + bob - kick * 0.03, -0.80 + kick * 0.10)
        glRotatef(kick * 12.0, 1.0, 0.0, 0.0)
        glRotatef(8.0, 0.0, 1.0, 0.0)

        length = profile["len"]
        height = profile["height"]
        width = profile["width"]
        barrel = profile["barrel"]
        metal = spec.color
        dark = (0.10, 0.11, 0.13)

        # Receiver.
        draw_box(0.0, 0.0, -length * 0.15, width, height, length, metal)
        # Barrel.
        draw_box(0.0, height * 0.15,
                 -length * 0.65 - barrel * 0.5,
                 width * 0.5, height * 0.45, barrel, dark)
        # Grip.
        draw_box(0.0, -height * 0.95, 0.02, width * 0.75, height * 1.5, width * 1.1,
                 (0.12, 0.13, 0.15))
        # Magazine.
        if profile["mag"] > 0.0:
            draw_box(0.0, -height * (1.0 + profile["mag"] * 0.5), -length * 0.10,
                     width * 0.65, profile["mag"], width * 0.95, (0.14, 0.15, 0.17))
        # Rear sight / rail detail so the silhouette reads as a firearm.
        draw_box(0.0, height * 0.62, -length * 0.28,
                 width * 0.24, height * 0.24, length * 0.10, (0.08, 0.09, 0.10))
        # Scope.
        if profile["scope"] > 0.0:
            draw_box(0.0, height * 1.0, -length * 0.25,
                     width * 0.5, height * 0.5, length * 0.45, (0.08, 0.09, 0.11))

        # Muzzle flash.
        if self.muzzle_timer > 0.0:
            flash = clamp(self.muzzle_timer / 0.055, 0.0, 1.0)
            tip = -length * 0.65 - barrel
            draw_box(0.0, height * 0.15, tip - 0.02,
                     0.12 * flash, 0.12 * flash, 0.18 * flash,
                     (1.0, 0.86, 0.38))

        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)

    # -- rendering: HUD ----------------------------------------------------

    def draw_hud(self) -> None:
        self.render_hud_surface()

        try:
            data = pygame.image.tobytes(self.hud_surface, "RGBA", True)
        except AttributeError:  # very old pygame
            data = pygame.image.tostring(self.hud_surface, "RGBA", True)

        glBindTexture(GL_TEXTURE_2D, self.hud_texture)
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, self.win_w, self.win_h,
                        GL_RGBA, GL_UNSIGNED_BYTE, data)

        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.win_w, self.win_h, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glEnable(GL_TEXTURE_2D)
        glColor4f(1.0, 1.0, 1.0, 1.0)

        glBegin(GL_QUADS)
        glTexCoord2f(0.0, 1.0)
        glVertex2f(0.0, 0.0)
        glTexCoord2f(1.0, 1.0)
        glVertex2f(self.win_w, 0.0)
        glTexCoord2f(1.0, 0.0)
        glVertex2f(self.win_w, self.win_h)
        glTexCoord2f(0.0, 0.0)
        glVertex2f(0.0, self.win_h)
        glEnd()

        glDisable(GL_TEXTURE_2D)
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

    # -- rendering: HUD content (pygame 2D) --------------------------------

    def blit_text(self, surface: pygame.Surface, text: str, pos: tuple[int, int],
                  size: int, color: Sequence[int], bold: bool = False,
                  align: str = "topleft", shadow: bool = True) -> pygame.Rect:
        image = self.fonts.text(text, size, color, bold)
        rect = image.get_rect()
        if align == "topleft":
            rect.topleft = pos
        elif align == "topright":
            rect.topright = pos
        elif align == "center":
            rect.center = pos
        elif align == "midleft":
            rect.midleft = pos
        elif align == "midright":
            rect.midright = pos

        if shadow:
            shadow_color = (0, 0, 0, 200) if len(color) == 4 else (0, 0, 0)
            shade = self.fonts.text(text, size, shadow_color, bold)
            surface.blit(shade, (rect.x + 1, rect.y + 2))
        surface.blit(image, rect)
        return rect

    @staticmethod
    def panel(surface: pygame.Surface, rect: pygame.Rect,
              fill: tuple[int, ...] = (10, 14, 19, 200),
              border: tuple[int, ...] = (78, 108, 138, 210),
              radius: int = 10, width: int = 1) -> None:
        pygame.draw.rect(surface, fill, rect, border_radius=radius)
        pygame.draw.rect(surface, border, rect, width=width, border_radius=radius)

    def render_hud_surface(self) -> None:
        surface = self.hud_surface
        surface.fill((0, 0, 0, 0))
        self.shop_rows = []

        self.menu_buttons = []
        self.menu_mode_buttons = []
        self.menu_difficulty_buttons = []
        self.lan_buttons = []
        self.settings_buttons = []
        self.settings_volume_rect = None

        if self.ui_state == "menu":
            self.draw_menu(surface)
            if self.confirm_action is not None:
                self.draw_confirm(surface)
        elif self.ui_state == "lan":
            self.draw_lan(surface)
        elif self.ui_state == "shop":
            self.draw_shop(surface)
        elif self.ui_state == "settings":
            self.draw_settings(surface)
        elif self.ui_state == "paused":
            self.draw_pause(surface)
        elif self.ui_state == "dead":
            self.draw_death(surface)
        else:
            self.draw_crosshair(surface)
            self.draw_status(surface)
            self.draw_name_tags(surface)
            self.draw_notifications(surface)
            self.draw_hitmarker(surface)
            if self.help_timer > 0.0:
                self.draw_help(surface)
            self.draw_damage_overlay(surface)
            if self.show_leaderboard:
                self.draw_leaderboard(surface)

    def draw_crosshair(self, surface: pygame.Surface) -> None:
        cx, cy = self.win_w // 2, self.win_h // 2
        spec = self.current_weapon()
        spread = spec.spread + abs(self.recoil_pitch) * 0.8 + self.gun_kick * 4.0
        gap = int(6 + spread * 2.2)
        length = 8

        for color, offset in (((0, 0, 0, 190), 1), ((240, 245, 255, 230), 0)):
            pygame.draw.line(surface, color, (cx - gap - length + offset, cy),
                             (cx - gap + offset, cy), 2)
            pygame.draw.line(surface, color, (cx + gap + offset, cy),
                             (cx + gap + length + offset, cy), 2)
            pygame.draw.line(surface, color, (cx, cy - gap - length + offset),
                             (cx, cy - gap + offset), 2)
            pygame.draw.line(surface, color, (cx, cy + gap + offset),
                             (cx, cy + gap + length + offset), 2)

        pygame.draw.circle(surface, (240, 245, 255, 210), (cx, cy), 1)

    def draw_hitmarker(self, surface: pygame.Surface) -> None:
        if self.hitmarker_timer <= 0.0:
            return
        cx, cy = self.win_w // 2, self.win_h // 2
        color = (255, 235, 120, 235)
        size = 9
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            pygame.draw.line(surface, color,
                             (cx + sx * 6, cy + sy * 6),
                             (cx + sx * (6 + size), cy + sy * (6 + size)), 2)

    def draw_status(self, surface: pygame.Surface) -> None:
        w, h = self.win_w, self.win_h
        spec = self.current_weapon()
        ammo = self.ammo[self.equipped]

        # Money / score panel (top-left).
        money_rect = pygame.Rect(22, 20, 264, 78)
        self.panel(surface, money_rect)
        if self.lan_session:
            players_here = len(self.remotes) + 1
            self.blit_text(surface, self.tx("lan_coop"), (40, 28), 24,
                           (120, 235, 170), True)
            self.blit_text(surface, self.tx("players", n=players_here),
                           (money_rect.right - 14, 34), 11, (170, 220, 190),
                           align="topright")
            self.blit_text(surface,
                           f"{self.tx('headshots')} {self.stats['headshots']}   "
                           f"{self.tx('kills')} {self.stats['kills']}",
                           (40, 66), 11, (170, 180, 195))
        else:
            self.blit_text(surface, f"${self.money:,}", (40, 30), 28,
                           (255, 208, 92), True)
            self.blit_text(surface, self.tx("money"), (40, 66), 11, (150, 160, 175))
            self.blit_text(surface,
                           f"{self.tx('headshots')} {self.stats['headshots']}   "
                           f"{self.tx('kills')} {self.stats['kills']}",
                           (40, 78), 11, (170, 180, 195))

        # Health panel (top-left, below the money panel).
        health_rect = pygame.Rect(22, 106, 264, 52)
        self.panel(surface, health_rect)
        self.blit_text(surface, self.tx("health"), (40, 112), 11, (150, 160, 175))
        self.blit_text(surface, f"{int(round(self.health))}",
                       (health_rect.right - 14, 112), 17, (235, 240, 250), True,
                       align="topright")
        bar = pygame.Rect(40, 134, 190, 12)
        pygame.draw.rect(surface, (46, 22, 24, 235), bar, border_radius=6)
        ratio = clamp(self.health / PLAYER_MAX_HEALTH, 0.0, 1.0)
        if ratio > 0.0:
            fill = pygame.Rect(bar.x, bar.y, max(2, int(bar.width * ratio)), bar.height)
            health_color = ((240, 90, 80) if ratio < 0.3 else
                            (240, 190, 90) if ratio < 0.6 else (110, 220, 130))
            pygame.draw.rect(surface, health_color, fill, border_radius=6)

        # Level / XP panel (top-left, under the health panel).
        level_rect = pygame.Rect(22, 166, 264, 60)
        self.panel(surface, level_rect)
        self.blit_text(surface, self.tx("level", level=self.level), (40, 174), 16,
                       (255, 214, 120), True)
        needed = xp_required(self.level)
        self.blit_text(surface, self.tx("xp", cur=self.xp, needed=needed),
                       (level_rect.right - 14, 176), 11, (165, 175, 190),
                       align="topright")
        xp_bar = pygame.Rect(40, 204, 190, 8)
        pygame.draw.rect(surface, (36, 40, 50, 235), xp_bar, border_radius=4)
        xp_ratio = clamp(self.xp / max(1, needed), 0.0, 1.0)
        if xp_ratio > 0.0:
            pygame.draw.rect(surface, (255, 205, 90),
                             pygame.Rect(xp_bar.x, xp_bar.y,
                                         max(2, int(xp_bar.width * xp_ratio)),
                                         xp_bar.height), border_radius=4)

        # Target counter or team score (top-right).
        if self.game_mode == MODE_TEAM:
            blue, red = self.team_scores()
            alive_blue = sum(1 for e in self.enemies
                             if e.alive and e.team == TEAM_BLUE)
            alive_red = sum(1 for e in self.enemies
                            if e.alive and e.team == TEAM_RED)
            if self.lan_session:
                # Humans are BLUE too, so include every living LAN player.
                if self.health > 0.0:
                    alive_blue += 1
                alive_blue += sum(1 for remote in self.remotes.values()
                                  if remote.alive)
            score_rect = pygame.Rect(w - 22 - 260, 20, 260, 54)
            self.panel(surface, score_rect)
            self.blit_text(surface, self.tx("team_score"), (score_rect.x + 16, 30), 11,
                           (150, 160, 175))
            self.blit_text(surface, f"{self.tx('team_blue')} {blue}",
                           (score_rect.x + 16, 42), 18,
                           team_rgb(TEAM_BLUE), True)
            self.blit_text(surface, f"{red} {self.tx('team_red')}",
                           (score_rect.right - 16, 42), 18,
                           team_rgb(TEAM_RED), True, align="topright")
            self.blit_text(surface, f"{alive_blue} v {alive_red}",
                           (score_rect.x + score_rect.width // 2, 32), 11,
                           (165, 175, 190), align="center")
        else:
            alive = sum(1 for e in self.enemies if e.alive)
            targets_rect = pygame.Rect(w - 22 - 200, 20, 200, 54)
            self.panel(surface, targets_rect)
            self.blit_text(surface, self.tx("targets"), (targets_rect.x + 16, 30), 11,
                           (150, 160, 175))
            self.blit_text(surface, f"{alive} / {len(self.enemies)}",
                           (targets_rect.right - 16, 42), 20,
                           (235, 240, 250), True, align="midright")

        # Weapon card (bottom-right).
        card = pygame.Rect(w - 22 - 340, h - 22 - 104, 340, 104)
        self.panel(surface, card)
        self.blit_text(surface, f"[{self.equipped + 1}]  {spec.name}",
                       (card.x + 16, card.y + 12), 17, (225, 232, 245), True)
        self.blit_text(surface, self.tx("auto") if spec.automatic else self.tx("semi"),
                       (card.x + 16, card.y + 38), 11, (140, 150, 165))

        bottomless = self.vip_minigun and self.equipped == LEO_MINIGUN_INDEX
        ammo_color = ((255, 205, 95) if bottomless else
                      (255, 90, 80) if ammo == 0 else
                      (255, 200, 90) if ammo <= spec.magazine * 0.25
                      else (235, 242, 255))
        self.blit_text(surface, "∞" if bottomless else f"{ammo}",
                       (card.right - 74, card.y + 24), 34,
                       ammo_color, True, align="topright")
        if not bottomless:
            self.blit_text(surface, f"/ {spec.magazine}", (card.right - 16, card.y + 46),
                           14, (150, 160, 175), align="topright")

        # Reload progress.
        if self.reloading:
            remaining = max(0.0, self.reload_end - self.game_time)
            progress = clamp(1.0 - remaining / max(0.01, self.reload_total), 0.0, 1.0)
            bar = pygame.Rect(card.x + 16, card.bottom - 26, card.width - 32, 8)
            pygame.draw.rect(surface, (40, 46, 56, 230), bar, border_radius=4)
            fill = pygame.Rect(bar.x, bar.y, int(bar.width * progress), bar.height)
            pygame.draw.rect(surface, (110, 190, 255, 255), fill, border_radius=4)
            self.blit_text(surface, self.tx("reloading"), (bar.x, bar.y - 15), 10,
                           (150, 190, 230))
        else:
            self.blit_text(surface, self.tx("r_reload"),
                           (card.right - 16, card.bottom - 26), 11,
                           (130, 140, 155), align="topright")

        # Action hints (bottom-center).
        self.blit_text(surface, self.tx("tab_leaderboard"),
                       (w // 2, h - 30), 12, (150, 170, 190), align="center")

        # Click-to-capture hint if the pointer grab was lost.
        if not self.pointer_locked:
            self.blit_text(surface, self.tx("click_capture"),
                           (w // 2, 18), 12, (255, 220, 120), True,
                           align="center")

    def draw_notifications(self, surface: pygame.Surface) -> None:
        cx = self.win_w // 2
        cy = self.win_h // 2
        for index, note in enumerate(reversed(self.notifications)):
            age = float(note["age"])       # type: ignore[arg-type]
            life = float(note["life"])     # type: ignore[arg-type]
            progress = age / max(0.001, life)
            alpha = 255
            if progress > 0.7:
                alpha = int(255 * clamp((1.0 - progress) / 0.3, 0.0, 1.0))
            rgb = note["color"]
            color = (int(rgb[0]), int(rgb[1]), int(rgb[2]), alpha)  # type: ignore[index]
            self.blit_text(surface, str(note["text"]),
                           (cx, cy - 84 - index * 28), 20, color, True,
                           align="center", shadow=alpha > 100)

    def draw_help(self, surface: pygame.Surface) -> None:
        lines = [
            self.tx("help_move"),
            self.tx("help_actions"),
        ]
        alpha = int(200 * clamp(self.help_timer / 3.0, 0.0, 1.0))
        y = self.win_h - 84
        for line in lines:
            self.blit_text(surface, line, (24, y), 12, (180, 192, 208, alpha))
            y += 18

    def draw_name_tags(self, surface: pygame.Surface) -> None:
        """Floating name plates above NPCs the player can actually see."""
        try:
            viewport = glGetIntegerv(GL_VIEWPORT)
            projection = glGetDoublev(GL_PROJECTION_MATRIX)
            modelview = glGetDoublev(GL_MODELVIEW_MATRIX)
        except Exception:
            return
        # PyOpenGL returns a NumPy array when NumPy is installed, so avoid
        # truth-testing the sequence directly.
        if viewport is None or len(viewport) < 4:
            return

        for enemy in self.enemies:
            if not enemy.alive:
                continue
            distance = math.hypot(enemy.x - self.pos[0], enemy.z - self.pos[2])
            if distance > 42.0:
                continue
            if not self.has_line_of_sight(self.camera_position(),
                                          (enemy.x, HEAD_HEIGHT, enemy.z)):
                continue

            try:
                sx, sy, depth = gluProject(enemy.x, HEAD_HEIGHT + 0.55, enemy.z,
                                           modelview, projection, viewport)
            except Exception:
                continue
            if not (0.0 <= depth <= 1.0):
                continue

            # gluProject works in framebuffer pixels; the HUD uses window pixels.
            x = int(sx * self.win_w / max(1, self.fb_w))
            y = int((self.fb_h - sy) * self.win_h / max(1, self.fb_h))
            if not (0 <= x <= self.win_w and 0 <= y <= self.win_h):
                continue

            color = (int(clamp(enemy.color[0] * 255.0 + 60.0, 0, 255)),
                     int(clamp(enemy.color[1] * 255.0 + 60.0, 0, 255)),
                     int(clamp(enemy.color[2] * 255.0 + 60.0, 0, 255)), 235)
            self.blit_text(surface, enemy.name, (x, y), 12, color, True,
                           align="center")
            self.blit_text(surface, WEAPONS[enemy.weapon_index].name,
                           (x, y + 14), 9, (205, 212, 224, 210), align="center")

        for remote in self.remotes.values():
            if not remote.alive:
                continue
            distance = math.hypot(remote.x - self.pos[0], remote.z - self.pos[2])
            if distance > 48.0:
                continue
            head_y = HEAD_HEIGHT + remote.jump_offset
            if not self.has_line_of_sight(self.camera_position(),
                                          (remote.x, head_y, remote.z)):
                continue
            try:
                sx, sy, depth = gluProject(remote.x, head_y + 0.55, remote.z,
                                           modelview, projection, viewport)
            except Exception:
                continue
            if not (0.0 <= depth <= 1.0):
                continue
            x = int(sx * self.win_w / max(1, self.fb_w))
            y = int((self.fb_h - sy) * self.win_h / max(1, self.fb_h))
            if not (0 <= x <= self.win_w and 0 <= y <= self.win_h):
                continue
            color = (int(clamp(remote.color[0] * 255.0 + 70.0, 0, 255)),
                     int(clamp(remote.color[1] * 255.0 + 70.0, 0, 255)),
                     int(clamp(remote.color[2] * 255.0 + 70.0, 0, 255)), 240)
            self.blit_text(surface, remote.name, (x, y), 12, color, True,
                           align="center")
            status = f"{self.tx('hp')} {int(round(remote.health))}"
            if remote.paused:
                status += f"  {self.tx('paused_tag')}"
            self.blit_text(surface, status, (x, y + 14), 9,
                           (205, 220, 235, 215), align="center")

    def draw_leaderboard(self, surface: pygame.Surface) -> None:
        """Kill leaderboard for the player and every named NPC."""
        w, h = self.win_w, self.win_h
        team_mode = self.game_mode == MODE_TEAM
        entries: list[tuple[str, int, int, int | None, bool, int]] = [
            (self.tx("lb_you"), int(self.stats["kills"]),
             int(self.stats["headshots"]), self.money, True,
             TEAM_BLUE if team_mode else -1)
        ]
        entries += [(enemy.name, enemy.kills, enemy.headshots, enemy.money,
                     False, enemy.team if team_mode else -1)
                    for enemy in self.enemies]
        # LAN players have no bank: their money is session-only, so show a dash.
        entries += [(remote.name, remote.kills, remote.headshots, None,
                     False, remote.team if team_mode else -1)
                    for remote in self.remotes.values()]
        entries.sort(key=lambda item: (-item[1], -item[2], item[0]))

        row_h = 28
        panel_w = 680
        extra = 24 if team_mode else 0
        panel_h = 104 + extra + len(entries) * row_h
        px = (w - panel_w) // 2
        py = (h - panel_h) // 2
        self.panel(surface, pygame.Rect(px, py, panel_w, panel_h),
                   fill=(11, 15, 21, 238), border=(90, 150, 200, 240),
                   radius=12, width=2)
        self.blit_text(surface, self.tx("lb_title"), (px + 22, py + 14), 22,
                       (240, 245, 255), True)
        self.blit_text(surface,
                       self.tx("lb_level_line", level=self.level,
                               mode=self.mode_name(self.game_mode),
                               difficulty=self.difficulty_name(self.difficulty)),
                       (px + panel_w - 22, py + 22), 11, (150, 170, 190),
                       align="topright")

        if team_mode:
            blue, red = self.team_scores()
            self.blit_text(surface, f"{self.tx('team_blue')} {blue}",
                           (w // 2 - 14, py + 52), 16,
                           team_rgb(TEAM_BLUE), True, align="midright")
            self.blit_text(surface, self.tx("lb_vs"), (w // 2, py + 52), 10,
                           (140, 150, 165), align="center")
            self.blit_text(surface, f"{self.tx('team_red')} {red}",
                           (w // 2 + 14, py + 52), 16,
                           team_rgb(TEAM_RED), True, align="midleft")

        header_y = py + 64 + extra
        self.blit_text(surface, "#", (px + 34, header_y), 10, (120, 135, 155))
        self.blit_text(surface, self.tx("lb_player"), (px + 72, header_y), 10,
                       (120, 135, 155))
        self.blit_text(surface, self.tx("lb_kills"),
                       (px + panel_w - 212, header_y), 10,
                       (120, 135, 155), align="topright")
        self.blit_text(surface, self.tx("lb_hs"),
                       (px + panel_w - 152, header_y), 10,
                       (120, 135, 155), align="topright")
        self.blit_text(surface, self.tx("lb_bank"),
                       (px + panel_w - 26, header_y), 10,
                       (120, 135, 155), align="topright")

        y = py + 84 + extra
        for rank, (name, kills, headshots, money, is_player,
                   team) in enumerate(entries, start=1):
            row = pygame.Rect(px + 16, y, panel_w - 32, row_h - 4)
            if is_player:
                pygame.draw.rect(surface, (36, 48, 30, 210), row, border_radius=6)
                pygame.draw.rect(surface, (150, 210, 120, 220), row, width=1,
                                 border_radius=6)
            if team_mode and team in TEAM_COLORS:
                pygame.draw.rect(surface, team_rgb(team),
                                 pygame.Rect(row.x + 28, row.centery - 4, 8, 8),
                                 border_radius=2)
            self.blit_text(surface, str(rank), (row.x + 14, row.y + 4), 13,
                           (140, 155, 175))
            label = (self.tx("lb_you_level", name=self.player_name,
                             level=self.level) if is_player else name)
            if is_player:
                label_color = (250, 220, 130)
            elif team_mode and team in TEAM_COLORS:
                label_color = team_rgb(team)
            else:
                label_color = (225, 232, 245)
            self.blit_text(surface, label, (row.x + 44, row.y + 3), 15,
                           label_color, is_player)
            self.blit_text(surface, str(kills), (row.right - 198, row.y + 4), 14,
                           (235, 240, 250), True, align="topright")
            self.blit_text(surface, str(headshots), (row.right - 138, row.y + 5), 13,
                           (255, 190, 120), align="topright")
            bank = f"${money:,}" if money is not None else "—"
            self.blit_text(surface, bank, (row.right - 12, row.y + 5), 12,
                           (190, 205, 165), align="topright")
            y += row_h

    def draw_shop(self, surface: pygame.Surface) -> None:
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((4, 6, 9, 190))
        surface.blit(overlay, (0, 0))

        panel_w = min(960, w - 80)
        panel_h = min(660, h - 60)
        px = (w - panel_w) // 2
        py = (h - panel_h) // 2
        panel = pygame.Rect(px, py, panel_w, panel_h)
        self.panel(surface, panel, fill=(13, 17, 24, 245),
                   border=(70, 150, 215, 255), radius=14, width=2)

        self.blit_text(surface, self.tx("armory_title"), (px + 26, py + 18), 26, (240, 245, 255), True)
        self.blit_text(surface, self.tx("armory_hint"),
                       (px + 26, py + 52), 12, (150, 165, 185))
        self.blit_text(surface, f"${self.money:,}", (px + panel_w - 26, py + 24), 24,
                       (255, 208, 92), True, align="topright")

        header_h = 82
        footer_h = 44
        row_height = (panel_h - header_h - footer_h) // len(WEAPONS)
        mouse_pos = pygame.mouse.get_pos()

        for index, spec in enumerate(WEAPONS):
            row = pygame.Rect(px + 16, py + header_h + index * row_height,
                              panel_w - 32, row_height - 6)
            self.shop_rows.append((row, index))

            owned = index in self.unlocked
            equipped = index == self.equipped
            affordable = self.money >= spec.price
            hovered = row.collidepoint(mouse_pos)

            if equipped:
                fill = (34, 46, 30, 245)
                border = (140, 205, 120, 255)
            elif owned:
                fill = (22, 30, 38, 240)
                border = (80, 120, 150, 210)
            elif hovered and affordable:
                fill = (32, 44, 58, 240)
                border = (95, 160, 210, 230)
            else:
                fill = (16, 20, 27, 235)
                border = (46, 56, 68, 200)

            pygame.draw.rect(surface, fill, row, border_radius=8)
            if hovered or equipped:
                pygame.draw.rect(surface, border, row, width=1, border_radius=8)

            name_color = (235, 240, 250) if (owned or affordable) else (130, 138, 150)
            self.blit_text(surface, f"{index + 1}.  {spec.name}",
                           (row.x + 16, row.y + 7), 16, name_color, True)

            stats = self.tx(
                "shop_stats", damage=f"{spec.damage:g}",
                rate=f"{spec.fire_rate:g}", recoil=f"{spec.recoil:g}",
                mag=spec.magazine,
                fire=self.tx("auto") if spec.automatic else self.tx("semi"))
            stats_color = (140, 152, 168) if (owned or affordable) else (100, 108, 120)
            self.blit_text(surface, stats, (row.x + 16, row.y + 28), 11, stats_color)

            if equipped:
                label, color = self.tx("equipped"), (150, 225, 130)
            elif owned:
                label, color = self.tx("owned"), (150, 195, 230)
            elif affordable:
                label, color = f"${spec.price:,}", (255, 208, 92)
            else:
                label, color = f"${spec.price:,}", (150, 100, 100)

            self.blit_text(surface, label, (row.right - 18, row.centery - 2), 16,
                           color, True, align="midright")

        self.blit_text(surface, self.tx("shop_footer"),
                       (px + 26, py + panel_h - 30), 12, (150, 165, 185))
        self.blit_text(surface, self.tx("balance", money=f"{self.money:,}"),
                       (px + panel_w - 26, py + panel_h - 30), 12,
                       (220, 200, 140), align="topright")

    def draw_menu(self, surface: pygame.Surface) -> None:
        """Title screen drawn over the slowly orbiting arena."""
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((4, 6, 9, 150))
        surface.blit(overlay, (0, 0))

        self.blit_text(surface, self.tx("title"), (w // 2, 76), 60, (245, 248, 255), True,
                       align="center")
        self.blit_text(surface, self.tx("subtitle"),
                       (w // 2, 134), 14, (150, 170, 195), align="center")
        save_label = self.tx("save_found") if self.has_save else self.tx("no_save")
        self.blit_text(surface,
                       self.tx("menu_status", level=self.level, money=f"{self.money:,}",
                               unlocked=len(self.unlocked), total=len(WEAPONS),
                               save=save_label),
                       (w // 2, 166), 13, (225, 200, 120), align="center")

        mouse_pos = pygame.mouse.get_pos()
        self.menu_mode_buttons = []
        self.menu_difficulty_buttons = []

        def choice_row(y: int, label: str,
                       options: Sequence[tuple[str, str, int, tuple[int, int, int]]],
                       selected: str, store: list[tuple[pygame.Rect, str]]) -> None:
            self.blit_text(surface, label, (w // 2 - 250, y), 11,
                           (145, 158, 176), align="midleft")
            x = w // 2 - 160
            for value, text, width, accent in options:
                rect = pygame.Rect(x, y - 14, width, 28)
                store.append((rect, value))
                active = value == selected
                hovered = rect.collidepoint(mouse_pos)
                fill = ((30, 42, 52, 245) if active else
                        (25, 33, 42, 235) if hovered else (14, 19, 26, 225))
                border = accent if (active or hovered) else (58, 64, 74)
                text_color = ((245, 248, 255) if active else
                              accent if hovered else (150, 160, 175))
                pygame.draw.rect(surface, fill, rect, border_radius=7)
                pygame.draw.rect(surface, border, rect, width=1, border_radius=7)
                self.blit_text(surface, text, rect.center,
                               11 if len(options) > 2 else 12,
                               text_color, active, align="center")
                x += width + 8

        choice_row(198, self.tx("mode"),
                   ((MODE_FFA, self.tx("mode_ffa"), 160, MODE_MENU_COLORS[MODE_FFA]),
                    (MODE_TEAM, self.tx("mode_team"), 164, MODE_MENU_COLORS[MODE_TEAM])),
                   self.game_mode, self.menu_mode_buttons)
        choice_row(232, self.tx("difficulty"),
                   (("easy", self.tx("diff_easy"), 112, DIFFICULTY_COLORS["easy"]),
                    ("medium", self.tx("diff_medium"), 112, DIFFICULTY_COLORS["medium"]),
                    ("hard", self.tx("diff_hard"), 112, DIFFICULTY_COLORS["hard"])),
                   self.difficulty, self.menu_difficulty_buttons)

        buttons = (
            ("continue", self.tx("continue"), (110, 200, 130), self.has_save),
            ("new", self.tx("new_game"), (110, 175, 225), True),
            ("shop", self.tx("armory"), (110, 160, 210), True),
            ("lan", self.tx("coop_lan"), (120, 215, 255), True),
            ("settings", self.tx("settings"), (150, 175, 225), True),
            ("clear", self.tx("clear_save"), (225, 170, 100), self.has_save),
            ("quit", self.tx("quit"), (225, 130, 120), True),
        )
        top = 254
        for action, label, accent, enabled in buttons:
            rect = pygame.Rect(w // 2 - 180, top, 360, 44)
            self.menu_buttons.append((rect, action))
            hovered = enabled and rect.collidepoint(mouse_pos)
            fill = (26, 36, 46, 240) if hovered else (14, 19, 26, 225)
            pygame.draw.rect(surface, fill, rect, border_radius=9)
            border = accent if enabled else (62, 68, 78)
            pygame.draw.rect(surface, border, rect, width=2, border_radius=9)
            text_color = accent if enabled else (105, 112, 124)
            self.blit_text(surface, label, rect.center, 20, text_color, True,
                           align="center")
            top += 50

        # Quick name editor in the bottom-left corner.
        name_rect = pygame.Rect(24, h - 78, 230, 36)
        self.menu_buttons.append((name_rect, "name"))
        hovered = name_rect.collidepoint(mouse_pos)
        pygame.draw.rect(surface, (26, 36, 46, 235) if hovered else (14, 19, 26, 220),
                         name_rect, border_radius=8)
        pygame.draw.rect(surface, (150, 175, 225) if hovered else (60, 72, 88),
                         name_rect, width=1, border_radius=8)
        self.blit_text(surface, self.tx("name_button", name=self.player_name),
                       name_rect.center, 14,
                       (215, 228, 245) if hovered else (150, 166, 188),
                       align="center")

        if self.menu_message_timer > 0.0 and self.menu_message:
            self.blit_text(surface, self.menu_message, (w // 2, top + 8), 13,
                           self.menu_message_color, align="center")
        hint = self.tx("hint_continue") if self.has_save else self.tx("hint_new")
        self.blit_text(surface, hint, (w // 2, top + 34), 13,
                       (160, 195, 225), align="center")

        controls = (self.tx("ctrl_move"), self.tx("ctrl_fire"))
        y = h - 52
        for line in controls:
            self.blit_text(surface, line, (w // 2, y), 12, (170, 182, 200),
                           align="center")
            y += 20

    def draw_lan(self, surface: pygame.Surface) -> None:
        """LAN host/join lobby drawn over the orbiting arena backdrop."""
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((4, 6, 9, 176))
        surface.blit(overlay, (0, 0))

        self.blit_text(surface, self.tx("lan_coop"), (w // 2, 62), 44,
                       (235, 246, 255), True, align="center")
        self.blit_text(surface, self.tx("lan_subtitle"),
                       (w // 2, 108), 13, (150, 175, 200), align="center")

        panel = pygame.Rect(w // 2 - 350, 138, 700, 486)
        self.panel(surface, panel, fill=(12, 16, 23, 242),
                   border=(75, 145, 200, 240), radius=14, width=2)

        def button(y: int, action: str, label: str,
                   accent: tuple[int, int, int], enabled: bool = True,
                   *, x: int | None = None,
                   width: int | None = None) -> None:
            rect = pygame.Rect(panel.x + 130 if x is None else x, y,
                               panel.width - 260 if width is None else width, 46)
            self.lan_buttons.append((rect, action))
            hovered = enabled and rect.collidepoint(pygame.mouse.get_pos())
            fill = ((30, 42, 54, 245) if hovered else (17, 22, 30, 235))
            pygame.draw.rect(surface, fill, rect, border_radius=9)
            border = accent if enabled else (60, 66, 76)
            pygame.draw.rect(surface, border, rect, width=2, border_radius=9)
            self.blit_text(surface, label, rect.center, 19,
                           accent if enabled else (105, 112, 124), True,
                           align="center")

        def player_list(y: int) -> int:
            self.blit_text(surface, self.tx("lan_players_label"),
                           (panel.x + 48, y), 11, (135, 150, 170))
            y += 22
            roster = (self.lan_roster_entries()
                      if self.net_role == "host" else self.lan_roster)
            if not roster:
                roster = [{"id": self.net_id, "name": self.net_name,
                           "color": list(self.net_color)}]
            for entry in roster:
                color = tuple(entry.get("color", (200, 210, 230)))
                rgb = (int(color[0] * 255), int(color[1] * 255),
                       int(color[2] * 255))
                pygame.draw.rect(surface, rgb,
                                 pygame.Rect(panel.x + 48, y + 5, 9, 9),
                                 border_radius=2)
                label = str(entry.get("name", self.tx("lan_player_default")))
                if int(entry.get("id", -1)) == 0:
                    label += self.tx("lan_host_suffix")
                self.blit_text(surface, label, (panel.x + 68, y), 15,
                               (228, 235, 246))
                y += 24
            return y

        if self.lan_mode == "menu":
            self.blit_text(surface,
                           self.tx("lan_address", ip=self.lan_ip, port=LAN_PORT),
                           (w // 2, panel.y + 36), 16, (255, 210, 110), True,
                           align="center")
            self.blit_text(surface, self.tx("lan_menu_help"),
                           (w // 2, panel.y + 72), 13, (165, 180, 198),
                           align="center")
            button(panel.y + 130, "host", self.tx("lan_host"), (120, 225, 160))
            button(panel.y + 190, "join", self.tx("lan_join"), (115, 190, 245))
            button(panel.y + 250, "back", self.tx("lan_back_menu"),
                   (190, 200, 215))
            self.blit_text(surface, self.tx("lan_menu_keys"),
                           (w // 2, panel.bottom - 38), 12, (150, 165, 185),
                           align="center")
        elif self.lan_mode == "host":
            self.blit_text(surface,
                           self.tx("lan_your_ip_value", ip=self.lan_ip,
                                   port=LAN_PORT),
                           (w // 2, panel.y + 28), 20, (255, 208, 92), True,
                           align="center")
            self.blit_text(surface, self.tx("lan_host_help"),
                           (w // 2, panel.y + 56), 12, (155, 175, 198),
                           align="center")
            player_list(panel.y + 92)
            button(panel.y + 268, "mode",
                   self.tx("lan_mode",
                           mode=self.mode_name(self.game_mode).upper()),
                   MODE_MENU_COLORS[self.game_mode])
            button(panel.bottom - 116, "start", self.tx("lan_start"),
                   (120, 225, 160))
            button(panel.bottom - 58, "back", self.tx("lan_stop_hosting"),
                   (225, 140, 120))
            self.blit_text(surface,
                           self.tx("lan_host_keys",
                                   difficulty=self.difficulty_name(
                                       self.difficulty)),
                           (w // 2, panel.y + 326), 12, (150, 165, 185),
                           align="center")
        elif self.lan_mode == "join":
            self.blit_text(surface, self.tx("lan_ip_label"),
                           (panel.x + 48, panel.y + 46), 11, (135, 150, 170))
            field = pygame.Rect(panel.x + 48, panel.y + 66, panel.width - 96, 54)
            pygame.draw.rect(surface, (20, 27, 36, 245), field, border_radius=8)
            pygame.draw.rect(surface, (95, 165, 215, 240), field, width=2,
                             border_radius=8)
            text = self.lan_ip_text or "127.0.0.1"
            self.blit_text(surface, text, (field.x + 16, field.y + 14), 22,
                           (235, 242, 252), True)
            if int(time.monotonic() * 2) % 2 == 0:
                cursor_x = field.x + 18 + self.fonts.text(
                    text, 22, (235, 242, 252), True).get_width()
                pygame.draw.line(surface, (235, 242, 252),
                                 (cursor_x, field.y + 14),
                                 (cursor_x, field.y + 40), 2)
            self.blit_text(surface,
                           self.tx("lan_typing_help", port=LAN_PORT),
                           (panel.x + 48, panel.y + 132), 12, (150, 168, 188))
            if self.lan_scan_results:
                y = panel.y + 172
                for ip, name, mode, difficulty in self.lan_scan_results[:4]:
                    label = self.tx("lan_found", name=name, ip=ip,
                                    mode=self.mode_name(mode),
                                    difficulty=self.difficulty_name(difficulty))
                    rect = pygame.Rect(panel.x + 48, y, panel.width - 96, 24)
                    hover = rect.collidepoint(pygame.mouse.get_pos())
                    fill = (30, 42, 54, 245) if hover else (17, 22, 30, 235)
                    pygame.draw.rect(surface, fill, rect, border_radius=6)
                    pygame.draw.rect(surface, (75, 145, 200, 240), rect, width=2,
                                     border_radius=6)
                    self.blit_text(surface, label, (panel.x + 68, y + 4), 13,
                                   (228, 235, 246))
                    y += 30
            # Fixed row below the scan results (max four rows end at y+286),
            # so CONNECT/FIND/BACK can never overlap each other or the list.
            button_y = panel.bottom - 160
            button(button_y, "connect", self.tx("lan_connect"),
                   (120, 225, 160), x=panel.x + 48, width=180)
            button(button_y, "find", self.tx("lan_find"),
                   (115, 190, 245), x=panel.x + 246, width=210)
            button(button_y, "back", self.tx("lan_back"),
                   (190, 200, 215), x=panel.x + 474, width=178)
            self.blit_text(surface, self.tx("lan_join_keys"),
                           (w // 2, panel.bottom - 38), 12, (150, 165, 185),
                           align="center")
        elif self.lan_mode == "connecting":
            self.blit_text(surface, self.tx("lan_connecting") + "...",
                           (w // 2, panel.y + 120),
                           32, (235, 245, 255), True, align="center")
            self.blit_text(surface, f"{self.lan_ip_text}:{LAN_PORT}",
                           (w // 2, panel.y + 172), 18, (255, 210, 110),
                           align="center")
            self.blit_text(surface, self.tx("lan_waiting_host"),
                           (w // 2, panel.y + 214), 13, (165, 185, 205),
                           align="center")
            button(panel.bottom - 96, "cancel", self.tx("lan_cancel"),
                   (225, 140, 120))
        elif self.lan_mode == "lobby":
            self.blit_text(surface, self.tx("lan_connected"),
                           (w // 2, panel.y + 36), 28,
                           (120, 230, 160), True, align="center")
            self.blit_text(surface, self.tx("lan_waiting_start"),
                           (w // 2, panel.y + 76), 14, (180, 195, 212),
                           align="center")
            self.blit_text(surface,
                           self.tx("lan_host_mode",
                                   mode=self.mode_name(
                                       self.lan_room_mode).upper(),
                                   difficulty=self.difficulty_name(
                                       self.lan_room_difficulty)),
                           (w // 2, panel.y + 104), 13,
                           MODE_MENU_COLORS[self.lan_room_mode], True,
                           align="center")
            player_list(panel.y + 136)
            button(panel.bottom - 96, "leave", self.tx("lan_leave"),
                   (225, 140, 120))

        if self.lan_message:
            self.blit_text(surface, self.lan_message,
                           (w // 2, panel.bottom + 16), 13,
                           self.lan_message_color, align="center")

    def draw_confirm(self, surface: pygame.Surface) -> None:
        """Modal yes/no prompt for new-game and clear-save actions."""
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((3, 5, 8, 200))
        surface.blit(overlay, (0, 0))

        if self.confirm_action == "new_game":
            title = self.tx("confirm_new_title")
            lines = (self.tx("confirm_new_line1"),
                     self.tx("confirm_new_line2"))
            confirm_label = self.tx("confirm_new_action")
            confirm_color = (225, 130, 120)
        else:
            title = self.tx("confirm_clear_title")
            lines = (self.tx("confirm_clear_line1"),
                     self.tx("confirm_clear_line2"))
            confirm_label = self.tx("confirm_clear_action")
            confirm_color = (235, 170, 90)

        panel = pygame.Rect(w // 2 - 290, h // 2 - 135, 580, 270)
        self.panel(surface, panel, fill=(15, 19, 26, 250),
                   border=confirm_color + (255,), radius=14, width=2)
        self.blit_text(surface, title, (w // 2, panel.y + 28), 27,
                       (245, 248, 255), True, align="center")
        y = panel.y + 86
        for line in lines:
            self.blit_text(surface, line, (w // 2, y), 13, (178, 188, 202),
                           align="center")
            y += 24

        yes_rect = pygame.Rect(w // 2 - 260, panel.bottom - 76, 250, 48)
        no_rect = pygame.Rect(w // 2 + 10, panel.bottom - 76, 250, 48)
        self.confirm_buttons = [(yes_rect, "confirm"), (no_rect, "cancel")]
        mouse_pos = pygame.mouse.get_pos()

        for rect, action in self.confirm_buttons:
            hovered = rect.collidepoint(mouse_pos)
            if action == "confirm":
                border = confirm_color
                fill = (48, 30, 26, 245) if hovered else (30, 20, 19, 240)
                color = confirm_color
            else:
                border = (110, 130, 155)
                fill = (30, 38, 48, 245) if hovered else (18, 24, 31, 240)
                color = (185, 198, 215)
            pygame.draw.rect(surface, fill, rect, border_radius=9)
            pygame.draw.rect(surface, border, rect, width=2, border_radius=9)
            label = (confirm_label if action == "confirm"
                     else self.tx("confirm_no"))
            self.blit_text(surface, label, rect.center, 18, color, True,
                           align="center")

    def draw_death(self, surface: pygame.Surface) -> None:
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((40, 4, 4, 150))
        surface.blit(overlay, (0, 0))
        title = self.tx("headshot_title") if self.last_death_headshot else self.tx("eliminated")
        self.blit_text(surface, title, (w // 2, h // 2 - 86), 52,
                       (255, 95, 85), True, align="center")
        if self.last_killer:
            self.blit_text(surface, self.tx("by", killer=self.last_killer,
                                            victim=self.player_name),
                           (w // 2, h // 2 - 30), 18,
                           (240, 200, 190), align="center")
        self.blit_text(surface, self.tx("respawning_in", time=max(0.0, self.death_timer)),
                       (w // 2, h // 2 + 8), 18, (240, 220, 220), align="center")
        self.blit_text(surface, self.tx("balance_kept", money=f"{self.money:,}"),
                       (w // 2, h // 2 + 44), 12, (205, 175, 175), align="center")
        self.blit_text(surface, self.tx("enter_respawn"),
                       (w // 2, h // 2 + 72), 11, (180, 160, 160), align="center")

    def draw_damage_overlay(self, surface: pygame.Surface) -> None:
        """Red screen edge that flashes when the player is hit."""
        if self.damage_flash <= 0.0:
            return
        alpha = int(170 * clamp(self.damage_flash / 0.6, 0.0, 1.0))
        pygame.draw.rect(surface, (190, 25, 20, alpha),
                         pygame.Rect(0, 0, self.win_w, self.win_h), width=80)

    def draw_settings(self, surface: pygame.Surface) -> None:
        """Settings overlay: language, volume slider and mute toggle."""
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((4, 6, 9, 180))
        surface.blit(overlay, (0, 0))

        panel = pygame.Rect(w // 2 - 240, h // 2 - 170, 480, 340)
        self.panel(surface, panel, fill=(13, 17, 24, 245),
                   border=(150, 175, 225, 240), radius=14, width=2)

        self.blit_text(surface, self.tx("settings_title"), (w // 2, h // 2 - 140), 28,
                       (240, 245, 255), True, align="center")

        mouse_pos = pygame.mouse.get_pos()

        # --- Language toggle ---
        self.blit_text(surface, self.tx("language"),
                       (panel.x + 28, h // 2 - 82), 13, (150, 165, 185),
                       align="midleft")
        lang_btn = pygame.Rect(panel.right - 200, h // 2 - 96, 172, 30)
        self.settings_buttons.append((lang_btn, "lang"))
        hovered = lang_btn.collidepoint(mouse_pos)
        fill = (30, 42, 52, 245) if hovered else (18, 24, 33, 235)
        pygame.draw.rect(surface, fill, lang_btn, border_radius=8)
        pygame.draw.rect(surface, (100, 150, 210, 230) if hovered else (60, 72, 88),
                         lang_btn, width=1, border_radius=8)
        lang_label = self.tx("lang_english") if self.lang == "en" else self.tx("lang_chinese")
        self.blit_text(surface, lang_label, lang_btn.center, 14,
                       (245, 248, 255), True, align="center")

        # --- Volume slider ---
        self.blit_text(surface, self.tx("volume"),
                       (panel.x + 28, h // 2 - 28), 13, (150, 165, 185),
                       align="midleft")
        slider = pygame.Rect(panel.x + 120, h // 2 - 36, 240, 16)
        self.settings_volume_rect = slider
        pygame.draw.rect(surface, (30, 38, 50, 235), slider, border_radius=8)
        vol_ratio = self.config.volume
        fill_w = max(4, int(slider.width * vol_ratio))
        vol_color = (110, 190, 255, 255) if not self.config.muted else (80, 80, 90)
        pygame.draw.rect(surface, vol_color,
                         pygame.Rect(slider.x, slider.y, fill_w, slider.height),
                         border_radius=8)
        # Knob.
        knob_x = slider.x + fill_w
        pygame.draw.circle(surface, (240, 245, 255), (knob_x, slider.centery), 8)
        pygame.draw.circle(surface, (120, 170, 220), (knob_x, slider.centery), 8, width=2)
        vol_pct = f"{int(vol_ratio * 100)}%"
        self.blit_text(surface, vol_pct, (slider.right + 12, h // 2 - 28), 13,
                       (200, 215, 230), align="midleft")

        # --- Mute toggle ---
        mute_btn = pygame.Rect(panel.x + 120, h // 2 + 6, 140, 30)
        self.settings_buttons.append((mute_btn, "mute"))
        hovered = mute_btn.collidepoint(mouse_pos)
        muted = self.config.muted
        if muted:
            fill = (52, 30, 30, 245)
            border = (210, 100, 90)
            label = self.tx("unmute")
            color = (230, 130, 120)
        else:
            fill = (30, 42, 52, 245) if hovered else (18, 24, 33, 235)
            border = (100, 150, 210, 230) if hovered else (60, 72, 88)
            label = self.tx("mute")
            color = (245, 248, 255)
        pygame.draw.rect(surface, fill, mute_btn, border_radius=8)
        pygame.draw.rect(surface, border, mute_btn, width=1, border_radius=8)
        self.blit_text(surface, label, mute_btn.center, 14, color, True,
                       align="center")

        # --- Player name ---
        self.blit_text(surface, self.tx("player_name"),
                       (panel.x + 28, h // 2 + 64), 13, (150, 165, 185),
                       align="midleft")
        name_btn = pygame.Rect(panel.x + 120, h // 2 + 48, 240, 32)
        self.settings_name_rect = name_btn
        self.settings_buttons.append((name_btn, "name"))
        hovered = name_btn.collidepoint(mouse_pos)
        pygame.draw.rect(surface, (30, 42, 52, 245) if (hovered or self.name_editing)
                         else (18, 24, 33, 235), name_btn, border_radius=8)
        border = ((110, 190, 235, 240) if self.name_editing else
                  (100, 150, 210, 230) if hovered else (60, 72, 88))
        pygame.draw.rect(surface, border, name_btn, width=1, border_radius=8)
        shown = self.name_buffer if self.name_editing else self.player_name
        self.blit_text(surface, shown, (name_btn.x + 12, name_btn.centery), 15,
                       (235, 242, 252), True, align="midleft")
        if self.name_editing and int(time.monotonic() * 2) % 2 == 0:
            cursor_x = (name_btn.x + 14 + self.fonts.text(
                shown, 15, (235, 242, 252), True).get_width())
            pygame.draw.line(surface, (235, 242, 252),
                             (cursor_x, name_btn.y + 7),
                             (cursor_x, name_btn.bottom - 7), 2)
        self.blit_text(surface, self.tx("name_hint"),
                       (panel.x + 28, h // 2 + 92), 10, (130, 148, 168))

        # --- Back button ---
        back_btn = pygame.Rect(panel.centerx - 90, panel.bottom - 60, 180, 38)
        self.settings_buttons.append((back_btn, "back"))
        hovered = back_btn.collidepoint(mouse_pos)
        fill = (26, 36, 46, 240) if hovered else (14, 19, 26, 225)
        pygame.draw.rect(surface, fill, back_btn, border_radius=9)
        pygame.draw.rect(surface, (110, 160, 210) if hovered else (62, 72, 84),
                         back_btn, width=2, border_radius=9)
        self.blit_text(surface, self.tx("settings_close"), back_btn.center, 16,
                       (190, 205, 220), True, align="center")

    def draw_pause(self, surface: pygame.Surface) -> None:
        w, h = self.win_w, self.win_h
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((4, 6, 9, 170))
        surface.blit(overlay, (0, 0))

        panel = pygame.Rect(w // 2 - 230, h // 2 - 150, 460, 300)
        self.panel(surface, panel, fill=(13, 17, 24, 245),
                   border=(80, 140, 190, 240), radius=12, width=2)
        self.blit_text(surface, self.tx("paused"), (w // 2, h // 2 - 118), 32,
                       (240, 245, 255), True, align="center")
        self.blit_text(surface,
                       f"{self.mode_name(self.game_mode)}   -   "
                       f"{self.difficulty_name(self.difficulty)}",
                       (w // 2, h // 2 - 82), 12, (155, 178, 205),
                       align="center")
        self.blit_text(surface, self.tx("esc_resume"), (w // 2, h // 2 - 46), 16,
                       (190, 205, 220), align="center")
        self.blit_text(surface, self.tx("m_main_menu"), (w // 2, h // 2 - 12), 16,
                       (190, 205, 220), align="center")
        self.blit_text(surface, self.tx("s_settings"), (w // 2, h // 2 + 22), 16,
                       (190, 205, 220), align="center")
        self.blit_text(surface, self.tx("q_quit_save"), (w // 2, h // 2 + 56), 16,
                       (190, 205, 220), align="center")
        if self.lan_session:
            self.blit_text(surface, self.tx("lan_paused_hint"),
                           (w // 2, h // 2 + 100), 11,
                           (255, 210, 120), align="center")
        else:
            self.blit_text(surface, self.tx("autosave_hint"),
                           (w // 2, h // 2 + 100), 11, (140, 150, 165),
                           align="center")

    # -- lifecycle ---------------------------------------------------------

    def run(self) -> None:
        try:
            while self.running:
                dt = min(self.clock.tick(120) / 1000.0, 0.05)
                self.handle_events()
                self.update(dt)
                self.render()
                pygame.display.flip()
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        if self._shutdown_done:
            return
        self._shutdown_done = True
        try:
            self.abort_net()
        except Exception:
            pass
        try:
            pygame.event.set_grab(False)
            pygame.mouse.set_visible(True)
        except Exception:
            pass
        try:
            # Do not recreate savegame.json when the player cleared the save
            # and quit from the menu without starting a run.
            if self.has_save or self.ui_state != "menu":
                self.save_game(quiet=True)
                print("[FPS Arena] Progress saved to", SAVE_FILE)
        except Exception as exc:
            print("[FPS Arena] Auto-save failed:", exc)
        try:
            self.config.save()
        except Exception:
            pass
        try:
            pygame.quit()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("[FPS Arena] Starting... (ENTER continues, B opens the shop, ESC pauses)")
    try:
        game = Game()
    except Exception as exc:
        print("[FPS Arena] Could not start the game:", exc)
        print("           Make sure Pygame and PyOpenGL are installed:")
        print("           pip install -r requirements.txt")
        sys.exit(1)
    try:
        game.run()
    except Exception:
        # The window is already closed by run()'s finally block; keep the
        # traceback visible but exit with a clean status instead of a raw
        # unhandled-exception dump.
        traceback.print_exc()
        print("[FPS Arena] The game stopped unexpectedly (see the traceback above).")
        sys.exit(1)


if __name__ == "__main__":
    main()
