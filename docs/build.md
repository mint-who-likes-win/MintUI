# 构建

需要 root 权限、约 30 GB 空闲磁盘和能访问 Debian 镜像的网络。
建议在 Debian 12 宿主机或容器里执行。

## 1. 拉底座

```bash
debootstrap --variant=minbase --arch=amd64 \
  --include=systemd,sudo,openssh-client,ca-certificates,curl,wget \
  bookworm base http://deb.debian.org/debian
```

然后在 chroot 里装桌面与 Live 所需组件（GNOME、GDM、NetworkManager、
xorg、plymouth、xorriso 等），并配置 `/etc/apt/sources.list`。

## 2. 覆盖定制层

```bash
cp -a overlay/. base/
```

`overlay/` 与目标 rootfs 同构（`etc/`、`usr/`），直接覆盖即可。
随后重建 initramfs，否则 plymouth 主题不会进开机早期：

```bash
chroot base update-initramfs -u -k all
```

## 3. 压 squashfs

```bash
mksquashfs base iso/live/filesystem.squashfs \
  -comp zstd -Xcompression-level 3 -b 128K \
  -noappend -no-progress -quiet -all-root
```

## 4. 出 ISO

```bash
xorriso -as mkisofs \
  -iso-level 3 -full-iso9660-filenames -volid MINTUI \
  -eltorito-boot boot/grub/i386-pc/eltorito.img \
  -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot \
  -isohybrid-gpt-basdat \
  -output out/MintUI.iso iso/
```

`build/build.sh` 是这套流程的可运行脚本（含校验与清理）。

## 快速验证

```bash
qemu-system-x86_64 -m 2048 -smp 2 \
  -drive file=out/MintUI.iso,media=cdrom,readonly=on \
  -boot d -vga std
```

装到硬盘后用 `qemu-img create -f raw disk.img 32G` 挂一块空盘再走安装器。
