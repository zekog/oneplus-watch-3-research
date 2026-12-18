# EDL, Bootloader & Unbrick Constraints (SW5100)

**Date:** 2026-12-18  
**Device:** OnePlus Watch 3 (`OPWWE251`), SoC `SW5100`  
**Scope:** Empirical and static constraints affecting EDL entry, Firehose/VIP authentication, and unbricking.

---

## 1. No D+/GND EDL cable on SW5100

The conventional Qualcomm "deep flash" / EDL cable trick (shorting USB `D+` to
`GND` at boot) does **not** work on `SW5100`:

- The deep-flash USB `D+`/`GND` shortcut is **disabled in PBL** on `SW5100`.
- Entering `05c6:9008` without working `adb`/`fastboot` requires **opening the
  watch and shorting motherboard testpoints**. This has been confirmed
  empirically on real hardware.
- EDL is hardcoded in the SoC bootROM (**PBL**), not stored in a partition.
  It cannot be patched or replaced by flashing a partition image.
- Existing static XBL analysis of FEDL/D+ detection describes code present in
  XBL, but does not override the PBL behavior observed on hardware. Do not rely
  on a D+/GND cable for unbricking.

> [!WARNING]
> Opening the watch to reach testpoints destroys the factory seal and 5ATM
> water resistance. There is no official consumer method to restore it.

---

## 2. Firehose and VIP authentication

| Item                                                      | Status                                                                               |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `fh_mcu.elf`                                              | Usable **without** VIP authentication, but hardcoded to `oplusreserve1`              |
| Full EDL flashing and commands beyond MCU/reboot/recovery | Require OEM-signed VIP packets (`DigestsToSign_24965`), not publicly available       |
| General Firehose commands beyond MCU/reboot/recovery      | Blocked without valid VIP authorization                                              |
| Supplied `elf1_xbl_15phdr.elf`                            | Starts Firehose, but digest-only VIP/configure sequence was rejected before GPT/read |

The practical consequence is that `fh_mcu.elf` is not a full replacement
programmer: it is restricted to `oplusreserve1` and does not unlock general
partition read/write access. The VIP authorization material required for
broader commands remains unavailable publicly.

> See [`edl_recovery_feasibility_en.md`](edl_recovery_feasibility_en.md),
> [`edl_readonly_session_2026-12-09.md`](edl_readonly_session_2026-12-09.md),
> and [`EDL_VIP_ANALYSIS_2026-12-14.md`](EDL_VIP_ANALYSIS_2026-12-14.md) for
> the detailed EDL/VIP investigation history and corrections.

---

## 3. ABL strings and button/recovery triggers

The following strings were observed in `abl.elf`:

- `keyPressed LP 5s, entry recovery`
- `boot-fastboot`
- `reboot-fastboot`

These strings align with the long-press recovery entry and BCB
`boot-recovery` / `boot-fastboot` path. They do **not** provide a general
hardware fastboot menu on a bricked device, and they do not make the stock
recovery UI menu reachable with the physical buttons (see
[`stock_recovery_ui_analysis.md`](../recovery/stock_recovery_ui_analysis.md)).

---

## 4. Low-power fallback

Even when Android hangs on the OnePlus logo, a low battery can still trigger
entry into the coprocessor MCU low-power mode (observed by `anto426`). This is
a power-state fallback, not a guarantee of USB/EDL access.

---

## 5. Practical unbrick summary

| Path                                                 | Availability                                                                            |
| ---------------------------------------------------- | --------------------------------------------------------------------------------------- |
| Software EDL from working Android (`adb reboot edl`) | Works while Android/ADB is functional                                                   |
| Fastboot `oem edl`                                   | Not reliable across builds; failed as `unknown command` in the 2026-12-09 A.165 session |
| D+/GND USB EDL cable                                 | **Disabled in PBL on SW5100**                                                           |
| Motherboard testpoint short                          | Hardware entry possible, requires opening watch and destroying water resistance         |
| Full EDL flash                                       | Blocked by OEM-signed VIP packet requirement; public material not available             |
| `fh_mcu.elf` limited path                            | Usable without VIP but hardcoded to `oplusreserve1`                                     |
| Low-battery fallback                                 | Can enter MCU low-power mode while Android hangs; not an EDL unlock                     |

---

## 6. Related documents

- [`edl_confirmation.md`](edl_confirmation.md) — early empirical software EDL entry notes.
- [`edl_readonly_session_2026-12-09.md`](edl_readonly_session_2026-12-09.md) — live read-only EDL probe and stop conditions.
- [`opwwe251_service_zip_vip_analysis.md`](opwwe251_service_zip_vip_analysis.md) — service ZIP inventory.
- [`elf1_xbl_15phdr_analysis.md`](elf1_xbl_15phdr_analysis.md) — static analysis of the supplied Firehose ELF.
- [`live_telemetry_a165.md`](../recovery/live_telemetry_a165.md) — live lock state and open unknowns on A.165.
