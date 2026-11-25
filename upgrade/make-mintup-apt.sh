#!/bin/bash
# 制作 A 路线升级包（离线 apt 包级升级）
# 用法：bash make-mintup-apt.sh <deb目录> "<from_version>" "<version>" ["<version_id>"]
set -e
cd "$(dirname "$0")"
DEBDIR=${1:?缺少 deb 目录}
FROM=${2:-1.0 Plus}
VER=${3:-1.0 Pro}
VID=${4:-1.0pro}
OUTPKG="out/MintUI-${VER// /-}-amd64-patch.mintup"
WORK=/tmp/mintup-apt
rm -rf "$WORK"; mkdir -p "$WORK/pkgs" "$WORK/scripts"
cp -a "$DEBDIR"/*.deb "$WORK/pkgs/"
echo "[1/4] 生成 Packages 索引"
unshare -rm bash -c "chroot $PWD/plus /usr/bin/env -i PATH=/usr/bin:/bin \
  dpkg-scanpackages '$WORK/pkgs' /dev/null | gzip -9c > '$WORK/pkgs/Packages.gz'"
echo "[2/4] 写 manifest 并签名"
python3 - "$WORK" "$FROM" "$VER" "$VID" <<'PY'
import hashlib, json, os, sys, time
work, frm, ver, vid = sys.argv[1:5]
files = {}
for d, _, fs in os.walk(os.path.join(work, "pkgs")):
    for f in fs:
        p = os.path.join(d, f); rel = os.path.relpath(p, work)
        files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
man = {"product": "MintUI", "kind": "upgrade-apt", "from_version": frm,
       "version": ver, "version_id": vid, "arch": "amd64",
       "build_time": time.strftime("%FT%T%z"), "files": files}
json.dump(man, open(os.path.join(work, "manifest.json"), "w"), ensure_ascii=False, indent=2)
print("包数:", len(files))
PY
openssl pkeyutl -sign -inkey keys/release.key -rawin \
  -in "$WORK/manifest.json" -out "$WORK/manifest.json.sig"
printf '#!/bin/sh\nexit 0\n' > "$WORK/scripts/postinst"; chmod +x "$WORK/scripts/postinst"
echo "[3/4] 打包"
tar -czf "$OUTPKG" -C "$WORK" .
echo "[4/4] 外层校验与签名"
sha256sum "$OUTPKG" > "$OUTPKG.sha256"
openssl pkeyutl -sign -inkey keys/release.key -rawin \
  -in "$OUTPKG.sha256" -out "$OUTPKG.sha256.sig"
openssl pkeyutl -verify -pubin -inkey keys/release.pub -rawin \
  -in "$OUTPKG.sha256" -sigfile "$OUTPKG.sha256.sig"
ls -lh "$OUTPKG"
