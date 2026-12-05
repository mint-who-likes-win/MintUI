"""MintUI Desk —— 设计 token 与全局 CSS。

一套 token 管住所有自绘界面：2 个主色、4 级灰阶、1 个强调色、3 档字号、3 档圆角、4 档间距。
改一处，顶栏 / 开始菜单 / dock / 锁屏全部跟着变。
"""

TOKEN = {
    "accent": "#3ce89b",
    "accent_hi": "#63f0b4",
    "accent_lo": "#22b878",
    "bg0": "#0d1014",
    "bg1": "#151a20",
    "bg2": "#1d232b",
    "bg3": "#262d36",
    "fg0": "#eaf0f5",
    "fg1": "#a7b3c0",
    "fg2": "#6d7987",
    "line": "#2b333d",
    "danger": "#f2606a",
    "warn": "#f2b45c",
    "radius_lg": 16,
    "radius": 12,
    "radius_sm": 8,
    "gap_xs": 4,
    "gap_sm": 8,
    "gap": 12,
    "gap_lg": 20,
    "font": "Noto Sans CJK SC",
    "fs_xs": 10,
    "fs_sm": 11,
    "fs": 13,
    "fs_lg": 15,
    "fs_xl": 22,
    "fs_huge": 64,
    "panel_h": 36,
    "dock_h": 56,
}


def _rgb(hexcolor):
    h = hexcolor.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def rgba(hexcolor, alpha):
    r, g, b = _rgb(hexcolor)
    return f"rgba({r},{g},{b},{alpha:.2f})"


def css(accent=None, font=None, scale=1.0):
    t = dict(TOKEN)
    if accent:
        t["accent"] = accent
    if font:
        t["font"] = font
    fs = t["fs"]
    return f"""
* {{
  font-family: "{t['font']}", "Noto Sans SC", sans-serif;
  -gtk-icon-shadow: none;
}}

window.mintwin {{ background-color: transparent; }}

.panel {{
  background-color: {rgba(t['bg0'], 0.92)};
  border-bottom: 1px solid {rgba(t['line'], 0.9)};
  color: {t['fg0']};
}}
.panel-btn {{
  background: transparent; border: none; border-radius: {t['radius_sm']}px;
  padding: 0 {t['gap_sm']}px; margin: {t['gap_xs']}px 0;
  color: {t['fg0']};
}}
.panel-btn:hover {{ background-color: {rgba(t['fg0'], 0.10)}; }}
.panel-btn:active {{ background-color: {rgba(t['accent'], 0.22)}; }}
.panel-label {{ color: {t['fg1']}; font-size: {t['fs_sm']}px; }}
.panel-clock {{ color: {t['fg0']}; font-size: {t['fs']}px; font-weight: 500; }}
.panel-date {{ color: {t['fg2']}; font-size: {t['fs_xs']}px; }}
.start-btn {{
  background: {rgba(t['accent'], 0.14)};
  border: 1px solid {rgba(t['accent'], 0.35)};
  border-radius: {t['radius']}px;
  color: {t['fg0']}; font-weight: 600; font-size: {t['fs_sm']}px;
  padding: 0 {t['gap']}px; margin: 4px 6px;
}}
.start-btn:hover {{ background: {rgba(t['accent'], 0.24)}; }}

.popup {{
  background-color: {rgba(t['bg1'], 0.97)};
  border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius_lg']}px;
  color: {t['fg0']};
  padding: {t['gap']}px;
}}
.launcher {{
  background-color: {rgba(t['bg1'], 0.97)};
  border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius_lg']}px;
  color: {t['fg0']};
}}
.launcher-title {{ font-size: {t['fs_sm']}px; color: {t['fg2']}; padding: {t['gap_sm']}px {t['gap']}px 0; }}
.search {{
  background: {rgba(t['bg0'], 0.7)};
  border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius']}px;
  color: {t['fg0']}; font-size: {t['fs_lg']}px;
  padding: {t['gap_sm']}px {t['gap']}px;
  caret-color: {t['accent']};
}}
.search:focus {{ border-color: {rgba(t['accent'], 0.6)}; }}
.chip {{
  background: {rgba(t['fg0'], 0.06)}; border: 1px solid transparent;
  border-radius: 999px; color: {t['fg1']}; font-size: {t['fs_sm']}px;
  padding: 3px {t['gap_sm']}px;
}}
.chip:hover {{ color: {t['fg0']}; background: {rgba(t['fg0'], 0.12)}; }}
.chip:checked {{ background: {rgba(t['accent'], 0.2)}; color: {t['accent']}; border-color: {rgba(t['accent'], 0.45)}; }}
.approw {{ background: transparent; border: none; border-radius: {t['radius_sm']}px; padding: {t['gap_sm']}px; }}
.approw:hover {{ background: {rgba(t['fg0'], 0.09)}; }}
.approw:selected {{ background: {rgba(t['accent'], 0.18)}; }}
.appname {{ color: {t['fg0']}; font-size: {t['fs']}px; }}
.appdesc {{ color: {t['fg2']}; font-size: {t['fs_xs']}px; }}
.empty {{ color: {t['fg2']}; font-size: {t['fs']}px; padding: {t['gap_lg']}px; }}

.dock {{
  background-color: {rgba(t['bg1'], 0.96)};
  border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius_lg']}px;
}}
.dock-btn {{ background: transparent; border: none; border-radius: {t['radius']}px; padding: 6px; }}
.dock-btn:hover {{ background: {rgba(t['fg0'], 0.12)}; }}
.dock-btn:active {{ background: {rgba(t['accent'], 0.2)}; }}
.dock-running {{ color: {t['accent']}; font-size: 9px; }}

.menu-item {{ background: transparent; border: none; border-radius: {t['radius_sm']}px; color: {t['fg0']}; padding: {t['gap_sm']}px {t['gap']}px; }}
.menu-item:hover {{ background: {rgba(t['fg0'], 0.10)}; }}
.menu-danger {{ color: {t['danger']}; }}

.tray-label {{ color: {t['fg1']}; font-size: {t['fs_sm']}px; }}
.batt-low {{ color: {t['warn']}; }}

.lock {{
  background-color: {rgba(t['bg0'], 0.55)};
}}
.lock-card {{
  background: {rgba(t['bg1'], 0.88)};
  border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius_lg']}px;
  padding: {t['gap_lg']}px {t['gap_lg']}px;
}}
.lock-time {{ color: {t['fg0']}; font-size: {t['fs_huge']}px; font-weight: 300; }}
.lock-date {{ color: {t['fg1']}; font-size: {t['fs_lg']}px; }}
.lock-user {{ color: {t['fg0']}; font-size: {t['fs']}px; }}
.lock-entry {{
  background: {rgba(t['bg0'], 0.65)}; border: 1px solid {rgba(t['line'], 1)};
  border-radius: {t['radius']}px; color: {t['fg0']}; padding: {t['gap_sm']}px {t['gap']}px;
}}
.lock-entry:focus {{ border-color: {rgba(t['accent'], 0.7)}; }}
.lock-error {{ color: {t['danger']}; font-size: {t['fs_sm']}px; }}
.lock-brand {{ color: {t['accent']}; font-size: {t['fs_sm']}px; font-weight: 600; }}
"""
