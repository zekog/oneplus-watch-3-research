# Reverse Engineering Analysis Index

This directory contains the complete reverse engineering analysis of the
OnePlus Watch 3 (OPWWE251) firmware, performed using REA + Ghidra.

## Firmware Scope

The main firmware corpus is from build **`OPWWE251_11_A.127`** (Linux
**5.15.170**-android14-11, security patch 2025-05-01), extracted from a **full OTA**
package.

The newer public build **`OPWWE251_11_A.165`** runs Linux **5.15.185**, but OnePlus
ships the public update as an **incremental (delta) OTA**: no full partition images
are included. Separately, this repository has evidence from an A.165 device:
selected device-side partition images, a stock recovery image, and live read-only
telemetry. There is no complete A.165 boot-chain/firmware dump. Findings below
therefore describe A.127 unless stated otherwise; A.165 observations are marked
and catalogued in [`recovery/live_telemetry_a165.md`](recovery/live_telemetry_a165.md),
[`recovery/stock_recovery_ui_analysis.md`](recovery/stock_recovery_ui_analysis.md), and
[`reference/firmware_versions.md`](reference/firmware_versions.md).

## Summary of Key Findings

### 1. Bootloader & EDL (bootloader/xbl_analysis/)

- **Auto-EDL watchdog**: dload_entry_count > 1 triggers EDL (var @ 0x0c29bbb0)
- **Automatic EDL via failed boot**: XBL auto-EDL failsafe remains the main
  non-hardware entry path when Android cannot boot
- **FDL via EDL cable — NOT USABLE on SW5100 hardware**: static XBL analysis found
  the D+ short to GND path and VBUS-low logic, but empirical testing shows the
  PBL deep-flash D+/GND shortcut is **disabled** on SW5100. Hardware entry to
  `05c6:9008` without working adb/fastboot requires opening the watch and shorting
  motherboard testpoints. See `edl/edl_sw5100_constraints.md`.
- **TCSR cookie**: 0x003D3000 |= 1 signals PBL to enter EDL
- **Firehose/VIP**: `fh_mcu.elf` is usable without VIP auth but hardcoded to
  `oplusreserve1`; general EDL flashing/commands require OEM-signed VIP packets
  (`DigestsToSign_24965`), not publicly available

### 2. ABL / BCB (bootloader/abl_analysis/)

- ABL reads BCB from misc partition at boot
- Commands: "boot-recovery", "boot-fastboot" (fastbootd)
- Reboot commands: reboot, reboot-bootloader, reboot-recovery, reboot-fastboot
- **No `boot:` / `fetch:`** in the fastboot command table (22 entries) → no `fastboot boot`, no image read-back, no `max-fetch-size`

### 3. IPC Protocol (subsystems/ipc_protocol/)

- **MSPI frame**: CRC16 (2B) + seq (2B) + type (1B) + count (1B) + len (2B) + payload
- **9 channels**: dcc_data (0x01), mcu_factory (0x02), gps_data (0x03),
  std_sns (0x04), dcc_datah (0x07), whs (0x0b), haptic (0x0d),
  audiok (0x0e), audioh (0x10)
- **77 MCU commands** documented
- **Char devices**: /dev/ccch_* (major 153)

### 4. RTOS Analysis (subsystems/rtos_analysis/)

- **Secure Boot DISABLED** (SEC_BOOT_EN eFuse unblown)
- Custom RTOS firmware possible (only CRC32 + magic 0xBE57EC1C required)
- Bootloader BES2610 does NOT verify cryptographic signatures

### 5. Health Features (subsystems/health_features/)

- **AFib algorithm exists in RTOS**, region-locked only on Android
- Enable AFib with 16-byte packet to /dev/dcc_data
- 12+ algorithms: sleep, heartrate, activity, sleep_spo2, stress,
  sensor_osa, afib, allday_spo2, breathrate, wrist_temp, altitude,
  baro, run_data, DRV_ECG

### 6. Hardware GPIO (hardware/hardware_gpio/)

- **tlmm_gpio_test_pin**: GPIO 64
- **tlmm_total_gpio**: 112
- **MCU reset GPIO**: 64 (10ms pulse)
- **MCU power GPIO**: 112
- **MCU buck enable**: GPIO 33
- **MCU dead pin**: GPIO 109
- **MCU dump pin**: GPIO 1017

### 7. Haptic Analysis (subsystems/haptic_analysis/)

