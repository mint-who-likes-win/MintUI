"""MintUI AI 的引擎：配置、API 调用、命令执行、多轮工具循环。

不依赖 requests，只用标准库 urllib，保证在最小化安装的系统上也能跑。
"""

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

CONFIG_DIR = os.path.expanduser("~/.config/mintui/ai")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
HISTORY_PATH = os.path.join(CONFIG_DIR, "history.json")

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

MAX_ROUNDS = 12
CMD_TIMEOUT = 180
OUT_LIMIT = 6000
HISTORY_CHAR_BUDGET = 26000

_CMD_RE = re.compile(r"```(?:bash|sh|shell|zsh|console)\s*\n(.*?)```", re.S)
_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# 工程护栏：这些模式会直接杀死系统或本进程，任何情况下不发出去
_GUARDS = [
    (re.compile(r"\brm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*r[a-zA-Z]*f?[a-zA-Z]*\s+/(\s|$|\*)"), "拒绝：删除根目录"),
    (re.compile(r"\bmkfs(\.\w+)?\s+[^\n]*\s/dev/(sd|nvme|vd|hd)"), "拒绝：格式化块设备"),
    (re.compile(r"\bdd\b[^\n]*\bof=/dev/(sd|nvme|vd|hd)"), "拒绝：dd 写块设备"),
    (re.compile(r"\b(pkill|killall)\b[^\n]*\b(python3?|mintui|gnome-shell|Xorg|dbus)\b"), "拒绝：可能杀死自身或桌面会话"),
    (re.compile(r"\bkill\s+-9\s+-1\b"), "拒绝：杀全部进程"),
    (re.compile(r"\brm\s+-rf\s+/boot(\s|$)"), "拒绝：清空 /boot"),
    (re.compile(r"\bchmod\s+-R\s+000\s+/(\s|$)"), "拒绝：锁死根目录权限"),
    # 1.1：引导与分区属于"修坏了就进不去系统"的一类，AI 只解释、不动手
    (re.compile(r"\bgrub-(install|mkconfig|mkimage|mkpasswd)\b|\bgrub2-(install|mkconfig)\b"),
     "拒绝：改引导（GRUB）。请用户自己在终端确认后执行"),
    (re.compile(r"\bdd\b[^\n]*\bof=/boot/"), "拒绝：往 /boot 写裸数据"),
    (re.compile(r"\brm\s+(-[a-zA-Z]+\s+)*[^\n]*/boot/(?!.*\.log)"), "拒绝：删 /boot 里的东西"),
    (re.compile(r"\b(mv|cp)\s+[^\n]*\s/boot/"), "拒绝：往 /boot 塞文件"),
    (re.compile(r"\b(parted|fdisk|sfdisk|sgdisk|gdisk|cfdisk)\b"), "拒绝：改分区表"),
    (re.compile(r"\bwipefs\b|\bblkdiscard\b"), "拒绝：擦除磁盘签名"),
    (re.compile(r"\b(apt|apt-get|dpkg)\s+[^\n]*(purge|remove)\s+[^\n]*(linux-image|grub|systemd)"),
     "拒绝：卸掉内核 / 引导 / init，机器会起不来"),
]


class Config:
    def __init__(self, base_url=DEFAULT_BASE_URL, api_key="", model=DEFAULT_MODEL,
                 temperature=0.2, auto_run=True, timeout=120):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.auto_run = auto_run
        self.timeout = timeout

    @property
    def ready(self):
        return bool(self.api_key.strip()) and bool(self.base_url.strip()) and bool(self.model.strip())

    def as_dict(self):
        return {"base_url": self.base_url, "api_key": self.api_key, "model": self.model,
                "temperature": self.temperature, "auto_run": self.auto_run, "timeout": self.timeout}

    @classmethod
    def load(cls):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return cls()
        c = cls()
        for k in ("base_url", "api_key", "model", "temperature", "auto_run", "timeout"):
            if k in d and d[k] is not None:
                setattr(c, k, d[k])
        return c

    def save(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.as_dict(), f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)
        os.chmod(CONFIG_PATH, 0o600)


