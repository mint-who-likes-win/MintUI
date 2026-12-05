#!/bin/bash
set -e
R=/home/user/mintui-1.1
cd "$R"
if [ ! -x /usr/bin/mksquashfs ] || [ ! -x /usr/bin/grub-mkrescue ]; then
  apt-get update -o Acquire::http::Proxy=false -qq >/dev/null 2>&1 || true
  DEBIAN_FRONTEND=noninteractive apt-get install -y -o Acquire::http::Proxy=false \
      squashfs-tools grub-pc-bin grub-efi-amd64-bin xorriso mtools >/dev/null 2>&1 || true
fi
rm -f out/filesystem.squashfs
/usr/bin/mksquashfs rootfs2 out/filesystem.squashfs -comp zstd -Xcompression-level 1 -no-xattrs -b 1M -processors 4 > logs/mksq.log 2>&1
cp out/filesystem.squashfs out/iso/live/filesystem.squashfs
rm -f MintUI-1.1-Pro-Bloom-amd64.iso
/usr/bin/grub-mkrescue -o MintUI-1.1-Pro-Bloom-amd64.iso out/iso -- -volid MINTUI_BLOOM > logs/mkiso.log 2>&1
ls -la MintUI-1.1-Pro-Bloom-amd64.iso
