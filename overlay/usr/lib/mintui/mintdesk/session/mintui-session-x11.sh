#!/bin/sh
# MintUI Desk —— X11 兜底会话（老机器/驱动不支持 Wayland 时用）。
export XDG_CURRENT_DESKTOP=MintUI
export XDG_SESSION_DESKTOP=mintui-x11
export XDG_SESSION_TYPE=x11
export GDK_BACKEND=x11

DESK=/usr/share/mintui/desk
WALL="$DESK/wallpaper.png"
[ -f "$WALL" ] || WALL=/usr/share/backgrounds/mintui-wallpaper.png

openbox &
OB=$!
sleep 0.5

command -v picom >/dev/null 2>&1 && picom -b --backend xrender >/dev/null 2>&1 &
command -v feh >/dev/null 2>&1 && feh --bg-fill "$WALL" >/dev/null 2>&1 &
command -v dunst >/dev/null 2>&1 && dunst >/dev/null 2>&1 &
command -v mintdesk-shell >/dev/null 2>&1 && mintdesk-shell >/tmp/mintdesk-shell.log 2>&1 &

wait "$OB"
