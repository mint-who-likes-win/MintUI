#!/bin/sh
# 把 MintUI Desk 装进目标根文件系统。
# 用法：R=/tmp/base13 SRC=/path/to/mintdesk ./install.sh
set -e
R="${R:-/}"
SRC="${SRC:-$(cd "$(dirname "$0")" && pwd)}"

mkdir -p "$R/usr/lib/mintui/desk" "$R/usr/share/mintui/desk" \
         "$R/usr/share/xsessions" "$R/usr/share/wayland-sessions" \
         "$R/etc/xdg/labwc" "$R/usr/share/themes/MintUI-Dark/openbox-3"

rm -rf "$R/usr/lib/mintui/desk/mintdesk"
cp -r "$SRC/mintdesk" "$R/usr/lib/mintui/desk/"
find "$R/usr/lib/mintui/desk/mintdesk" -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true

install -Dm755 "$SRC/bin/mintdesk-shell"                    "$R/usr/local/bin/mintdesk-shell"
install -Dm755 "$SRC/bin/mintdesk-lock"                     "$R/usr/local/bin/mintdesk-lock"
install -Dm755 "$SRC/session/mintui-session-wayland.sh"     "$R/usr/local/bin/mintui-session-wayland"
install -Dm755 "$SRC/session/mintui-session-x11.sh"         "$R/usr/local/bin/mintui-session-x11"

install -Dm644 "$SRC/data/mintui-wayland.desktop"           "$R/usr/share/xsessions/mintui-wayland.desktop"
install -Dm644 "$SRC/data/mintui-x11.desktop"               "$R/usr/share/xsessions/mintui-x11.desktop"
install -Dm644 "$SRC/data/mintui-wayland.desktop"           "$R/usr/share/wayland-sessions/mintui-wayland.desktop"

install -Dm644 "$SRC/data/mako.conf"                        "$R/usr/share/mintui/desk/mako.conf"
install -Dm644 "$SRC/data/labwc-rc.xml"                     "$R/etc/xdg/labwc/rc.xml"
install -Dm644 "$SRC/data/themes/MintUI-Dark/openbox-3/themerc" \
                                                            "$R/usr/share/themes/MintUI-Dark/openbox-3/themerc"

if [ -f "$SRC/data/wallpaper.png" ]; then
    install -Dm644 "$SRC/data/wallpaper.png" "$R/usr/share/mintui/desk/wallpaper.png"
fi

# 老 mintshelf 的演示条目一并清掉，避免和新壳并存
rm -f "$R/usr/share/applications/mintui-desktop-demo.desktop"

python3 -m compileall -q "$R/usr/lib/mintui/desk/mintdesk" 2>/dev/null || true
echo "MintUI Desk -> $R"
