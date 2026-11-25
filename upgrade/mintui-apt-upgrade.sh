#!/bin/bash
# A 路线：离线包级真升级（apt）
# 用法：mintui-apt-upgrade.sh <解包后的升级包目录>
# 包目录里需有 pkgs/Packages.gz 与 pkgs/*.deb
set -u
WORK=${1:?缺少升级包目录}
D=/var/lib/mintui/upgrade/apt
PR=/run/mintui-apt-progress
LIST="-o Dir::Etc::sourcelist=$D/sources.list -o Dir::Etc::sourceparts=/dev/null -o APT::Get::List-Cleanup=0 -o APT::Sandbox::User=root"

mkdir -p "$D"
cp -a "$WORK"/pkgs/. "$D"/
echo "deb [trusted=yes] file://$D ./" > "$D/sources.list"

echo "0|正在更新包索引"
apt-get $LIST update >/run/apt-update.log 2>&1
RC=$?
if [ $RC -ne 0 ]; then
  echo "ERR|包索引更新失败"; tail -6 /run/apt-update.log; exit $RC
fi

TOTAL=$(apt-get $LIST -s dist-upgrade 2>/dev/null | grep -c '^Inst')
[ -z "$TOTAL" ] && TOTAL=0
echo "0|共 $TOTAL 个包待升级，开始"

N=0
apt-get $LIST -y --allow-downgrades --no-remove -o Dpkg::Options::=--force-confdef \
        -o Dpkg::Options::=--force-confold dist-upgrade 2>&1 |
while IFS= read -r line; do
  case "$line" in
    *"Setting up "*)
      N=$((N+1))
      PKG=${line#*Setting up }
      PKG=${PKG%% *}
      P=$(( TOTAL > 0 ? N * 100 / TOTAL : 0 ))
      echo "$P|正在升级 $PKG（第 $N/$TOTAL 个）"
      ;;
    *"Unpacking "*)
      PKG=${line#*Unpacking }
      PKG=${PKG%% *}
      echo "${P:-0}|正在展开 $PKG"
      ;;
  esac
done
echo "99|重建 initramfs 与 GRUB"
update-initramfs -u >/run/apt-initramfs.log 2>&1 || true
update-grub >/run/apt-grub.log 2>&1 || true
echo "100|系统升级完成"
