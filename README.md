# OnePlus Watch 3 (OPWWE251) Research

[![Firmware Build](https://img.shields.io/badge/Build-OPWWE251__11__A.127-blue.svg)](https://github.com)
[![Platform](<https://img.shields.io/badge/SoC-Qualcomm_Snapdragon_W5+_Gen_1_(Monaco)-green.svg>)](https://www.qualcomm.com)
[![Co--processor](https://img.shields.io/badge/MCU-Bestechnic_BES2610-orange.svg)](https://www.bestechnic.com)
[![Android](<https://img.shields.io/badge/OS-Wear_OS_(Android_14_GKI)-brightgreen.svg>)](https://source.android.com)
[![Discord](https://img.shields.io/badge/Discord-Join%20Community-5865F2?logo=discord&logoColor=white)](https://discord.gg/F4YK2YhFMc)

A reverse-engineering, firmware-analysis, and hardware/software research repository for the **OnePlus Watch 3 (OPWWE251)** smartwatch — covering the A.127 full OTA corpus, partial A.165 evidence and live telemetry, DTS and kernel modules, BES2610 RTOS/IPC, stock recovery and UI behavior, community findings, and EDL/AVB/bootloader constraints.

---

## Firmware Version & Scope

The main reverse-engineering corpus (kernel, `system`/`vendor`/`product` images,
DTS, kernel modules, RTOS blobs) was extracted from the **full OTA package of
build `OPWWE251_11_A.127`**:

| Property             | Value                                                 |
| -------------------- | ----------------------------------------------------- |
| OTA version          | `OPWWE251_11.A.127_1270_202505202143`                 |
| Display ID           | `OPWWE251_11_A.127` (`OPWWE251_11_A.127_250520`)      |
| Build date           | 2025-05-20                                            |
| Security patch level | 2025-05-01                                            |
| Linux kernel         | **5.15.170**-android14-11                             |
| Package type         | Full OTA (complete `*.new.dat.br` partition payloads) |

> [!IMPORTANT]
> **A.165 is covered by live read-only telemetry, a stock recovery image, and a partial device-side dump — not by a full A.165 firmware dump.** The public update for **`OPWWE251_11_A.165`** runs Linux **5.15.185**, but OnePlus ships it as an **incremental (delta) OTA** containing only block-level patches, not full partition images. A separate device-side archive supplies selected A.165 Android partitions (no XBL/TZ/`init_boot`).
>
> Consequences:
>
> - Main firmware artifacts here (kernel 5.15.170, `system`/`vendor`/`product` images, DTS, kernel modules, RTOS blobs) belong to **A.127**, not to A.165.
> - A.165 evidence is tracked separately in [`live_telemetry_a165.md`](docs/analysis/recovery/live_telemetry_a165.md), [`stock_recovery_ui_analysis.md`](docs/analysis/recovery/stock_recovery_ui_analysis.md), [`firmware_versions.md`](docs/analysis/reference/firmware_versions.md), and the [community findings](docs/analysis/reference/community_findings.md).
> - Findings such as the kernel symbol count, module inventory, and driver audit hold for **A.127** only until re-verified on A.165.

> [!TIP]
> Exact build fingerprints, artifact-by-artifact coverage, and the incremental-OTA explanation are catalogued in [`docs/analysis/reference/firmware_versions.md`](docs/analysis/reference/firmware_versions.md).

---

## ⚡ What Works and What Doesn't

Current modding, flashing, and recovery capabilities on the OnePlus Watch 3:

### Works:

- **Fastboot flash:** Works once the bootloader is officially unlocked. The A.127 build properties advertise `ro.oem_unlock_supported=1`; however, live locked A.165 telemetry returned that property empty with `sys.oem_unlock_allowed=0`, so unlock support/state must be verified per build and unit. Unlocking wipes `/data`; the first boot may show **"Can't load Android system"** and needs **one** factory data reset (expected).
- **Magisk / Root:** Viable with **Magisk** (`armeabi-v7a` binaries) — the userspace is **32-bit only** (`ro.system.product.cpu.abilist64` empty). See the note below on KernelSU.
- **Custom kernel:** Standard Linux 5.15 GKI v4 with out-of-tree vendor modules (`vendor_dlkm`). Must be **flashed** — there is no `fastboot boot`.
- **Software EDL entry:** `adb reboot edl` works while Android/ADB is functional. The supplied Firehose ELF starts and announces VIP, but the tested digest-only VIP/configure sequence was rejected before GPT/partition reads.
- **Auto-EDL failsafe:** Automatic transition to Emergency Download (9008) mode after 2 consecutive boot failures.

### Doesn't Work:

- **EDL flash / general Firehose commands:** Blocked by Qualcomm VIP (Validated Image Programming). Full EDL flashing and commands beyond MCU/reboot/recovery require OEM-signed VIP packets (`DigestsToSign_24965`), which are not publicly available. `fh_mcu.elf` is usable without VIP auth but hardcoded to `oplusreserve1`.
- **D+/GND EDL cable:** The USB D+/GND deep-flash shortcut is **disabled in PBL on SW5100**. Hardware EDL entry without working adb/fastboot requires opening the watch and shorting motherboard testpoints (confirmed empirically).
- **Stock recovery "No command" menu:** Physically unreachable. `RecoveryUI::CheckKey` only handles `KEY_UP`, `KEY_VOLUMEUP`, and `KEY_POWER`, while OPWWE251 inputs expose `KEY_VOLUMEDOWN` (crown click) and `KEY_POWER` (bottom button); the Oplus `librecovery_ui_ext.so` stub does not override it. Stock recovery USB/ADB also does not enumerate, and the screen auto-reboots after ~60 s.
- **Fastboot boot / fetch:** ABL registers **no `boot:` and no `fetch:`** command (`fastboot boot x.img` → `FAILED (remote: 'unknown command')`), and `fastbootd` has no `max-fetch-size`. No temporary boot, no reading images back over fastboot.
- **KernelSU:** Its userspace daemon `ksud` is 64-bit; the 32-bit-only userspace cannot run it. Use Magisk instead.
- **Fastboot on brick:** Unreachable when the OS fails to boot (no physical button combination enters fastboot).
- **CVE-2026-25262 bypass:** Sahara write-what-where vulnerability is patched in XBL, Firehose loader is encrypted, and PBL ROM is inaccessible.

---

## 📋 Overview & Hardware Architecture

The OnePlus Watch 3 utilizes a 4-processor hybrid architecture designed for extreme battery efficiency and responsiveness:

| Processor                                    | Role                                                        | Communication                           |
| -------------------------------------------- | ----------------------------------------------------------- | --------------------------------------- |
| **Snapdragon W5+ Gen 1** (SW5100 / `monaco`) | Primary Application Processor (Wear OS, Linux 5.15 GKI)     | Host                                    |
| **Bestechnic BES2610** (`M55C0` / `M55C1`)   | WiFi 6 + BT 5.x + 24/7 RTOS Health & Coprocessor Subsystem  | High-Speed SPI (`oplus_comm_master.ko`) |
| **SSHUB**                                    | Sensor Subsystem Hub (Optical PPG, IMU motion cancellation) | Internal IPC to M55                     |
| **Slate**                                    | Display Controller & Always-On Display (AOD) Engine         | SPI (`slate_events_bridge.ko`)          |

### Confirmed Project IDs & Hardware Revisions

- **OnePlus Watch 3 (`OPWWE251`):** Project ID **`24965`** (`ro.separate.soft=24965`), Hardware Revision **`XK929`** (`ro.product.hardware=XK929`), Brand `OnePlus` (`ro.oppo.market.name=OnePlus Watch`, `ro.product.display_name=OnePlus Watch 3`).
- **OPPO Watch X2 (`OWWE251`):** Project ID **`24966`** (`ro.separate.soft=24966`), Hardware Revision **`XK927`** (`ro.product.hardware=XK927`), Brand `OPPO` (`ro.oppo.market.name=OPPO Watch`, `ro.product.display_name=OPPO Watch X2`).

---

## 🔍 Major Reverse Engineering Discoveries

Comprehensive reverse-engineering of the bootloader, RTOS firmware, and kernel modules revealed several critical architectural mechanisms:

1. **Auto-EDL Watchdog:** The secondary bootloader (XBL) tracks boot attempts via `dload_entry_count` (`0x0c29bbb0`). If the device fails to boot twice consecutively, XBL automatically forces Qualcomm Sahara Emergency Download mode (`05c6:9008`).
2. **Hardware EDL Entry Reality:** Static XBL analysis found a D+/GND forced-EDL path, but the **deep-flash D+/GND cable shortcut is disabled in PBL on SW5100**. On real hardware, entering `05c6:9008` without working adb/fastboot requires opening the watch and shorting motherboard testpoints.
3. **VBUS Low Trigger:** Dropping the USB VBUS supply voltage below ~4.25V trips the PMIC comparator (`qusb_pmi_charger_detect_forced_edl`) and directs XBL into forced EDL.
4. **BCB Fastbootd Support:** The Android Boot Loader (ABL) parses the Bootloader Control Block (`misc` partition). Writing `"boot-fastboot"` directly instructs the device to boot into userspace `fastbootd`.
5. **Secure Boot is DISABLED on BES2610 RTOS:** The Cortex-M55 coprocessor firmware does **not** enforce cryptographic signature checks (`SEC_BOOT_EN` eFuse unblown). Custom RTOS code is possible requiring only CRC32 and the `0xBE57EC1C` header magic.
6. **AFib Algorithm Unlock:** The Atrial Fibrillation detection engine exists fully formed inside RTOS firmware; restriction is enforced only at the Android userspace level and can be toggled via DCC Command 21 over `/dev/dcc_data`.
7. **Complete IPC Protocol Documented:** 9 dedicated communication channels, 77 unique MCU commands, and character device interfaces (`/dev/ccch_*`, `/dev/dcc_data`) fully decoded.
8. **Partition Write Protection is a Software Flag:** The `setPartionWriteProtectState` HAL API writes an 8-byte ASCII flag to offset `0x42d000` of `oplusreserve1` (pure software, no RPMB or PMIC registers).
9. **Custom Haptic Waveforms:** The AW86927 haptic motor driver supports uploading custom vibration waveforms via `/sys/class/leds/vibrator/ram_update`.
10. **Button Combination Audit:** Physical button combos are strictly handled by the PMIC PON block. Holding both buttons ~12s triggers a PMIC hardware power-cycle; holding a button 5s during early boot triggers Recovery (`keyPressed LP 5s, entry recovery`).
11. **Stock Recovery Menu Is Physically Unreachable:** `RecoveryUI::CheckKey` in `librecovery_ui.so` only checks `KEY_UP` (103), `KEY_VOLUMEUP` (115), and `KEY_POWER` (116); the Oplus `librecovery_ui_ext.so` is an empty stub, while the watch exposes `KEY_VOLUMEDOWN` (114) on crown click and `KEY_POWER` on bottom button. Stock recovery USB does not enumerate, so the "No command" screen can only auto-reboot (~60 s).
12. **Live Input & Display Mapping (A.165):** `event1` (`qpnp_pon`) carries crown click `KEY_VOLUMEDOWN` and bottom button `KEY_POWER`; `event3` (`oplus_crown`) streams signed `int32_t REL_WHEEL` deltas at ~65 Hz with trailing recoil. The display is a single `466x466 @ 60.000004 Hz`, 320 dpi round panel (`FT2390`, radius 233), so UI must stay inside the inscribed circle.

> [!TIP]
> Full reports, disassembled routines, and pseudo-code are available in the [`docs/analysis/`](docs/analysis/) directory. See [`docs/analysis/RE_ANALYSIS_INDEX.md`](docs/analysis/RE_ANALYSIS_INDEX.md) for the master index and [`docs/analysis/reference/firmware_versions.md`](docs/analysis/reference/firmware_versions.md) for build/kernel coverage.

---

## 🔐 Bootloader, EDL & Recovery Deep-Dive

### Bootloader Files Inventory (`firmware-update/`)

| File                 | Size   | Format  | Description                                                          |
| -------------------- | ------ | ------- | -------------------------------------------------------------------- |
| `xbl.elf`            | 2.8 MB | ELF     | eXtended Boot Loader (SBL1) - contains Sahara & forced EDL failsafes |
| `abl.elf`            | 263 KB | UEFI FV | Application Boot Loader (`section1.pe` LinuxLoader / fastboot)       |
| `xbl_config.elf`     | 24 KB  | ELF     | XBL DDR and platform configuration                                   |
| `devcfg_msm_ddr.mbn` | 38 KB  | ELF     | Device Config (TLMM GPIO, clock, and auth settings)                  |
| `qupv3fw.elf`        | 58 KB  | ELF     | QUP v3 serial bus engine firmware                                    |
| `rpm.mbn`            | 244 KB | MBN     | Resource Power Manager firmware                                      |
| `hyp.mbn`            | 354 KB | MBN     | Qualcomm Type-1 Hypervisor                                           |
| `tz.mbn`             | 2.9 MB | MBN     | TrustZone / QSEE security kernel                                     |
| `keymint.mbn`        | 326 KB | MBN     | Hardware Keymint / Keymaster enclave                                 |
| `imagefv.elf`        | 16 KB  | UEFI FV | Image Firmware Verification & splash UI bitmaps                      |
| `uefi_sec.mbn`       | 118 KB | MBN     | UEFI Security verification module                                    |
| `NON-HLOS.bin`       | 33 MB  | FAT     | Baseband modem firmware image                                        |
| `dspso.bin`          | 64 MB  | ELF     | Hexagon DSP firmware image                                           |
| `dtbo.img`           | 10 MB  | DTBO    | Board variant Device Tree Overlays                                   |
| `vbmeta.img`         | 12 KB  | VBMETA  | Android Verified Boot (AVB 2.0) root descriptor                      |
| `vbmeta_system.img`  | 4 KB   | VBMETA  | System partition AVB 2.0 metadata                                    |

---

### EDL Entry & Failsafe Mechanisms

Software and hardware EDL access has been empirically confirmed:

- **USB VID:PID:** `05c6:9008` (Qualcomm Gobi QDL).
- **Software Trigger:** `adb reboot edl` on a working Android system; `fastboot oem edl` was not reproducible on the 2026-12-09 A.165 session (`unknown command`).
- **Hardware Trigger (Testpoints):** The D+/GND EDL cable shortcut is **disabled in PBL on SW5100**. Hardware entry without working adb/fastboot requires opening the watch and shorting motherboard testpoints (empirically confirmed). EDL itself is hardcoded in SoC bootROM (PBL), not stored in a partition.
- **Auto-Timeout:** ~10 seconds before handshake; once the Sahara handshake completes, the session stays open indefinitely without timing out.
- **Exit:** Hold both buttons for ~12 seconds to force a PMIC Stage 2 hardware reboot.

> [!NOTE]
> See [`docs/analysis/edl/edl_sw5100_constraints.md`](docs/analysis/edl/edl_sw5100_constraints.md) for PBL/testpoint constraints, `fh_mcu.elf` VIP limitations, observed `abl.elf` strings, and low-power fallback behavior.

---

### Complete EDL Flash Protocol & The Two Missing Packets

Full reverse-engineering of the EDL flashing stream for OPWWE251 revealed the protocol pipeline:

- **Protocol:** Qualcomm Firehose + OPPO VIP (Validated Image Programming) + Secure Boot.
- **Packet Stream:** ~4,235 packets are required for a complete Android-side restoration.
- **Reproducibility:** 4,233 of the 4,235 packets are byte-reproducible directly from the stock OFP service package.

#### The Two Missing Packets:

1. **Packet 4 (`flash-sign`):** Per-firmware authorization token generated dynamically by OPPO's online signing service. Sent after `<verify>`, immediately preceding GPT patching.
   - A.94: `445b937d961b24639d3faf8003631b328f45fc7d873875ede69dd1403bd76dbd`
   - A.108: `6d56a50fcb3f556ff85870532dfa7499af8626cff7cf2302978bf9f5b5dd8057`
   - A.127: not captured (build dumped in this repository)
   - A.165: unobtainable from the update package, which is incremental-only
2. **Packet 8 (`signed CDT`):** 1024-byte signed Cellular Device Table ("OSIG") that is firmware-independent and valid across all OPWWE251 devices.
   - SHA-256: `4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82`

> [!IMPORTANT]
> `fh_mcu.elf` is usable **without** VIP authentication, but is hardcoded to `oplusreserve1`. Full EDL flashing and commands beyond MCU/reboot/recovery require OEM-signed VIP packets (`DigestsToSign_24965`), which are not currently available publicly.

Both packets are generated at flash-time by OPPO's OCSM/WCSM backend and discarded immediately; neither is stored in any OFP or OTA archive. Their **SHA-256 values are pinned inside the signed digest table** (`digest[4]` and `digest[8]` of `DigestsToSign_24965_all.bin.mbn`), which is why they cannot be forged. They are **not bound to a specific unit** — the sign blob is specific to the **(chip, loader)** pair, so every Watch 3 on the same loader build shares the same blob. Capturing one authorized set therefore unlocks offline EDL for every unit on that loader (but not for a different loader build).

> [!NOTE]
> See [`docs/analysis/edl/edl_complete_analysis.md`](docs/analysis/edl/edl_complete_analysis.md) for the full protocol analysis and replay pipeline architecture.

---

### Stock Recovery & UI Analysis (A.165)

- **Image layout:** Android boot image v4, ramdisk-only (`kernel=0 B`, `hdr=1584 B`, gzip ramdisk at offset `0x1000`, compressed `12,077,901 B`, decompressed `23,258,112 B` CPIO `070701`), AVB footer at byte `12,083,200`.
- **Dump discrepancy:** The local EDL backup `recovery.img` and service-package `recovery.img` have different SHA-256 hashes and AVB key identifiers — do not mix them blindly.
- **Stock binaries/strings:** Ramdisk contains `adbd`, `minadbd`, `fastbootd`, `recovery` (`1,644,292 B`), the fastboot/health recovery HAL services, and `recovery.fstab`; `recovery` contains `Enter fastboot`, `Apply update from ADB`, `Reboot to bootloader`, and `Wipe data/factory reset`.
- **USB bringup:** `init.recovery.qcom.rc` sets `sys.usb.configfs 1`, configures `sys.usb.controller`, writes `peripheral`, and sets `MaxPower 900`, but does not automatically start USB/ADB. On real hardware in stock recovery, USB does not enumerate.
- **Why "No command" is unreachable:** `librecovery_ui_ext.so` is an empty stub (0 matches for `CheckKey`/`ShowText`/`KEY_*`). `RecoveryUI::CheckKey` in `librecovery_ui.so` (`0x0001d864`, Thumb-2) checks only `KEY_UP` (103), `KEY_POWER` (116), and `KEY_VOLUMEUP` (115), with the `KEY_POWER` toggle/reboot paths. No OPWWE251 input exposes `KEY_VOLUMEUP` or `KEY_UP`; the screen auto-reboots after ~60 s.
- **Open questions:** Locked-bootloader acceptance of modified recovery is unproven (a modified image carrying the copied stock AVB footer fails digest verification against the modified ramdisk); recovery `adbd` auth (`ro.adb.secure` / `libadbd_auth.so`) is unverified.

> [!NOTE]
> Full analysis: [`docs/analysis/recovery/stock_recovery_ui_analysis.md`](docs/analysis/recovery/stock_recovery_ui_analysis.md). Custom recovery development is maintained separately in [OPWRP](https://github.com/OpWatch-Os/OPWRP).

---

### Fastboot Accessibility on Bricked Devices

On a hard-bricked OnePlus Watch 3, Fastboot cannot be reached via hardware buttons:

- **Reboot Reason Dependency:** The ABL fastboot handler executes only if an explicit reboot-reason cookie is present in RAM or set via the `misc` BCB partition.
- **Suppressed Menu UI:** While ABL contains navigation handlers for Fastboot Menu items (`START`, `Restart bootloader`, `Recovery`, `Power off`), the menu display is hard-coded as disabled (`"Display menu is not enabled!"`).
- **EDL Limitations:** Firehose does not support rebooting directly into Fastboot mode; write operations to set reboot cookies are blocked without VIP authentication.

> [!NOTE]
> See [`docs/analysis/bootloader/fastboot_analysis.md`](docs/analysis/bootloader/fastboot_analysis.md) and the button behavior notes in [`docs/analysis/reference/community_findings.md`](docs/analysis/reference/community_findings.md).

---

### Secure Boot & eFuse Analysis

- **Snapdragon W5+ Gen 1 Status:** Statically undecidable (eFuses are read at runtime by TrustZone via SMC `0x82000119`).
- **Evidence Leaning Toward Unblown (~50–60% Chance of Bypass):**
  - `SEC_BOOT_EN` bit 0 = 0 (`SecurityFlag = 0xC4`).
  - `devcfg` parameters `OEM_rot_enable_transfer_APPS = 0` and `OEM_rot_pk_hash1_fuse_values = 0`.
- **Evidence for Blown:** OTA update archives include the full signing verification stack (`qcom.tz.uefisecapp`).
- **BES2610 eFuse:** Secure boot is unblown on the BES2610 coprocessor; however, this is an independent chip and does not affect the Snapdragon application processor.

> [!NOTE]
> See [`docs/analysis/security/secure_boot_efuse_analysis.md`](docs/analysis/security/secure_boot_efuse_analysis.md).

---

### CVE-2026-25262 Vulnerability Analysis: Dead End

Analysis of the reported Qualcomm Sahara write-what-where vulnerability confirmed that it **does not apply** to the OPWWE251:

- **Encrypted Firehose:** `prog_firehose_ddr.elf` has an entropy of 7.93 bits/byte (no ELF header magic, no plain text strings).
- **Patched XBL:** The Sahara handler (`FUN_45e36a68`) utilizes a fixed `0x400` buffer with strict packet size bounds checking.
- **False Positive Check:** The `[x+0x38] -> cmp #5` instruction sequence matches the BGCOM SPI bridge for the BES2610 coprocessor, not authentication logic.
- **PBL Inaccessibility:** Primary Boot Loader code resides in on-chip masked ROM and cannot be inspected statically.

> [!NOTE]
> See [`docs/analysis/security/cve_2026_25262_analysis.md`](docs/analysis/security/cve_2026_25262_analysis.md).

---

### OplusFlashTool Protocol Analysis

Reverse engineering of the factory service tool (`OplusFlashTool`) documented the remote authentication flow:

- **Server Endpoints:** OCSM (`api.myoas.com/asymes/service/secLoginExt.json`), WCSM (`service-{sg,eu,in-wcsm}.myoppo.com`), and CRMNA (`crmna.oneplus.com`).
- **Cryptographic Keys:** `auth.pub` contains 57 platform RSA-2048 keys (no entry for Monaco / W5+); `nv_ecdsa.pub` contains ECDSA P-384.
- **Binary Hardening:** `FTLibBase.dll` is protected with VMProtect (`.vmp0`/`.vmp1`, entropy 7.97).
- **Signing Flow:** Packet 4 (`execGetSignData`) and Packet 8 (`execWriteCdtData`) are calculated server-side after engineer credentials are authenticated.

> [!NOTE]
> See [`docs/analysis/oplus_flashtool_analysis.md`](docs/analysis/edl/oplus_flashtool_analysis.md).

---

## 📡 Community Findings

Field notes from an owner of an **unlocked** Watch 3 running **`OPWWE251_11_A.165`**
(kernel **5.15.185**-android14-11), a follow-up on EDL reads, and additional
community reports such as the low-battery MCU fallback observed by `anto426`.
Claims marked **✅ verified** were re-checked against this repository's A.127 dump;
the rest are **community-reported**. Full detail and evidence table:
[`docs/analysis/reference/community_findings.md`](docs/analysis/reference/community_findings.md).

### Unlock & first boot

- **Standard unlock:** `fastboot flashing unlock` (data wipe). Afterwards the watch may show **"Can't load Android system"** — one **Factory data reset** is expected and fixes it.
- **No temporary boot:** ABL registers **no `boot:` / `fetch:`** command ✅, so `fastboot boot x.img` fails with `unknown command`, and there is no `fetch` to read images back. `fastbootd` also lacks `max-fetch-size`. Custom kernels/`init_boot` must be **flashed**.

### Partition layout ✅

- **`init_boot` exists: 8 MB, single slot, boot header v4.** The Android boot flow is `boot` = raw kernel (`kernel_size` 43 493 888, `ramdisk_size` 0), `init_boot` = generic ramdisk (≈1.45 MB), `vendor_boot` = vendor ramdisk.
- **Single slot:** fstab has no `slotselect`, partitions have no `_a`/`_b` suffix.

### ⚠️ The circulated `init_boot.img` is the Watch 2 image

A widely shared `init_boot.img` from a root/Magisk channel is a **Watch 2 / `monaco` Android 13** build ✅:

```
google/monaco/monaco:13/TWR7.231113.001/34:user/release-keys   (patch 2025-05)
```

**Do not flash it on a Watch 3.** On a single-slot device with no `fastboot boot`, a wrong `init_boot` is only recoverable through EDL — the very path this project is still trying to unlock.

### 32-bit userspace: KernelSU ✗, Magisk ✓

```properties
ro.system.product.cpu.abilist=armeabi-v7a,armeabi
ro.system.product.cpu.abilist64=            # empty
```

The **kernel is 64-bit** (`aarch64`, 137 modules, 6 746 exported symbols ✅) but the **userspace is 32-bit only** ✅. **KernelSU will not work** (its `ksud` daemon is 64-bit); **Magisk** with `armeabi-v7a` binaries is the compatible path.

### Kernel version: dump 5.15.170 vs A.165 5.15.185

- This repository's kernel is **5.15.170** (A.127) ✅; A.165 runs **5.15.185** and is incremental-only (see [`docs/analysis/reference/firmware_versions.md`](docs/analysis/reference/firmware_versions.md)).
- The **6 746** exported symbols reported for the stock A.165 kernel match the **6 746 `__ksymtab_` entries** measured here ✅ — the export set is unchanged between builds.
- A community **5.15.185** build (Google `android14-5.15-2025-07_r2`, watch's own `config.gz`) has all 6 746 symbols and **7 609/7 609** vendor-module checksums matching — **not booted yet** (needs flashing, so it waits for a spare watch).

### Running without OHealth / Google Play (microG, /e/OS)

- The watch's **Wear data layer** uses **Bluetooth RFCOMM**, UUID **`5e8945b0-9525-11e3-a5e2-0800200c9a66`** ✅ (property `ro.cw.bt.proxy_service`).
- A custom app answers the watch's **Connect** as the old phone, then performs the account match: **`GetAccounts` → `RemoveAccounts` with an empty list** (keep all accounts) → the watch reports **`onMigrationSucceeded`** ✅ (all three identifiers live in `PrebuiltGmsCoreForClockworkWearable.apk`).
- **Settings → "Transfer watch" closes instantly?** Run `adb shell settings put global secure_frp_mode 0` (it was stuck at `1`) ✅.
- A **fresh** setup still needs a phone **with Play services once** (the Google-account handover is not plain data-layer messaging). A full Bluetooth HCI capture of a setup exists.
- **Tip:** OHealth's **"generate report"** saves a full Android **bugreport** to the phone (`Download/bugreports`) — handy before ADB is enabled.

### Other community reports

- **Low-battery MCU fallback (`anto426`):** even when Android hangs on the OnePlus logo, a low battery can still trigger the coprocessor MCU low-power mode. This is a power-state fallback, not an EDL or unlock path.

### Open question: can EDL **read** work with VIP on recent firmware?

**In principle yes** — `read`/`printgpt` share the Firehose session, and there is no separate cryptographic gate beyond the VIP handshake. **In practice unconfirmed:** a full VIP session needs the signed digest table **and** the per-(chip, loader) sign blob, and whether the programmer authorizes `read` after `<verify>` has not been demonstrated on SW5100. For a bricked unit the write path is what matters; for a working unit, a plain EDL read is the low-risk way to find out whether reads are gated.

---

## 📱 Live Read-Only Telemetry (A.165, Unrooted)

Read-only telemetry from a **locked, unrooted** `OPWWE251_11_A.165` unit:

| Item              | Observed                                                                                        |
| ----------------- | ----------------------------------------------------------------------------------------------- |
| Build fingerprint | `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.165.260910/01:user/release-keys` |
| Security patch    | `2026-08-01`                                                                                    |
| Live kernel       | `5.15.185` (local full firmware/symbols remain **A.127 / 5.15.170**)                            |
| Lock state        | `ro.boot.flash.locked=1`, `ro.boot.verifiedbootstate=green`                                     |
| OEM unlock props  | `ro.oem_unlock_supported` empty, `sys.oem_unlock_allowed=0`                                     |
| Root              | `su` inaccessible / not found; blocks live `/proc/cmdline`, `/dev/dri`, `misc` reads            |

### Input devices (`getevent -lp`)

| Node                | Name          | Capabilities                                                                                                                                                                                                         |
| ------------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/dev/input/event3` | `oplus_crown` | `EV_REL`: `REL_WHEEL` (code `8`)                                                                                                                                                                                     |
| `/dev/input/event2` | `fts_ts`      | `EV_KEY`: `KEY_F12`, `KEY_SLEEP`, `BTN_TOUCH`; `ABS_MT_SLOT` `0..9`, `ABS_MT_TOUCH_MAJOR` `0..255`, `ABS_MT_POSITION_X/Y` `0..466`, `ABS_MT_TRACKING_ID` `0..65535`, `ABS_MT_PRESSURE` `0..255`; `INPUT_PROP_DIRECT` |
| `/dev/input/event1` | `qpnp_pon`    | `EV_KEY`: `KEY_VOLUMEDOWN` (`114`), `KEY_POWER` (`116`)                                                                                                                                                              |
| `/dev/input/event0` | `gpio-keys`   | `EV_KEY`: `KEY_F5`, `KEY_WAKEUP`                                                                                                                                                                                     |

Verified mapping (`getevent -lt`): crown click -> `qpnp_pon` `KEY_VOLUMEDOWN` (`114`, ~126 ms); bottom button -> `qpnp_pon` `KEY_POWER` (`116`, ~101–102 ms); `gpio-keys` silent; crown rotation -> `oplus_crown` signed `int32_t REL_WHEEL` stream at ~65 Hz (~15.4 ms). A controlled positive burst was 35 events `+1..+11` (cumulative `+103`) followed ~174 ms later by a trailing `-1` recoil; negative burst was 41 events `-12..-1` (cumulative `-107`). Treating each event as a step causes severe overshoot — accumulate signed `int32_t` deltas with a step threshold and recoil/idle damping; physical CW/CCW sign mapping still needs a final check.

### Display (`dumpsys display` + bugreport)

- Single mode `466x466 @ 60.000004 Hz` (`modeId=1`, SurfaceFlinger `DisplayMode id=0`), no alternate refresh rates, `colorMode=0` (only supported), `orientation=0`, `physicalPort=129`.
- `density=320` (`319.902 x 319.902` dpi), `uniqueId="local:4630946184284775553"`, `manufacturerPnpId=QCM`, `productId=1`.
- Panel ID `FT2390` (`0x108004`); `FLAG_ROUND`, all four `RoundedCorners` at `radius=233`, `center=Point(233, 233)` — keep UI inside the inscribed circle.
- Brightness `min=0.0`, `max=1.0`, `default=0.35826772`; HDR max/average luminance `500.0`, min `0.0`.

> [!NOTE]
> Full telemetry, crown burst measurements, and open unknowns: [`docs/analysis/recovery/live_telemetry_a165.md`](docs/analysis/recovery/live_telemetry_a165.md).

---

## 🔓 Security Model & Bootloader Unlocking

### Official Bootloader Unlock Supported (`ro.oem_unlock_supported=1` in A.127)

Analysis of A.127 system build properties (`build_24965.prop`) confirms that OEM unlocking was enabled in that build:

- **Property:** `ro.oem_unlock_supported=1` (A.127 build prop). Live locked A.165 telemetry returned this property empty and `sys.oem_unlock_allowed=0`, so check the current build/unit before relying on it.
- **Fastboot Command:**
  ```bash
  fastboot flashing unlock
  ```
- **AVB Bypass on Unlock:** When the device is unlocked, ABL explicitly bypasses Android Verified Boot (AVB 2.0) verification:
  ```text
  Device is unlocked, Skipping boot verification
  ```
  This allows booting modified `init_boot` images (Magisk) and custom GKI kernels.
- **Consequences of Unlocking:**
  - **Data Wipe:** Automatically triggers a cryptographic factory reset of `/data`.
  - **Google Wallet / Play Integrity Loss:** Permanently breaks hardware-backed Play Integrity, disabling NFC Google Wallet payments.
  - **Warranty Void:** Flags the tamper state in bootloader parameters.
- **Locked recovery acceptance is unproven:** A modified recovery image carrying a copied stock AVB footer fails digest verification against the modified ramdisk. Do not assume a locked bootloader accepts an altered recovery image.

---

## 🎛️ MCU Firmware, RTOS & Health Subsystems (BES2610)

The Bestechnic BES2610 coprocessor runs an RTOS across dual Cortex-M55 cores and manages all low-power tasks:

### RTOS Firmware Files (`mcu_firmware/OPWWE251/`)

- `OPWWE251_M55C0_2505201801.bin` (6.34 MB) - Core 0 main RTOS binary.
- `OPWWE251_M55C1_2505201801.bin` (5.57 MB) - Core 1 secondary RTOS binary.
- `OPWWE251_SSHUB_2505201801.bin` (980.1 KB) - Sensor Subsystem Hub firmware.
- `bootloader.bin` (254.1 KB) & `programmer.bin` (68.9 KB) - MCU flashing and bootstrap code.

### Biometrics & AFib Unlock

Biometric sensing runs autonomously on the BES2610:

- **Supported Algorithms:** Heart rate, continuous SpO2, sleep tracking, OSA (Sleep Apnea), wrist temperature, pedometer, and AFib (Atrial Fibrillation).
- **AFib Enablement:** The detection engine is dormant in EU/Poland builds due to software licensing. It can be activated by writing a 16-byte packet to `/dev/dcc_data` (DCC Module `0x3F`, Command ID `21` `APP_MCU_SET_FC_IRREGULARY_HEART_WARN_SW`):
  ```hex
  01 00 08 00 3F 00 01 00 15 00 04 00 01 00 00 00
  ```

### Inter-Processor Communication (IPC) Protocol

- **Physical Layer:** High-speed SPI interconnect managed by `oplus_comm_master.ko`.
- **Channels (9 Total):** `dcc_data` (`0x01`), `mcu_factory` (`0x02`), `gps_data` (`0x03`), `std_sns` (`0x04`), `dcc_datah` (`0x07`), `whs` (`0x0b`), `haptic` (`0x0d`), `audiok` (`0x0e`), `audioh` (`0x10`).
- **Frame Format:** CRC16 (2B) + Sequence (2B) + Type (1B) + Count (1B) + Length (2B) + Payload.
- **Commands:** 77 unique `MCU_*` commands documented in [`docs/analysis/subsystems/ipc_protocol/bes2610_findings.md`](docs/analysis/subsystems/ipc_protocol/bes2610_findings.md).

---

## 🔬 Hardware Components & Peripheral Mapping

- **Touchscreen (Dual-Sourced):**
  - FocalTech FTS (`focaltech_fts.ko`, I2C `0x38`) & Zinitix BT541 (`zinitix.ko`, I2C `0x20`). Shared IRQ GPIO TLMM 13, Reset GPIO TLMM 12.
- **Display & Graphics:**
  - Chipone ICNA3311 (466x466) & FocalTech FT2390 AMOLED via MIPI DSI Command Mode (`msm_drm.ko`). Live A.165 telemetry reports a single `466x466 @ 60.000004 Hz` mode, 320 dpi, panel `FT2390` (`0x108004`), and `FLAG_ROUND` with corner radius `233`; see [`docs/analysis/recovery/live_telemetry_a165.md`](docs/analysis/recovery/live_telemetry_a165.md).
- **Rotary Crown (Encoder):**
  - Mixosense MOT6010 (`0x74`) & PixArt PAT9125 (`0x75`) on IRQ GPIO TLMM 56 (`oplus_crown.ko`). Live A.165 exposes it as `/dev/input/event3` (`oplus_crown`) with `EV_REL REL_WHEEL` signed `int32_t` deltas at ~65 Hz plus trailing recoil; crown click is `KEY_VOLUMEDOWN` (`114`) on `event1` (`qpnp_pon`).
- **Haptic Motor:**
  - Awinic AW86927 driver (`haptic.ko`) with 31 built-in waveforms and RTP real-time audio-to-haptics streaming.
- **Power Management:**
  - Qualcomm PM5100 PMIC over SPMI, Battery Gauge (`qti-qbg-main.ko`), and SMB Lite Charger (`qpnp-smblite-main.ko`).

---

## 🧩 Kernel & Dynamic Vendor Modules

- **Reconstructed Kernel Symbols:** [`extracted_images/kernel_with_symbols.elf`](extracted_images/kernel_with_symbols.elf) contains **141,777 unstripped symbols** reconstructed from the **A.127** GKI Linux **5.15.170** kernel. The incremental-only A.165 build ships Linux 5.15.185 and is not represented here.
- **Dynamic Modules (`vendor_dlkm`):** 137 dynamic `.ko` modules covering touch, display, wireless (WiFi 6 `bes2610.ko`), audio, and security.
- **Early-Boot Modules (`vendor_boot`):** 212 ramdisk drivers including `arm_smmu.ko`, `oplus_snshub.ko`, and `qpnp-smblite-main.ko`.

---

## 🛠️ Included Automation & Analysis Scripts

1. **[`scripts/analyze_modules.sh`](scripts/analyze_modules.sh):** Audits and indexes all vendor `.ko` modules into CSV.
2. **[`scripts/extract_dlkm.sh`](scripts/extract_dlkm.sh):** Automates clean ext4 extraction of `vendor_dlkm.img` via `debugfs`.
3. **[`scripts/verify_kernel.sh`](scripts/verify_kernel.sh):** Verifies symbols and driver presence in `kernel_with_symbols.elf`.
4. **[`scripts/extract_ota.py`](scripts/extract_ota.py):** Unpacks and decompresses `*.new.dat.br` partitions to `.img`.
5. **[`scripts/analyze_firmware.py`](scripts/analyze_firmware.py):** Indexes low-level firmware binaries and dumps HAL services.
6. **[`scripts/decompile_kernel_dtb.py`](scripts/decompile_kernel_dtb.py):** Reconstructs kernel symbols and decompiles DTBs to `.dts`.
7. **[`scripts/sdat2img.py`](scripts/sdat2img.py):** Converts Android sparse image formats to raw filesystem images.

---

## 💬 Community & Support

Have questions, need unbricking assistance, or want to collaborate on OnePlus Watch 3 / OPPO Watch X2 reverse engineering?

[![Join Discord](https://img.shields.io/badge/Discord-Join%20Community-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.gg/F4YK2YhFMc)

Join the discussion on Discord: **[https://discord.gg/F4YK2YhFMc](https://discord.gg/F4YK2YhFMc)**

---

## 📄 License & Attribution

- Device firmware, vendor binaries, and proprietary descriptors are intellectual property of OnePlus, OPlus, Qualcomm, and Bestechnic.
- Documentation, scripts, and reverse-engineering findings are provided strictly for educational, interoperability, and research purposes under fair use.
