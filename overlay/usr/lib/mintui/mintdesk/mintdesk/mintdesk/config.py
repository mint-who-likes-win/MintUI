"""MintUI Desk —— 配置与常量。"""
import json
import os
from pathlib import Path

APP = "MintUI Desk"
RELEASE = "MintUI 1.0 Pro Debian 13"
CODENAME = "Start Pro"
DESK_VERSION = "1.0-d13"

HOME = Path(os.environ.get("HOME") or "/root")
CONF_PATH = Path(os.environ.get("MINTDESK_CONF") or (HOME / ".config" / "mintui" / "desk.json"))
RUN_DIR = Path("/tmp/mintdesk")

DATA_DIR = Path(os.environ.get("MINTDESK_DATA") or "/usr/share/mintui/desk")
WALLPAPER = "/usr/share/mintui/wallpaper/mintui-start-pro.png"

DEFAULT = {
    "panel": {"height": 36, "hide_on_fullscreen": True},
    "dock": {
        "enabled": True,
        "autohide": False,
        "apps": [
            "org.gnome.Nautilus",
            "org.gnome.Terminal",
            "org.gnome.Settings",
            "org.gnome.TextEditor",
        ],
    },
    "accent": "#3ce89b",
    "clock_24h": True,
    "show_seconds": False,
    "launcher_categories": True,
}


def _merge(base, extra):
    out = dict(base)
    for key, val in extra.items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], val)
        else:
            out[key] = val
    return out


def load():
    cfg = dict(DEFAULT)
    try:
        if CONF_PATH.exists():
            cfg = _merge(cfg, json.loads(CONF_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save(cfg):
    try:
        CONF_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONF_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
