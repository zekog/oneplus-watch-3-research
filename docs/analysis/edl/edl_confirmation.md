# EDL Access Confirmation - OnePlus Watch 3 (OPWWE251)

## Summary

Empirical confirmation that OnePlus Watch 3 can enter Qualcomm EDL mode
via software-only method (no case opening, no test points required).

## Test Environment

- Date: 2026-10-09
- Device: OnePlus Watch 3 (OPWWE251), working unit
- Host: Linux, USB 3.0
- Tools: adb, fastboot, lsusb

## Test Results

### Test 1: Fastboot Mode

Command: `adb reboot bootloader`
Result:

```text
Bus 003 Device 060: ID 22d9:2024 OPPO Electronics Corp. Android
```

- VID:PID = 22d9:2024 (OPPO/OnePlus fastboot)
- Fastboot commands work
- Auto-timeout: device returns to system after inactivity

### Test 2: EDL Mode

Command: `fastboot oem edl` (from fastboot mode)
Result:

```text
Bus 003 Device 064: ID 05c6:9008 Qualcomm, Inc. Gobi Wireless Modem (QDL mode)
```

- VID:PID = 05c6:9008 (Qualcomm EDL / Sahara mode)
- Device enumerates as Qualcomm Gobi QDL
- Auto-timeout: ~10 seconds, then auto-reboot to system
- No user intervention required

### Test 3: Recovery Mode

Command: `adb reboot recovery`
Result:

- Displays static Android "No command" screen
- Designed strictly for automated OTA update scripts
- No hardware button combination (crown + side button) brings up the interactive recovery menu
- Watchdog auto-timeout: device automatically reboots back to the standard OS after ~60 seconds (1 minute) of inactivity

## XBL Analysis (static)

Confirmed strings in `xbl.elf`:

- `Sahara: Hello pkt sent` (offset 0x002cd590)
- `Sahara: Hello Response Received`
- `Sahara: Reset request received`
- `sbl1_sahara.c` (source file reference)
- `Entering DeviceProg lite` (offset 0x0003e510)
- `pmic DevPrg init`
- `QUSB_BULK`, `QUSB_PORT_PRIM`
- `qusb_ldr_utils_enable_eud_dep_qb`

Extracted candidate: `firehose_search/xbl_melf_candidate.bin` (376 832 B)

- Format: ELF64 AArch64
- Type: XBLRamDump (Sahara protocol implementation + memory dump)
- NOT a Firehose loader

## Implications

### What works

- Software-only EDL entry: YES
- Auto-exit via timeout: YES (~10 s)
- No brick risk from entering EDL: CONFIRMED

### What does NOT work (yet)

- Flashing via EDL: NO (requires signed Firehose loader)
- Reading partitions via EDL: UNKNOWN (needs testing with proper loader)

### Safety notes

- Entering EDL does not modify any partitions
- Timeout guarantees return to system
- Manual exit: hold both buttons ~12 s
- Last resort: drain battery to 0

## Next Steps

- [ ] Acquire signed Firehose loader for Snapdragon W5 (SW5100)
- [ ] Test Sahara handshake with proper loader (on sacrificial unit)
- [ ] Analyze XBL in Ghidra for exact EDL trigger conditions
- [ ] Test vbus_low forced EDL method

## Warning

Do NOT attempt to flash anything via EDL without a signed Firehose loader.
Do NOT test on a daily-driver device. Use a sacrificial unit.

---

## Update (2026-12-18)

Later findings refine several points in this historical test record:

- **D+/GND EDL cable is NOT usable on SW5100:** the deep-flash USB D+/GND shortcut is disabled in PBL. Hardware entry to `05c6:9008` without working adb/fastboot requires opening the watch and shorting motherboard testpoints (confirmed empirically). See [`edl_sw5100_constraints.md`](edl_sw5100_constraints.md).
- **Fastboot OEM route is not reliable:** `fastboot oem edl` worked in the 2026-10-09 session, but failed as `unknown command` in the 2026-12-09 A.165 probe; `adb reboot edl` worked from the running OS. See [`edl_readonly_session_2026-12-09.md`](edl_readonly_session_2026-12-09.md).
- **Stock recovery "No command" is explained:** `librecovery_ui_ext.so` is an empty stub and AOSP `RecoveryUI::CheckKey` only handles `KEY_UP`, `KEY_VOLUMEUP`, and `KEY_POWER`, while the hardware exposes `KEY_VOLUMEDOWN` (crown click) and `KEY_POWER` (bottom button). Stock recovery USB does not enumerate. See [`stock_recovery_ui_analysis.md`](../recovery/stock_recovery_ui_analysis.md).
- **VIP detail:** `fh_mcu.elf` is usable without VIP auth but hardcoded to `oplusreserve1`; full EDL flashing/commands require OEM-signed VIP packets (`DigestsToSign_24965`), not publicly available.
