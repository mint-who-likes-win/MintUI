"""mpkg 容器：tar.xz，里面只有清单、签名和一堆内容块。

布局（和旧的 .mint 不一样，没有 data/、没有脚本目录）：

    mintpkg.json        规范化 JSON 清单（被签名的就是它）
    mintpkg.sig         Ed25519 分离签名，对 mintpkg.json 的字节签
    blobs/<sha256>      文件内容，按内容哈希命名

读包时先把清单和签名取出来校验，通过了才碰 blobs。
"""

import json
import os
import tarfile
import tempfile

from . import FORMAT
from .manifest import canonical_bytes, load_bytes
from .signing import sha256_file, verify_blob

MANIFEST_NAME = "mintpkg.json"
SIGNATURE_NAME = "mintpkg.sig"
BLOB_PREFIX = "blobs/"


class PackageError(RuntimeError):
    pass


class Package:
    def __init__(self, path, meta, raw_manifest, blob_dir):
        self.path = path
        self.meta = meta
        self.raw_manifest = raw_manifest
        self.blob_dir = blob_dir

    @property
    def name(self):
        return self.meta["name"]

    @property
    def version(self):
        return self.meta["version"]

    def blob_path(self, sha):
        return os.path.join(self.blob_dir, sha)

    def open_blob(self, sha):
        return open(self.blob_path(sha), "rb")


def read(path, pub_key=None, require_signature=True, workdir=None):
    """打开并校验包；返回 Package，blobs 暂存在 workdir 里。"""
    if not os.path.exists(path):
        raise PackageError(f"包不存在：{path}")
    workdir = workdir or tempfile.mkdtemp(prefix="mintpkg-")
    os.makedirs(workdir, exist_ok=True)
    blob_dir = os.path.join(workdir, "blobs")
    os.makedirs(blob_dir, exist_ok=True)

    with tarfile.open(path, "r:xz") as tar:
        names = tar.getnames()
        for required in (MANIFEST_NAME, SIGNATURE_NAME):
            if required not in names:
                raise PackageError(f"{os.path.basename(path)} 里缺少 {required}")
        manifest_file = tar.extractfile(MANIFEST_NAME)
        raw = manifest_file.read()
        sig = tar.extractfile(SIGNATURE_NAME).read()

        if require_signature:
            if not pub_key:
                raise PackageError("没有公钥，无法校验签名")
            if not verify_blob(raw, sig, pub_key):
                raise PackageError(f"签名校验不通过：{os.path.basename(path)}")

        meta = load_bytes(raw)

        for sha in meta["files"]:
            member = tar.getmember(BLOB_PREFIX + sha)
            if not member.isfile():
                raise PackageError(f"blob 不是普通文件：{sha}")
            target = os.path.join(blob_dir, sha)
            with tar.extractfile(member) as src, open(target, "wb") as dst:
                dst.write(src.read())

    # 逐个内容校验，坏一个就整体拒绝
    for sha, size in meta["files"].items():
        blob = os.path.join(blob_dir, sha)
        if not os.path.exists(blob):
            raise PackageError(f"包里缺内容：{sha}")
        if sha256_file(blob) != sha:
            raise PackageError(f"内容哈希对不上：{sha}")
        if size and os.path.getsize(blob) != int(size):
            raise PackageError(f"内容大小对不上：{sha}")

    return Package(path, meta, raw, blob_dir)


def write(path, meta, blobs, key_path):
    """打包：blobs 是 {sha256: 本地路径}。"""
    from .signing import sign_blob

    raw = canonical_bytes(meta)
    sig = sign_blob(raw, key_path)
    with tarfile.open(path, "w:xz") as tar:
        info = tarfile.TarInfo(MANIFEST_NAME)
        info.size = len(raw)
        info.mode = 0o644
        tar.addfile(info, _Bytes(raw))
        info = tarfile.TarInfo(SIGNATURE_NAME)
        info.size = len(sig)
        info.mode = 0o644
        tar.addfile(info, _Bytes(sig))
        for sha, blob_path in blobs.items():
            ti = tar.gettarinfo(blob_path, arcname=BLOB_PREFIX + sha)
            ti.size = os.path.getsize(blob_path)
            ti.mode = 0o644
            ti.uname = ti.gname = ""
            with open(blob_path, "rb") as handle:
                tar.addfile(ti, handle)


class _Bytes:
    """给 tarfile 用的最小 file-like。"""

    def __init__(self, data):
        self.data = data
        self.pos = 0

    def read(self, n=-1):
        if n is None or n < 0:
            chunk = self.data[self.pos:]
            self.pos = len(self.data)
            return chunk
        chunk = self.data[self.pos:self.pos + n]
        self.pos += len(chunk)
        return chunk


def inspect(path):
    """不校验签名，只看清单（用于 mint info 之类）。"""
    with tarfile.open(path, "r:xz") as tar:
        raw = tar.extractfile(MANIFEST_NAME).read()
    return json.loads(raw.decode("utf-8"))