- AW86927 driver
- 31 waveform .bin files
- Custom waveforms via /sys/class/leds/vibrator/ram_update
- Haptic audio via /sys/class/leds/vibrator/haptic_audio

### 8. Engineer HAL (subsystems/engineer_hal/)

- setPartionWriteProtectState writes 8 bytes to oplusreserve1 @ 0x42d000
- Value "43008462" = protected, 8 zeros = unprotected
- No PMIC or RPMB - purely software flag

### 9. Vulnerability Assessments

- **CVE-2026-25302** (Improper Verification of Cryptographic Signature in Boot, non-ELF partitions):
  **AFFECTED** on A.127. SW5100 / Snapdragon W5+ Gen 1 is on the Qualcomm affected list, and
  A.127 (built 2025-05-20) predates the report (2026-01-11). XBL delegates all image auth to TZ
  via SCM `0x82000210`-`0x82000213` (`Auth Metadata`, `Segments hash check`), and the hash check
  runs **conditionally per image-table entry** — the exact dispatch the CVE describes. Android
  partitions are fine (AVB enabled, `flags=0x0`), so the exposure is the non-ELF firmware images
  (`dspso.bin` ext4, `NON-HLOS.bin` FAT, `static_nvbk.bin`). Not exploit-confirmed.
  See `security/cve_2026_25302_analysis.md`.
- **CVE-2026-25262** (Sahara write-what-where): NOT VULNERABLE / UNTESTABLE on A.127. See
  `security/cve_2026_25262_analysis.md`.

### 10. Stock Recovery & UI (A.165)

- **Image**: Android bootimg v4, ramdisk-only (`kernel=0 B`, `hdr=1584 B`, gzip ramdisk
  at `0x1000`, compressed `12,077,901 B`, decompressed `23,258,112 B` CPIO `070701`),
  AVB footer starts at byte `12,083,200`.
- **Dump discrepancy**: local EDL backup `recovery.img` and service-package
  `recovery.img` differ in SHA-256 and AVB key identifiers — do not mix them.
- **Stock menu unreachable**: `librecovery_ui_ext.so` is an empty stub; AOSP
  `RecoveryUI::CheckKey` only handles `KEY_UP` (103), `KEY_VOLUMEUP` (115), and
  `KEY_POWER` (116), while OPWWE251 hardware exposes `KEY_VOLUMEDOWN` (114) on
  crown click and `KEY_POWER` on bottom button. UI cannot be opened/navigated
  physically and auto-reboots after ~60 s.
- **USB**: `init.recovery.qcom.rc` configures configfs/controller/peripheral and
  `MaxPower 900` but does not auto-start USB/ADB; stock recovery USB does not
  enumerate on real hardware.
- **Open**: locked-bootloader acceptance of modified recovery is unproven (copied
  stock AVB footer fails digest check against modified ramdisk); recovery `adbd`
  auth is unverified. See `recovery/stock_recovery_ui_analysis.md`.

### 11. Live A.165 Telemetry (Unrooted)

- **Lock/build**: `ro.boot.flash.locked=1`, verified boot `green`,
  `ro.oem_unlock_supported` empty, `sys.oem_unlock_allowed=0`, `su` unavailable.
- **Input**: `event1` `qpnp_pon` -> crown click `KEY_VOLUMEDOWN` (114), bottom button
  `KEY_POWER` (116); `event3` `oplus_crown` -> signed `int32_t EV_REL REL_WHEEL`
  at ~65 Hz with trailing recoil; `event0` `gpio-keys` silent; `event2` `fts_ts`
  touchscreen.
- **Display**: single `466x466 @ 60.000004 Hz` mode, 320 dpi, panel `FT2390`
  (`0x108004`), `FLAG_ROUND` radius `233`; UI must stay inside the inscribed circle.
- See `recovery/live_telemetry_a165.md`.

## How to Use This Analysis

This reverse engineering documentation is structured by subsystem to aid developers, modders, and security researchers in understanding the OnePlus Watch 3 architecture:

