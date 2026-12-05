#!/usr/bin/env python3
# MintUI 桌面 · 音量控制弹窗（Wayland，overlay 层右上角）
import subprocess
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, GtkLayerShell, GLib

import theme

CSS = f"""
window {{ background: {theme.BG2}; border: 1px solid {theme.LINE}; border-radius: {theme.RADIUS_M}px; }}
label {{ color: {theme.FG}; }}
"""

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()

def get_vol():
    out = sh("pactl get-sink-volume @DEFAULT_SINK@")
    import re
    m = re.search(r"(\d+)%", out)
    return int(m.group(1)) if m else 0

class Vol(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_default_size(240, 60)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "mintdesk-volume")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        for e in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, e, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, theme.BAR_H + 4)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 8)

        box = Gtk.Box(spacing=8)
        box.set_border_width(10)
        self.add(box)

        self.lbl = Gtk.Label(label="音量")
        box.pack_start(self.lbl, False, False, 0)

        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.scale.set_value(get_vol())
        self.scale.set_draw_value(False)
        self.scale.connect("value-changed", self.on_change)
        box.pack_start(self.scale, True, True, 0)

        self.val = Gtk.Label(label=f"{get_vol()}%")
        box.pack_start(self.val, False, False, 0)

        self.connect("key-press-event", lambda *a: Gtk.main_quit())
        GLib.timeout_add_seconds(6, Gtk.main_quit)

    def on_change(self, s):
        v = int(s.get_value())
        self.val.set_text(f"{v}%")
        subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{v}%"])

def main():
    css = Gtk.CssProvider()
    css.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w = Vol()
    w.show_all()
    Gtk.main()

if __name__ == "__main__":
    main()
