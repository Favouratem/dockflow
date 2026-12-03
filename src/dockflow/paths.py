"""Where DockFlow finds its assets and keeps per-user data."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def asset_dir() -> Path:
    """The assets folder: next to the repository root, or inside a PyInstaller bundle."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle) / "assets"
    return Path(__file__).resolve().parents[2] / "assets"


def user_data_dir() -> Path:
    """Folder for settings.json, highscores.json and game logs.

    DOCKFLOW_USER_DATA overrides it (used by the tests); otherwise %APPDATA%\\DockFlow on
    Windows and ~/.dockflow elsewhere.
    """
    override = os.environ.get("DOCKFLOW_USER_DATA")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    if sys.platform == "win32" and appdata:
        return Path(appdata) / "DockFlow"
    return Path.home() / ".dockflow"
