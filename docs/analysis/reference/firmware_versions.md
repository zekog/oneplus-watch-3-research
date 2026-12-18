# Firmware Versions & Dump Coverage - OnePlus Watch 3 (OPWWE251)

This document records exactly which OTA builds this repository contains, and why
the newest build cannot be dumped from the published update package.

---

## 1. Covered Build: `OPWWE251_11_A.127`

| Property                             | Value                                                                                           |
| ------------------------------------ | ----------------------------------------------------------------------------------------------- |
| OTA version (`ro.build.version.ota`) | `OPWWE251_11.A.127_1270_202505202143`                                                           |
| Display ID (`ro.build.display.id`)   | `OPWWE251_11_A.127`                                                                             |
| Full ID (`ro.build.display.full_id`) | `OPWWE251_11_A.127_250520`                                                                      |
| Build fingerprint                    | `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.127.250520/01:user/release-keys` |
| Build date                           | Tue May 20 22:59:40 CST 2025 (`ro.build.date.utc=1747753180`)                                   |
| Security patch level                 | `2025-05-01`                                                                                    |
| Android / Wear OS                    | Android 14 (Wear OS), GKI boot image header v4                                                  |
| Linux kernel                         | **5.15.170**-android14-11-maybe-dirty                                                           |
| Bootloader string                    | `OPWWE251-OPWWE251_11_A.127_250520`                                                             |
| Package type                         | **Full OTA** (`ota-type=BLOCK`, complete `*.new.dat.br` payloads)                               |

Source: `META-INF/com/android/metadata` and
`extracted_images/system_dump/system/build_24965.prop`.

All artifacts in this repository come from this build:

- `extracted_images/kernel`, `extracted_images/kernel_with_symbols.elf` (141,777 symbols)
- `extracted_images/*.img` (`system`, `vendor`, `product`, `system_ext`, `vendor_dlkm`, `system_dlkm`, `boot`, `init_boot`, `vendor_boot`, `dtbo`)
- `extracted_images/device_tree/*.dts`
- `extracted_images/vendor_dlkm_extracted/lib/modules/*.ko` (vermagic `5.15.170-android14-11-maybe-dirty`)
- `mcu_firmware/OPWWE251/*` (BES2610 RTOS, build tag `2505201801`)
- `firmware-update/*` (XBL/ABL/TZ/HYP/RPM/DSP images shipped with the OTA)

---

## 2. Covered: `OPWWE251_11_A.165`

| Property                   | Value                                                                                      |
| -------------------------- | ------------------------------------------------------------------------------------------ |
| OTA version                | `OPWWE251_11_A.165`                                                                        |
| Linux kernel               | **5.15.185**                                                                               |
| Package type               | **Incremental (delta) OTA**                                                                |
| Device-side dump available | **Partial** — `OPWWE251-A.165-dump.zip` (selected Android partitions; no XBL/TZ/init_boot) |

### Why the public OTA did not contain an A.165 dump

OnePlus distributes A.165 as an incremental update. Such a package contains only
block-level **patch** data (`*.patch.dat` plus a `transfer.list` that references
the already-installed blocks), not whole partition images:

- There is no `*.new.dat.br` payload to decompress.
- `extract_ota.py` requires full-OTA payloads; it cannot reconstruct partitions
  from a delta package, because the missing blocks must be read from the
  previously installed A.127 images.
- Consequently the public OTA alone could not provide an A.165 kernel, DTS,
  kernel module, HAL binary, or RTOS firmware. The device-side dump now provides
  the Android partition images listed below.

### A.165 dump coverage

The local archive contains these A.165 images:

- Physical images: `boot`, `vendor_boot`, `dtbo`, `recovery`, `vbmeta`, and
  `vbmeta_system`.
- Logical ext4 images from `super`: `system`, `system_ext`, `product`, `vendor`,
  `system_dlkm`, and `vendor_dlkm`.
- The archive does not contain the original A.165 `init_boot`, `userdata`,
  `persist`, modem/FSG, `devinfo`, FRP, or other device-specific partitions.
- A stock `recovery.img` from an A.165 device is analyzed separately in
  [`stock_recovery_ui_analysis.md`](../recovery/stock_recovery_ui_analysis.md). The local EDL
  backup `recovery.img` and the service-package `recovery.img` have different
  SHA-256 hashes and AVB key identifiers; do not mix them.

The ZIP member list contains no additional partition image beyond this set. It
does not include a GPT dump or a complete `/dev/block/by-name` inventory, so the
absence of other physical partitions cannot be proven from this archive alone.

---

## 3. Impact on Existing Documentation

The original analysis was produced against **A.127 / Linux 5.15.170**, including:

- kernel symbol count (141,777) and the driver/module audit
- the `vendor_dlkm` module inventory and `vermagic` values
- DTS/DTBO decompilation
- kernel-version references in security analysis (e.g. privilege-escalation notes)

Kernel-version-sensitive claims can now be re-verified against the A.165
`boot`, `vendor_boot`, `vendor_dlkm`, `system_dlkm`, and logical system images.

---

## 4. A.165 field observations (community, November 2026)

A watch owner running **`OPWWE251_11_A.165` / Linux 5.15.185-android14-11** reported
the following. These are **community-reported**, not extracted from a dump, but two
points are corroborated by this repository's A.127 artifacts:

| Observation                                                                              | Status                                                                 |
| ---------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| A.165 kernel is **5.15.185**                                                             | Reported (matches the OTA metadata already known)                      |
| Stock kernel exports **6 746** symbols                                                   | **Corroborated** — A.127 kernel has exactly 6 746 `__ksymtab_` entries |
| Custom 5.15.185 build: all 6 746 symbols present, **7 609/7 609** module checksums match | Reported by builder; **not booted**                                    |
| Unlock is standard `fastboot flashing unlock` + one factory reset                        | Reported (behavioral)                                                  |
| `boot` = raw kernel, `init_boot` = 8 MB ramdisk, single slot, header v4                  | **Corroborated** — verified on the A.127 images                        |
| Userspace 32-bit only (`abilist64` empty)                                                | **Corroborated** — verified on A.127 `build.prop`                      |

Full details: [`community_findings_nov2026.md`](community_findings_nov2026.md).

The practical takeaway for coverage: an A.165 **kernel** can be reproduced by building
Google's `android14-5.15-2025-07_r2` with the watch's own `/proc/config.gz`, but a full
**partition dump** of A.165 still requires a device-side pull (`dd` / `edl r`) or a
future full-OTA package.

---

## 5. Live A.165 read-only telemetry (unrooted, locked)

A locked, unrooted A.165 unit was inspected read-only (`getprop`, `getevent`,
`dumpsys display`, bugreport):

- Build fingerprint:
  `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.165.260910/01:user/release-keys`
- Security patch: `2026-08-01`
- Kernel: `5.15.185` (local extracted full firmware/symbols remain A.127 / `5.15.170`)
- `ro.boot.flash.locked=1`, `ro.boot.verifiedbootstate=green`
- `ro.oem_unlock_supported` empty, `sys.oem_unlock_allowed=0`
- `su` unavailable, blocking live reads of `/proc/cmdline`, `/dev/dri`, and `misc`

Full input/display/crown measurements and open unknowns:
[`live_telemetry_a165.md`](../recovery/live_telemetry_a165.md).