def load_history():
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def save_history(messages):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(messages, f, ensure_ascii=False)
    except Exception:
        pass


def transcript(text):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        path = os.path.join(CONFIG_DIR, "transcript-%s.log" % time.strftime("%Y%m%d"))
        with open(path, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), text))
    except Exception:
        pass


REPO_DIR = "/usr/lib/mintui/repo"
DB_PATH = "/var/lib/mintui/db.sqlite3"


def repo_catalog(limit=60):
    """扫本机 mintpm2 仓库，给模型一份实时清单：只能从这里面挑包。"""
    import sqlite3
    import tarfile

    rows = []
    try:
        names = sorted(os.listdir(REPO_DIR))
    except OSError:
        names = []
    for fn in names[:limit]:
        if not fn.endswith(".mintpkg"):
            continue
        path = os.path.join(REPO_DIR, fn)
        try:
            with tarfile.open(path, "r:*") as tar:
                member = next((m for m in tar.getmembers() if m.name == "mintpkg.json"), None)
                if member is None:
                    continue
                meta = json.loads(tar.extractfile(member).read().decode("utf-8"))
            size = int(meta.get("installed_size") or 0) // 1024
            rows.append("- %s %s · %d KB · %s" % (
                meta.get("name"), meta.get("version"), size,
                (meta.get("summary") or "").strip()[:70]))
        except Exception:
            continue

    installed = []
    try:
        con = sqlite3.connect("file:%s?mode=ro" % DB_PATH, uri=True)
        installed = [r[0] for r in con.execute("select name from pkg order by name")]
        con.close()
    except Exception:
        installed = []

    lines = ["# 本机软件仓库（mintpm2 私有仓库，实时清单，只认这里的包名）"]
    lines += rows or ["-（仓库是空的，或 /usr/lib/mintui/repo 下没有 .mintpkg）"]
    lines.append("")
    lines.append("# 已安装（不要重复装，直接告诉用户在哪打开）")
    lines.append("、".join(installed) if installed else "（读不到已装清单）")
    return "\n".join(lines)


_sudo_cache = None


def sudo_prefix():
    """有免密 sudo 就用，没有就普通权限跑。结果缓存。"""
    global _sudo_cache
    if _sudo_cache is None:
        _sudo_cache = []
        if shutil.which("sudo") and os.geteuid() != 0:
            try:
                r = subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=6)
                if r.returncode == 0:
                    _sudo_cache = ["sudo", "-n"]
            except Exception:
                pass
    return _sudo_cache


def guard_reason(cmd):
    for rx, why in _GUARDS:
        if rx.search(cmd):
            return why
    return None


def _clip(text, limit=OUT_LIMIT):
    text = text or ""
    if len(text) <= limit:
        return text
    head = limit // 2
    tail = limit - head - 60
    return text[:head] + "\n…（中间省略 %d 字符）…\n" % (len(text) - head - tail) + text[-tail:]


_GUARD_LOG = "/var/log/mintui/ai-guard.log"


def _guard_log(cmd, why):
    try:
        os.makedirs(os.path.dirname(_GUARD_LOG), exist_ok=True)
        with open(_GUARD_LOG, "a", encoding="utf-8") as f:
            f.write("%s\t%s\t%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), why, cmd.replace("\n", " ")[:300]))
    except Exception:
        pass


def run_command(cmd, timeout=CMD_TIMEOUT):
    """执行一条 shell 命令，返回 (returncode, stdout, stderr)。"""
    why = guard_reason(cmd)
    if why:
        _guard_log(cmd, why)
        return 126, "", ("已被安全护栏拦下：%s。\n"
                         "这条命令会动引导或分区，1.1 起不再由 AI 直接执行："
                         "请用户自己看清楚后在终端里手动运行，并在运行前备份。") % why
    argv = sudo_prefix() + ["bash", "-c", cmd]
    env = dict(os.environ)
    env["PATH"] = _PATH
    env["LANG"] = "C.UTF-8"
    env["LC_ALL"] = "C.UTF-8"
    env["DEBIAN_FRONTEND"] = "noninteractive"
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                           cwd="/", env=env)
        return p.returncode, _clip(p.stdout), _clip(p.stderr)
    except subprocess.TimeoutExpired:
        return 124, "", "命令超过 %d 秒未结束，已终止。需要的话加 timeout 或换更短的操作。" % timeout
    except Exception as e:  # noqa: BLE001
        return 125, "", "执行失败：%s" % e


