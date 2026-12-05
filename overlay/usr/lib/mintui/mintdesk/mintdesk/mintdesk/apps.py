"""MintUI Desk —— 应用目录：枚举 .desktop、分类、搜索、启动、使用记录。"""
import json

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, Gtk

from . import config

CATS = [
    ("all", "全部"),
    ("freq", "常用"),
    ("net", "网络"),
    ("media", "影音"),
    ("tool", "工具"),
    ("game", "游戏"),
    ("sys", "系统"),
]

_CAT_MAP = {
    "net": ("Network", "WebBrowser"),
    "media": ("AudioVideo", "Audio", "Video", "Graphics"),
    "tool": ("Utility", "Development", "Office", "TextEditor"),
    "game": ("Game",),
    "sys": ("System", "Settings", "Administration"),
}


def recents_path():
    return config.HOME / ".config" / "mintui" / "recents.json"


def load_recents():
    try:
        return json.loads(recents_path().read_text(encoding="utf-8"))
    except Exception:
        return []


def push_recent(app_id):
    items = load_recents()
    items = [i for i in items if i != app_id]
    items.insert(0, app_id)
    try:
        recents_path().parent.mkdir(parents=True, exist_ok=True)
        recents_path().write_text(json.dumps(items[:24], ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def all_apps():
    found = []
    seen = set()
    try:
        infos = Gio.AppInfo.get_all()
    except Exception:
        infos = []
    for info in infos:
        try:
            if not info.should_show():
                continue
            ident = info.get_id() or ""
            if ident and ident in seen:
                continue
            name = (info.get_display_name() or info.get_name() or "").strip()
            if not name:
                continue
            seen.add(ident)
            found.append(info)
        except Exception:
            continue
    found.sort(key=lambda a: (a.get_display_name() or a.get_name() or "").lower())
    return found


def ident(info):
    try:
        return info.get_id() or ""
    except Exception:
        return ""


def name(info):
    try:
        return (info.get_display_name() or info.get_name() or "").strip()
    except Exception:
        return ""


def categories(info):
    try:
        raw = info.get_categories() or ""
    except Exception:
        raw = ""
    return [c for c in raw.split(";") if c]


def cat_key(info):
    cats = categories(info)
    for key, names in _CAT_MAP.items():
        for c in cats:
            if c in names:
                return key
    return "tool"


def matches(info, query):
    if not query:
        return True
    q = query.strip().lower()
    fields = [name(info)]
    try:
        fields.append(info.get_executable() or "")
    except Exception:
        pass
    try:
        fields.append(" ".join(info.get_keywords() or []))
    except Exception:
        pass
    fields.append(ident(info))
    return any(q in f.lower() for f in fields)


def filtered(query="", category="all"):
    items = all_apps()
    if category == "freq":
        order = load_recents()
        index = {appid: i for i, appid in enumerate(order)}
        items = [a for a in items if ident(a) in index]
        items.sort(key=lambda a: index.get(ident(a), 999))
        items = [a for a in items if matches(a, query)]
        return items
    if category != "all":
        items = [a for a in items if cat_key(a) == category]
    return [a for a in items if matches(a, query)]


def icon_paint(image, info, size=32):
    try:
        gicon = info.get_icon()
        if gicon is not None:
            image.set_from_gicon(gicon, size)
            return
    except Exception:
        pass
    try:
        image.set_from_icon_name("application-x-executable-symbolic", size)
    except Exception:
        pass


def launch(info):
    """启动一个应用；把使用记录写进 recents，dock 用它显示运行点。"""
    ok = False
    try:
        ctx = Gdk.Display.get_default().get_app_launch_context()
        info.launch([], ctx)
        ok = True
    except Exception:
        try:
            info.launch([], None)
            ok = True
        except Exception:
            ok = False
    if ok:
        push_recent(ident(info))
    return ok


def find_by_id(appid):
    for info in all_apps():
        if ident(info) == appid:
            return info
    try:
        return Gio.DesktopAppInfo.new(appid + ".desktop")
    except Exception:
        return None


def open_settings_page(section=None):
    """设置入口：优先自研设置中心，退到 GNOME 控制中心。"""
    for cmd in ("mintui-settings", "gnome-control-center"):
        if _which(cmd):
            return _spawn(cmd, section)
    return False


def _which(name):
    import shutil

    return shutil.which(name) is not None


def _spawn(cmd, section=None):
    import subprocess

    try:
        args = [cmd]
        if section:
            args.append(section)
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except Exception:
        return False
