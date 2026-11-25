# 离线升级：`.mintup`

MintUI 的升级不走网络，靠一个带签名的离线包。包本身是 tar.gz，
根目录固定两样：`manifest.json`、`manifest.json.sig`，再加载荷。

## 两种包

| `kind` | 载荷 | 适用 |
| --- | --- | --- |
| `upgrade`（增量） | `payload/` + `scripts/postinst` | 只换几个文件，比如安装器、包管理器 |
| `upgrade-full`（全量） | `rootfs/filesystem.squashfs` | 整块根文件系统替换，旧系统留在磁盘上可回退 |

`mintui_upgrade.py` 先读 manifest 的 `kind`，再决定走哪条路径：
增量逐文件覆盖 `payload/`，全量把 squashfs 写到新的 live 目录并切换引导项。

## 签名

- 算法 Ed25519，分离签名
- 签的是 `manifest.json` 的**原始字节**（`openssl pkeyutl -sign -rawin`）
- 验签公钥固定在 `/etc/mintui/release.pub`
- 校验不通过直接拒绝，一个文件都不会落到系统里

签名私钥（`keys/release.key`）**不入库**，由发布者自己保管；
本仓库只保留公钥。

## 应用流程

1. 校验签名
2. 版本比较（不比当前新就不装）
3. 备份 `/etc`、`/usr/local`、`/opt/MintUI` 到 `/var/backups/mintui`
4. 应用增量或全量载荷
5. 全量包额外写一条新的引导项并切换，旧系统保留

## manifest 字段

| 字段 | 说明 |
| --- | --- |
| `format` | 固定 `mintup` |
| `kind` | `upgrade` / `upgrade-full` |
| `from_version` / `version` / `version_id` | 升级前后版本，用于比较 |
| `arch` | `amd64` |
| `channel` | `internal-beta` / `stable` |
| `files` | 增量包：相对路径 → sha256 |
| `rootfs` | 全量包：`path` / `size` / `sha256` |
| `notes` | 升级说明，会显示在升级界面上 |

示例见 `upgrade/manifest-delta.example.json` 与 `upgrade/manifest-full.example.json`。

## 构建

```bash
bash upgrade/make-mintup.sh                                   # 增量
bash upgrade/make-mintup-full.sh "1.0 Pro" "1.1" "11"         # 全量
```

两个脚本都要求在仓库外放好 `keys/release.key`（签名用），产出在 `out/`。
