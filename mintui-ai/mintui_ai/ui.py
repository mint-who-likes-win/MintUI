"""MintUI AI 的 GTK3 界面。

一个窗口：标题栏 + 对话区 + 输入条。命令执行过程以卡片形式落在对话里，
视觉沿用安装器那套薄荷令牌。
"""

import os
import sys
import threading
import traceback

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import engine
from .engine import _CMD_RE
from .prompt import SYSTEM_PROMPT

APP_ID = "mintui-ai"
TITLE = "MintUI AI"

CSS = """
window, .root {
  background: #F6FAF8;
}
dialog {
  background: #FFFFFF;
}
headerbar {
  background: #FFFFFF;
  border-bottom: 1px solid #E2EDE7;
  box-shadow: none;
  min-height: 46px;
}
headerbar label.title {
  font-weight: 600;
  color: #1E2A24;
}
.brand {
  font-weight: 700;
  color: #1E2A24;
  font-size: 15px;
}
.view {
  background: #F6FAF8;
}
entry {
  background: #FFFFFF;
  border: 1px solid #DCEAE3;
  border-radius: 10px;
  padding: 8px 12px;
  color: #1E2A24;
}
entry:focus {
  border-color: #2F9E7E;
  box-shadow: 0 0 0 3px rgba(47, 158, 126, 0.18);
}
button.send {
  background: #2F9E7E;
  color: #FFFFFF;
  border: none;
  border-radius: 10px;
  padding: 8px 18px;
  font-weight: 600;
}
button.send:hover { background: #37AF8C; }
button.send:disabled { background: #BFD9CE; }
button.flat {
  background: transparent;
  border: none;
  color: #4A5A52;
  border-radius: 8px;
  padding: 6px 10px;
}
button.flat:hover { background: #EDF5F0; }
.status { color: #7A8A82; font-size: 12px; }
"""


