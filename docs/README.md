# Documentation Guide

This directory is the human-readable entry point for the repository. The main
firmware corpus comes from the complete **A.127** package. **A.165** evidence is
kept separate: it includes selected device-side partition images, a stock
recovery image, and live read-only telemetry, but there is no complete A.165
boot-chain/firmware dump.

Start with the repository [README](../README.md), then use the
[analysis index](analysis/RE_ANALYSIS_INDEX.md) or the topic guides below.

## Reading Order

1. [Repository README](../README.md) — scope, capabilities, and key conclusions.
2. [Analysis index](analysis/RE_ANALYSIS_INDEX.md) — complete report map.
3. [Firmware versions](analysis/reference/firmware_versions.md) — A.127 vs A.165 coverage.
4. Recovery and UI:
   - [Stock recovery & UI analysis](analysis/recovery/stock_recovery_ui_analysis.md)
   - [Live A.165 telemetry](analysis/recovery/live_telemetry_a165.md)
   - [Custom recovery port plan](analysis/recovery/custom_recovery_port_plan_en.md)
   - [Recovery menu tool](../tools/opwwe251/recovery-menu/README.md)
5. EDL and unbricking:
   - [SW5100 EDL constraints](analysis/edl/edl_sw5100_constraints.md)
   - [EDL recovery feasibility](analysis/edl/edl_recovery_feasibility_en.md)
   - [Read-only test runbook](analysis/edl/edl_readonly_test_runbook.md)
   - [Latest EDL session record](analysis/edl/edl_readonly_session_2026-12-09.md)
6. Boot flow: [XBL findings](analysis/bootloader/xbl_analysis/xbl_findings.md),
   [ABL findings](analysis/bootloader/abl_analysis/abl_findings_en.md), and
   [fastboot analysis](analysis/bootloader/fastboot_analysis.md).
7. Architecture: [hardware architecture](analysis/hardware/hardware_architecture.md),
   [DTS hardware map](analysis/hardware/dts_hardware_map.md),
   [IPC protocol](analysis/subsystems/ipc_protocol/bes2610_findings.md), and
   [RTOS findings](analysis/subsystems/rtos_analysis/rtos_whs_findings.md).

## Documentation Conventions

- Files ending in `_en.md` are English translations of preserved Polish originals.
- Dated reports record a specific investigation or device session; later
  corrections and dated session records take priority over older interpretations.
- Reports distinguish static evidence, runtime observations, inferences, and open
  questions.
- `docs/analysis/` contains committed reports and selected extraction outputs.
  Heavy generated decompilation trees and runtime logs are local artifacts and
  are excluded by `.gitignore`.

## Directory Map

| Path                                                                   | Contents                                                                     |
| ---------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| [`analysis/recovery/`](analysis/recovery/)                             | Stock recovery/UI, live A.165 telemetry, custom recovery port plans          |
| [`analysis/edl/`](analysis/edl/)                                       | EDL, Firehose, VIP, Sahara, OFP/service-package analyses and session records |
| [`analysis/bootloader/`](analysis/bootloader/)                         | XBL, ABL/LinuxLoader, BCB, and fastboot analyses                             |
| [`analysis/security/`](analysis/security/)                             | CVE analyses and secure-boot/eFuse assessment                                |
| [`analysis/hardware/`](analysis/hardware/)                             | Hardware architecture, DTS peripheral map, devcfg GPIO findings              |
| [`analysis/subsystems/`](analysis/subsystems/)                         | IPC, RTOS/MCU, health features, haptics, engineer mode/HAL                   |
| [`analysis/reference/`](analysis/reference/)                           | Firmware-version coverage, community field notes, RTOS overview              |
| [`analysis/artifacts/`](analysis/artifacts/)                           | Decompiled sources, strings, UEFI extraction, tables, generated reports      |
| [`../scripts/`](../scripts/)                                           | Extraction, verification, and analysis scripts                               |
| [`../tools/opwwe251/recovery-menu/`](../tools/opwwe251/recovery-menu/) | Custom `sn0wmenu9` source, packer, verifier, tests, and flashing helpers     |
