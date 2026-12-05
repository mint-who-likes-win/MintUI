#!/usr/bin/python3
"""GNOME 搜索提供者：overview 搜索框里输入任意一句话，回车直接交给 MintUI AI 执行。"""

import subprocess

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

BUS_NAME = "org.mintui.AI.SearchProvider"
OBJECT_PATH = "/org/mintui/AI/SearchProvider"
AI_BIN = "/usr/local/bin/mintui-ai"
ICON = "/usr/lib/mintui/icons/hicolor/256x256/apps/mintui-ai.png"
RESULT_ID = "ask"

XML = """<node>
  <interface name="org.gnome.Shell.SearchProvider2">
    <method name="GetInitialResultSet">
      <arg type="as" name="terms" direction="in"/>
      <arg type="as" name="results" direction="out"/>
    </method>
    <method name="GetSubsearchResultSet">
      <arg type="as" name="previous" direction="in"/>
      <arg type="as" name="terms" direction="in"/>
      <arg type="as" name="results" direction="out"/>
    </method>
    <method name="GetResultMetas">
      <arg type="as" name="ids" direction="in"/>
      <arg type="aa{sv}" name="metas" direction="out"/>
    </method>
    <method name="ActivateResult">
      <arg type="s" name="id" direction="in"/>
      <arg type="as" name="terms" direction="in"/>
      <arg type="u" name="timestamp" direction="in"/>
    </method>
    <method name="LaunchSearch">
      <arg type="as" name="terms" direction="in"/>
      <arg type="u" name="timestamp" direction="in"/>
    </method>
  </interface>
</node>"""


class Provider:
    def __init__(self):
        self.loop = GLib.MainLoop()
        self.node = Gio.DBusNodeInfo.new_for_xml(XML)
        self.iface = self.node.interfaces[0]
        self.last_query = ""
        self.sub = None

    def _launch(self, query, ask=True):
        if self.sub and self.sub.poll() is None and not ask:
            return
        argv = [AI_BIN]
        if ask and query:
            argv += ["--ask", query]
        try:
            self.sub = subprocess.Popen(argv, start_new_session=True,
                                        stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def on_call(self, conn, sender, path, iface_name, method, params, inv):
        if method == "GetInitialResultSet":
            terms = params.unpack()[0]
            query = " ".join(terms).strip()
            self.last_query = query
            ids = [RESULT_ID] if len(query) >= 2 else []
            inv.return_value(GLib.Variant("(as)", (ids,)))
        elif method == "GetSubsearchResultSet":
            terms = params.unpack()[1]
            query = " ".join(terms).strip()
            self.last_query = query
            ids = [RESULT_ID] if len(query) >= 2 else []
            inv.return_value(GLib.Variant("(as)", (ids,)))
        elif method == "GetResultMetas":
            metas = []
            for rid in params.unpack()[0]:
                if rid != RESULT_ID:
                    continue
                meta = {
                    "id": GLib.Variant("s", rid),
                    "name": GLib.Variant("s", "MintUI AI・让这台机器直接干活"),
                    "description": GLib.Variant("s", "执行：" + self.last_query),
                }
                try:
                    meta["gicon"] = GLib.Variant("s", "file://" + ICON)
                except Exception:
                    pass
                metas.append(meta)
            inv.return_value(GLib.Variant("(aa{sv})", (metas,)))
        elif method == "ActivateResult":
            rid, terms = params.unpack()[0], params.unpack()[1]
            query = " ".join(terms).strip() or self.last_query
            if rid == RESULT_ID:
                self._launch(query, ask=True)
            inv.return_value(None)
        elif method == "LaunchSearch":
            terms = params.unpack()[0]
            self._launch(" ".join(terms).strip(), ask=False)
            inv.return_value(None)
        else:
            inv.return_error(GLib.Error.new_literal(
                Gio.io_error_quark(), "unknown method", method))


provider = Provider()


def on_bus_acquired(conn, name):
    conn.register_object(OBJECT_PATH, provider.iface, provider.on_call, None, None)


def main():
    Gio.bus_own_name(Gio.BusType.SESSION, BUS_NAME, Gio.BusNameOwnerFlags.NONE,
                     on_bus_acquired, None, None)
    provider.loop.run()
    return 0