1. **Unbricking and Low-Level Recovery:** Refer to `bootloader/xbl_analysis/` and `hardware/hardware_gpio/` for emergency download (EDL) triggers, pinouts, and hardware watchdog thresholds.
2. **Boot Flow & Fastbootd:** Refer to `bootloader/abl_analysis/` for BCB commands and entering `fastbootd` without button combos.
3. **Inter-Processor Communication & Custom Daemons:** Refer to `subsystems/ipc_protocol/` for channel IDs, packet framing, and character device nodes (`/dev/ccch_*`, `/dev/dcc_data`) to communicate directly with the Bestechnic BES2610 coprocessor.
4. **Custom MCU Firmware & RTOS Hacking:** Refer to `subsystems/rtos_analysis/` for eFuse configurations, image formats, and flashing protocols.
5. **Feature Activation (AFib & Sensors):** Refer to `subsystems/health_features/` for the binary packets required to enable dormant health algorithms.
6. **Hardware Control & Vibrations:** Refer to `subsystems/haptic_analysis/` for custom haptic feedback patterns and `subsystems/engineer_hal/` for partition write-protection toggling.

## Files

### Recovery, UI & telemetry

- `recovery/stock_recovery_ui_analysis.md`: Stock `recovery.img` layout, ramdisk binaries and menu strings, USB bringup (`init.recovery.qcom.rc` configfs without auto USB/ADB), dump discrepancy between local EDL backup and service-package recovery images, and disassembly of `RecoveryUI::CheckKey` explaining why "No command" is physically unreachable.
- `recovery/live_telemetry_a165.md`: Read-only telemetry from a locked, unrooted A.165 device: build/lock properties, A.127 vs A.165 kernel mismatch, input device table, verified bottom-button/crown-click mapping and crown `REL_WHEEL` stream measurements, display mode/DPI/round safe area, and open unknowns.
- `recovery/custom_recovery_port_plan_en.md` (`recovery/custom_recovery_port_plan.md`): Updated port plan reflecting confirmed display/input findings, stock recovery UI limits, dump discrepancy, and locked-bootloader/adbd open questions.
- `tools/opwwe251/recovery-menu/` (repo root): `sn0wmenu9` source, profile, packer/verifier, simulation tests, and flashing helpers. Not yet flashed on hardware.

### EDL / VIP session records

- `edl/edl_sw5100_constraints.md`: Empirical/static SW5100 constraints: D+/GND EDL cable shortcut disabled in PBL (testpoints required for hardware EDL), `fh_mcu.elf` usable without VIP but hardcoded to `oplusreserve1`, full commands need OEM-signed VIP packets (`DigestsToSign_24965`), observed `abl.elf` recovery/fastboot strings, and low-power fallback.
- `edl/edl_readonly_session_2026-12-09.md`: English record of the live A.165 EDL probe, Firehose/configure failure, service ZIP inventory, device recovery, and unresolved VIP/CVE questions. The probe did not read GPT or write storage.
- The post-probe protocol audit confirms that PR #829's run omitted `--vip-sign`; its client-side `VIP: authentication completed` message did not represent target authorization. No local `Sign.bin`, `.verify`, A.119 table, or A.131 table was found, so the next hardware test requires a captured compatible sign blob or vendor-session trace.
- English translations use the `_en.md` suffix and retain their original-language source alongside them. Existing reports already written in English do not have duplicate copies.
- Translated reports: `bootloader/abl_analysis/abl_findings_en.md`, `hardware/hardware_gpio/devcfg_findings_en.md`, `bootloader/xbl_analysis/fedl_findings_en.md`, `recovery/custom_recovery_port_plan_en.md`, `edl/edl_recovery_feasibility_en.md`, `edl/edl_loader_crypto_analysis_en.md`, `edl/edl_bypass_audit_en.md`, `edl/edl_how_to_capture_blobs_en.md`, `edl/edl_vip_packets_correction_en.md`, `edl/edl_vip_external_post_verification_en.md`, and `security/cve_2026_25302_analysis_en.md`.
- The older EDL/VIP reports contain claims later corrected or left unresolved. Their translations preserve the report history and mark those claims as historical; consult the dated read-only session record for observed device behavior.

### `bootloader/xbl_analysis/`

- `xbl_findings.md`: Analysis of Qualcomm secondary bootloader (XBL), boot counters, and auto-EDL watchdog.
- `fedl_findings.md`: Static XBL PMIC and USB D+/D- forced EDL detection mechanisms and VBUS thresholds. **Historical note:** the D+/GND cable shortcut is disabled in PBL on SW5100 hardware; see `edl/edl_sw5100_constraints.md`.

### `bootloader/abl_analysis/`

