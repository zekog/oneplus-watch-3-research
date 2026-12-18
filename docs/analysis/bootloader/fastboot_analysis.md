# Fastboot Access Analysis - Bricked Unit

## Summary

Fastboot is UNREACHABLE on bricked OnePlus Watch 3.

## ABL Fastboot Menu

- Menu exists: START / Restart bootloader / Recovery / Power off / FFBM / QMMI
- Navigation: bottom button (KPDPWR) = power/pause, crown (RESIN) = navigate
- Entry needs: reboot-reason cookie (only running system or VIP-gated write can set)
- Menu display disabled: "Display menu is not enabled!"

## EDL No Help

- No "reset to fastboot" command
- Poke disabled on secure boot
- Only erase behind unsendable sign packet

## MCU No Help

- BES2800 protocol: normal boot, recovery, power only
- No fastboot command

## Button Combos

- XBL: 0 button reads at boot
- sbl1_tlmm_init: only ATH_A2S_GPIO (GPIO 16)
- Recovery: 5s long-press enters recovery, but the stock AOSP menu is physically unreachable: `librecovery_ui_ext.so` is a stub and `RecoveryUI::CheckKey` only handles `KEY_UP`/`KEY_VOLUMEUP`/`KEY_POWER`, while OPWWE251 exposes `KEY_VOLUMEDOWN`/`KEY_POWER`. USB does not enumerate; auto-reboot ~60 s. See [`stock_recovery_ui_analysis.md`](../recovery/stock_recovery_ui_analysis.md).
- Dual 12s: PMIC hardware reset only
- Hardware EDL: D+/GND cable shortcut disabled in PBL on SW5100; testpoints required. See [`edl_sw5100_constraints.md`](../edl/edl_sw5100_constraints.md).

## Verdict

FASTBOOT = UNREACHABLE ON BRICK. EDL ONLY.
