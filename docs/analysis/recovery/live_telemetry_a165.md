# Live Read-Only Telemetry — A.165 (Unrooted)

**Date:** 2026-12-18  
**Device:** OnePlus Watch 3 (`OPWWE251`)  
**Mode:** Read-only telemetry on a locked, unrooted device running `OPWWE251_11_A.165`

---

## 1. Build, lock state & firmware mismatch

| Property                          | Observed value                                                                                  |
| --------------------------------- | ----------------------------------------------------------------------------------------------- |
| `ro.build.fingerprint`            | `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.165.260910/01:user/release-keys` |
| `ro.build.version.security_patch` | `2026-08-01`                                                                                    |
| Live kernel version               | `5.15.185`                                                                                      |
| Repository main firmware corpus   | **A.127**, Linux `5.15.170`                                                                     |
| `ro.boot.flash.locked`            | `1`                                                                                             |
| `ro.boot.verifiedbootstate`       | `green`                                                                                         |
| `ro.oem_unlock_supported`         | _(empty)_                                                                                       |
| `sys.oem_unlock_allowed`          | `0`                                                                                             |
| `su`                              | inaccessible / not found                                                                        |

> [!IMPORTANT]
> The live device is **A.165 / Linux 5.15.185**. Local extracted full firmware,
> kernel symbols, and the main A.127 analysis corpus are **A.127 / Linux
> 5.15.170**. Do not apply A.127 kernel-version-specific claims to this live
> A.165 unit without re-verification.
>
> The live locked unit reports `ro.oem_unlock_supported` as empty and
> `sys.oem_unlock_allowed=0`, while the A.127 build property analysis found
> `ro.oem_unlock_supported=1`. Verify unlock capability per build and per
> device state rather than assuming the A.127 value carries over.

`su` is unavailable, which blocks live reads of `/proc/cmdline`, `/dev/dri`,
and the `misc` block device on this unrooted unit.

---

## 2. Input devices (`getevent -lp`)

