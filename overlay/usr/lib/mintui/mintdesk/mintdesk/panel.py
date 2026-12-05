#!/usr/bin/env python3
# MintUI 桌面 · 顶栏（Wayland 原生，gtk-layer-shell）
import os, subprocess, time
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell

import theme

CSS = f"""
* {{ font-family: "{theme.FONT}"; font-size: {theme.SIZE_M}px; }}
panel {{ background: {theme.BAR_BG}; border-bottom: 1px solid {theme.LINE}; }}
.btn {{ background: transparent; border: none; border-radius: {theme.RADIUS_S}px;
        padding: 0 {theme.PAD}px; color: {theme.FG}; min-height: 0; }}
.btn:hover {{ background: {theme.HOVER}; }}
.clock {{ color: {theme.FG}; padding: 0 8px; }}
.ws {{ color: {theme.FG_DIM}; padding: 0 8px; }}
.title {{ color: {theme.ACCENT}; font-weight: bold; padding: 0 4px; }}
"""

def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=2).stdout.strip()
    except Exception:
        return ""

def screen_geometry():
    d = Gdk.Display.get_default()
    mon = d.get_primary_monitor() or d.get_monitor(0)
    return mon.get_geometry()

def volume_text():
    v = sh("pactl get-sink-volume @DEFAULT_SINK@ 2>/dev/null")
    import re
    m = re.search(r"(\d+)%", v)
    return (m.group(1) + "%") if m else ""

def net_text():
    t = sh("nmcli -t -f TYPE,NAME,DEVICE connection show --active 2>/dev/null").splitlines()
    for line in t:
        parts = line.split(":")
        if len(parts) >= 2:
            return "WiFi" if parts[0] in ("wifi", "802-11-wireless") else "WAN"
    return ""

def battery_text():
    for p in (os.listdir("/sys/class/power_supply") if os.path.isdir("/sys/class/power_supply") else []):
        if p.startswith("BAT"):
            cap = sh(f"cat /sys/class/power_supply/{p}/capacity")
            if cap:
                return cap + "%"
    return ""

class Panel(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("panel")
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "mintdesk-panel")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        for a in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, a, True)
        GtkLayerShell.set_exclusive_zone(self, theme.BAR_H)
        self.set_default_size(screen_geometry().width, theme.BAR_H)

        box = Gtk.Box(spacing=4)
        box.set_border_width(0)
        self.add(box)

        self.start_btn = Gtk.Button(label="≡")
        self.start_btn.get_style_context().add_class("btn")
        self.start_btn.connect("clicked", self.on_start)
        box.pack_start(self.start_btn, False, False, 2)

        title = Gtk.Label(label="MintUI")
        title.get_style_context().add_class("title")
        box.pack_start(title, False, False, 2)

        self.ws = Gtk.Label(label="①")
        self.ws.get_style_context().add_class("ws")
        box.pack_start(self.ws, False, False, 8)

        self.spacer = Gtk.Box()
        box.pack_start(self.spacer, True, True, 0)

        self.net = Gtk.Label()
        self.net.get_style_context().add_class("clock")
        box.pack_end(self.net, False, False, 0)

        self.vol = Gtk.Label()
        self.vol.get_style_context().add_class("clock")
        vol_box = Gtk.EventBox()
        vol_box.add(self.vol)
        vol_box.connect("button-press-event", self.on_volume)
        box.pack_end(vol_box, False, False, 0)

        self.bat = Gtk.Label()
        self.bat.get_style_context().add_class("clock")
        box.pack_end(self.bat, False, False, 0)

        self.clock = Gtk.Label()
        self.clock.get_style_context().add_class("clock")
        box.pack_end(self.clock, False, False, 8)

        self.refresh()
        GLib.timeout_add_seconds(5, self.refresh)

    def refresh(self):
        self.clock.set_text(time.strftime("%H:%M  %m/%d"))
        n, v, b = net_text(), volume_text(), battery_text()
        self.net.set_text(n)
        self.vol.set_text(("🔊 " + v) if v else "")
        self.bat.set_text(("🔋 " + b) if b else "")
        return True

    def on_start(self, _b):
        subprocess.Popen(["python3", os.path.join(os.path.dirname(__file__), "launcher.py")])

    def on_volume(self, _w, _e):
        subprocess.Popen(["python3", os.path.join(os.path.dirname(__file__), "volpopup.py")])
        return True

def main():
    css = Gtk.CssProvider()
    css.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    p = Panel()
    p.show_all()
    Gtk.main()

if __name__ == "__main__":
    main()