def extract_commands(text):
    out = []
    for m in _CMD_RE.finditer(text or ""):
        body = m.group(1).strip("\n")
        if body.strip():
            out.append(body)
    return out


def call_api(cfg, messages, timeout=None):
    """调 OpenAI 兼容的 /chat/completions。返回 (ok, content_or_error)。"""
    base = (cfg.base_url or "").strip().rstrip("/")
    if not base:
        return False, "没有填 base_url"
    if not base.endswith("/chat/completions"):
        base += "/chat/completions"
    body = {
        "model": cfg.model,
        "messages": messages,
        "temperature": cfg.temperature,
        "stream": False,
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer %s" % cfg.api_key.strip())
    try:
        with urllib.request.urlopen(req, timeout=timeout or cfg.timeout) as r:
            raw = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:800]
        except Exception:
            detail = ""
        return False, "HTTP %s %s：%s" % (e.code, e.reason, detail)
    except urllib.error.URLError as e:
        return False, "连不上 %s（%s）。检查网络、代理，或 base_url 是否写错。" % (base, e.reason)
    except Exception as e:  # noqa: BLE001
        return False, "请求失败：%s" % e
    try:
        j = json.loads(raw)
        msg = j["choices"][0]["message"]
        content = msg.get("content") or ""
        if isinstance(content, list):  # 有些端点返回分段内容
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        return True, content
    except Exception as e:  # noqa: BLE001
        return False, "返回内容解析失败（%s）：%s" % (e, raw[:400])


def trim_history(messages, budget=HISTORY_CHAR_BUDGET):
    """按字符预算裁剪历史，保留 system 与最近若干条。"""
    if not messages:
        return messages
    head = messages[0] if messages[0].get("role") == "system" else None
    rest = messages[1:] if head else list(messages)
    total = len(json.dumps(rest, ensure_ascii=False))
    while total > budget and len(rest) > 2:
        rest.pop(0)
        total = len(json.dumps(rest, ensure_ascii=False))
    return ([head] if head else []) + rest


class Agent:
    """一次用户提问驱动的多轮循环：模型出命令 → 执行 → 回灌结果 → 直到不再出命令。"""

    def __init__(self, cfg, messages, emit):
        self.cfg = cfg
        self.messages = messages
        self.emit = emit   # emit(kind, payload)

    def turn(self, user_text):
        self.messages.append({"role": "user", "content": user_text})
        transcript("USER: " + user_text)
        for _ in range(MAX_ROUNDS):
            ok, text = call_api(self.cfg, trim_history(self.messages))
            if not ok:
                self.emit("error", text)
                transcript("API-ERROR: " + text)
                return
            transcript("ASSISTANT: " + text)
            self.messages.append({"role": "assistant", "content": text})
            self.emit("assistant", text)

            cmds = extract_commands(text)
            if not cmds:
                save_history(trim_history(self.messages))
                self.emit("done", None)
                return

            results = []
            for i, cmd in enumerate(cmds, 1):
                self.emit("command", cmd)
                transcript("COMMAND: " + cmd)
                rc, out, err = run_command(cmd)
                self.emit("result", {"cmd": cmd, "rc": rc, "out": out, "err": err})
                transcript("RESULT rc=%s\n%s\n%s" % (rc, out, err))
                parts = ["[命令 #%d 执行结果] %s" % (i, cmd), "returncode=%s" % rc]
                if out.strip():
                    parts.append("stdout:\n" + out)
                if err.strip():
                    parts.append("stderr:\n" + err)
                results.append("\n".join(parts))
            self.messages.append({"role": "user", "content": "\n\n".join(results)})
            self.messages = trim_history(self.messages)

        self.emit("error", "连续 %d 轮还在执行命令，先停下。把目标拆小一点再试。" % MAX_ROUNDS)
        save_history(trim_history(self.messages))
