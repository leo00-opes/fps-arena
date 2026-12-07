"""Application configuration for FPS Arena.

Stores language preference, master volume and mute state in ``config.json``
next to the game executable. The file is read at startup and written back
whenever a setting changes. Missing or invalid values silently fall back to
safe defaults so the game always starts.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

GAME_DIR = Path(__file__).resolve().parent
CONFIG_FILE = GAME_DIR / "config.json"

DEFAULT_LANGUAGE = "en"
DEFAULT_VOLUME = 0.55
DEFAULT_MUTED = False
DEFAULT_PLAYER_NAME = "PLAYER"
PLAYER_NAME_MAX_LENGTH = 16

VALID_LANGUAGES = ("en", "zh")


class ConfigManager:
    """Load, persist and expose user-configurable settings.

    The manager keeps an in-memory copy of the settings so callers never
    touch the disk on the hot path. ``save`` is called explicitly whenever
    a value changes.
    """

    def __init__(self, path: Path = CONFIG_FILE) -> None:
        self.path = path
        self.language = DEFAULT_LANGUAGE
        self.volume = DEFAULT_VOLUME
        self.muted = DEFAULT_MUTED
        self.player_name = DEFAULT_PLAYER_NAME
        self.load()

    @staticmethod
    def _sanitize_name(value: object) -> str:
        """Keep a display name short, printable and single-line."""
        if not isinstance(value, str):
            return DEFAULT_PLAYER_NAME
        name = " ".join(value.strip().split())
        if not name:
            return DEFAULT_PLAYER_NAME
        name = name[:PLAYER_NAME_MAX_LENGTH]
        if any(not ch.isprintable() for ch in name):
            return DEFAULT_PLAYER_NAME
        return name

    # -- disk ----------------------------------------------------------------

    def load(self) -> None:
        """Read ``config.json`` and populate fields, falling back on errors."""
        if not self.path.exists():
            self._apply_defaults()
            return
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, json.JSONDecodeError):
            self._apply_defaults()
            return
        if not isinstance(data, dict):
            self._apply_defaults()
            return

        lang = data.get("language", DEFAULT_LANGUAGE)
        self.language = lang if lang in VALID_LANGUAGES else DEFAULT_LANGUAGE

        vol = data.get("volume", DEFAULT_VOLUME)
        if isinstance(vol, bool) or not isinstance(vol, (int, float)):
            self.volume = DEFAULT_VOLUME
        else:
            self.volume = max(0.0, min(1.0, float(vol)))

        muted = data.get("muted", DEFAULT_MUTED)
        self.muted = bool(muted) if isinstance(muted, bool) else DEFAULT_MUTED
        self.player_name = self._sanitize_name(data.get("player_name"))

    def save(self) -> None:
        """Write the current settings back to ``config.json`` atomically."""
        data: Dict[str, Any] = {
            "language": self.language,
            "volume": round(self.volume, 4),
            "muted": self.muted,
            "player_name": self.player_name,
        }
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            # Non-fatal: settings stay in memory for this session.
            pass

    # -- mutators ------------------------------------------------------------

    def set_language(self, lang: str) -> None:
        if lang in VALID_LANGUAGES:
            self.language = lang
            self.save()

    def set_volume(self, vol: float) -> None:
        self.volume = max(0.0, min(1.0, float(vol)))
        self.save()

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)
        self.save()

    def toggle_muted(self) -> bool:
        self.muted = not self.muted
        self.save()
        return self.muted

    # -- helpers -------------------------------------------------------------

    def set_player_name(self, name: str) -> None:
        """Persist *name* after sanitising it; invalid names restore the default."""
        self.player_name = self._sanitize_name(name)
        self.save()

    def _apply_defaults(self) -> None:
        self.language = DEFAULT_LANGUAGE
        self.volume = DEFAULT_VOLUME
        self.muted = DEFAULT_MUTED
        self.player_name = DEFAULT_PLAYER_NAME

    @property
    def effective_volume(self) -> float:
        """Return 0 when muted, otherwise the stored volume."""
        return 0.0 if self.muted else self.volume
