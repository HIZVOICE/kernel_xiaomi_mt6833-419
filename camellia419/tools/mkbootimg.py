#!/usr/bin/env python3
"""Camellia 4.19 Stage 0 boot image packer.

Builds a deterministic initramfs (newc cpio, fixed inode/mtime/owner,
/dev/console node included without root -- pattern from Thunder OS
thunder-mkboot) and an Android boot image header v2 with camellia's
stock offsets (verified against the stock recovery-as-boot header:
kernel 0x40080000, ramdisk 0x51100000, tags/dtb 0x47c80000, page 2048).

Usage: mkbootimg.py --kernel Image.gz --dtb mt6833.dtb \
         --initramfs-dir DIR --cmdline "..." --output boot.img
The initramfs dir must contain: init, bin/busybox, usr/lib/camellia/
usb-gadget, etc/udhcpd-usb.conf (staged by the workflow).
No AVB footer: Stage 0 is tested with `fastboot boot` on an unlocked
bootloader (Thunder OS pattern); do not flash until AVB is handled.
"""
import argparse, gzip, os, stat, struct, sys

def cpio_entry(out, ino, name, mode, data=b"", nlink=1, rdev=(0, 0)):
    n = name.encode() + b"\0"
    hdr = "070701" + "".join(f"{v:08x}" for v in (
        ino, mode, 0, 0, nlink, 0, len(data), 0, 0, rdev[0], rdev[1], len(n), 0))
    out.write(hdr.encode() + n + b"\0" * (-(110 + len(n)) % 4))
    out.write(data + b"\0" * (-len(data) % 4))
    return ino + 1

def build_ramdisk(root):
    import io
    buf = io.BytesIO()
    ino = 1
    paths = []
    for d, dirs, files in os.walk(root):
        for x in dirs + files:
            paths.append(os.path.relpath(os.path.join(d, x), root))
    for rel in sorted(paths, key=lambda p: p.encode()):
        full = os.path.join(root, rel)
        st = os.lstat(full)
        perm = stat.S_IMODE(st.st_mode)
        if stat.S_ISDIR(st.st_mode):
            ino = cpio_entry(buf, ino, rel, stat.S_IFDIR | perm, nlink=2)
        elif stat.S_ISREG(st.st_mode):
            with open(full, "rb") as f:
                ino = cpio_entry(buf, ino, rel, stat.S_IFREG | perm, f.read())
        elif stat.S_ISLNK(st.st_mode):
            ino = cpio_entry(buf, ino, rel, stat.S_IFLNK | perm,
                             os.readlink(full).encode())
        else:
            sys.exit(f"unsupported initramfs entry: {rel}")
    ino = cpio_entry(buf, ino, "dev/console", stat.S_IFCHR | 0o600, rdev=(5, 1))
    cpio_entry(buf, ino, "TRAILER!!!", 0)
    return gzip.compress(buf.getvalue(), compresslevel=9, mtime=0)

def pad(data, page):
    return data + b"\0" * (-len(data) % page)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--dtb", required=True)
    ap.add_argument("--initramfs-dir", required=True)
    ap.add_argument("--cmdline", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()

    if len(a.cmdline.encode()) > 100:
        sys.exit(f"cmdline too long ({len(a.cmdline)} bytes); Stage 0 keeps it short")
    kernel = open(a.kernel, "rb").read()
    dtb = open(a.dtb, "rb").read()
    if dtb[:4] != b"\xd0\x0d\xfe\xed":
        sys.exit("dtb magic mismatch")
    ramdisk = build_ramdisk(a.initramfs_dir)

    page = 2048
    kaddr, raddr, tags = 0x40080000, 0x51100000, 0x47C80000
    header_size = 1660
    # offsets: header page, kernel, ramdisk, second(0), recovery_dtbo(0), dtb
    off = page
    koff = off; off += len(pad(kernel, page))
    roff = off; off += len(pad(ramdisk, page))
    dtb_off = off; off += len(pad(dtb, page))

    import hashlib
    sha = hashlib.sha1()
    for part in (kernel, ramdisk, b"", b"", dtb):
        sha.update(struct.pack("<I", len(part))); sha.update(part)
    img_id = sha.digest() + b"\0" * 12

    hdr = struct.pack("<8s10I16s512s32s1024sI Q I I Q".replace(" ", ""),
                      b"ANDROID!", len(kernel), kaddr, len(ramdisk), raddr,
                      0, 0, tags, page, 2, 0, b"", a.cmdline.encode(),
                      img_id, b"", 0, 0, header_size, len(dtb), tags)
    assert len(hdr) == header_size, len(hdr)

    img = pad(hdr, page) + pad(kernel, page) + pad(ramdisk, page) + pad(dtb, page)
    open(a.output, "wb").write(img)
    print(f"boot.img: {a.output} ({len(img)} B) kernel={len(kernel)} "
          f"ramdisk={len(ramdisk)} dtb={len(dtb)} cmdline={a.cmdline!r}")

if __name__ == "__main__":
    main()
