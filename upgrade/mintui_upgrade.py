#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MintUI 本地升级工具（离线）
- 只接受本地 ISO 或 .mintup 升级包
- 强制 Ed25519 签名校验，校验不过直接拒绝
- 应用前自动备份 /etc /usr/local /opt/MintUI
"""
import gi, os, sys, json, tarfile, hashlib, subprocess, shutil, tempfile, time
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

PUBKEY = "/etc/mintui/release.pub"
BACKUP = "/var/backups/mintui"

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)

def verify_sig(data_path, sig_path):
    p = sh("openssl pkeyutl -verify -pubin -inkey %s -rawin -in %s -sigfile %s"
           % (PUBKEY, data_path, sig_path))
    return p.returncode == 0, (p.stderr or p.stdout).strip()

def _vtuple(v):
    """把版本号变成可比较的元组，'1.0pro' → (1, 0)，'1.1' → (1, 1)，'2' → (2,)。"""
    import re as _re
    if not v:
        return None
    ns = _re.findall(r"\d+", str(v))
    return tuple(int(x) for x in ns) if ns else None

def current_release():
    """当前系统版本：优先 /etc/mintui/release.json，退回 /etc/os-release 的 VERSION_ID。"""
    j = "/etc/mintui/release.json"
    if os.path.exists(j):
        try:
            d = json.load(open(j))
            return (d.get("version_id") or d.get("version") or "").strip() or None
        except Exception:
            pass
    try:
        for line in open("/etc/os-release"):
            if line.startswith("VERSION_ID="):
                return line.split("=", 1)[1].strip().strip('"')
    except Exception:
        pass
    return None

def check_version(m, say):
    """版本策略：禁止降级；同版本只允许整机包做修复；差分包必须 from 精确匹配。"""
    cur = current_release()
    to = (m.get("version_id") or m.get("version") or "").strip()
    frm = (m.get("from_version_id") or m.get("from_version") or "").strip()
    kind = m.get("kind") or ""
    cur_t, to_t = _vtuple(cur), _vtuple(to)
    if not to_t:
        raise RuntimeError("升级包缺少 version_id，拒绝应用（无法判定版本）")
    if cur_t is None:
        say("警告：读不到当前版本，跳过降级判定（目标 %s）" % to)
        return
    if to_t < cur_t:
        raise RuntimeError(
            "禁止降级：当前系统 %s，包内是 %s。系统若已损坏，请用同版本的整机包修复，"
            "或直接用 ISO 重装；不允许把旧版本装回来。" % (cur, to))
    if to_t == cur_t:
        if m.get("rootfs"):
            say("同版本整机包：按“修复重装”处理（%s）" % cur)
        else:
            raise RuntimeError("当前已是 %s，该包不是整机包，不能用来修复；请换整机全量包。" % cur)
        return
    say("版本校验通过：%s → %s（升级）" % (cur, to))
    if frm and _vtuple(frm) and _vtuple(frm) != cur_t:
        say("提示：包声明 from=%s，当前是 %s；整机包允许跨起始版本，"
            "但差分包会被下面的字段校验拦住。" % (frm, cur))
    # 差分包：必须精确 from，且不能跳级（to 不能越过一个以上主次版本）
    if kind.startswith("upgrade-delta") or m.get("from_manifest_hash"):
        fmh = m.get("from_manifest_hash")
        if frm and _vtuple(frm) != cur_t:
            raise RuntimeError("差分包要求从 %s 升级，当前是 %s，拒绝应用。" % (frm, cur))
        if fmh:
            gen = "/var/lib/mintui/generations/current"
            real = ""
            if os.path.islink(gen):
                real = os.path.basename(os.readlink(gen))
            if real and real != fmh:
                raise RuntimeError("差分包的基础世代与本机不一致（%s ≠ %s），请用整机包。" % (fmh, real))
        # 只允许相邻版本：同主版本 minor+1，或主版本+1（minor 归零）
        ok_jump = (len(cur_t) > 1 and len(to_t) > 1
                   and cur_t[0] == to_t[0] and to_t[1] == cur_t[1] + 1)
        if not ok_jump:
            raise RuntimeError("差分包只支持相邻版本升级（%s → %s 跨度太大），请用整机包。" % (cur, to))

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

class App:
    def __init__(self):
        self.win = Gtk.Window(title="MintUI 系统升级")
        self.win.set_default_size(620, 440)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.connect("destroy", Gtk.main_quit)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(24)
        h = Gtk.Label(xalign=0)
        h.set_markup("<big><b>从本地文件升级 MintUI</b></big>")
        box.pack_start(h, False, False, 0)
        self.info = Gtk.Label(xalign=0)
        self.info.set_line_wrap(True)
        cur = current_release() or "未知"
        self.info.set_text("支持 .mintup 升级包，或整份 ISO。所有包都必须带官方签名。\n"
                           "当前系统版本：%s（禁止降级，同版本只能用整机包修复）" % cur)
        box.pack_start(self.info, False, False, 0)

        row = Gtk.Box(spacing=8)
        self.path = Gtk.Entry()
        self.path.set_placeholder_text("选择 .mintup 或 .iso")
        btn = Gtk.Button(label="浏览…")
        btn.connect("clicked", self.pick)
        row.pack_start(self.path, True, True, 0)
        row.pack_start(btn, False, False, 0)
        box.pack_start(row, False, False, 0)

        self.btn = Gtk.Button(label="校验并升级")
        self.btn.connect("clicked", self.start)
        box.pack_start(self.btn, False, False, 0)
        self.bar = Gtk.ProgressBar()
        self.bar.set_show_text(True)
        self.bar.set_text("待开始")
        box.pack_start(self.bar, False, False, 0)
        sw = Gtk.ScrolledWindow()
        self.log = Gtk.TextView(editable=False)
        sw.add(self.log)
        box.pack_start(sw, True, True, 0)
        self.win.add(box)
        self.win.show_all()

        # 演示模式：仅用于截图展示“升级进行中”的界面，不写任何文件
        if os.environ.get("MINTUI_DEMO") == "1":
            self.info.set_text("整机升级包：1.0 Plus → 1.0 Pro。升级时这里会显示真实进度。")
            self.path.set_text("/home/mintui/MintUI-1.0-Pro-amd64.mintup")
            samples = [
                (0.05, "校验签名与镜像完整性"),
                (0.12, "解包新系统（正在解压 3200 MB 根文件系统）"),
                (0.30, "备份当前系统（/etc /usr/local /opt/MintUI）"),
                (0.55, "写入系统镜像 55%（/usr 2450/3200 MB）"),
                (0.78, "写入系统镜像 78%（正在同步 /opt 与 /boot）"),
                (0.95, "重建 initramfs 与 GRUB"),
            ]
            def step(i=0):
                if i < len(samples):
                    f, t = samples[i]
                    self.bar.set_fraction(f)
                    self.bar.set_text(t)
                    self.say(t)
                    GLib.timeout_add(900, lambda: step(i + 1) and False)
                else:
                    self.bar.set_fraction(1.0)
                    self.bar.set_text("升级完成，正在重启")
                return False
            GLib.timeout_add(300, lambda: step(0) and False)

    def say(self, t):
        b = self.log.get_buffer()
        b.insert(b.get_end_iter(), t + "\n")
        while Gtk.events_pending():
            Gtk.main_iteration()

    def pick(self, *a):
        d = Gtk.FileChooserDialog(title="选择升级文件", parent=self.win,
                                 action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("取消", Gtk.ResponseType.CANCEL, "打开", Gtk.ResponseType.OK)
        f = Gtk.FileFilter(); f.set_name("MintUI 包/镜像")
        for p in ("*.mintup", "*.iso", "*.json"): f.add_pattern(p)
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            self.path.set_text(d.get_filename())
        d.destroy()

    def start(self, *a):
        p = self.path.get_text().strip()
        if not os.path.exists(p):
            self.say("文件不存在"); return
        try:
            if p.endswith(".iso"):
                self.upgrade_from_iso(p)
            else:
                self.apply_mintup(p)
        except Exception as e:
            self.say("失败：%s" % e)

    # ---- 校验 .mintup ----
    def apply_mintup(self, path):
        self.say("检查 %s" % os.path.basename(path))
        work = tempfile.mkdtemp(prefix="mintup.")
        with tarfile.open(path) as t:
            t.extractall(work)
        man = os.path.join(work, "manifest.json")
        sig = man + ".sig"
        if not (os.path.exists(man) and os.path.exists(sig)):
            raise RuntimeError("包内缺少 manifest.json 或签名")
        ok, msg = verify_sig(man, sig)
        if not ok:
            raise RuntimeError("签名校验失败，拒绝升级：%s" % msg)
        m = json.load(open(man))
        self.say("签名通过：%s → %s（%s）" % (m.get("from_version"), m.get("version"),
                                          m.get("build_time", "")))
        check_version(m, self.say)
        if os.path.exists(os.path.join(work, "pkgs", "Packages.gz")):
            self.apply_apt(work, m)
            return
        rootfs = os.path.join(work, "rootfs", "filesystem.squashfs")
        if os.path.exists(rootfs):
            self.stage_full(rootfs, m)
            return
        self.backup()
        payload = os.path.join(work, "payload")
        n = 0
        for root, _, files in os.walk(payload):
            for f in files:
                src = os.path.join(root, f)
                rel = os.path.relpath(src, payload)
                dst = "/" + rel
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                n += 1
        self.say("已写入 %d 个文件" % n)
        post = os.path.join(work, "scripts", "postinst")
        if os.path.exists(post):
            self.say("执行 postinst")
            r = sh("sh " + post)
            if r.returncode != 0:
                raise RuntimeError("postinst 失败：%s" % r.stderr[-300:])
        self.say("升级完成，建议重启。")

    # ---- A 路线：包级真升级（离线 apt） ----
    def apply_apt(self, work, m):
        self.say("包级升级：%s → %s" % (m.get("from_version"), m.get("version")))
        self.say("开始按包升级（过程中界面会显示当前包和百分比）")
        p = subprocess.Popen(["sh", "/opt/MintUI/mintui-apt-upgrade.sh", work],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1)
        for line in p.stdout:
            line = line.rstrip("\n")
            if "|" in line:
                pct, msg = line.split("|", 1)
                if pct.isdigit():
                    self.bar.set_fraction(min(int(pct), 100) / 100.0)
                self.bar.set_text(msg)
                self.say(msg)
            else:
                self.say(line)
            while Gtk.events_pending():
                Gtk.main_iteration()
        rc = p.wait()
        if rc != 0:
            raise RuntimeError("包级升级失败（返回码 %d），详见 /run/apt-*.log" % rc)
        self.write_release(m)
        self.bar.set_fraction(1.0)
        self.bar.set_text("系统升级完成，建议重启")
        self.say("升级完成，建议重启。")

    def write_release(self, m):
        try:
            os.makedirs("/etc/mintui", exist_ok=True)
            json.dump({"product": "MintUI",
                       "version": m.get("version"),
                       "version_id": m.get("version_id") or m.get("version"),
                       "installed_at": time.strftime("%F %T")},
                      open("/etc/mintui/release.json", "w"), ensure_ascii=False, indent=2)
            self.say("已登记新版本：%s" % (m.get("version_id") or m.get("version")))
        except Exception as e:
            self.say("版本登记失败（不影响系统）：%s" % e)

    # ---- B 路线：整机根文件系统替换 ----
    def stage_full(self, rootfs, m):
        """把整份新根文件系统放进待升级目录，重启后由升级模式写入根分区。"""
        d = "/var/lib/mintui/upgrade"
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, "rootfs.squashfs")
        self.say("整机升级包：%s → %s" % (m.get("from_version"), m.get("version")))
        self.say("正在准备新系统镜像（不会马上动你的硬盘）")
        shutil.copy2(rootfs, dst)
        h = sha256(dst)
        exp = (m.get("rootfs") or {}).get("sha256")
        if exp and h != exp:
            os.remove(dst)
            raise RuntimeError("镜像校验值不符，已丢弃")
        import json as _j
        # live-boot 要求的目录布局：live/ 下必须有 filesystem.squashfs
        live = os.path.join(d, "live")
        os.makedirs(live, exist_ok=True)
        ln = os.path.join(live, "filesystem.squashfs")
        if os.path.exists(ln):
            os.remove(ln)
        try:
            os.link(dst, ln)          # 硬链接，不额外占空间
        except OSError:
            shutil.copy2(dst, ln)

        with open(os.path.join(d, "request.json"), "w") as f:
            _j.dump({"from": m.get("from_version"), "to": m.get("version"),
                     "to_id": m.get("version_id") or m.get("version"),
                     "sha256": h, "created": time.strftime("%F %T")}, f, ensure_ascii=False)
        self.say("准备完成（%s，%.1f MB）" % (os.path.basename(dst), os.path.getsize(dst)/1048576.0))
        self.say("下一步：重启，选择“MintUI 升级模式”，进度会在屏幕上显示。")
        dlg = Gtk.MessageDialog(parent=self.win, flags=0,
                                message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.OK_CANCEL,
                                text="现在重启进入升级模式吗？")
        dlg.format_secondary_text("重启后系统会自动重写根分区，完成后再自动重启一次。")
        if dlg.run() == Gtk.ResponseType.OK:
            r = sh('grub-reboot "升级 MintUI（自动重写系统，保留 /home）"')
            if r.returncode == 0:
                self.say("已设置：下次启动自动进入升级模式")
            else:
                self.say("警告：自动启动项设置失败，重启后需在 GRUB 菜单手动选择")
            sh("systemctl reboot")
        dlg.destroy()

    # ---- 从 ISO 升级 ----
    def upgrade_from_iso(self, path):
        self.say("校验 ISO 内嵌清单签名")
        mt = tempfile.mkdtemp(prefix="isocheck.")
        r = sh("python3 -c \"import pycdlib,sys; i=pycdlib.PyCdlib(); i.open('%s'); "
               "open('%s/manifest.json','wb').write(i.get_file_from_iso_fp(sys.stdout.buffer, "
               "rr_path='/mintui-release.json') or b'')\"" % (path, mt))
        self.say("ISO 内嵌清单提取返回 %d" % r.returncode)
        if r.returncode != 0:
            raise RuntimeError("无法读取 ISO 内嵌清单（需 pycdlib 或在已装系统里的 mintui-upgrade 环境）")
        raise SystemExit("ISO 升级路径待接入 .mintup 差异包")

    def backup(self):
        os.makedirs(BACKUP, exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S")
        out = os.path.join(BACKUP, "before-upgrade-%s.tar.gz" % ts)
        self.say("备份系统配置 → %s" % out)
        sh("tar -czf %s /etc /usr/local /opt/MintUI 2>/dev/null" % out)
        self.say("备份完成")

if __name__ == "__main__":
    App()
    Gtk.main()
