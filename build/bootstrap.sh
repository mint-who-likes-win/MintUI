#!/bin/bash
# MintUI · 从零构建 rootfs（Debian 12 bookworm 底座 + GNOME 43 + Live 运行环境）
# 这一步以前是手工做的、没进仓库，现在补上：跑完得到 base/，再交给 build.sh 打包。
#
# 用法：sudo bash build/bootstrap.sh [base|gui|all]
#   base  只做 debootstrap 底座 + 内核
#   gui   在已有底座上装 GNOME 43 / Live / 固件 / 预下载离线组件
#   all   两步全做（默认）
# 环境变量：BASE_DIR（默认 ./base）、MIRROR（默认华为云）、PRELOAD=0 跳过离线组件预下载
set -e
cd "$(dirname "$0")/.."

R="${BASE_DIR:-$PWD/base}"
STAGE="${1:-all}"
MIRROR="${MIRROR:-https://mirrors.huaweicloud.com/debian}"

# chroot 里必须清掉宿主代理，否则 apt 会去打宿主代理地址
CH() { env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
       chroot "$R" /bin/bash -lc "$1"; }

MOUNTS() {
  for m in proc sys dev dev/pts; do
    mkdir -p "$R/$m"
    mountpoint -q "$R/$m" || mount --bind "/$m" "$R/$m" 2>/dev/null || true
  done
  return 0
}
UMOUNTS() {
  for m in dev/pts dev sys proc; do
    mountpoint -q "$R/$m" && umount "$R/$m" || true
  done
}

if [ "$STAGE" = "base" ] || [ "$STAGE" = "all" ]; then
  echo "[1/4] debootstrap 底座 → $R"
  command -v debootstrap >/dev/null || {
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends debootstrap
  }
  if [ -d "$R/etc" ]; then
    echo "  $R 已存在，跳过 debootstrap（要重头再来先 rm -rf $R）"
  else
    mkdir -p "$R"
    debootstrap --arch=amd64 --variant=minbase \
      --include=apt-utils,ca-certificates,locales \
      bookworm "$R" "$MIRROR"
  fi

  echo "[2/4] 换源 + 语言 + 时区 + 内核"
  tee "$R/etc/apt/sources.list" >/dev/null <<EOF
deb $MIRROR bookworm main contrib non-free non-free-firmware
deb $MIRROR bookworm-updates main contrib non-free non-free-firmware
deb $MIRROR bookworm-security main contrib non-free non-free-firmware
EOF
  printf 'zh_CN.UTF-8 UTF-8\nen_US.UTF-8 UTF-8\n' | tee "$R/etc/locale.gen" >/dev/null
  echo "Asia/Shanghai" | tee "$R/etc/timezone" >/dev/null
  ln -sf /usr/share/zoneinfo/Asia/Shanghai "$R/etc/localtime"

  MOUNTS
  CH "apt-get update -qq"
  CH "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends locales tzdata console-setup keyboard-configuration"
  CH "locale-gen || true"
  CH "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends initramfs-tools linux-image-amd64 firmware-linux-free"
  UMOUNTS
fi

if [ "$STAGE" = "gui" ] || [ "$STAGE" = "all" ]; then
  echo "[3/4] GNOME 43 + Live 运行环境"
  MOUNTS
  CH "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      dbus systemd-sysv sudo rsync curl wget ca-certificates zstd pv \
      network-manager network-manager-gnome wpasupplicant iw rfkill \
      xorg xinit xserver-xorg-video-intel xserver-xorg-video-amdgpu xserver-xorg-video-nouveau xserver-xorg-input-libinput \
      gnome-shell gnome-session gdm3 gnome-control-center gnome-terminal nautilus gnome-text-editor \
      gnome-keyring adwaita-icon-theme gnome-backgrounds gnome-tweaks \
      plymouth plymouth-themes \
      grub-common grub-pc-bin grub-efi-amd64-bin squashfs-tools xorriso \
      fonts-noto-cjk fonts-noto-color-emoji fonts-dejavu \
      python3 python3-gi gir1.2-gtk-3.0 python3-xlib \
      pipewire pipewire-pulse wireplumber \
      lightdm lightdm-gtk-greeter \
      wl-clipboard grim slurp \
      libgtk-layer-shell0 gir1.2-gtklayershell-0.1 \
      live-boot live-config live-config-systemd \
      firmware-iwlwifi firmware-realtek firmware-atheros firmware-brcm80211 firmware-misc-nonfree firmware-amd-graphics firmware-sof-signed"

  echo "[3/4] 桌面用户 mintui"
  CH "id mintui >/dev/null 2>&1 || useradd -m -s /bin/bash mintui"
  CH "usermod -aG sudo,audio,video,netdev mintui 2>/dev/null || true"
  CH "echo 'mintui:mintui' | chpasswd"
  CH "printf 'mintui ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/mintui && chmod 440 /etc/sudoers.d/mintui"
  # 自动登录 live 环境
  CH "mkdir -p /etc/lightdm/lightdm.conf.d && printf '[Seat:*]\nautologin-user=mintui\nautologin-user-timeout=0\n' > /etc/lightdm/lightdm.conf.d/50-autologin.conf"

  if [ "${PRELOAD:-1}" = "1" ]; then
    echo "[3/4] 组件仓库预下载（离线装到目标系统用）"
    CH "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --download-only \
        build-essential git python3-pip python3-venv gdb cmake \
        libreoffice-writer libreoffice-calc libreoffice-impress \
        fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config \
        openssh-server podman mpv ffmpeg \
        htop iftop strace lsof zip unzip zstd \
        intel-microcode amd64-microcode fonts-noto-mono" || true
  fi
  UMOUNTS

  echo "[4/4] 清理，收敛体积"
  rm -rf "$R/var/lib/apt/lists"/* "$R/var/cache/apt/archives"/*.deb 2>/dev/null || true
  : > "$R/etc/machine-id"
fi

echo "done: $STAGE → $R"
echo "下一步：bash build/build.sh"
