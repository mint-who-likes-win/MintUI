#!/bin/sh
# MintUI Desk —— Wayland 主会话。
# 合成器交给 labwc（wlroots，原生 Wayland），看得见的壳交给 mintdesk。
export XDG_CURRENT_DESKTOP=MintUI
export XDG_SESSION_DESKTOP=mintui-wayland
export XDG_SESSION_TYPE=wayland
export GDK_BACKEND=wayland,x11
export QT_QPA_PLATFORM=wayland
export MOZ_ENABLE_WAYLAND=1
export _JAVA_AWT_WM_NONREPARENTING=1
# 无 GPU / 虚拟机上允许软件渲染，否则 wlroots 起不来
export WLR_RENDERER_ALLOW_SOFTWARE=1

RUNTIME="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
DESK=/usr/share/mintui/desk
WALL="$DESK/wallpaper.png"
[ -f "$WALL" ] || WALL=/usr/share/backgrounds/mintui-wallpaper.png

mkdir -p "$RUNTIME" 2>/dev/null

labwc &
LWPID=$!

i=0
while [ "$i" -lt 80 ]; do
    [ -S "$RUNTIME/wayland-0" ] && break
    sleep 0.2
    i=$((i + 1))
done

if [ -f "$WALL" ]; then
    swaybg -m fill -i "$WALL" >/dev/null 2>&1 &
fi
if [ -f "$DESK/mako.conf" ]; then
    mako -c "$DESK/mako.conf" >/dev/null 2>&1 &
fi
if command -v mintdesk-shell >/dev/null 2>&1; then
    mintdesk-shell >/tmp/mintdesk-shell.log 2>&1 &
fi
if command -v swayidle >/dev/null 2>&1 && command -v mintdesk-lock >/dev/null 2>&1; then
    swayidle -w timeout 900 'mintdesk-lock' >/dev/null 2>&1 &
fi

wait "$LWPID"
