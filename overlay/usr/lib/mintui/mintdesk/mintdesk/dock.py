#!/usr/bin/env python3
# MintUI 桌面 · Dock（Wayland 原生，bottom 层）
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, Gio, GtkLayerShell

import theme

PINNED = [
    "org.gnome.Nautilus.desktop",
    "org.gnome.Terminal.desktop",
    "org.gnome.TextEditor.desktop",
    "org.gnome.Settings.desktop",
    "mint-toolbox.desktop",
    "mintui-installer.desktop",
]

CSS = f"""
* {{ font-family: "{theme.FONT}"; }}
dock {{ background: rgba(16,27,22,0.86); border: 1px solid {theme.LINE};
        border-radius: {theme.RADIUS_M}px; }}
.b {{ background: transparent; border: none; border-radius: {theme.RADIUS_S}px;
      padding: 4px; min-width: 0; min-height: 0; }}
.b:hover {{ background: {theme.HOVER}; }}
"""

def find_app(desktop_id):
    target = desktop_id.replace(".desktop", "")
    for a in Gio.AppInfo.get_all():
        if not a.should_show():
            continue
        did = a.get_id() or ""
        if did == desktop_id or did.replace(".desktop", "") == target:
            return a
    return None

class Dock(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("dock")
        self.set_decorated(False)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "mintdesk-dock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        for a in (GtkLayerShell.Edge.BOTTOM,):
            GtkLayerShell.set_anchor(self, a, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 12)
        GtkLayerShell.set_exclusive_zone(self, -1)
        self.set_default_size(420, theme.DOCK_H)

        box = Gtk.Box(spacing=2)
        box.set_border_width(6)
        self.add(box)

        any_icon = False
        for did in PINNED:
            app = find_app(did)
            if app is None:
                continue
            img = Gtk.Image()
            if app.get_icon():
                img.set_from_gicon(app.get_icon(), Gtk.IconSize.DIALOG)
            else:
                img.set_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
            b = Gtk.Button()
            b.get_style_context().add_class("b")
            b.set_image(img)
            b.set_tooltip_text(app.get_name())
            b.connect("clicked", lambda _b, a=app: a.launch([], None))
            box.pack_start(b, False, False, 0)
            any_icon = True

        if not any_icon:
            box.pack_start(Gtk.Label(label="没有找到固定应用", margin=8), False, False, 0)

def main():
    css = Gtk.CssProvider()
    css.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    d = Dock()
    d.show_all()
    Gtk.main()

if __name__ == "__main__":
    main()
