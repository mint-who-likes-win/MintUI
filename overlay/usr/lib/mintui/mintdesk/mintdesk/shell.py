#!/usr/bin/env python3
"""MintUI Desk —— 桌面壳主进程：顶栏 + dock + 开始菜单 + 系统菜单。

一个进程开多个 layer 表面，状态共享，退出即整壳退出。
"""
import math
import os
import re
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from . import apps, config, layer, theme  # noqa: E402

WDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
LOCK_FILE = "/tmp/mintdesk/shell.lock"


def run(cmd, timeout=3):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (p.stdout or "").strip()
    except Exception:
        return ""


def spawn(cmdlist):
    try:
        subprocess.Popen(list(cmdlist), stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


def which(name):
    import shutil

    return shutil.which(name)


class Mark(Gtk.DrawingArea):
    """自绘的薄荷菱形标记，代替贴图 logo。"""

    def __init__(self, size=11, color=theme.TOKEN["accent"]):
        super().__init__()
        self.set_size_request(size, size)
        self.color = color
        self.connect("draw", self._draw)

    def _draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        r, g, b = theme._rgb(self.color)
        cr.set_source_rgba(r / 255, g / 255, b / 255, 1.0)
        rad = 3
        cr.new_sub_path()
        cr.arc(w - rad, rad, rad, -math.pi / 2, 0)
        cr.arc(w - rad, h - rad, rad, 0, math.pi / 2)
        cr.arc(rad, h - rad, rad, math.pi / 2, math.pi)
        cr.arc(rad, rad, rad, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.fill()
        return False


def flat_button(cls="panel-btn"):
    b = Gtk.Button()
    b.set_relief(Gtk.ReliefStyle.NONE)
    b.set_can_focus(False)
    b.get_style_context().add_class(cls)
    return b


class Panel(Gtk.Window):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell
        self.cfg = shell.cfg
        h = int(self.cfg["panel"]["height"])
        self.get_style_context().add_class("panel")
        layer.surface(self, "top", ("top", "left", "right"), height=h,
                      exclusive=h, namespace="mintui-panel")

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        bar.set_margin_start(4)
        bar.set_margin_end(6)
        self.add(bar)

        start = flat_button("start-btn")
        inner = Gtk.Box(spacing=7)
        inner.pack_start(Mark(11, theme.TOKEN["accent"]), False, False, 0)
        title = Gtk.Label(label="MintUI")
        title.set_markup('<span weight="600" size="small">MintUI</span>')
        inner.pack_start(title, False, False, 0)
        start.add(inner)
        start.connect("clicked", lambda *_: self.shell.toggle_launcher())
        bar.pack_start(start, False, False, 0)

        bar.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 6)

        self.clock = Gtk.Label()
        self.clock.get_style_context().add_class("panel-clock")
        self.date = Gtk.Label()
        self.date.get_style_context().add_class("panel-date")
        centre = Gtk.Box(spacing=8)
        centre.set_halign(Gtk.Align.CENTER)
        centre.pack_start(self.clock, False, False, 0)
        centre.pack_start(self.date, False, False, 0)
        bar.pack_start(centre, True, True, 0)

        self.tray_labels = {}
        self.batt_btn = self.tray("battery-good-symbolic", "", "电池", lambda: self.shell.popup("battery"))
        self.net_btn = self.tray("network-wireless-symbolic", "", "网络", lambda: self.shell.popup("network"))
        self.vol_btn = self.tray("audio-volume-high-symbolic", "", "音量", lambda: self.shell.popup("volume"))
        for b in (self.batt_btn, self.net_btn, self.vol_btn):
            bar.pack_end(b, False, False, 0)

        self.menu_btn = self.tray("open-menu-symbolic", "", "菜单", lambda: self.shell.popup("menu"))
        bar.pack_end(self.menu_btn, False, False, 0)

        self.tick()
        GLib.timeout_add_seconds(15, self.tick)
        self.connect("destroy", Gtk.main_quit)

    def tray(self, icon, text, tip, action):
        b = flat_button("panel-btn")
        box = Gtk.Box(spacing=5)
        img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU)
        img.set_pixel_size(15)
        box.pack_start(img, False, False, 0)
        lb = Gtk.Label(label=text)
        lb.get_style_context().add_class("tray-label")
        box.pack_start(lb, False, False, 0)
        b.add(box)
        b.set_tooltip_text(tip)
        b.connect("clicked", lambda *_: action())
        self.tray_labels[tip] = lb
        return b

    def tick(self):
        now = time.localtime()
        self.clock.set_text(time.strftime("%H:%M", now))
        self.date.set_text("%d月%d日 %s" % (now.tm_mon, now.tm_mday, WDAY[now.tm_wday]))
        self.paint_battery()
        self.paint_volume()
        return True

    def paint_battery(self):
        lb = self.tray_labels.get("电池")
        cap, status = battery_state()
        if cap is None:
            lb.set_text("—")
            return
        mark = "⚡" if "Charg" in (status or "") else ""
        lb.set_text("%s%d%%" % (mark, cap))
        ctx = lb.get_style_context()
        if cap <= 20 and "Discharg" in (status or ""):
            ctx.add_class("batt-low")
        else:
            ctx.remove_class("batt-low")

    def paint_volume(self):
        lb = self.tray_labels.get("音量")
        vol, muted = volume_state()
        lb.set_text("静音" if muted else ("%d%%" % vol if vol is not None else "—"))


