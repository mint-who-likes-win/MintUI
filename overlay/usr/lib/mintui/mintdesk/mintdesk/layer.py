"""MintUI Desk —— 窗口落地层。

Wayland 下走 gtk-layer-shell（wlr-layer-shell 协议，原生 Wayland layer，不经 XWayland）；
X11 下回退成 DOCK 类型窗口并手工写 _NET_WM_STRUT_PARTIAL，保证老机器也能开。
"""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk

EDGE = ("top", "bottom", "left", "right")
LAYER = ("background", "bottom", "top", "overlay")


def is_wayland():
    d = Gdk.Display.get_default()
    return d is not None and "Wayland" in type(d).__name__


def _rgba_visual(win):
    try:
        screen = Gdk.Screen.get_default()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            win.set_visual(visual)
    except Exception:
        pass
    win.set_app_paintable(True)


def surface(win, layer="top", anchors=("top", "left", "right"), height=None, width=None,
            exclusive=None, namespace="mintui-desk", keyboard=False, margins=None):
    """把一个 Gtk.Window 变成 layer 表面（Wayland）或 DOCK 窗口（X11）。"""
    win.set_decorated(False)
    win.set_resizable(False)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    _rgba_visual(win)
    if height is not None or width is not None:
        win.set_size_request(width if width is not None else -1,
                             height if height is not None else -1)
    if not is_wayland():
        win.set_type_hint(Gtk.WindowTypeHint.DOCK)
        win.set_keep_above(True)
        win.connect("realize", _x11_place, anchors, height, width)
        return "x11"
    try:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell as L
    except Exception:
        win.set_type_hint(Gtk.WindowTypeHint.DOCK)
        return "fallback"
    L.init_for_window(win)
    L.set_namespace(win, namespace)
    L.set_layer(win, getattr(L.Layer, layer.upper(), L.Layer.TOP))
    edge_map = {"top": L.Edge.TOP, "bottom": L.Edge.BOTTOM, "left": L.Edge.LEFT, "right": L.Edge.RIGHT}
    for a in anchors:
        L.set_anchor(win, edge_map[a], True)
    if exclusive is not None:
        L.set_exclusive_zone(win, exclusive)
    for a, v in (margins or {}).items():
        if a in edge_map:
            L.set_margin(win, edge_map[a], int(v))
    if keyboard:
        L.set_keyboard_mode(win, L.KeyboardMode.EXCLUSIVE)
    return "wayland"


def _x11_place(win, anchors, height, width):
    """X11 下摆位置 + 声明工作区留白（strut），让最大化窗口不盖住顶栏/dock。"""
    try:
        win.move(0, 0)
    except Exception:
        pass
    if not height:
        return
    top = height if "top" in anchors else 0
    bottom = height if "bottom" in anchors else 0
    try:
        from Xlib import X, Xatom, display

        gdk_win = win.get_window()
        if gdk_win is None:
            return
        d = display.Display()
        xw = d.create_resource_object("window", gdk_win.get_xid())
        sw = d.screen().width_in_pixels
        sh = d.screen().height_in_pixels
        # left, right, top, bottom, left_start_y, left_end_y, right_start_y,
        # right_end_y, top_start_x, top_end_x, bottom_start_x, bottom_end_x
        data = [0, 0, top, bottom, 0, 0, 0, 0, 0, sw, 0, sw]
        atoms = [Xatom.CARDINAL] * 12
        xw.change_property(d.intern_atom("_NET_WM_STRUT_PARTIAL"), Xatom.CARDINAL, 32, data)
        if top:
            xw.change_property(d.intern_atom("_NET_WM_STRUT"), Xatom.CARDINAL, 32, [0, 0, top, bottom])
        d.flush()
    except Exception:
        pass
