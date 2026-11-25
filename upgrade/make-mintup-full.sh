#!/bin/bash
# 制作整机升级包（B 路线）：把整份新根文件系统打进 .mintup
# 用法：bash make-mintup-full.sh "<from_version>" "<version>" ["<version_id>"]
set -e
cd "$(dirname "$0")"

FROM=${1:-1.0 Plus}
VER=${2:-1.0 Pro}
VID=${3:-1.0pro}
SQ=${SQ:-iso-pro/live/filesystem.squashfs}
OUTPKG="out/MintUI-${VER// /-}-amd64.mintup"

[ -f "$SQ" ] || { echo "找不到 squashfs：$SQ"; exit 1; }
[ -f keys/release.key ] || { echo "缺少签名私钥 keys/release.key"; exit 1; }

WORK=/tmp/mintup-full
rm -rf "$WORK"; mkdir -p "$WORK/rootfs" "$WORK/scripts"

echo "[1/5] 拷贝根文件系统镜像"
cp --sparse=always "$SQ" "$WORK/rootfs/filesystem.squashfs"

echo "[2/5] 计算校验值并写 manifest"
python3 - "$WORK" "$FROM" "$VER" "$VID" <<'PY'
import hashlib, json, os, sys, time
work, frm, ver, vid = sys.argv[1:5]
sq = os.path.join(work, "rootfs", "filesystem.squashfs")
h = hashlib.sha256(open(sq, "rb").read()).hexdigest()
man = {"product": "MintUI", "kind": "upgrade-full",
       "from_version": frm, "version": ver, "version_id": vid,
       "arch": "amd64", "build_time": time.strftime("%FT%T%z"),
       "files": {},
       "rootfs": {"path": "rootfs/filesystem.squashfs", "sha256": h,
                  "size_mb": round(os.path.getsize(sq) / 1048576.0, 1)}}
json.dump(man, open(os.path.join(work, "manifest.json"), "w"),
          ensure_ascii=False, indent=2)
print("rootfs sha256:", h)
PY

echo "[3/5] 签名 manifest"
openssl pkeyutl -sign -inkey keys/release.key -rawin \
  -in "$WORK/manifest.json" -out "$WORK/manifest.json.sig"

cat > "$WORK/scripts/postinst" <<'EOF'
#!/bin/sh
# 整机包由“升级模式”写入，这里只做收尾提示
echo "MintUI 整机升级包已由升级模式应用"
exit 0
EOF
chmod +x "$WORK/scripts/postinst"

echo "[4/5] 打包"
tar -czf "$OUTPKG" -C "$WORK" .
ls -lh "$OUTPKG"

echo "[5/5] 外层校验值 + 签名"
sha256sum "$OUTPKG" > "$OUTPKG.sha256"
openssl pkeyutl -sign -inkey keys/release.key -rawin \
  -in "$OUTPKG.sha256" -out "$OUTPKG.sha256.sig"
openssl pkeyutl -verify -pubin -inkey keys/release.pub -rawin \
  -in "$OUTPKG.sha256" -sigfile "$OUTPKG.sha256.sig"
echo "完成：$OUTPKG"
