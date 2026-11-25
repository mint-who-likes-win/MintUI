#!/bin/bash
# 生成 .mintup 升级包（1.0 Plus → 1.0 Pro），Ed25519 签名
set -e
cd "$(dirname "$0")"
R="$PWD/base"
STAGE="$PWD/mintup-stage"
OUT="$PWD/out"
rm -rf "$STAGE"; mkdir -p "$STAGE/payload" "$STAGE/scripts" "$OUT"

stage() { # src_rel...
  for f in "$@"; do
    mkdir -p "$STAGE/payload/$(dirname "$f")"
    cp -aL "$R/$f" "$STAGE/payload/$f"
  done
}

echo "[1/5] 收集变更文件"
stage etc/os-release etc/lsb-release etc/issue etc/issue.net etc/mintui-release
stage usr/local/bin/mintui-install usr/local/bin/mint usr/local/bin/mintui-guard \
      usr/local/bin/mintui-mode usr/local/bin/mintui-upgrade usr/local/bin/mintui-driver-setup \
      usr/local/bin/mintui-oobe
stage opt/MintUI/mintui_install.py opt/MintUI/mintui_upgrade.py
stage etc/mintui/release.pub etc/xdg/autostart/mintui-installer.desktop
stage usr/share/applications/mintui-installer.desktop usr/share/applications/mintui-upgrade.desktop
stage etc/mintui/desktop.conf 2>/dev/null || true

echo "[2/5] postinst（清 Calamares、刷桌面缓存）"
cat > "$STAGE/scripts/postinst" <<'EOF'
#!/bin/sh
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get -o APT::Sandbox::User=root -y purge calamares calamares-settings-debian 2>/dev/null || true
apt-get -o APT::Sandbox::User=root -y autoremove --purge 2>/dev/null || true
rm -f /etc/xdg/autostart/mintui-oobe.desktop
update-desktop-database /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true
echo "MintUI 升级完成：1.0 Pro"
EOF
chmod +x "$STAGE/scripts/postinst"

echo "[3/5] manifest.json"
python3 - "$STAGE" <<'PY'
import sys, os, json, hashlib, time
S = sys.argv[1]
files = {}
for root, _, fs in os.walk(os.path.join(S, "payload")):
    for f in fs:
        p = os.path.join(root, f)
        rel = os.path.relpath(p, os.path.join(S, "payload"))
        files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
man = {
    "product": "MintUI",
    "kind": "upgrade",
    "from_version": "1.0 Plus",
    "version": "1.0 Pro",
    "version_id": "1.0pro",
    "arch": "amd64",
    "build_time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "files": files,
}
json.dump(man, open(os.path.join(S, "manifest.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print("文件数：", len(files))
PY

echo "[4/5] 签名"
openssl pkeyutl -sign -inkey keys/release.key -rawin -in "$STAGE/manifest.json" -out "$STAGE/manifest.json.sig"
openssl pkeyutl -verify -pubin -inkey keys/release.pub -rawin -in "$STAGE/manifest.json" -sigfile "$STAGE/manifest.json.sig"

echo "[5/5] 打包"
cd "$STAGE"
tar -czf "$OUT/MintUI-1.0-Pro-amd64.mintup" manifest.json manifest.json.sig payload scripts
cd "$OUT"
sha256sum MintUI-1.0-Pro-amd64.mintup > MintUI-1.0-Pro-amd64.mintup.sha256
openssl pkeyutl -sign -inkey ../keys/release.key -rawin -in MintUI-1.0-Pro-amd64.mintup.sha256 -out MintUI-1.0-Pro-amd64.mintup.sha256.sig
ls -lh MintUI-1.0-Pro-amd64.mintup*