def battery_state():
    base = "/sys/class/power_supply"
    try:
        names = os.listdir(base)
    except Exception:
        return None, None
    for n in names:
        d = os.path.join(base, n)
        try:
            if open(os.path.join(d, "type")).read().strip() != "Battery":
                continue
            cap = int(open(os.path.join(d, "capacity")).read().strip())
            status = open(os.path.join(d, "status")).read().strip()
            return cap, status
        except Exception:
            continue
    return None, None


def volume_state():
    out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if not out:
        return None, False
    muted = "MUTED" in out
    m = re.search(r"Volume:\s*([0-9.]+)", out)
    vol = int(round(float(m.group(1)) * 100)) if m else None
    return vol, muted


class Dock(Gtk.Window):
    def __init__(self, shell):
        super().__init__()
        self.shell = shell
        self.cfg = shell.cfg
        h = int(theme.TOKEN["dock_h"])
        self.get_style_context().add_class("dock")
        layer.surface(self, "bottom", ("bottom",), height=h, exclusive=h,
                      namespace="mintui-dock", margins={"bottom": 8})
        box = Gtk.Box(spacing=4)
        box.set_margin_top(6)
        box.set_margin_bottom(4)
        box.set_margin_start(8)
        box.set_margin_end(8)
        self.add(box)
        self.buttons = {}
        self.dots = {}
        self.infos = {}
        for appid in self.cfg["dock"]["apps"]:
            self.buttons[appid] = self.make_btn(box, appid)
        self.refresh_running()

    def make_btn(self, box, appid):
        info = apps.find_by_id(appid)
        b = flat_button("dock-btn")
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        img = Gtk.Image()
        if info is not None:
            apps.icon_paint(img, info, 30)
        else:
            img.set_from_icon_name("application-x-executable-symbolic", Gtk.IconSize.DND)
            img.set_pixel_size(30)
        vb.pack_start(img, False, False, 0)
        dot = Gtk.Label(label="●")
        dot.get_style_context().add_class("dock-running")
        dot.set_opacity(0.0)
        vb.pack_start(dot, False, False, 0)
        b.add(vb)
        b.set_tooltip_text(apps.name(info) if info is not None else appid)
        b.connect("clicked", lambda *_: self.launch(appid))
        box.pack_start(b, False, False, 0)
        self.dots[appid] = dot
        self.infos[appid] = info
        return b

    def launch(self, appid):
        info = self.infos.get(appid)
        if info is None:
            info = apps.find_by_id(appid)
            self.infos[appid] = info
        if info is not None and apps.launch(info):
            self.refresh_running()

    def refresh_running(self):
        recent = apps.load_recents()
        for appid, dot in self.dots.items():
            dot.set_opacity(1.0 if appid in recent[:8] else 0.0)