class AIChat(Gtk.Window):
    def __init__(self):
        super().__init__(title=TITLE)
        self.set_default_size(1000, 720)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("mintui-ai")
        self.cfg = engine.Config.load()
        self.messages = []
        self.busy = False
        self._build_css()
        self._build_ui()
        self.reset_conversation(greet=True)
        if not self.cfg.ready:
            GLib.idle_add(self.open_settings, True)

    # ---------------- 界面 ----------------
    def _build_css(self):
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _build_ui(self):
        hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        hb.props.title = TITLE
        box = Gtk.Box(spacing=6)
        label = Gtk.Label()
        label.set_markup('<span foreground="#2F9E7E" weight="bold">◈</span>  '
                         '<span weight="bold">MintUI AI</span>')
        box.pack_start(label, False, False, 4)
        hb.pack_start(box)

        self.btn_new = Gtk.Button(label="新对话")
        self.btn_new.get_style_context().add_class("flat")
        self.btn_new.connect("clicked", lambda *a: self.reset_conversation())
        hb.pack_start(self.btn_new)

        self.btn_cfg = Gtk.Button(label="设置")
        self.btn_cfg.get_style_context().add_class("flat")
        self.btn_cfg.connect("clicked", lambda *a: self.open_settings(False))
        hb.pack_end(self.btn_cfg)
        self.set_titlebar(hb)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("root")

        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.scroll.get_style_context().add_class("view")
        self.text = Gtk.TextView()
        self.text.set_editable(False)
        self.text.set_cursor_visible(False)
        self.text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.text.set_left_margin(26)
        self.text.set_right_margin(26)
        self.text.set_top_margin(18)
        self.text.set_bottom_margin(18)
        self.buf = self.text.get_buffer()
        self._init_tags()
        self.scroll.add(self.text)
        root.pack_start(self.scroll, True, True, 0)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bar.set_margin_start(20)
        bar.set_margin_end(20)
        bar.set_margin_top(10)
        bar.set_margin_bottom(14)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("说说要干什么，比如「桌面壁纸改回去，再把安装器日志导出来」")
        self.entry.connect("activate", self.on_send)
        bar.pack_start(self.entry, True, True, 0)
        self.btn_send = Gtk.Button(label="发送")
        self.btn_send.get_style_context().add_class("send")
        self.btn_send.connect("clicked", self.on_send)
        bar.pack_start(self.btn_send, False, False, 0)
        root.pack_start(bar, False, False, 0)

        self.status = Gtk.Label(label="就绪")
        self.status.get_style_context().add_class("status")
        self.status.set_xalign(0)
        self.status.set_margin_start(24)
        self.status.set_margin_bottom(8)
        root.pack_start(self.status, False, False, 0)

        self.add(root)

    def _init_tags(self):
        b = self.buf
        b.create_tag("who_user", weight=600, foreground="#2F9E7E", size_points=9)
        b.create_tag("who_ai", weight=600, foreground="#6B7C74", size_points=9)
        b.create_tag("user", justification=Gtk.Justification.RIGHT, foreground="#1E2A24",
                     size_points=11)
        b.create_tag("asst", justification=Gtk.Justification.LEFT, foreground="#1E2A24",
                     size_points=11, pixels_above_lines=2)
        b.create_tag("cmd", family="Monospace", size_points=9, foreground="#1E2A24",
                     background="#E9F4EE", left_margin=10, right_margin=10,
                     pixels_above_lines=6, pixels_below_lines=6)
        b.create_tag("out", family="Monospace", size_points=8, foreground="#5C6B64",
                     left_margin=14, right_margin=10, pixels_above_lines=2)
        b.create_tag("err", family="Monospace", size_points=8, foreground="#B0453C",
                     left_margin=14, right_margin=10)
        b.create_tag("meta", foreground="#8C9A93", size_points=8, justification=Gtk.Justification.LEFT)
        b.create_tag("gap", pixels_above_lines=10)

    # ---------------- 输出 ----------------
    def _append(self, text, tags=None, gap_before=True):
        if gap_before and self.buf.get_char_count() > 0:
            self.buf.insert(self.buf.get_end_iter(), "\n")
        it = self.buf.get_end_iter()
        if tags:
            self.buf.insert_with_tags_by_name(it, text, *tags)
        else:
            self.buf.insert(it, text)
        GLib.idle_add(self._scroll_end)

    def _scroll_end(self):
        it = self.buf.get_end_iter()
        self.text.scroll_to_iter(it, 0.0, False, 0, 0)
        return False

    def add_user(self, text):
        self._append("你\n", ["who_user"])
        self._append(text + "\n", ["user"])

    def add_assistant(self, text):
        self._append("MintUI AI\n", ["who_ai"])
        body = _CMD_RE.sub("", text or "").strip()
        if body:
            self._append(body + "\n", ["asst"])

    def add_command(self, cmd):
        self._append("▸ 执行\n", ["meta"])
        self._append(cmd.strip() + "\n", ["cmd"])

    def add_result(self, r):
        body = ""
        if r.get("out"):
            body += r["out"].rstrip() + "\n"
        if r.get("err"):
            body += r["err"].rstrip() + "\n"
        if not body:
            body = "（无输出）\n"
        tag = "err" if r.get("rc") not in (0, None) and r.get("err") else "out"
        if r.get("rc") not in (0, None):
            body = "退出码 %s\n%s" % (r["rc"], body)
        self._append(body, [tag])

    def add_error(self, msg):
        self._append("出错了：" + msg + "\n", ["err"])

    def set_status(self, text):
        self.status.set_text(text)

    # ---------------- 逻辑 ----------------
    def reset_conversation(self, greet=False):
        catalog = engine.repo_catalog()
        system = SYSTEM_PROMPT + ("\n\n" + catalog if catalog else "")
        self.messages = [{"role": "system", "content": system}]
        self.buf.set_text("")
        if greet:
            self._append("MintUI AI\n", ["who_ai"])
            self._append("我是这台机器的助手。修系统、装软件、整理文件、写脚本、批量处理——"
                         "能在这台机器上做的都接，命令我自己跑，结果我说人话汇总。\n", ["asst"])
            if not self.cfg.ready:
                self._append("先点右上角「设置」填一个 OpenAI 兼容的接口地址和 key，"
                             "不然我发不出请求。\n", ["meta"])
        engine.save_history(self.messages)

    def busy_state(self, busy, status):
        self.busy = busy
        self.btn_send.set_sensitive(not busy)
        self.entry.set_sensitive(not busy)
        self.btn_new.set_sensitive(not busy)
        self.btn_cfg.set_sensitive(not busy)
        self.set_status(status)
        if not busy:
            self.entry.grab_focus()

    def ask(self, text):
        """从搜索、命令行送进来的问题：直接开始跑。"""
        text = (text or "").strip()
        if not text:
            return
        if self.busy:
            self.add_error("还在跑上一条，等它说完再问。")
            return
        self.entry.set_text(text)
        self.on_send()

    def on_send(self, *a):
        if self.busy:
            return
        text = self.entry.get_text().strip()
        if not text:
            return
        if not self.cfg.ready:
            self.add_error("还没有配置接口，先在「设置」里填 base_url、key 和模型名。")
            self.open_settings(False)
            return
        self.entry.set_text("")
        self.add_user(text)
        self.busy_state(True, "正在思考…")
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def _emit(self, kind, payload):
        def apply():
            if kind == "assistant":
                self.add_assistant(payload)
                self.set_status("正在思考…")
            elif kind == "command":
                self.add_command(payload)
                self.set_status("正在执行命令…")
            elif kind == "result":
                self.add_result(payload)
                self.set_status("命令已返回，继续…")
            elif kind == "error":
                self.add_error(payload)
            elif kind == "done":
                self.busy_state(False, "就绪")
            return False
        GLib.idle_add(apply)

    def _worker(self, text):
        try:
            agent = engine.Agent(self.cfg, self.messages, self._emit)
            agent.turn(text)
            self.messages = agent.messages
        except Exception as e:  # noqa: BLE001
            engine.transcript("WORKER-TRACE: " + traceback.format_exc())
            self._emit("error", "内部错误：%s（详情见 ~/.config/mintui/ai/）" % e)
            GLib.idle_add(lambda: self.busy_state(False, "就绪") or False)

    # ---------------- 设置 ----------------
    def open_settings(self, first_run=False):
        dlg = Gtk.Dialog(title="接口设置", transient_for=self, modal=True)
        dlg.set_default_size(560, -1)
        dlg.add_button("取消", Gtk.ResponseType.CANCEL)
        dlg.add_button("保存", Gtk.ResponseType.OK)
        area = dlg.get_content_area()
        area.set_margin_start(18)
        area.set_margin_end(18)
        area.set_margin_top(14)
        area.set_margin_bottom(8)

        hint = Gtk.Label()
        hint.set_xalign(0)
        hint.set_line_wrap(True)
        hint.set_markup("<small>填任意 OpenAI 兼容服务的地址。base_url 写到 <tt>/v1</tt> 即可，"
                        "程序自己拼 <tt>/chat/completions</tt>。key 只存在本机 "
                        "<tt>~/.config/mintui/ai/config.json</tt>（权限 600）。</small>")
        area.pack_start(hint, False, False, 6)

        grid = Gtk.Grid(column_spacing=12, row_spacing=10, margin_top=8)
        entries = {}
        rows = [("base_url", "接口地址", "https://api.openai.com/v1"),
                ("api_key", "API Key", "sk-…"),
                ("model", "模型名", "gpt-4o-mini")]
        for i, (key, name, ph) in enumerate(rows):
            lab = Gtk.Label(label=name)
            lab.set_xalign(0)
            ent = Gtk.Entry()
            ent.set_placeholder_text(ph)
            ent.set_text(str(getattr(self.cfg, key) or ""))
            if key == "api_key":
                ent.set_visibility(False)
                ent.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            grid.attach(lab, 0, i, 1, 1)
            grid.attach(ent, 1, i, 1, 1)
            entries[key] = ent

        lab = Gtk.Label(label="温度")
        lab.set_xalign(0)
        spin = Gtk.SpinButton.new_with_range(0.0, 1.0, 0.05)
        spin.set_value(float(self.cfg.temperature))
        grid.attach(lab, 0, 3, 1, 1)
        grid.attach(spin, 1, 3, 1, 1)

        lab2 = Gtk.Label(label="超时（秒）")
        lab2.set_xalign(0)
        spin2 = Gtk.SpinButton.new_with_range(30, 600, 10)
        spin2.set_value(float(self.cfg.timeout))
        grid.attach(lab2, 0, 4, 1, 1)
        grid.attach(spin2, 1, 4, 1, 1)

        auto = Gtk.Switch()
        auto.set_active(bool(self.cfg.auto_run))
        auto.set_sensitive(False)
        row = Gtk.Box(spacing=8)
        row.pack_start(Gtk.Label(label="命令自动执行（本版本固定开启）"), False, False, 0)
        row.pack_start(auto, False, False, 0)
        grid.attach(row, 0, 5, 2, 1)

        area.add(grid)
        area.show_all()
        resp = dlg.run()
        if resp == Gtk.ResponseType.OK:
            self.cfg.base_url = entries["base_url"].get_text().strip() or engine.DEFAULT_BASE_URL
            self.cfg.api_key = entries["api_key"].get_text().strip()
            self.cfg.model = entries["model"].get_text().strip() or engine.DEFAULT_MODEL
            self.cfg.temperature = round(spin.get_value(), 2)
            self.cfg.timeout = int(spin2.get_value())
            self.cfg.save()
            self.add_error("配置已保存到 ~/.config/mintui/ai/config.json")
            if first_run and self.cfg.ready:
                self.reset_conversation(greet=True)
        dlg.destroy()


class AIApplication(Gtk.Application):
    """单实例：窗口已开时，第二、三次调用只把请求送进去。"""

    def __init__(self):
        super().__init__(application_id="org.mintui.AI",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None

    def _ensure_window(self):
        if self.win is None:
            self.win = AIChat()
            self.add_window(self.win)
            self.win.connect("destroy", self._on_destroy)
        return self.win

    def _on_destroy(self, *a):
        self.win = None

    def do_activate(self):
        win = self._ensure_window()
        win.show_all()
        win.present()

    def do_command_line(self, cmdline):
        args = list(cmdline.get_arguments())
        ask = None
        if "--ask" in args:
            i = args.index("--ask")
            if i + 1 < len(args):
                ask = args[i + 1]
        self.do_activate()
        if ask:
            self.win.ask(ask)
        else:
            self.win.entry.grab_focus()
        return 0


def main(argv=None):
    app = AIApplication()
    return app.run(argv if argv is not None else sys.argv)


if __name__ == "__main__":
    sys.exit(main())
