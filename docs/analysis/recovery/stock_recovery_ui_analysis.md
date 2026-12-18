# Stock Recovery & UI Analysis (OPWWE251)

**Date:** 2026-12-18  
**Target:** OnePlus Watch 3 (`OPWWE251`), stock `recovery.img` and recovery UI libraries  
**Scope:** Image layout, ramdisk contents, USB bringup, recovery menu key handling, and implications for recovery UI behavior.

---

## 1. Recovery image structure

The stock recovery image is an **Android boot image v4** with a ramdisk-only layout:

| Property                  | Value                           |
| ------------------------- | ------------------------------- |
| Image format              | Android bootimg v4 (`ANDROID!`) |
| Kernel                    | `0` bytes (ramdisk-only)        |
| Boot header               | `1,584` bytes                   |
| Ramdisk offset            | `0x1000`                        |
| Ramdisk compression       | gzip                            |
| Compressed ramdisk size   | `12,077,901` bytes              |
| Decompressed ramdisk size | `23,258,112` bytes              |
| CPIO format               | `070701` (newc)                 |
| AVB footer offset         | byte `12,083,200`               |

> [!WARNING]
> **Dump discrepancy.** The local EDL backup `recovery.img` and the
> service-package `recovery.img` have different SHA-256 hashes and different
> AVB key identifiers. Do not treat them as interchangeable or mix files from
> one dump with metadata/verification assumptions from the other. Record the
> exact source, SHA-256, and AVB key identifier before packing or flashing.

### Included binaries and files

The unpacked ramdisk contains:

- `system/bin/adbd`
- `system/bin/minadbd`
- `system/bin/fastbootd`
- `system/bin/recovery` (`1,644,292` bytes)
- `hw/android.hardware.fastboot-service.example_recovery`
- `hw/android.hardware.health-service.qti_recovery`
- `system/etc/recovery.fstab`

### Verified strings inside `recovery`

The stock recovery binary contains the expected AOSP recovery menu labels:

- `Enter fastboot`
- `Apply update from ADB`
- `Reboot to bootloader`
- `Wipe data/factory reset`

### USB bringup in stock recovery

`init.recovery.qcom.rc` configures the USB controller plumbing:

- `sys.usb.configfs 1`
- sets `sys.usb.controller`
- writes `peripheral`
- sets `MaxPower 900`

It does **not** automatically start USB/ADB on boot. On real hardware in stock
recovery, USB does not enumerate. This is separate from the recovery binary
having `adbd`/`minadbd` present in the ramdisk.

---

## 2. Why the stock recovery menu ("No command") is physically unreachable

### Recovery UI libraries

Extracted libraries:

| File                               |            Size | Notes                                                                       |
| ---------------------------------- | --------------: | --------------------------------------------------------------------------- |
| `system/lib/librecovery_ui.so`     | `241,128` bytes | Contains `RecoveryUI::CheckKey(int, bool)`                                  |
| `system/lib/librecovery_ui_ext.so` |   `2,740` bytes | Empty vendor stub; **0** matches for `CheckKey`/`ShowText`/`KEY_*` handlers |

Because `librecovery_ui_ext.so` is an empty stub, Oplus did not override the
AOSP key handling for this device.

### Disassembly of `RecoveryUI::CheckKey(int, bool)`

Symbol `_ZN10RecoveryUI8CheckKeyEib` at offset **`0x0001d864`** in
`librecovery_ui.so` (Thumb-2) shows unmodified AOSP key handling:

| Address               | Instruction bytes | Meaning                                               |
| --------------------- | ----------------- | ----------------------------------------------------- |
| `0x1d8f4`             | `2d67`            | `cmp r5, #0x67` — `KEY_UP` (`103`)                    |
| `0x1d8f8`             | `2d74`            | `cmp r5, #0x74` — `KEY_POWER` (`116`)                 |
| `0x1d8fc`             | `2d73`            | `cmp r5, #0x73` — `KEY_VOLUMEUP` (`115`)              |
| `0x1d904`             | `2174`            | `movs r1, #0x74` — `IsKeyPressed(KEY_POWER)`          |
| `0x1d90c`             | `2001`            | `movs r0, #1` — `TOGGLE` (opens/closes recovery menu) |
| `0x1d914` + `0x1d924` | `2d74` + `2805`   | repeated `KEY_POWER` check; returns `2` / `REBOOT`    |