- `abl_findings.md`: Analysis of Android Bootloader (ABL/LinuxLoader.efi), BCB parsing from the `misc` partition, and reboot handling.

### `reference/`

- `rtos_analysis.md`: High-level RTOS/MCU architecture, health subsystems, and AT/MCU command overview.

### `hardware/hardware_gpio/`

- `devcfg_findings.md`: Qualcomm device configuration (devcfg) GPIO mapping, test pins, and MCU control lines.

### `subsystems/ipc_protocol/`

- `oplus_comm_master_findings.md`: Inter-chip communication driver (`oplus_comm_master.ko`), SPI transport layer, state machine, and channel demultiplexing.
- `oplus_snshub_findings.md`: Sensor hub driver (`oplus_snshub.ko`), power management, uevents, and reset handling.
- `bes2610_findings.md`: BES2610 MSPI driver, Wi-Fi/BT FullMAC commands, and host sleep signaling.
- `transfer_findings.md`: HIDL Transfer HAL service (`vendor.oplus.hardware.transfer@1.0.so`) and diagnostic socket bridges.

### `subsystems/rtos_analysis/`

- `rtos_whs_findings.md`: RTOS memory layout, Wearable Health Service (`whs`) channel, algorithm dispatch tables, and execution flow.
- `programmer_findings.md`: Flashing programmer binary, Secure Boot eFuse verification, and header magic parsing.

### `subsystems/health_features/`

- `dcc_command_21_findings.md`: Reverse engineering of `APP_MCU_SET_FC_IRREGULARY_HEART_WARN_SW` (Command 21), AFib switch, packet structures, and userspace access.
- `whs_handler_findings.md`: Dispatcher routines and algorithm management for 12+ health algorithms in RTOS.

### `subsystems/haptic_analysis/`

- `haptic_findings.md`: AW86927 haptic motor driver, RAM waveform updates, and RTP audio-to-haptics streaming.

### `subsystems/engineer_hal/`

- `engineer_so_findings.md`: Partition write protect implementation in `vendor.oplus.hardware.engineer@1.0.so` and `oplusreserve1` storage offset.

### Reference & historical EDL notes

- `reference/firmware_versions.md`: Which OTA build each artifact came from (`A.127`, Linux 5.15.170) and why `A.165` (Linux 5.15.185) is incremental-only with only a partial device-side dump plus live telemetry.
- `edl/edl_vip_packets_correction.md`: **Corrects** `edl/edl_complete_analysis.md`. The "packet 4 / packet 8" values are entries #4/#8 of the signed VIP digest table (an oracle), but the payloads are NOT in the OFP. §8 supersedes §7.2.
- `edl/edl_how_to_capture_blobs.md`: **Operational guide.** How to obtain the two missing VIP blobs (256 B `.verify`, 1024 B signed CDT) from a WORKING Watch 3 — USBPcap (free) vs MITM `/api/tools/sign` (needs OPPO account). Also: verify blob is per (chip,loader), not per unit; test reusability to determine if the loader has a broken challenge binding.
- `edl/edl_recovery_feasibility.md`: **READ THIS FIRST** for the unbrick question. Reconciles all conflicting reports: the digest table is an allowlist, `digest[4]`/`digest[8]` are the SHA256 of the two missing 256 B / 1024 B service blobs. Unbreakable cryptographically; recoverable by reusing a blob from another SW5100 (per chip+loader, NOT per unit). Also: temblast loader catalogue contains no 1a50e1/SW5100/monaco entry at all.
- `edl/edl_bypass_audit.md`: Audit of every possible EDL/VIP bypass route for OPWWE251. Refutes 4 common myths (CVE-2026-25302 is not an EDL bypass; padding to 8192 is not the fix; packet 8 is not in the OFP; the signed table cannot be forged). Lists 5 real routes including the Nov-2025 leaked Firehose+Digest+Sign bundle and the plaintext devprg embedded in xbl.elf at 0x279000.
- `edl/opwwe231_a125_ofp_edl_analysis.md`: Extraction and analysis of the Watch 2 A.125 OFP. Contains projects 23902/23911/24960, opaque standard Firehose payloads, Watch 2 GPT/rawprogram metadata, and the distinction between those payloads and Andrei's not-yet-supplied `elf1_xbl_15phdr.elf`.
- `edl/elf1_xbl_15phdr_analysis.md`: Ghidra 12.1.4 static analysis of the supplied plaintext 15-PHDR AArch64 ELF. Confirms Firehose/UFS handlers and traces secure-boot, TrustZone/VIP digest-table, auth-context, and program-data hash checks; explains why it is not proof of Sahara bypass or project 24965 write permission.
- `edl/edl_readonly_test_runbook.md`: Staged OPWWE251 procedure to test Sahara loading, Firehose startup and GPT/partition reads without issuing UFS-changing commands; includes current host limitations and protocol-specific stop gates.
- `edl/edl_sahara_image_id_and_vip_audit.md`: Resolves the observed Sahara image-ID question (Watch 3 requests ID 13, matching the service manifest) and separates package XML/profile metadata from the unresolved OPPO VIP command/signature sequence.
- `edl/opwwe251_service_zip_vip_analysis.md`: Inventory of `OWWE251_extracted_SERVICE.zip`; records its 24965/24966 digest and chained-table variants, distinguishes them from the two runtime VIP blobs, and documents why the package is not verified as A.165.
- `edl/edl_vip_external_post_verification.md`: Byte-level verification of the external EDL/VIP teardown post against the local OFP. Confirms the 4495-digest structure, 17x8192 chained chunks, PK_HASH anchoring; refutes the claim that packet 8 is `sha256(oppo24965.bin)`.
- `reference/community_findings_nov2026.md`: Field notes from an unlocked **A.165 / 5.15.185** Watch 3 (unlock + first-boot reset, no `boot`/`fetch`, `init_boot` 8 MB single-slot v4, 32-bit userspace → KernelSU unusable / Magisk ok, the circulated `init_boot.img` is the Watch 2 image, OHealth-free microG pairing, custom 5.15.185 kernel status). Includes a **verified-vs-reported** table; the 6 746-symbol export count and the RFCOMM UUID `5e8945b0-…` (`ro.cw.bt.proxy_service`) were confirmed locally.

