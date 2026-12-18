# OnePlus Watch 3 Custom Recovery

This is the initial `sn0wbite` recovery port for `OPWWE251_11_A.165`.

The input image is `/home/zek/Pobrane/recovery.img`. Its measured AVB image
boundary is `12,083,200` bytes. The recovery has Android boot image header v4,
no kernel, a gzip ramdisk, and the stock service declaration expected by the
packer.

> [!WARNING]
> **Verify the stock image identity first.** The local EDL backup
> `recovery.img` and the service-package `recovery.img` have different SHA-256
> hashes and AVB key identifiers. Do not mix them. Record the exact source,
> SHA-256, and AVB key identifier before packing or flashing.

The port keeps the stock recovery binary and SELinux policy byte-identical. It
replaces only the recovery init service, appends the deadman service, and adds
the menu binary and an initially empty payload list.

## Hardware findings relevant to this port

- **Stock recovery menu is not usable:** `librecovery_ui_ext.so` is an empty
  stub; AOSP `RecoveryUI::CheckKey` only handles `KEY_UP` (103),
  `KEY_VOLUMEUP` (115), and `KEY_POWER` (116). The watch exposes
  `KEY_VOLUMEDOWN` (114) on crown click and `KEY_POWER` on bottom button; stock
  recovery USB does not enumerate and the screen auto-reboots after ~60 s.
- **Input mapping (live A.165):** `/dev/input/event1` (`qpnp_pon`) carries crown
  click `KEY_VOLUMEDOWN` and bottom button `KEY_POWER`; `/dev/input/event3`
  (`oplus_crown`) streams signed `int32_t EV_REL REL_WHEEL` at ~65 Hz with a
  trailing recoil event. `event0` (`gpio-keys`) was silent; `event2` (`fts_ts`)
  is the touchscreen. The current `sn0wmenu9` handles key events and does not
  yet consume `EV_REL` crown rotation; adding crown scrolling needs signed
  `int32_t` accumulation, a step threshold, and recoil/idle damping.
- **Display (live A.165):** single `466x466 @ 60.000004 Hz` mode, 320 dpi,
  round panel with corner radius `233` centered at `(233, 233)` (`FT2390`,
  `0x108004`). Keep UI content inside the inscribed circle. Recovery-mode DRM
  connector/CRTC/pixel format still need a hardware probe.
- **Unverified risks:** locked-bootloader acceptance of a modified recovery is
  unproven (a copied stock AVB footer fails digest verification against the
  modified ramdisk); recovery `adbd` authentication (`ro.adb.secure` /
  `libadbd_auth.so`) is unverified; `misc`/BCB offsets `0x8000` and `0x9000`
  are not verified for `OPWWE251` (no `*misc*` file in the local EDL backup).

See `docs/analysis/recovery/stock_recovery_ui_analysis.md`,
`docs/analysis/recovery/live_telemetry_a165.md`, and
`docs/analysis/recovery/custom_recovery_port_plan_en.md` for the analysis.

## Build and verify from `src`

```sh
clang -static -Os -Wall -D_FILE_OFFSET_BITS=64 \
  -o sn0wmenu9 sn0wmenu9.c -lm
llvm-strip -o sn0wmenu9.stripped sn0wmenu9
python3 -I pack_menu9.py /home/zek/Pobrane/recovery.img \
  sn0wmenu9.stripped sn0w-targets.conf recovery_opwwe251_a165.img
python3 -I verify_image.py /home/zek/Pobrane/recovery.img \
  recovery_opwwe251_a165.img sn0wmenu9.stripped sn0w-targets.conf
```

The host `clang` command is suitable for syntax and host-side checks only. The
hardware image must be built with the Android ARMv7 static toolchain from the
Android NDK.
