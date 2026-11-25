# 目录与系统路径对应

仓库里的 `overlay/` 就是一条可以直接 `cp -a` 进 rootfs 的目录树，
下面是对应关系。

| 仓库路径 | 系统路径 | 作用 |
| --- | --- | --- |
| `overlay/usr/local/bin/mintui-install` | `/usr/local/bin/mintui-install` | GTK 安装器（分区、桌面、账户、OOBE） |
| `overlay/usr/local/bin/mintui-oobe` | `/usr/local/bin/mintui-oobe` | 首次启动向导 |
| `overlay/usr/local/bin/mintui-recovery` | `/usr/local/bin/mintui-recovery` | 图形救援台 |
| `overlay/usr/local/bin/mintui-diag` | `/usr/local/bin/mintui-diag` | 诊断模式的命令行入口 |
| `overlay/usr/local/bin/mintui-bootwatch` | `/usr/local/bin/mintui-bootwatch` | 开机看门狗，失败计数落盘 |
| `overlay/usr/local/bin/mintui-boot-ok` | `/usr/local/bin/mintui-boot-ok` | 成功启动后清空计数 |
| `overlay/usr/local/bin/mintui-upgrade*` | `/usr/local/bin/` | `.mintup` 离线升级的三件套 |
| `upgrade/mintui_upgrade.py` | `/opt/MintUI/mintui_upgrade.py` | 升级器本体：验签、版本比较、备份、应用 |
| `overlay/etc/grub.d/09_mintui_bootguard` | `/etc/grub.d/09_mintui_bootguard` | GRUB 阶段读计数，连续失败切诊断 |
| `overlay/etc/systemd/system/*.service` | `/etc/systemd/system/` | 上述组件的开机单元 |
| `overlay/usr/sbin/mint-driver-agent` | `/usr/sbin/mint-driver-agent` | 驱动匹配 agent |
| `overlay/usr/share/mintui/drivers.map` | `/usr/share/mintui/drivers.map` | 硬件 ID → 驱动包 映射表 |
| `overlay/usr/lib/mintui/icons/` | `/usr/lib/mintui/icons/` | 应用图标 |
| `mintpm/` | `/usr/lib/mintui/mintpm2/` | 包管理器源码 |
| `mintui-ai/` | `/usr/lib/mintui/mintui_ai/` | AI 助手模块 |