### Vulnerability Reports

- `security/cve_2026_25302_analysis.md`: CVE-2026-25302 (boot image signature verification bypass for non-ELF partitions) - affected-platform check, XBL/TZ `SecImgAuth` SCM path, per-image auth gating, non-ELF image inventory, verdict for A.127.
- `security/cve_2026_25262_analysis.md`: CVE-2026-25262 (Sahara write-what-where) - dead end, PBL ROM not present in any image.

### Artifacts

- `artifacts/decompiled/`: Decompiled C sources (`abl_decompiled.c`, `bes2610_decompiled.c`, `ghidra_decompiled.c`, `haptic_decompiled.c`, `libmcuupdater_decompiled.c`, `oplus_comm_master_decompiled.c`, `oplus_snshub_decompiled.c`, `programmer_decompiled.c`).
- `artifacts/strings/`: Extracted string dumps (`devcfg_strings.txt`, `qupv3_interesting_strings.txt`, `rpm_interesting_strings.txt`, `uefi_abl_strings.txt`, `xbl_interesting_strings.txt`).
- `artifacts/uefi/`: UEFI unpack logs and extracted firmware volumes under `uefi_extracted/`.
- `artifacts/tables/`: `kernel_driver_check.txt` and `vendor_dlkm_modules.csv`.
- `artifacts/reports/`: Generated extraction/decompilation reports (`decompilation_report.txt`, `firmware_report.txt`, `verification_report.txt`).

### Open Unknowns / Unverified

- **Live `/proc/cmdline` and `/dev/dri` modes:** blocked on unrooted A.165.
- **`misc` / BCB layout:** no `*misc*` file found in `/home/zek/opw3_edl_backup` at `-maxdepth 2`, and live block reads require root. OPW2 scratch offsets in `misc` are **not** verified for `OPWWE251`.
- **Locked-bootloader acceptance:** unproven. A modified recovery image carrying the copied stock AVB footer fails digest verification against the modified ramdisk.
- **Recovery `adbd` auth:** unverified on real hardware (`ro.adb.secure` / `libadbd_auth.so` behavior when booting modified recovery).

## Important Notes

- These findings are for educational and interoperability purposes.
- Modifying the device voids warranty.
- Unlocking the bootloader disables Google Wallet.
- The OFP/service package and supplied Firehose ELF do not bypass VIP; no EDL write or full GPT read has been demonstrated. See `edl/edl_sw5100_constraints.md` and `edl/edl_readonly_session_2026-12-09.md`.
