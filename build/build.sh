#!/bin/bash
# 组 MintUI 1.0 Pro ISO：GNOME live + 自研安装器 + ISO 内本地 apt 仓库
set -e
cd "$(dirname "$0")"
R="$PWD/base"
# 底座不存在就先引导，见 build/bootstrap.sh
if [ ! -d "$R/etc" ]; then
  echo "缺少底座 $R —— 先跑：sudo bash build/bootstrap.sh base gui" >&2
  exit 1
fi
OUT="$PWD/iso-pro"
mkdir -p "$PWD/out"

echo "[1/7] 铺 live overlay / 安装器 / 公钥 / live 标记"
cp -a live-overlay/. "$R/"
install -m755 mintui_install.py "$R/usr/local/bin/mintui-install"
install -m755 mintui_install.py "$R/opt/MintUI/mintui_install.py"
install -m755 mintui_upgrade.py "$R/opt/MintUI/mintui_upgrade.py"
install -m755 mintui-apt-upgrade.sh "$R/opt/MintUI/mintui-apt-upgrade.sh"
mkdir -p "$R/etc/mintui"
install -m644 keys/release.pub "$R/etc/mintui/release.pub"
touch "$R/etc/mintui-live"

echo "[2/7] ISO 骨架"
rm -rf "$OUT"
mkdir -p "$OUT/live" "$OUT/boot/grub" "$OUT/mintui-repo"
cp "$R"/boot/vmlinuz-* "$OUT/live/vmlinuz"
cp "$R"/boot/initrd.img-* "$OUT/live/initrd.img"
cp -a repo/pool "$OUT/mintui-repo/pool"
cp repo/Packages.gz "$OUT/mintui-repo/Packages.gz"
cp repo/Packages "$OUT/mintui-repo/Packages" 2>/dev/null || zcat repo/Packages.gz > "$OUT/mintui-repo/Packages"

if [ "${SKIP_SQUASH:-0}" = "1" ] && [ -f "$OUT/live/filesystem.squashfs" ]; then echo "[3/7] 复用已有 squashfs（SKIP_SQUASH=1）"; else
 echo "[3/7] 打 squashfs"

# 家目录必须是 mintui(1000) 的：userns/宿主 uid 1234 进了镜像就是 nobody
chown -R 1000:1000 "$R/home/mintui"
find "$R" -type p -delete 2>/dev/null || true
# 用真 root 打 squashfs：userns 里 uid 1000 会被映射成 nobody，家目录权限会坏
"$PWD/plus/usr/bin/mksquashfs" "$R" "$OUT/live/filesystem.squashfs" -comp zstd -Xcompression-level 3 -b 128K -noappend -no-progress -quiet
ls -lh "$OUT/live/filesystem.squashfs"
fi

echo "[4/7] GRUB 菜单"
mkdir -p "$OUT/boot/grub/fonts"
cp "$R/usr/share/grub/unicode.pf2" "$OUT/boot/grub/fonts/"

cat > "$OUT/boot/grub/grub.cfg" <<'EOF'
set default="0"
set timeout=10
set timeout_style=menu

insmod all_video
insmod gfxterm
insmod png

if loadfont /boot/grub/fonts/unicode.pf2 ; then
    set gfxmode=auto
    set gfxpayload=keep
    terminal_output gfxterm
else
    terminal_output console
fi

menuentry "启动 MintUI 1.0 Pro（安装 / 试用）" {
    linux /live/vmlinuz boot=live components locales=zh_CN.UTF-8 console=tty0 console=ttyS0,115200 loglevel=7 plymouth.enable=0 i915.enable_psr=0 i915.enable_fbc=0 i915.enable_dc=0
    initrd /live/initrd.img
}

menuentry "启动 MintUI 1.0 Pro（安全图形模式 nomodeset）" {
    linux /live/vmlinuz boot=live components nomodeset locales=zh_CN.UTF-8 console=tty0
    initrd /live/initrd.img
}

menuentry "启动 MintUI 1.0 Pro（详细日志，排查用）" {
    linux /live/vmlinuz boot=live components loglevel=7 locales=zh_CN.UTF-8 console=tty0
    initrd /live/initrd.img
}

menuentry "控制台修复模式（不启动图形）" {
    linux /live/vmlinuz boot=live components locales=zh_CN.UTF-8 systemd.unit=multi-user.target plymouth.enable=0
    initrd /live/initrd.img
}

menuentry "升级 MintUI（用本机升级包重写系统，保留 /home）" {
    linux /live/vmlinuz boot=live components mintui.upgrade=1 plymouth.enable=0
    initrd /live/initrd.img
}

EOF

echo "[5/7] 发布清单 + Ed25519 签名"
python3 - "$PWD" "$OUT" <<'PY'
import sys, os, json, time, hashlib
P, OUT = sys.argv[1], sys.argv[2]
sq = os.path.join(OUT, "live/filesystem.squashfs")
man = {
    "product": "MintUI",
    "version": "1.0 Pro v18.8",
    "version_id": "1.0pro-v18.8",
    "base": "1.0 Plus (2026-11-13)",
    "codename": "bookworm",
    "arch": "amd64",
    "build_time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "desktop_choices": ["gnome", "kde", "xfce", "cinnamon", "mintdesk"],
    "session_choices": ["x11", "wayland"],
    "installer": "mintui_install.py (GTK3)",
    "upgrade_scheme": "mintup/Ed25519",
    "filesystem_sha256": hashlib.sha256(open(sq, "rb").read()).hexdigest(),
}
p = os.path.join(OUT, "mintui-release.json")
json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("清单：", p)
PY
openssl pkeyutl -sign -inkey keys/release.key -rawin -in "$OUT/mintui-release.json" -out "$OUT/mintui-release.json.sig"
openssl pkeyutl -verify -pubin -inkey keys/release.pub -rawin -in "$OUT/mintui-release.json" -sigfile "$OUT/mintui-release.json.sig"

echo "[6/7] grub-mkrescue"
mkdir -p "$PWD/plus/iso-bind" "$PWD/plus/out-bind"
unshare -rm bash -c "mount --bind '$OUT' '$PWD/plus/iso-bind' && mount --bind '$PWD/out' '$PWD/plus/out-bind' && chroot '$PWD/plus' /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root grub-mkrescue -o /out-bind/MintUI-1.0-Pro-amd64-v188.iso /iso-bind -- -volid MINTUI_PRO 2>&1 | tail -3"

echo "[7/7] 外部校验文件"
cd out
sha256sum MintUI-1.0-Pro-amd64-v188.iso > MintUI-1.0-Pro-amd64-v188.iso.sha256
openssl pkeyutl -sign -inkey ../keys/release.key -rawin -in MintUI-1.0-Pro-amd64-v188.iso.sha256 -out MintUI-1.0-Pro-amd64-v188.iso.sha256.sig
ls -lh
