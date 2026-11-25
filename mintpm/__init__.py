"""MintUI 包管理器 · 核心（mintpkg/2）

设计要点（与旧的 .mint / tar+mint.json 完全不同）：

* 内容寻址：包内文件按 sha256 存在 `blobs/<sha256>`，安装时只往
  `/usr/lib/mintui/store/<sha256>` 落一份，天然去重、天然可校验。
* 链接场：目标路径一律是指向 store 的软链，卸载只删链、不动别人的文件，
  升级 = 换链，回滚 = 换回上一代的链。
* 不做生命周期脚本：包内不跑 preinst/postinst，装包不会执行任意代码，
  不可控的失败面直接归零。
* 私有根：store / bin / icons / applications / share 全在 /usr/lib/mintui，
  状态全在 /var/lib/mintui，配置与公钥在 /etc/mintui。
"""

__version__ = "2.0.0"
FORMAT = "mintpkg-2"
