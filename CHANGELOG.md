# Changelog

## 1.0 Pro DEV (Start)
- 自研 GTK 安装器：分区、桌面选择、显示模式、账户、首次启动向导
- `mint` 包管理器与 `mintpkg-2` 包格式（`.mintpkg`：签名清单 + 内容寻址 blobs + 软链场 + 世代快照）
- 离线升级：`.mintup` 签名包（增量 `payload/` / 全量 `rootfs`），升级器 `mintui_upgrade.py`
- 图形救援台 `mintui-recovery`（系统状态 / 网络 / AI 诊断 / U 盘恢复 / 工具）
- 开机看门狗 `mintui-bootwatch`：连续启动失败自动进入诊断模式
- GRUB 阶段启动计数 `09_mintui_bootguard`
- 薄荷绿桌面主题、壁纸、图标、plymouth 开机动画
