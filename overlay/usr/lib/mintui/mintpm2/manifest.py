"""包清单：schema、版本比较、依赖约束、规范化。"""

import hashlib
import json
import re

from . import FORMAT
from .layout import allowed, normalize

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+._-]{0,63}$")
BLOB_RE = re.compile(r"^[0-9a-f]{64}$")
DEP_RE = re.compile(r"^([a-z0-9][a-z0-9+._-]{0,63})(?:\s*(>=|<=|>|<|=)\s*([0-9][0-9a-zA-Z.+~-]*))?$")


class ManifestError(ValueError):
    pass


def canonical_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(obj):
    return hashlib.sha256(canonical_bytes(obj)).hexdigest()


class Version:
    """只做 MintUI 需要的比较：数字段 + 可选后缀，缺段按 0 处理。"""

    def __init__(self, text):
        self.text = str(text).strip()
        main, _, suffix = self.text.partition("~")
        self.segments = []
        for part in re.split(r"[.]", main):
            num = re.match(r"^(\d+)", part or "0")
            self.segments.append(int(num.group(1)) if num else 0)
        self.suffix = suffix

    def _key(self):
        return tuple(self.segments)

    def __eq__(self, other):
        return self._key() == Version(other)._key()

    def __lt__(self, other):
        a, b = self._key(), Version(other)._key()
        width = max(len(a), len(b))
        a = a + (0,) * (width - len(a))
        b = b + (0,) * (width - len(b))
        return a < b

    def __gt__(self, other):
        return Version(other) < self

    def __le__(self, other):
        return not self > other

    def __ge__(self, other):
        return not self < other

    def __repr__(self):
        return self.text


def full_version(meta):
    rel = int(meta.get("release", 1) or 1)
    return f"{meta['version']}-{rel}" if rel else str(meta["version"])


def parse_dep(text):
    match = DEP_RE.match(str(text).strip())
    if not match:
        raise ManifestError(f"依赖写法不对：{text}")
    name, op, ver = match.groups()
    return name, op, ver


def dep_satisfied(meta, op, ver):
    if op is None:
        return True
    current = Version(meta["version"])
    want = Version(ver)
    return {
        ">=": current >= want,
        "<=": current <= want,
        ">": current > want,
        "<": current < want,
        "=": current == want,
    }[op]


def validate(meta, strict=True):
    if not isinstance(meta, dict):
        raise ManifestError("清单不是 JSON 对象")
    if meta.get("format") != FORMAT:
        raise ManifestError(f"不是 {FORMAT} 包（format={meta.get('format')!r}）")

    name = meta.get("name")
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ManifestError(f"包名不合法：{name!r}")

    version = str(meta.get("version", "")).strip()
    if not version:
        raise ManifestError("缺少 version")
    try:
        int(meta.get("release", 1))
    except (TypeError, ValueError):
        raise ManifestError("release 必须是整数")

    targets = meta.get("targets")
    if not isinstance(targets, list) or not targets:
        raise ManifestError("targets 必须是非空列表")

    blobs = meta.get("files")
    if not isinstance(blobs, dict):
        raise ManifestError("files 必须是 {sha256: size} 映射")

    seen = set()
    for entry in targets:
        if not isinstance(entry, dict):
            raise ManifestError("targets 每项必须是对象")
        path = normalize(entry.get("path", ""))
        if path in seen:
            raise ManifestError(f"同一个目标路径出现了两次：{path}")
        seen.add(path)
        if strict and not allowed(path):
            raise ManifestError(f"目标路径不在私有白名单里：{path}")
        kind = entry.get("kind", "file")
        if kind not in ("file", "symlink", "tree"):
            raise ManifestError(f"不认识的 kind：{kind}")
        if kind in ("file", "tree"):
            blob = entry.get("blob")
            if not isinstance(blob, str) or not BLOB_RE.match(blob):
                raise ManifestError(f"{path} 缺少合法 blob")
            if blob not in blobs:
                raise ManifestError(f"{path} 指向的 blob 不在 files 清单里")
        if kind == "symlink":
            target = normalize(entry.get("target", ""))
            if not target:
                raise ManifestError(f"{path} 是软链但没写 target")
        mode = str(entry.get("mode", "0644"))
        if not re.match(r"^0?[0-7]{3,4}$", mode):
            raise ManifestError(f"{path} 的 mode 不合法：{mode}")

    for dep in meta.get("depends", []) or []:
        parse_dep(dep)

    return meta


def load_bytes(raw):
    try:
        meta = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ManifestError(f"清单解析失败：{exc}")
    return validate(meta)


def describe(meta, width=0):
    """一行摘要，给列表用。"""
    return meta.get("summary") or meta.get("description") or ""