| Node                | Name          | Capabilities                                                                                                                                                                                                         |
| ------------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/dev/input/event3` | `oplus_crown` | `EV_REL` (`0002`): `REL_WHEEL` (code `8`)                                                                                                                                                                            |
| `/dev/input/event2` | `fts_ts`      | `EV_KEY`: `KEY_F12`, `KEY_SLEEP`, `BTN_TOUCH`; `ABS_MT_SLOT` `0..9`, `ABS_MT_TOUCH_MAJOR` `0..255`, `ABS_MT_POSITION_X/Y` `0..466`, `ABS_MT_TRACKING_ID` `0..65535`, `ABS_MT_PRESSURE` `0..255`; `INPUT_PROP_DIRECT` |
| `/dev/input/event1` | `qpnp_pon`    | `EV_KEY`: `KEY_VOLUMEDOWN` (`114`), `KEY_POWER` (`116`)                                                                                                                                                              |
| `/dev/input/event0` | `gpio-keys`   | `EV_KEY`: `KEY_F5`, `KEY_WAKEUP`                                                                                                                                                                                     |

Note that no input device exposes `KEY_VOLUMEUP` (`115`) or `KEY_UP` (`103`).
That is the hardware-side reason the stock AOSP recovery menu cannot be
navigated; see [`stock_recovery_ui_analysis.md`](stock_recovery_ui_analysis.md).

---

## 3. Verified physical button & crown mapping (`getevent -lt`)

Verified by a controlled test consisting of 1x crown click, 2x bottom button
click, then crown rotation in both directions.

| Physical control         | Device                              | Event                                                                                     |
| ------------------------ | ----------------------------------- | ----------------------------------------------------------------------------------------- |
| Crown click (top button) | `/dev/input/event1` (`qpnp_pon`)    | `EV_KEY KEY_VOLUMEDOWN` (`114`), press `DOWN`/`UP`, ~126 ms                               |
| Bottom button            | `/dev/input/event1` (`qpnp_pon`)    | `EV_KEY KEY_POWER` (`116`), press `DOWN`/`UP`, ~101–102 ms                                |
| `gpio-keys`              | `/dev/input/event0`                 | Silent during both physical button presses                                                |
| Crown rotation           | `/dev/input/event3` (`oplus_crown`) | Continuous signed `int32_t` `EV_REL REL_WHEEL` (`8`) stream at ~65 Hz (~15.4 ms interval) |

An earlier unscripted capture measured a crown-click press at ~150 ms, slightly
longer than the ~126 ms controlled run.

### Crown rotation details

- **Positive burst:** 35 events over ~0.61 s, values `+1`..`+11`
  (`0x00000001`..`0x0000000b`), cumulative delta **`+103`**, followed ~174 ms
  later by a single trailing **`-1`** (`0xffffffff`) recoil event.
- **Negative burst:** 41 events over ~0.69 s, values `-12`..`-1`
  (`0xfffffff4`..`0xffffffff`), cumulative delta **`-107`**.
- Earlier unscripted captures showed 52 events `-13`..`-1` over ~0.78 s and 62
  events `+1`..`+7` over ~0.95 s.
- **Direction caveat:** physical CW/CCW versus `+`/`-` sign mapping should still
  be double-checked before hardcoding scroll direction.

**UI implication:** Treating each `REL_WHEEL` event as one step causes massive
overshoot. Drivers and menus need signed `int32_t` delta accumulation with a
step threshold plus recoil/idle damping. The current `sn0wmenu9` source handles
key devices and does not yet consume `EV_REL` crown events; see
[`custom_recovery_port_plan_en.md`](custom_recovery_port_plan_en.md) and
[`../../../tools/opwwe251/recovery-menu/`](../../../tools/opwwe251/recovery-menu).

---

## 4. Display (`dumpsys display` + A.165 bugreport)

| Property              | Observed value                                                                                                   |
| --------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Active/supported mode | Single mode `466x466 @ 60.000004 Hz` (`modeId=1`, SurfaceFlinger `DisplayMode id=0`, no alternate refresh rates) |
| Color mode            | `colorMode=0` (only supported)                                                                                   |
| Orientation           | `orientation=0`, `installOrientation=0`, `rotation=0`                                                            |
| Physical port         | `physicalPort=129`                                                                                               |
| Density / DPI         | `density=320` (`319.902 x 319.902` dpi)                                                                          |
| Product info          | `uniqueId="local:4630946184284775553"`, `manufacturerPnpId=QCM`, `productId=1`                                   |
| Panel ID              | `FT2390` (`0x108004` from A.165 bugreport; panel name is not exposed in `dumpsys display`)                       |
| Shape / safe area     | `FLAG_ROUND`; all four `RoundedCorners` have `radius=233`, `center=Point(233, 233)`                              |
| Brightness            | `min=0.0`, `max=1.0`, `default=0.35826772`                                                                       |
| HDR luminance         | max/average `500.0`, min `0.0`                                                                                   |

A `466x466` display with corner radius `233` means the usable UI region is the
inscribed circle centered at `(233, 233)`. Content intended to remain readable
on hardware must stay inside that circle.

The live display telemetry is from the running Android system (`dumpsys
display` + bugreport), not from a recovery-mode `/dev/dri` probe. The recovery
DRM mode/connector/CRTC behavior is still unconfirmed because `/dev/dri` was
unreadable without root.

---

## 5. Open unknowns / unverified

- Live `/proc/cmdline` and `/dev/dri` modes: blocked on unrooted A.165.
- `misc` / BCB layout: no `*misc*` file found in `/home/zek/opw3_edl_backup`
  at `-maxdepth 2`, and live block reads require root. OPW2 scratch offsets in
  `misc` (for example `0x8000` and `0x9000`) are **not** verified for
  `OPWWE251`.
- Locked-bootloader acceptance of modified recovery: **unproven**. A modified
  recovery image carrying a copied stock AVB footer fails digest verification
  against the modified ramdisk.
- Recovery `adbd` authentication: unverified on real hardware (`ro.adb.secure`
  / `libadbd_auth.so` behavior when booting modified recovery).
- Recovery USB enumeration: observed **not enumerating** in stock recovery on
  real hardware, despite `init.recovery.qcom.rc` configuring configfs.
- Crown physical CW/CCW sign mapping: still needs a final directional check.

### Related documents

- [`stock_recovery_ui_analysis.md`](stock_recovery_ui_analysis.md) — recovery
  image structure, USB bringup, and `RecoveryUI::CheckKey` disassembly.
- [`edl_sw5100_constraints.md`](../edl/edl_sw5100_constraints.md) — EDL, PBL, VIP,
  and unbrick constraints.
- [`community_findings_nov2026.md`](../reference/community_findings_nov2026.md) — earlier
  unlocked A.165 field notes.
- [`firmware_versions.md`](../reference/firmware_versions.md) — A.127 vs A.165 coverage.
