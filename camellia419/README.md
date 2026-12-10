# Camellia 4.19 — thunder-base port

Linux-first 4.19.325 kernel for the Redmi Note 10 5G (camellia, MT6833),
built on Xiaomi's public MiCode 4.19 tree (@ `a40ceab89`) with the
Thunder OS patch series (vitoramaral10/thunder-os @ `7faa96d1`, panfrost
pair deferred to Stage 3) and camellia deltas in `camellia419/`.

This replaces Hizvoice's November 4.19.191 stage0 approach (authored
camellia DTB → LK CMDLINE overflow; stock-DTB bisect → hang, no log).
The November debug releases in this repo stay as history.

## Stage 0 — boot to Linux shell

- DT Route A: 4.19 `mt6833.dtb` in boot.img + stock camellia dtbo
  overlay merged by LK. Pre-flight label-diff: 44/46 overlay base
  symbols satisfied by the 4.19 base; `irq_nfc` restored by patch
  0001; `pm8953_l8` reference is commented out in camellia.dts.
- Ramoops @ 0x60000000 (phoenix Stage 8-proven address) from the
  first image, so a hang leaves a pstore log.
- Initramfs: USB RNDIS rescue shell at 172.16.42.1 (telnet, no
  password) + UDP diagnostic beacon on port 9999 carrying pstore +
  dmesg. No root filesystem is mounted at Stage 0.
- Boot image: header v2, camellia stock offsets, 40-byte cmdline
  (`bootopt=64S3,32N2,64N2 buildvariant=user`), no AVB footer —
  test with `fastboot boot`, do not flash.

Pass criteria: LK accepts the image, USB shell answers at
172.16.42.1, dmesg captured, ramoops record survives a warm reboot.
Fallback: the untouched phoenix slot.

Stages: 1 display+touch (NT36672C first), 2 power/audio/sensors/
connectivity, 3 panfrost, 4 Android-compat gate. Full plan:
`~/workspace/proactivity/camellia-419-thunder-port-2026-12-10/PORT-PLAN.md`
(in the maintainer's workspace).
