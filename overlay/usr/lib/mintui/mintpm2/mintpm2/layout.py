"""路径布局：一切私有目录只在这里出现一次。"""

import os

STORE = "/usr/lib/mintui/store"
BIN = "/usr/lib/mintui/bin"
ICONS = "/usr/lib/mintui/icons"
APPLICATIONS = "/usr/lib/mintui/applications"
SHARE = "/usr/lib/mintui/share"
KEYS = "/etc/mintui/keys"
CONF = "/etc/mintui/mintpm.conf"

STATE = "/var/lib/mintui"
DB = "/var/lib/mintui/db.sqlite3"
GENERATIONS = "/var/lib/mintui/generations"
CACHE = "/var/lib/mintui/cache"

# 允许包往哪些地方放东西（前缀白名单，防止包乱写系统目录）
ALLOWED_PREFIXES = (
    "/usr/lib/mintui/",
    "/usr/share/applications/",
    "/usr/share/dbus-1/",
    "/usr/share/gnome-shell/search-providers/",
    "/usr/local/bin/",
)

PRIVATE_PREFIX = "/usr/lib/mintui/"


class Paths:
    """按 root 前缀解析的路径集合；--root 用于沙箱测试与离线装系统。"""

    def __init__(self, root="/"):
        self.root = os.path.abspath(root) if root not in ("", "/") else "/"

    def abs(self, path):
        path = os.path.normpath(path)
        if not path.startswith("/"):
            raise ValueError(f"路径必须是绝对路径：{path}")
        if self.root == "/":
            return path
        return os.path.join(self.root, path.lstrip("/"))

    def __getattr__(self, item):
        const = globals().get(item)
        if not isinstance(const, str):
            raise AttributeError(item)
        return self.abs(const)


def allowed(path):
    path = os.path.normpath(path)
    return any(path.startswith(p) for p in ALLOWED_PREFIXES)


def normalize(path):
    path = os.path.normpath(str(path).strip())
    if ".." in path.split("/"):
        raise ValueError(f"路径里不允许出现 ..：{path}")
    return path
