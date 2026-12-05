#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""MintUI 工具公共库（1.1 新增）

一堆小工具都要“跑命令 + 显示输出 + 一两个按钮”，把这层抽出来，
省得每个脚本各写一套 GTK 样板，也让命令行模式（--cli）统一。
"""

import os
import shutil
import subprocess
import sys

PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def run(cmd, timeout=120, root=False, input_text=None):
    """跑命令，返回 (rc, stdout, stderr)，永不抛异常。"""
    if root and os.geteuid() != 0:
        if shutil.which("sudo") and subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0:
            cmd = "sudo -n " + cmd
        else:
            return 126, "", "需要 root，但当前没有免密 sudo / pkexec"
    env = dict(os.environ)
    env["PATH"] = PATH
    env["DEBIAN_FRONTEND"] = "noninteractive"
    try:
        p = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True,
                           timeout=timeout, env=env, input=input_text)
        return p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", "超时（%ds）：%s" % (timeout, cmd)
    except Exception as e:  # noqa: BLE001
        return 125, "", str(e)


def out(cmd, timeout=30, root=False):
    return run(cmd, timeout=timeout, root=root)[1].strip()


def has(cmd):
    return shutil.which(cmd) is not None


def read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except Exception:
        return default


def human(n):
    n = float(n)
    for unit in ("B", "K", "M", "G", "T"):
        if n < 1024 or unit == "T":
            return ("%.0f%s" if unit == "B" else "%.1f%s") % (n, unit)
        n /= 1024.0


class App:
    """最小 GTK 应用骨架：标题、可选控件区、输出区、底部按钮。"""

    def __init__(self, title, width=880, height=620):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        self.Gtk = Gtk
        self.win = Gtk.Window(title=title)
        self.win.set_default_size(width, height)
        self.win.set_border_width(14)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.controls = Gtk.Box(spacing=8)
        self.box.pack_start(self.controls, False, False, 0)
        self.view = Gtk.TextView()
        self.view.set_editable(False)
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_monospace(True)
        sc = Gtk.ScrolledWindow()
        sc.add(self.view)
        self.box.pack_start(sc, True, True, 0)
        self.buttons = Gtk.Box(spacing=8)
        self.box.pack_start(self.buttons, False, False, 0)
        self.win.add(self.box)
        self.win.connect("destroy", Gtk.main_quit)
        self.buf = self.view.get_buffer()

    def label(self, text):
        l = self.Gtk.Label(label=text, xalign=0)
        self.controls.pack_start(l, False, False, 0)
        return l

    def entry(self, text=""):
        e = self.Gtk.Entry()
        e.set_text(text)
        e.set_hexpand(True)
        self.controls.pack_start(e, True, True, 0)
        return e

    def check(self, text, active=False):
        c = self.Gtk.CheckButton(label=text)
        c.set_active(active)
        self.controls.pack_start(c, False, False, 0)
        return c

    def combo(self, items):
        c = self.Gtk.ComboBoxText()
        for it in items:
            c.append_text(it)
        c.set_active(0)
        self.controls.pack_start(c, False, False, 0)
        return c

    def button(self, text, fn):
        b = self.Gtk.Button(label=text)
        b.connect("clicked", lambda *a: fn())
        self.buttons.pack_start(b, False, False, 0)
        return b

    def log(self, text):
        from gi.repository import GLib

        def _do():
            self.buf.insert(self.buf.get_end_iter(), str(text) + "\n")
            self.view.scroll_to_iter(self.buf.get_end_iter(), 0.0, False, 0.0, 0.0)
            return False

        GLib.idle_add(_do)
        print(text, flush=True)

    def clear(self):
        self.buf.set_text("")

    def run_async(self, fn):
        import threading
        threading.Thread(target=fn, daemon=True).start()

    def main(self):
        self.win.show_all()
        self.Gtk.main()
