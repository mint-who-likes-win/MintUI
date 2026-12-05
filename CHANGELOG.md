# Changelog

## 1.1 Pro（Bloom）
- 修 `mint` 入口：真实二进制在 `/usr/lib/mintui/bin/mint`，包装器改为先试它、再回退 `/opt/MintUI/bin/mint`
- 安装器 `find_local_repo()` 首选 `/opt/mintui-repo`（1083 个离线 deb），开发工具链 / 中文输入法 / 多媒体三组组件恢复可装
- 装完 GRUB 不再被 `/etc/grub.d/05_debian_theme` 覆盖：安装时停用该脚本并把 `background.png` 拷进 `/boot/MINTUI`，菜单标题改 `MintUI 1.1 Pro (Start)`，补 `系统恢复模式（诊断与救援）` 项
- `MIN_DISK_GB` 8 → 16，安装器磁盘页对 <16G 直接提示空间不足
- dconf 默认值写全（`/etc/dconf/db/local.d/00-mintui`，约 60 行）：`gtk-theme=MintUI`、`icon-theme=MintUI`、`Noto Sans CJK SC 11`、`button-layout=appmenu:minimize,maximize,close`、24h 时钟 + 秒 + 星期、触摸板开关、四工作区、启用 window-list / places-menu / apps-menu / drive-menu
- `mintui-no-overview@mintui` 改写为 ESM（`import {Extension}`），`shell-version` 标 `43/44`，此前旧写法在 43 上从未被加载
- GRUB 主题资产落到 `/usr/share/mintui/boot/`（`theme.txt`、`background.png`、`bg.png`、`font.pf2`）
- 工具集扩到 62 个命令、40 个 `mintui-*.desktop`

## 1.0 Pro DEV (Start)
- 自研 GTK 安装器：分区、桌面选择、显示模式、账户、首次启动向导
- `mint` 包管理器与 `mintpkg-2` 包格式（`.mintpkg`：签名清单 + 内容寻址 blobs + 软链场 + 世代快照）
- 离线升级：`.mintup` 签名包（增量 `payload/` / 全量 `rootfs`），升级器 `mintui_upgrade.py`
- 图形救援台 `mintui-recovery`（系统状态 / 网络 / AI 诊断 / U 盘恢复 / 工具）
- 开机看门狗 `mintui-bootwatch`：连续启动失败自动进入诊断模式
- GRUB 阶段启动计数 `09_mintui_bootguard`
- 薄荷绿桌面主题、壁纸、图标、plymouth 开机动画