### Result on OPWWE251 hardware

No input device on `OPWWE251` exposes `KEY_VOLUMEUP` (`115`) or `KEY_UP`
(`103`). The verified hardware mapping is:

- bottom button (`qpnp_pon`): `KEY_POWER` (`116`)
- crown click (`qpnp_pon`): `KEY_VOLUMEDOWN` (`114`)
- crown rotation (`oplus_crown`): `EV_REL REL_WHEEL` (`8`)

See [`live_telemetry_a165.md`](live_telemetry_a165.md) for the complete input
device table and measurements.

Consequences:

- There is no physical input that reaches the `KEY_UP`/`KEY_VOLUMEUP` menu
  navigation branches of `RecoveryUI::CheckKey`.
- `KEY_VOLUMEDOWN` from the crown click is not handled by this `CheckKey`
  implementation.
- Oplus did not override `CheckKey` in `librecovery_ui_ext.so`.
- The "No command" screen therefore cannot be dismissed or navigated with the
  physical buttons and auto-reboots after roughly **60 seconds**.

The presence of menu strings inside the `recovery` binary confirms the AOSP
menu code exists, but it is unreachable on this hardware with the stock UI
library and input mapping.

---

## 3. Implications for recovery UI work

- A custom recovery implementation (maintained separately in the
  [OPWRP](https://github.com/OpWatch-Os/OPWRP) project) cannot rely on pressing
  the stock button combination to open the AOSP recovery menu. Its menu service
  must render its own UI and handle `qpnp_pon` and/or `oplus_crown` events directly.
- The live display is a single `466x466 @ 60.000004 Hz` mode at `320` dpi
  (`319.902 x 319.902` dpi) with `FLAG_ROUND` and all four rounded corners at
  `radius=233`, `center=Point(233, 233)`. UI content must stay inside the
  inscribed circle; see [`live_telemetry_a165.md`](live_telemetry_a165.md).
- The crown emits signed `int32_t` `REL_WHEEL` deltas at about 65 Hz with a
  trailing recoil event. Counting each event as one step causes severe
  overshoot; menus should accumulate signed `int32_t` deltas, apply a step
  threshold, and damp recoil/idle noise. Physical CW/CCW versus `+`/`-` still
  needs a final directional check before hardcoding scroll direction.
- Stock recovery `init.recovery.qcom.rc` configures configfs but does not start
  USB/ADB automatically, and stock recovery USB does not enumerate. Custom
  recovery USB/ADB bringup (for example `sys.usb.config=adb`) and
  `ro.adb.secure` / `libadbd_auth.so` behavior have **not** been verified on
  hardware.
- Locked-bootloader acceptance of a modified recovery is **unproven**. A
  modified recovery image carrying a copied stock AVB footer fails digest
  verification against the modified ramdisk. Do not assume the stock AVB
  footer makes an altered recovery image acceptable to a locked bootloader.
- No `*misc*` file was found in `/home/zek/opw3_edl_backup` at `-maxdepth 2`,
  and live block reads require root. OPW2 scratch offsets in `misc` (for
  example `0x8000` and `0x9000`) are **not verified** for `OPWWE251`.

### Related documents

- [`live_telemetry_a165.md`](live_telemetry_a165.md) — input/display telemetry
  and verified button/crown mapping.
- [`../reference/community_findings.md`](../reference/community_findings.md) —
  community field notes and status matrix.
- [OPWRP](https://github.com/OpWatch-Os/OPWRP) — separate custom recovery
  project for this device.
