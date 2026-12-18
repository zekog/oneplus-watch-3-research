# Analysis Reports

This directory contains the detailed research record. Use
[RE_ANALYSIS_INDEX.md](RE_ANALYSIS_INDEX.md) as the complete catalogue.

## Current State

- The main firmware corpus is OnePlus Watch 3 **A.127** (Linux 5.15.170).
- **A.165** evidence comes from live read-only telemetry, a stock recovery
  image, selected device-side partition images, the EDL session, and community
  observations. It is not a complete A.165 firmware/boot-chain dump.
- The latest EDL result is that the supplied programmer starts on Watch 3, but
  the tested VIP/configure sequence was rejected before GPT or partition reads.
  The D+/GND EDL cable shortcut is disabled in PBL on SW5100; hardware EDL
  entry requires motherboard testpoints. See
  [edl_sw5100_constraints.md](edl/edl_sw5100_constraints.md).
- Stock recovery's AOSP "No command" menu is unreachable with the physical
  buttons on OPWWE251: `RecoveryUI::CheckKey` only handles `KEY_UP`,
  `KEY_VOLUMEUP`, and `KEY_POWER`, while the hardware exposes `KEY_VOLUMEDOWN`
  (crown click) and `KEY_POWER` (bottom button). Stock recovery USB also does
  not enumerate. See [stock_recovery_ui_analysis.md](recovery/stock_recovery_ui_analysis.md).
- The custom recovery source/tooling exists under
  [`../../tools/opwwe251/recovery-menu/`](../../tools/opwwe251/recovery-menu/)
  and has **not** been flashed. Locked-bootloader acceptance and recovery
  `adbd` auth remain unverified.

## Topic Directories

| Directory                  | Start here                                                                                                                                                                                                      |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [recovery/](recovery/)     | [stock_recovery_ui_analysis.md](recovery/stock_recovery_ui_analysis.md), [live_telemetry_a165.md](recovery/live_telemetry_a165.md), [custom_recovery_port_plan_en.md](recovery/custom_recovery_port_plan_en.md) |
| [edl/](edl/)               | [edl_sw5100_constraints.md](edl/edl_sw5100_constraints.md), [edl_recovery_feasibility_en.md](edl/edl_recovery_feasibility_en.md), [edl_readonly_session_2026-12-09.md](edl/edl_readonly_session_2026-12-09.md)  |
| [bootloader/](bootloader/) | [xbl_findings.md](bootloader/xbl_analysis/xbl_findings.md), [abl_findings_en.md](bootloader/abl_analysis/abl_findings_en.md), [fastboot_analysis.md](bootloader/fastboot_analysis.md)                           |
| [security/](security/)     | [cve_2026_25302_analysis_en.md](security/cve_2026_25302_analysis_en.md), [secure_boot_efuse_analysis.md](security/secure_boot_efuse_analysis.md)                                                                |
| [hardware/](hardware/)     | [hardware_architecture.md](hardware/hardware_architecture.md), [dts_hardware_map.md](hardware/dts_hardware_map.md)                                                                                              |
| [subsystems/](subsystems/) | IPC protocol, RTOS/MCU, health features, haptics, engineer mode/HAL                                                                                                                                             |
| [reference/](reference/)   | [firmware_versions.md](reference/firmware_versions.md), [community_findings_nov2026.md](reference/community_findings_nov2026.md), [rtos_analysis.md](reference/rtos_analysis.md)                                |
| [artifacts/](artifacts/)   | Decompiled C, strings, UEFI extraction, tables, generated reports                                                                                                                                               |
