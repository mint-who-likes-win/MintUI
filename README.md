# MintUI 1.1 Pro（Bloom）

MintUI 是一个**基于 Debian 12 的定制 Linux 发行版**。

| 版本 | 状态 | 说明 |
| --- | --- | --- |
| **1.1 Pro（Bloom）** | 当前 / 最新 | 底座 Debian 12 + GNOME 43，安装器、组件、GRUB 主题、桌面默认值全部修过一轮 |
| 1.0 Pro（Start，DEV） | 老版本 | 首版发布，已被 1.1 取代，见 `v1.0-pro-final` 发行版 |

1.1 相对 1.0 的实质变化（都在本仓源码里，不是只有镜像）：

- `mint` 入口改为 `/usr/lib/mintui/bin/mint`，包装器先试它再回退，修掉 `exec: not found`
- 安装器本地仓库候选加 `/opt/mintui-repo`，开发工具链 / 中文输入法 / 多媒体三组组件能装上了
- 装完不再被 `05_debian_theme` 盖掉，GRUB 走薄荷光弧主题，菜单含系统恢复模式项
- 磁盘预检 `MIN_DISK_GB` 由 8 提到 16（未压缩根文件系统约 12G）
- 桌面默认值写全：主题、图标、字体、窗口按钮、24h 时钟（含秒与星期）、触摸板、四个工作区
- `mintui-no-overview` 扩展改成 GNOME 43 认的 ESM 写法，此前是 GNOME 40 前的老式 `init()`
- 工具集扩到 62 个命令、40 个桌面入口

ISO 不在仓库里，放发行版页：<https://gitee.com/mintmiao-who-loves-playing-win/MintUI/releases>

这个仓库放的不是整套系统，而是我在 Debian 之上加的那一层——安装器、
包管理器、图形救援台、开机看门狗、桌面主题，以及配套的构建脚本。
内核、GNOME、Debian 的基础包都不在这里，它们按各自的许可证分发。

换句话说：**底座是 Debian，自研的是它上面的体验层和工具链。**

仓库地址：<https://gitee.com/mintmiao-who-loves-playing-win/MintUI>

## 这一层里有什么

- **安装器**：自研 GTK 安装流程，选桌面、选显示模式、分区、建账户，装完直接进 OOBE
- **mint 包管理器**：自研 `mintpkg-2` 包格式（`.mintpkg`）——内容寻址 store、软链场、世代快照回滚、Ed25519 签名，装包不跑任何脚本
- **离线升级**：签名过的 `.mintup` 包——增量换文件、全量换根文件系统，装前先验 Ed25519 签名，应用前自动备份
- **图形救援台**：系统起不来时进的恢复界面，五个页签——系统状态 / 网络 / AI 诊断 / U 盘恢复 / 工具
- **开机看门狗**：GRUB 阶段记账，连续启动失败自动切诊断模式
- **桌面层**：薄荷绿主题、壁纸、图标、plymouth 开机动画

## 包格式：mintpkg-2

`.mintpkg` 是一个 tar.xz 容器，里面只有三样东西：

| 条目 | 作用 |
| --- | --- |
| `mintpkg.json` | 规范化 JSON 清单，被签名的就是这份字节 |
| `mintpkg.sig` | Ed25519 分离签名 |
| `blobs/<sha256>` | 文件内容，按内容哈希命名 |

装包时先验签名，通过了才碰 blobs。文件落到 `/usr/lib/mintui/store/<sha256>`，
目标路径是指向 store 的软链——升级是换链，回滚是换回上一代的链。
包里没有 `preinst` / `postinst`，**装包不执行任意代码**。

相比上一代（tar + `mint.json`、带 `data/` 和脚本目录），这一版把
"装个包会不会把系统跑坏"这个风险面直接归零。

## 升级：`.mintup`

