# Custom Recovery Port Plan — OnePlus Watch 3

## Goal

Port the recovery menu from the `sn0wbite` OnePlus Watch 2 project (`OPWWE231`) to the OnePlus Watch 3 (`OPWWE251`) in a reversible way that can be verified against the stock recovery image.

The starting point is `sn0wmenu9`, which replaces the stock `/system/bin/recovery` service with a custom static ARM32 program. The stock kernel, SELinux policy, and recovery binary remain in the image, and the menu can hand off control to stock recovery. See [`../../../tools/opwwe251/recovery-menu/`](../../../tools/opwwe251/recovery-menu) for the source, packer, verifier, and tests.

## What is known

| Area                | Watch 3                                                                                                                                                                                                           | Porting implication                                                                                                                                      |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Platform            | Snapdragon W5+ Gen 1 / SW5100 / `monaco`                                                                                                                                                                          | Same SoC family, but do not assume all peripherals are identical                                                                                         |
| Workspace firmware  | `OPWWE251_11_A.127`, Linux `5.15.170`                                                                                                                                                                             | Main corpus is A.127; first recovery target is A.165                                                                                                     |
| Android userspace   | 32-bit ARM, `armeabi-v7a`                                                                                                                                                                                         | The Watch 2 static ARM32 program is a suitable starting point                                                                                            |
| Slots               | Single-slot, no `_a` / `_b`                                                                                                                                                                                       | Recovery cannot depend on a second kernel or `kexec`                                                                                                     |
| `boot` image        | v4, kernel only, ramdisk size `0`                                                                                                                                                                                 | Recovery uses the kernel from `boot`                                                                                                                     |
| `init_boot`         | v4, 8 MiB                                                                                                                                                                                                         | Not the location for this recovery                                                                                                                       |
| `vendor_boot`       | v4                                                                                                                                                                                                                | Supplies the vendor ramdisk and DTB for the kernel                                                                                                       |
| ABL                 | Recognizes `boot-recovery` and `boot-fastboot` in `misc`; observed strings include `keyPressed LP 5s, entry recovery`, `boot-fastboot`, `reboot-fastboot`                                                         | Entry through `adb reboot recovery` / `fastboot reboot recovery` is available                                                                            |
| Fastboot            | No `boot:` or `fetch:`                                                                                                                                                                                            | Image testing requires flashing; there is no temporary boot                                                                                              |
| Panel (live A.165)  | Single `466x466 @ 60.000004 Hz` mode, 320 dpi, panel `FT2390` (`0x108004`), `FLAG_ROUND` radius `233`, center `(233, 233)`                                                                                        | UI must stay inside the inscribed circle. Live Android mode is known; recovery `/dev/dri` mode/CRTC/connector still need probing                         |
| Inputs (live A.165) | `event1` `qpnp_pon`: crown click = `KEY_VOLUMEDOWN` (114), bottom button = `KEY_POWER` (116); `event3` `oplus_crown`: `EV_REL REL_WHEEL` ~65 Hz; `event0` `gpio-keys` silent; `event2` `fts_ts` touch             | Menu must handle `qpnp_pon` keys; crown rotation needs signed `int32_t` accumulation + threshold + recoil damping; recovery node numbering still confirm |
| Stock recovery UI   | `librecovery_ui_ext.so` is an empty stub; AOSP `RecoveryUI::CheckKey` only handles `KEY_UP` (103), `KEY_VOLUMEUP` (115), `KEY_POWER` (116); stock "No command" is physically unreachable and auto-reboots (~60 s) | A custom menu is required rather than relying on the stock AOSP recovery menu                                                                            |
| Stock recovery USB  | `init.recovery.qcom.rc` sets `sys.usb.configfs 1`, controller, `peripheral`, `MaxPower 900`, but does not auto-start USB/ADB; stock recovery USB does not enumerate on hardware                                   | Do not assume ADB is available in stock recovery; custom recovery USB/adbd auth still needs hardware verification                                        |

