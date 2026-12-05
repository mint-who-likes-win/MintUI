#!/usr/bin/env python3
# MintUI 桌面 · 应用启动器（Wayland 原生，overlay 层居中）
import os
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, Gdk, Gio, GtkLayerShell

import theme

CSS = f"""
* {{ font-family: "{theme.FONT}"; font-size: {theme.SIZE_M}px; }}
window {{ background: {theme.BG2}; border: 1px solid {theme.LINE}; border-radius: {theme.RADIUS_M}px; }}
entry {{ background: {theme.BG}; color: {theme.FG}; border: none; border-radius: {theme.RADIUS_S}px;
         padding: 8px; caret-color: {theme.ACCENT}; }}
list {{ background: transparent; }}
row {{ padding: 4px 8px; border-radius: {theme.RADIUS_S}px; color: {theme.FG}; }}
row:hover {{ background: {theme.HOVER}; }}
"""

class Launcher(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_decorated(False)
        self.set_default_size(480, 560)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "mintdesk-launcher")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 72)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)

        self.apps = [a for a in Gio.AppInfo.get_all() if a.should_show()]
        self.apps.sort(key=lambda a: (a.get_name() or "").lower())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(12)
        self.add(box)

        self.entry = Gtk.SearchEntry()
        self.entry.set_placeholder_text("搜索应用…")
        self.entry.connect("search-changed", self.refilter)
        self.entry.connect("key-press-event", self.on_key)
        box.pack_start(self.entry, False, False, 0)

        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(sw, True, True, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-activated", self.on_launch)
        sw.add(self.listbox)

        self.refilter()
        self.connect("focus-in-event", lambda *a: self.entry.grab_focus())

    def refilter(self, *_):
        q = self.entry.get_text().strip().lower()
        for c in self.listbox.get_children():
            self.listbox.remove(c)
        n = 0
        for app in self.apps:
            name = (app.get_name() or "")
            if q and q not in name.lower() and q not in (app.get_executable() or "").lower():
                continue
            row = Gtk.ListBoxRow()
            hb = Gtk.Box(spacing=10)
            icon = Gtk.Image()
            gicon = app.get_icon()
            if gicon:
                icon.set_from_gicon(gicon, Gtk.IconSize.DND)
            else:
                icon.set_from_icon_name("application-x-executable", Gtk.IconSize.DND)
            hb.pack_start(icon, False, False, 0)
            hb.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
            row.add(hb)
            row.app = app
            self.listbox.add(row)
            n += 1
            if n > 60:
                break
        self.listbox.show_all()
        rows = self.listbox.get_children()
        if rows:
            self.listbox.select_row(rows[0])

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            row = self.listbox.get_selected_row()
            if row:
                self.launch(row.app)
            return True
        return False

    def on_launch(self, _lb, row):
        self.launch(row.app)

    def launch(self, app):
        try:
            app.launch([], None)
        except Exception:
            pass
        Gtk.main_quit()

def main():
    css = Gtk.CssProvider()
    css.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    w = Launcher()
    w.show_all()
    w.entry.grab_focus()
    Gtk.main()

if __name__ == "__main__":
    main()