升级不走网络，靠离线签名包：`manifest.json` + `manifest.json.sig`（Ed25519），
载荷分两种——增量包 `payload/` 逐文件替换，全量包直接换 `rootfs/filesystem.squashfs`。
验签公钥在 `/etc/mintui/release.pub`，校验不过直接拒绝；应用前把 `/etc`、`/usr/local`、
`/opt/MintUI` 备份到 `/var/backups/mintui`。

格式、字段和构建方式见 [`docs/upgrade.md`](docs/upgrade.md)。

## 目录

| 路径 | 内容 |
| --- | --- |
| `overlay/usr/local/bin/` | 自研命令：`mint`、`mintui-install`、`mintui-oobe`、`mintui-recovery`、`mintui-diag`、`mintui-bootwatch`、`mintui-upgrade-*` 等 26 个 |
| `overlay/usr/sbin/mint-driver-agent` | 驱动自动匹配与安装 agent |
| `overlay/etc/grub.d/09_mintui_bootguard` | 开机计数与诊断模式切换（GRUB 阶段） |
| `overlay/etc/grub.d/40_mintui_upgrade` | GRUB 里的升级入口 |
| `overlay/etc/systemd/system/` | 上述组件的 systemd unit 与 drop-in |
| `overlay/usr/share/mintui/` | 驱动映射表、GRUB 主题、Openbox 配置 |
| `overlay/usr/share/plymouth/themes/mintui/` | 开机动画主题 |
| `overlay/usr/share/themes/MintUI/`、`overlay/usr/share/backgrounds/` | 薄荷绿桌面主题与壁纸 |
| `overlay/usr/lib/mintui/icons/` | 应用图标 |
| `apps/` | 以 `.mintpkg` 包分发的自研应用（mintfetch、终端小游戏、工具箱、天气、AI 命令），安装后落在 `/usr/lib/mintui/store/` |
| `mintpm/` | `mint` 包管理器源码（`mintpkg-2` 格式解析、blob store、软链场、索引与安装事务） |
| `mintui-ai/` | AI 助手模块（引擎、UI、工具调用） |
| `upgrade/` | `.mintup` 升级体系：升级器源码、增量/全量打包脚本、manifest 示例 |
| `build/build.sh` | 一键构建脚本（debootstrap → overlay → squashfs → ISO） |
| `docs/` | 构建、结构、AI 参与说明 |
| `screenshots/` | 系统实拍截图 |

## 仓库里没有什么

- 发行版 ISO、`filesystem.squashfs`、内核与 initrd
- Debian 的二进制包（它们按各自的许可证分发，不在本仓库）
- `.mintpkg` 包仓库的实际内容（`store/`、`repo/`，体积过大且含第三方软件）
- **任何私钥、签名密钥或凭据**（本仓库只保留验证用的公钥 `overlay/keys/release.pub`）

## 怎么用

仓库里的 `overlay/` 就是一条能直接 `cp -a` 进 rootfs 的目录树。
构建顺序见 [`docs/build.md`](docs/build.md)：debootstrap → 覆盖 overlay → mksquashfs → xorriso。
各文件对应到系统里的哪个路径，见 [`docs/structure.md`](docs/structure.md)。

```bash
git clone https://gitee.com/mintmiao-who-loves-playing-win/MintUI.git
cd MintUI
cp -a overlay/. /path/to/rootfs/
```

## 关于 AI

相当比例的组件代码由 AI 起草，我负责架构、集成、调试和验收。
哪些是 AI 写的、哪些是手写的、有哪些已知坑，都写在
[`docs/AI-DISCLOSURE.md`](docs/AI-DISCLOSURE.md) 里，不藏着。

## 许可证

**GPL-2.0-only**，全文见 [`LICENSE`](LICENSE)。

`overlay/usr/share/plymouth/`、`overlay/usr/share/themes/`、`overlay/usr/share/backgrounds/`
下的美术资源按 CC BY-SA 4.0 释出。

本项目以独立脚本的形式加载系统库（GTK、PyGObject 等），不修改也不链接 Debian
以 GPL 发布的程序；如需在别的许可证下复用某个脚本，请单独开 issue 说明。
