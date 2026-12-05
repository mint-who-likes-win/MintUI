"""签名与校验：包清单用 Ed25519 签，私钥不进镜像。"""

import hashlib
import os
import subprocess

HASH_CHUNK = 1 << 20


class SignatureError(RuntimeError):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(HASH_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _openssl(args, stdin=None):
    try:
        proc = subprocess.run(
            ["openssl"] + args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SignatureError("系统里没有 openssl，无法校验签名") from exc
    return proc.returncode, proc.stdout, proc.stderr


def sign_blob(data, key_path):
    import tempfile

    with tempfile.NamedTemporaryFile(delete=False) as handle:
        handle.write(data)
        name = handle.name
    try:
        code, out, err = _openssl(["pkeyutl", "-sign", "-inkey", key_path, "-rawin", "-in", name])
    finally:
        os.unlink(name)
    if code != 0:
        raise SignatureError(f"签名失败：{err.decode('utf-8', 'replace').strip()}")
    return out


def verify_blob(data, sig, pub_path):
    """只返回 True/False，不抛异常，方便 doctor 汇总。"""
    import tempfile

    if not os.path.exists(pub_path):
        raise SignatureError(f"找不到公钥：{pub_path}")
    with tempfile.NamedTemporaryFile(delete=False) as data_file:
        data_file.write(data)
        data_name = data_file.name
    with tempfile.NamedTemporaryFile(delete=False) as sig_file:
        sig_file.write(sig)
        sig_name = sig_file.name
    try:
        code, _, _ = _openssl(
            ["pkeyutl", "-verify", "-pubin", "-inkey", pub_path, "-rawin",
             "-in", data_name, "-sigfile", sig_name]
        )
    finally:
        os.unlink(data_name)
        os.unlink(sig_name)
    return code == 0


def has_openssl():
    code, _, _ = _openssl(["version"])
    return code == 0