### Verified against the supplied A.165 `recovery.img`

| Property                | Result                                                                             |
| ----------------------- | ---------------------------------------------------------------------------------- |
| File SHA-256            | `a0659108a5f96cb175dfac2e9287c7785015e3963f53de8523e075e7ea09ff4e`                 |
| File size               | `71,303,168` bytes                                                                 |
| Boot image              | Android header v4, `ANDROID!`                                                      |
| Boot header size        | `1,584` bytes                                                                      |
| Kernel                  | `0` bytes                                                                          |
| Ramdisk offset / format | `0x1000`, gzip                                                                     |
| Ramdisk (compressed)    | `12,077,901` bytes                                                                 |
| Ramdisk (decompressed)  | `23,258,112` bytes, CPIO `070701`                                                  |
| AVB signed image size   | `12,083,200` bytes                                                                 |
| AVB offset              | `12,083,200` bytes                                                                 |
| AVB footer              | RSA-4096, SHA-256, partition `recovery`                                            |
| Build fingerprint       | `google/monaco/monaco:14/AW2A.240903.001.A3/1:user/release-keys`                   |
| Recovery service        | `/system/bin/recovery`, SELinux `u:r:recovery:s0`                                  |
| Recovery init           | `/system/etc/init/hw/init.rc` imports `/init.recovery.${ro.hardware}.rc`           |
| Qualcomm init           | `init.recovery.qcom.rc` exists and configures backlight and USB configfs           |
| Block devices           | `boot`, `vendor_boot`, `init_boot`, `recovery`, and `misc` are in `recovery.fstab` |
| DRM                     | `ueventd.rc` creates `/dev/dri` and assigns `/dev/dri/*` to group `graphics`       |
| Input                   | `ueventd.rc` creates `/dev/input` and assigns `/dev/input/*` to group `input`      |
| Target identity         | `OPWWE251`, project `24965`, hardware `XK929`, OnePlus Watch 3                     |

> [!WARNING]
> **Do not mix recovery dumps.** The local EDL backup `recovery.img` and the
> service-package `recovery.img` have different SHA-256 hashes and AVB key
> identifiers. Choose one verified stock image, record its exact source + SHA-256
>
> - AVB key ID, and use only that image as the packing/restore baseline.

## What can be inherited from Watch 2

- Menu program structure, watchdog, and simulation tests.
- Legacy DRM, two dumb buffers, and page flipping.
- Key handling through `/dev/input/event*`; for Watch 3, add crown `EV_REL REL_WHEEL` handling with signed `int32_t` delta accumulation, a step threshold, and recoil/idle damping.
- Clearing BCB before entering the menu and before every exit.
- Handoff to stock recovery, fastboot, and normal Wear OS through `sys.powerctl`.
- Flight recorder in an unused `misc` area, after confirming the partition map (OPW2 offsets `0x8000` / `0x9000` are not verified for OPWWE251).
- The v4 image packer and verifier, after removing Watch 2-specific constants.
- Round-panel safe-area layout: keep content inside the `radius=233` circle centered at `(233, 233)`.

## What must be measured before copying

- Confirm the chosen stock dump's identity and preserve the `12,083,200`-byte recovery image limit and 64 KiB margin.
- Ramdisk paths and filenames (checked once against the selected dump; keep the verifier enforcing byte identity).
- Exact recovery service entries in init files.
- Which ramdisk files can be removed.
- Recovery-mode DRM device path, connector number, CRTC number, pixel format, and `SETCRTC` behavior while the splash screen is active (live Android telemetry gave the display mode, but `/dev/dri` was blocked without root).
- Confirm input node numbering in recovery and test button/crown timing. Live Android telemetry confirmed `qpnp_pon` and `oplus_crown` mapping, but recovery-mode device enumeration still needs a hardware probe.
- `misc`, battery sysfs, and block-device paths; live block reads require root.
- Unused offsets `0x8000` and `0x9000` in `misc` (not verified on OPWWE251; no `*misc*` file was found in `/home/zek/opw3_edl_backup` at `-maxdepth 2`).
- Recovery SELinux domain permissions for DRM, input, `misc`, sysfs, and `sys.powerctl`.
- `install-recovery.sh` behavior, which may replace a modified recovery after returning to Android.
- Recovery USB/ADB bringup and `adbd` authentication (`ro.adb.secure` / `libadbd_auth.so`) when booting a modified recovery.
- Locked-bootloader acceptance: currently **unproven**; a modified recovery carrying the copied stock AVB footer fails digest verification against the modified ramdisk.

