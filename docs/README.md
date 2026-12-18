# Documentation Guide

This directory is the human-readable entry point for the repository. The main
firmware corpus comes from the complete **A.127** package. **A.165** evidence is
kept separate: it includes selected device-side partition images, a stock
recovery image, and live read-only telemetry, but there is no complete A.165
boot-chain/firmware dump.

## Reading Order

1. Read the repository [README](../README.md) for the project scope and the
   main conclusions.
2. Read the [analysis index](analysis/RE_ANALYSIS_INDEX.md) for the complete
   report map.
3. Read [firmware versions](analysis/firmware_versions.md) to understand which
   observations belong to A.127, A.165, or community reports.
4. For recovery and UI work, read:
   - [stock recovery & UI analysis](analysis/stock_recovery_ui_analysis.md)
   - [live A.165 telemetry](analysis/live_telemetry_a165.md)
   - [custom recovery port plan](analysis/custom_recovery_port_plan_en.md)
   - the [recovery menu tool](../tools/opwwe251/recovery-menu/README.md)
5. For EDL and unbricking, read the
   [SW5100 EDL constraints](analysis/edl_sw5100_constraints.md), the
   [EDL recovery feasibility](analysis/edl_recovery_feasibility_en.md), the
   [read-only test runbook](analysis/edl_readonly_test_runbook.md), and the
   [latest session record](analysis/edl_readonly_session_2026-12-09.md).
6. For boot flow, read the [XBL findings](analysis/xbl_analysis/xbl_findings.md)
   and [ABL findings](analysis/abl_analysis/abl_findings_en.md).
7. For the device architecture, read [hardware architecture](analysis/hardware_architecture.md),
   [IPC findings](analysis/ipc_protocol/bes2610_findings.md), and the [RTOS
   findings](analysis/rtos_analysis/rtos_whs_findings.md).

## Documentation Conventions

- Files ending in `_en.md` are English translations of preserved Polish originals.
- Reports with dated names record a specific investigation or device session.
- Reports marked as historical may contain earlier interpretations that were
  later corrected. The latest dated session and correction reports take priority.
- A report distinguishes static evidence, runtime observations, inferences, and
  unresolved questions. These categories should not be merged when extending the
  analysis.
- `docs/analysis/` contains committed reports and selected extraction outputs;
  heavy generated decompilation trees and runtime logs are local build artifacts
  and are excluded by `.gitignore`.

## Sections

| Section                                                              | Contents                                                                         |
| -------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| [analysis/](analysis/)                                               | Reports, decompilations, strings, protocol notes, and extracted analysis outputs |
| [analysis/abl_analysis/](analysis/abl_analysis/)                     | Android bootloader and BCB analysis                                              |
| [analysis/xbl_analysis/](analysis/xbl_analysis/)                     | Qualcomm XBL and EDL entry analysis                                              |
| [analysis/ipc_protocol/](analysis/ipc_protocol/)                     | Host-to-coprocessor communication                                                |
| [analysis/rtos_analysis/](analysis/rtos_analysis/)                   | BES2610 RTOS and MCU firmware                                                    |
| [analysis/engineer_mode/](analysis/engineer_mode/)                   | Engineer mode and partition protection                                           |
| [analysis/firehose_search/](analysis/firehose_search/)               | Firehose and embedded-loader searches                                            |
| [../tools/opwwe251/recovery-menu/](../tools/opwwe251/recovery-menu/) | Custom recovery menu source, packer, verifier, and flashing helpers              |
