#!/bin/sh
# MintUI 桌面会话（Wayland，labwc + 自研外壳）
export XDG_CURRENT_DESKTOP=MintUI
export XDG_SESSION_DESKTOP=mintui
export XDG_SESSION_TYPE=wayland

DIR="$(cd "$(dirname "$0")" && pwd)"
LOG="/tmp/mintdesk-session.log"

# 首次把默认配置铺到用户目录（labwc 会读 ~/.config/labwc）
mkdir -p "$HOME/.config/labwc"
for f in rc.xml menu.xml themerc; do
  [ -f "$DIR/labwc/$f" ] && cp -f "$DIR/labwc/$f" "$HOME/.config/labwc/$f"
done

command -v swaybg >/dev/null 2>&1 && \
  swaybg -i /usr/share/backgrounds/mintui-wallpaper.png -m fill >>"$LOG" 2>&1 &
command -v mako >/dev/null 2>&1 && mako >>"$LOG" 2>&1 &
command -v swayidle >/dev/null 2>&1 && \
  swayidle -w timeout 600 'swaylock -f -c 101b16' >>"$LOG" 2>&1 &

python3 "$DIR/panel.py" >>"$LOG" 2>&1 &
python3 "$DIR/dock.py"  >>"$LOG" 2>&1 &

exec labwc >>"$LOG" 2>&1
