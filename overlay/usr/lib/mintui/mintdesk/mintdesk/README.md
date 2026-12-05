# mintdesk —— MintUI 自研桌面（Wayland）

compositor 用 labwc（wlroots，Wayland 原生），外壳全部自己写（GTK3 + gtk-layer-shell），
不依赖 XWayland 也不会被 XWayland 限制。

## 部件

| 文件 | 作用 |
| --- | --- |
| `panel.py` | 顶栏：时钟、工作区、网络、音量、电量、开始按钮 |
| `launcher.py` | 启动器：搜索、回车启动、Esc 关闭（overlay 层居中） |
| `dock.py` | 底部 dock：固定应用图标 |
| `session.sh` | 会话入口：壁纸、通知、空闲锁屏、部件、labwc |
| `rc.xml` | labwc 配置：主题、快捷键、拖拽 |

## 已知边界

- 任务栏目前只放固定应用，窗口级列表要等 wlr-foreign-toplevel 协议接入
- 窗口预览/动画/模糊不在本版
- 输入法走 Wayland 的 input-method 协议，fcitx5 可用但需要额外配置
