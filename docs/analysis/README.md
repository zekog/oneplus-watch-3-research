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
  [edl_sw5100_constraints.md](edl_sw5100_constraints.md).
- Stock recovery's AOSP "No command" menu is unreachable with the physical
  buttons on OPWWE251: `RecoveryUI::CheckKey` only handles `KEY_UP`,
  `KEY_VOLUMEUP`, and `KEY_POWER`, while the hardware exposes `KEY_VOLUMEDOWN`
  (crown click) and `KEY_POWER` (bottom button). Stock recovery USB also does
  not enumerate. See [stock_recovery_ui_analysis.md](stock_recovery_ui_analysis.md).
- The custom recovery image/source exists under
  `../../tools/opwwe251/recovery-menu/` in the repository root and has **not**
  been flashed. Locked-bootloader acceptance and recovery `adbd` auth remain
  unverified.

## Main Report Groups

| Topic                  | Start here                                                                               |
| ---------------------- | ---------------------------------------------------------------------------------------- |
| Stock recovery & UI    | [stock_recovery_ui_analysis.md](stock_recovery_ui_analysis.md)                           |
| Live A.165 telemetry   | [live_telemetry_a165.md](live_telemetry_a165.md)                                         |
| Custom recovery port   | [custom_recovery_port_plan_en.md](custom_recovery_port_plan_en.md)                       |
| EDL / unbrick          | [edl_recovery_feasibility_en.md](edl_recovery_feasibility_en.md)                         |
| SW5100 EDL constraints | [edl_sw5100_constraints.md](edl_sw5100_constraints.md)                                   |
| EDL protocol           | [edl_readonly_session_2026-12-09.md](edl_readonly_session_2026-12-09.md)                 |
| VIP corrections        | [edl_vip_external_post_verification_en.md](edl_vip_external_post_verification_en.md)     |
| Boot chain             | [xbl_analysis/xbl_findings.md](xbl_analysis/xbl_findings.md)                             |
| Android bootloader     | [abl_analysis/abl_findings_en.md](abl_analysis/abl_findings_en.md)                       |
| Hardware               | [hardware_architecture.md](hardware_architecture.md)                                     |
| MCU and RTOS           | [rtos_analysis/rtos_whs_findings.md](rtos_analysis/rtos_whs_findings.md)                 |
| Health features        | [health_features/dcc_command_21_findings.md](health_features/dcc_command_21_findings.md) |
| Security assessments   | [cve_2026_25302_analysis_en.md](cve_2026_25302_analysis_en.md)                           |
