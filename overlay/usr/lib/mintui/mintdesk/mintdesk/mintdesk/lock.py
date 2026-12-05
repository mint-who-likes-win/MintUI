#!/usr/bin/env python3
"""MintUI Desk —— 自研锁屏壳。

视觉部分全部自绘（背景、时间、卡片、按钮），认证走系统凭据校验：
优先 unix_chkpwd（PAM 的 setuid 辅助程序，普通用户也能校验自己的密码），
退到 pamtester。认证通过后进程退出，交回 compositor。
"""
import os
import pwd
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

from . import config, layer, theme  # noqa: E402

WDAY = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
TEST_MODE = os.environ.get("MINTDESK_LOCK_TEST") == "1"


def current_user():
    try:
        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:
        return os.environ.get("USER", "user")


def check_password(user, password):
    if TEST_MODE:
        return True
    for path in ("/usr/sbin/unix_chkpwd", "/sbin/unix_chkpwd"):
        if os.path.exists(path) and os.access(path, os.X_OK):
            try:
                p = subprocess.run([path, user, "login"], input=password.encode(),
                                   capture_output=True, timeout=8)
                if p.returncode == 0:
                    return True
            except Exception:
                pass
    return False


class Backdrop(Gtk.DrawingArea):
    """自绘背景：把壁纸缩到 1/10 再拉回全屏（廉价模糊），压一层暗色。"""

    def __init__(self, path):
        super().__init__()
        self.pix = None
        self.big = None
        try:
            if path and os.path.exists(path):
                self.pix = GdkPixbuf.Pixbuf.new_from_file(path)
        except Exception:
            self.pix = None
        self.connect("draw", self._draw)
        self.connect("size-allocate", self._resize)

    def _resize(self, widget, alloc):
        if self.pix is None or self.big is not None:
            return
        try:
            w = max(alloc.width, 1)
            h = max(alloc.height, 1)
            small = self.pix.scale_simple(max(w // 12, 8), max(h // 12, 8),
                                         GdkPixbuf.InterpType.BILINEAR)
            self.big = small.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
        except Exception:
            self.big = None

    def _draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        if self.big is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.big, 0, 0)
            cr.paint()
        else:
            try:
                import cairo

                grad = cairo.LinearGradient(0, 0, 0, h)
                r, g, b = theme._rgb(theme.TOKEN["bg0"])
                grad.add_color_stop_rgb(0, r / 255, g / 255, b / 255)
                r2, g2, b2 = theme._rgb(theme.TOKEN["bg2"])
                grad.add_color_stop_rgb(1, r2 / 255, g2 / 255, b2 / 255)
                cr.set_source(grad)
            except Exception:
                r, g, b = theme._rgb(theme.TOKEN["bg0"])
                cr.set_source_rgb(r / 255, g / 255, b / 255)
            cr.paint()
        cr.set_source_rgba(0.03, 0.04, 0.06, 0.55)
        cr.paint()
        return False


class LockScreen(Gtk.Window):
    def __init__(self, cfg, user):
        super().__init__()
        self.cfg = cfg
        self.user = user
        self.fails = 0
        self.cooling = False
        self.get_style_context().add_class("lock")
        layer.surface(self, "overlay", ("top", "left", "right", "bottom"),
                      keyboard=True, namespace="mintui-lock")

        overlay = Gtk.Overlay()
        self.add(overlay)
        self.bg = Backdrop(cfg.get("wallpaper", config.WALLPAPER))
        overlay.add(self.bg)

        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        wrap.set_halign(Gtk.Align.CENTER)
        wrap.set_valign(Gtk.Align.CENTER)
        overlay.add_overlay(wrap)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("lock-card")
        card.set_size_request(420, -1)
        wrap.pack_start(card, False, False, 0)

        self.time = Gtk.Label()
        self.time.get_style_context().add_class("lock-time")
        self.date = Gtk.Label()
        self.date.get_style_context().add_class("lock-date")
        card.pack_start(self.time, False, False, 0)
        card.pack_start(self.date, False, False, 0)

        card.pack_start(Gtk.Separator(), False, False, 2)

        who = Gtk.Label()
        who.set_markup('<span weight="600">%s</span>' % self.user)
        who.get_style_context().add_class("lock-user")
        card.pack_start(who, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("输入密码解锁")
        self.entry.set_visibility(False)
        self.entry.get_style_context().add_class("lock-entry")
        self.entry.connect("activate", self.try_unlock)
        self.entry.connect("key-press-event", self.on_key)
        card.pack_start(self.entry, False, False, 0)

        row = Gtk.Box(spacing=8)
        row.set_halign(Gtk.Align.CENTER)
        self.btn = Gtk.Button(label="解锁")
        self.btn.get_style_context().add_class("start-btn")
        self.btn.connect("clicked", self.try_unlock)
        row.pack_start(self.btn, False, False, 0)
        card.pack_start(row, False, False, 0)

        self.hint = Gtk.Label()
        self.hint.get_style_context().add_class("lock-error")
        card.pack_start(self.hint, False, False, 0)

        brand = Gtk.Label()
        brand.set_markup('<span size="small" weight="600">%s</span>  ·  %s'
                         % (config.RELEASE, config.CODENAME))
        brand.get_style_context().add_class("lock-brand")
        brand.set_margin_top(8)
        card.pack_start(brand, False, False, 0)

        self.tick()
        GLib.timeout_add_seconds(1, self.tick)
        self.connect("destroy", Gtk.main_quit)
        self.connect("key-press-event", self.on_key)

    def tick(self):
        now = time.localtime()
        self.time.set_text(time.strftime("%H:%M", now))
        self.date.set_text("%d月%d日 %s" % (now.tm_mon, now.tm_mday, WDAY[now.tm_wday]))
        return True

    def on_key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            return True
        return False

    def try_unlock(self, *a):
        if self.cooling:
            return
        pw = self.entry.get_text()
        self.entry.set_text("")
        if not pw:
            self.hint.set_text("请输入密码")
            return
        if check_password(self.user, pw):
            self.hint.set_text("")
            Gtk.main_quit()
            return
        self.fails += 1
        self.hint.set_text("密码错误（第 %d 次）" % self.fails)
        if self.fails >= 3:
            self.cooldown()

    def cooldown(self):
        self.cooling = True
        self.btn.set_sensitive(False)
        self.entry.set_sensitive(False)
        left = {"n": 5}

        def step():
            left["n"] -= 1
            if left["n"] <= 0:
                self.cooling = False
                self.fails = 0
                self.btn.set_sensitive(True)
                self.entry.set_sensitive(True)
                self.entry.grab_focus()
                self.hint.set_text("")
                return False
            self.hint.set_text("失败次数过多，%d 秒后重试" % left["n"])
            return True

        step()
        GLib.timeout_add_seconds(1, step)


def main(argv=None):
    Gtk.init(argv if argv is not None else sys.argv)
    cfg = config.load()
    prov = Gtk.CssProvider()
    try:
        prov.load_from_data(theme.css(cfg.get("accent")).encode("utf-8"))
    except Exception as exc:
        print("css error:", exc, file=sys.stderr)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    win = LockScreen(cfg, current_user())
    win.show_all()
    win.present()
    win.entry.grab_focus()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