class Launcher(Gtk.Window):
    WIDTH = 720
    HEIGHT = 560

    def __init__(self, shell):
        super().__init__()
        self.shell = shell
        self.cat = "all"
        self.chips = {}
        self.visible = []
        self.get_style_context().add_class("launcher")
        self.set_size_request(self.WIDTH, self.HEIGHT)
        layer.surface(self, "overlay", (), width=self.WIDTH, height=self.HEIGHT,
                      namespace="mintui-launcher")
        self.set_position(Gtk.WindowPosition.CENTER)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_top(14)
        root.set_margin_bottom(12)
        root.set_margin_start(16)
        root.set_margin_end(16)
        self.add(root)

        head = Gtk.Box(spacing=10)
        head.pack_start(Mark(14, theme.TOKEN["accent"]), False, False, 0)
        t = Gtk.Label(label="应用")
        t.get_style_context().add_class("launcher-title")
        head.pack_start(t, False, False, 0)
        root.pack_start(head, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("搜索应用…")
        self.entry.get_style_context().add_class("search")
        self.entry.connect("changed", lambda *_: self.refilter())
        self.entry.connect("activate", lambda *_: self.launch_first())
        self.entry.connect("key-press-event", self.on_key)
        root.pack_start(self.entry, False, False, 0)

        chips = Gtk.Box(spacing=6)
        for key, label in apps.CATS:
            btn = Gtk.ToggleButton(label=label)
            btn.get_style_context().add_class("chip")
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.set_active(key == "all")
            btn.connect("clicked", self.on_chip, key)
            self.chips[key] = btn
            chips.pack_start(btn, False, False, 0)
        root.pack_start(chips, False, False, 0)

        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.connect("row-activated", self.on_row)
        sw.add(self.list)
        root.pack_start(sw, True, True, 0)

        self.status = Gtk.Label()
        self.status.get_style_context().add_class("appdesc")
        self.status.set_halign(Gtk.Align.START)
        root.pack_start(self.status, False, False, 0)

        self.connect("key-press-event", self.on_key)
        self.refilter()

    def on_chip(self, btn, key):
        self.cat = key
        for k, b in self.chips.items():
            b.set_active(k == key)
        self.refilter()

    def refilter(self):
        q = self.entry.get_text()
        for child in self.list.get_children():
            self.list.remove(child)
        items = apps.filtered(q, self.cat)
        self.visible = items[:120]
        for info in self.visible:
            self.list.add(self.make_row(info))
        self.list.show_all()
        self.status.set_text("%d 个应用" % len(items) if items else "没有匹配的应用")
        if self.list.get_children():
            self.list.select_row(self.list.get_children()[0])

    def make_row(self, info):
        row = Gtk.ListBoxRow()
        hb = Gtk.Box(spacing=12)
        hb.get_style_context().add_class("approw")
        hb.set_margin_top(1)
        img = Gtk.Image()
        apps.icon_paint(img, info, 34)
        hb.pack_start(img, False, False, 0)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        n = Gtk.Label(label=apps.name(info))
        n.set_halign(Gtk.Align.START)
        n.get_style_context().add_class("appname")
        vb.pack_start(n, False, False, 0)
        try:
            desc = info.get_description() or ""
        except Exception:
            desc = ""
        if desc:
            d = Gtk.Label(label=desc[:70])
            d.set_halign(Gtk.Align.START)
            d.get_style_context().add_class("appdesc")
            vb.pack_start(d, False, False, 0)
        hb.pack_start(vb, True, True, 0)
        row.add(hb)
        return row

    def on_row(self, lb, row):
        if row is None:
            return
        idx = row.get_index()
        if 0 <= idx < len(self.visible):
            apps.launch(self.visible[idx])
            self.hide()
            self.entry.set_text("")
            self.shell.dock.refresh_running()

    def launch_first(self):
        rows = self.list.get_children()
        if rows:
            self.on_row(self.list, rows[0])

    def on_key(self, widget, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def open(self):
        self.entry.set_text("")
        self.cat = "all"
        for k, b in self.chips.items():
            b.set_active(k == "all")
        self.refilter()
        self.show_all()
        self.present()
        self.entry.grab_focus()


class Popup(Gtk.Window):
    """右上角统一的弹出面板：音量 / 电池 / 网络 / 系统菜单共用。"""

    def __init__(self, shell):
        super().__init__()
        self.shell = shell
        self.get_style_context().add_class("popup")
        ph = int(shell.cfg["panel"]["height"])
        layer.surface(self, "overlay", ("top", "right"), namespace="mintui-popup",
                      margins={"top": ph + 6, "right": 8})
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.box.set_margin_top(10)
        self.box.set_margin_bottom(10)
        self.box.set_margin_start(10)
        self.box.set_margin_end(10)
        self.add(self.box)
        self._kind = None
        self.connect("key-press-event", self._key)

    def _key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def clear(self):
        for c in self.box.get_children():
            self.box.remove(c)

    def show_kind(self, kind):
        self.clear()
        builder = {
            "volume": self.build_volume,
            "battery": self.build_battery,
            "network": self.build_network,
            "menu": self.build_menu,
        }.get(kind)
        if not builder:
            return
        builder()
        self.box.show_all()
        self.show_all()
        self.present()
        self._kind = kind

    # --- 音量
    def build_volume(self):
        self.box.pack_start(self.head("音量"), False, False, 0)
        vol, muted = volume_state()
        row = Gtk.Box(spacing=8)
        icon = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic", Gtk.IconSize.MENU)
        row.pack_start(icon, False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        scale.set_value(vol if vol is not None else 50)
        scale.set_size_request(210, -1)
        scale.connect("value-changed", self._on_vol)
        row.pack_start(scale, True, True, 0)
        self.box.pack_start(row, False, False, 0)
        t = Gtk.Label(label="静音中" if muted else "拖动调整输出音量")
        t.get_style_context().add_class("appdesc")
        self.box.pack_start(t, False, False, 0)
        if muted:
            b = flat_button("menu-item")
            b.add(Gtk.Label(label="取消静音"))
            b.connect("clicked", lambda *_: (spawn(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"]),
                                             self.shell.panel.paint_volume(), self.hide()))
            self.box.pack_start(b, False, False, 0)

    def _on_vol(self, scale):
        val = int(scale.get_value())
        spawn(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%d%%" % val])
        self.shell.panel.paint_volume()

    # --- 电池
    def build_battery(self):
        cap, status = battery_state()
        self.box.pack_start(self.head("电池"), False, False, 0)
        txt = "无电池（台式机或虚拟环境）" if cap is None else "%d%% · %s" % (cap, status or "未知")
        lb = Gtk.Label(label=txt)
        lb.set_halign(Gtk.Align.START)
        self.box.pack_start(lb, False, False, 0)
        t = Gtk.Label(label="取自 /sys/class/power_supply，1s 内实时值" if cap is not None else "")
        t.get_style_context().add_class("appdesc")
        self.box.pack_start(t, False, False, 0)

    # --- 网络
    def build_network(self):
        self.box.pack_start(self.head("网络"), False, False, 0)
        for line in network_lines():
            lb = Gtk.Label(label=line)
            lb.set_halign(Gtk.Align.START)
            lb.get_style_context().add_class("appdesc")
            self.box.pack_start(lb, False, False, 0)
        b = flat_button("menu-item")
        b.add(Gtk.Label(label="打开网络设置"))
        b.connect("clicked", lambda *_: (apps.open_settings_page("network"), self.hide()))
        self.box.pack_start(b, False, False, 0)

    # --- 系统菜单
    def build_menu(self):
        self.box.pack_start(self.head("%s · %s" % (config.RELEASE, config.CODENAME)), False, False, 0)
        items = [
            ("锁屏", self.do_lock, None),
            ("设置", lambda: apps.open_settings_page(), None),
            ("关于本机", lambda: spawn(["mintui-about"]) if which("mintui-about") else None, None),
            ("注销", self.do_logout, None),
            ("重启", lambda: spawn(["systemctl", "reboot"]), None),
            ("关机", lambda: spawn(["systemctl", "poweroff"]), "menu-danger"),
        ]
        for text, action, cls in items:
            b = flat_button("menu-item" + (" " + cls if cls else ""))
            lb = Gtk.Label(label=text)
            lb.set_halign(Gtk.Align.START)
            b.add(lb)
            b.connect("clicked", lambda _b, a=action: (self.hide(), a()))
            self.box.pack_start(b, False, False, 0)

    def head(self, text):
        lb = Gtk.Label()
        lb.set_markup('<span size="small" weight="600" alpha="70%%">%s</span>' % text)
        lb.set_halign(Gtk.Align.START)
        lb.set_margin_bottom(4)
        return lb

    def do_lock(self):
        if which("mintdesk-lock"):
            spawn(["mintdesk-lock"])
        elif layer.is_wayland() and which("swaylock"):
            spawn(["swaylock", "-f", "-c", "0d1014"])
        elif which("xlock"):
            spawn(["xlock"])

    def do_logout(self):
        if layer.is_wayland():
            spawn(["pkill", "-TERM", "-x", "labwc"])
        else:
            spawn(["pkill", "-TERM", "-x", "openbox"])
        GLib.timeout_add(1200, Gtk.main_quit)


def network_lines():
    out = []
    base = "/sys/class/net"
    try:
        for n in sorted(os.listdir(base)):
            if n == "lo":
                continue
            try:
                state = open(os.path.join(base, n, "operstate")).read().strip()
            except Exception:
                state = "?"
            ip = run(["ip", "-4", "-o", "addr", "show", n])
            m = re.search(r"inet\s+([0-9.]+)", ip)
            out.append("%s · %s%s" % (n, state, (" · " + m.group(1)) if m else ""))
    except Exception:
        pass
    if not out:
        out.append("未发现网络接口")
    nm = run(["nmcli", "-t", "-f", "TYPE,STATE", "device", "status"])
    if nm:
        out.append("---")
        for line in nm.splitlines()[:6]:
            out.append(line.replace(":", " · "))
    return out


class Shell:
    def __init__(self):
        self.cfg = config.load()
        self.panel = None
        self.dock = None
        self.launcher = None
        self.popup_win = None

    def build(self):
        self.panel = Panel(self)
        self.launcher = Launcher(self)
        self.popup_win = Popup(self)
        if self.cfg["dock"].get("enabled"):
            self.dock = Dock(self)
        else:
            self.dock = None

    def show(self):
        self.panel.show_all()
        if self.dock is not None:
            self.dock.show_all()
        self.launcher.show_all()
        self.launcher.hide()
        self.popup_win.show_all()
        self.popup_win.hide()

    def toggle_launcher(self):
        if self.launcher.get_visible():
            self.launcher.hide()
        else:
            self.popup_win.hide()
            self.launcher.open()

    def popup(self, kind):
        if self.popup_win.get_visible() and self.popup_win._kind == kind:
            self.popup_win.hide()
            return
        self.launcher.hide()
        self.popup_win.show_kind(kind)


def apply_css(cfg):
    prov = Gtk.CssProvider()
    data = theme.css(cfg.get("accent")).encode("utf-8")
    try:
        prov.load_from_data(data)
    except Exception as exc:
        print("css error:", exc, file=sys.stderr)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def single_instance():
    os.makedirs("/tmp/mintdesk", exist_ok=True)
    try:
        import fcntl

        fh = open(LOCK_FILE, "w")
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.write(str(os.getpid()))
        fh.flush()
        return fh
    except Exception:
        return None


def main(argv=None):
    lock = single_instance()
    if lock is None:
        print("mintdesk-shell 已在运行", file=sys.stderr)
        return 1
    Gtk.init(argv if argv is not None else sys.argv)
    cfg = config.load()
    apply_css(cfg)
    shell = Shell()
    shell.build()
    shell.show()
    try:
        Gtk.main()
    finally:
        lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