## Missing input material

The A.165 input image is available outside the workspace at `/home/zek/Pobrane/recovery.img` and has been unpacked for analysis. Remember the dump discrepancy above: confirm whether that file is the EDL backup or the service-package recovery before using it. There is not yet an A.127 recovery dump, but it is not needed for the first A.165 port. A separate image will be needed for version comparisons and later A.127 support.

Minimal acquisition from an unlocked and rooted watch:

```sh
adb shell su -c 'readlink -f /dev/block/by-name/recovery'
adb shell su -c 'blockdev --getsize64 /dev/block/by-name/recovery'
adb shell su -c 'dd if=/dev/block/by-name/recovery of=/sdcard/opw3-recovery-a127.img bs=4096'
adb pull /sdcard/opw3-recovery-a127.img .
sha256sum opw3-recovery-a127.img
```

Before flashing, preserve a separate read of the stock image and its SHA-256. This device has no `fastboot boot`, so the first image test will require flashing.

## Work sequence

1. Acquire and archive the stock `recovery.img` and partition size; record SHA-256 and AVB key identifier and verify which dump it came from.
2. Unpack the boot image header, CPIO ramdisk, and AVB footer.
3. Compare the Watch 3 recovery structure with the `sn0wmenu9` packer assumptions.
4. Identify init rc files, the recovery service, SELinux domain, and available device nodes.
5. Build a host probe for DRM and input that writes observations to a flight log or uses a controlled diagnostic binary.
6. Replace Watch 2 constants with a Watch 3 profile (round safe area, input nodes, crown handling) and add image validation.
7. Run host-side renderer tests and the menu simulator.
8. Generate an image without flashing; check size, alignment, unchanged stock files, and AVB tail.
9. Run the first test on a watch with a working stock-recovery restoration path.
10. Add the payload runner and flight recorder only after the menu is confirmed.

## First-success criteria

- ABL accepts the image and starts the recovery ramdisk.
- The menu draws without hanging on the boot splash and stays inside the round safe area.
- Both physical buttons and crown rotation trigger the expected actions without overshoot from crown recoil events.
- `WEAR OS`, `FASTBOOT`, and stock recovery return to the correct modes.
- A menu crash or timeout clears BCB and does not create a recovery loop.
- Stock recovery and SELinux policy are byte-identical to the input dump.
- The modified image is not automatically replaced with stock recovery after Android boots.

## Status and risks

Porting recovery appears technically feasible because the supplied A.165 image confirms a compatible header, empty kernel, gzip ramdisk, AVB boundary, and init structure expected by the `sn0wbite` packer. The stock "No command" menu is not usable on this hardware: `librecovery_ui_ext.so` is an empty stub, AOSP `RecoveryUI::CheckKey` only handles `KEY_UP`/`KEY_VOLUMEUP`/`KEY_POWER`, and the watch exposes `KEY_VOLUMEDOWN`/`KEY_POWER`. Stock recovery USB also does not enumerate.

The menu has not yet been shown working on physical Watch 3 hardware. Display mode/DPI/safe area and input mapping are now known from live A.165 telemetry, but the largest remaining unknowns are recovery-mode DRM/CRTC behavior, recovery-domain SELinux permissions, `misc` offsets, recovery `adbd` auth/USB bringup, and locked-bootloader acceptance of a modified recovery image.
