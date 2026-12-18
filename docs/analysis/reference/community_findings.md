# Community Findings — OnePlus Watch 3 (OPWWE251)

**Sources**

- **November 2026 field notes** from "Boyan" (owner of an unlocked OPWWE251 running
  `OPWWE251_11_A.165`, kernel `5.15.185-android14-11`), plus a follow-up from Zek.
- **Additional community report** from `anto426` (low-battery fallback while Android hangs).

**Purpose:** keep practical, first-hand community facts in one place and separate
what this repository could verify locally from what is only community-reported.

**Status legend**

- **[VERIFIED]** — re-checked against the artifacts in this repository (A.127 dump).
- **[REPORTED]** — community-reported; not reproducible locally.
- **[INFERRED]** — strong inference from verified facts, not directly tested on hardware.

> **Related local research (not community-reported):** locked/unrooted A.165 live
> telemetry and stock recovery/UI analysis are in
> [`../recovery/live_telemetry_a165.md`](../recovery/live_telemetry_a165.md) and
> [`../recovery/stock_recovery_ui_analysis.md`](../recovery/stock_recovery_ui_analysis.md).
> EDL and SW5100 constraints are summarized in
> [`../edl/edl_sw5100_constraints.md`](../edl/edl_sw5100_constraints.md).

---

## 1. Verification summary

| Claim                                                                                        | Status         | Local evidence / note                                                                                                           |
| -------------------------------------------------------------------------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Unlock is standard `fastboot flashing unlock`, wipes data                                    | **[REPORTED]** | A.127 has `ro.oem_unlock_supported=1`; live locked A.165 telemetry returned the property empty, so verify per build/unit        |
| "Can't load Android system" → one factory data reset expected                                | **[REPORTED]** | Behavioral, device-specific                                                                                                     |
| ABL has **no** `boot:` and **no** `fetch:` command                                           | **[VERIFIED]** | ABL fastboot table, 22 entries (see [`../bootloader/abl_analysis/abl_findings.md`](../bootloader/abl_analysis/abl_findings.md)) |
| `fastboot boot x.img` → `FAILED (remote: 'unknown command')`                                 | **[REPORTED]** | Consistent with the ABL table above                                                                                             |
| `fastbootd` has no `max-fetch-size`                                                          | **[REPORTED]** | Userspace fastbootd, not in ABL table                                                                                           |
| `init_boot` exists, 8 MB, single slot, header v4                                             | **[VERIFIED]** | `init_boot.img` = 8,388,608 B, header v4                                                                                        |
| `boot` = raw kernel only (`kernel_size>0`, `ramdisk_size=0`)                                 | **[VERIFIED]** | `boot.img` kernel 43,493,888 B, ramdisk 0                                                                                       |
| Userspace is 32-bit only (`abilist64` empty)                                                 | **[VERIFIED]** | `ro.system.product.cpu.abilist64=` (empty)                                                                                      |
| KernelSU unusable (its `ksud` is 64-bit)                                                     | **[INFERRED]** | 32-bit userspace + 64-bit kernel; strong inference                                                                              |
| Magisk `armeabi-v7a` binaries should work                                                    | **[REPORTED]** | Not tested locally                                                                                                              |
| Circulated `init_boot.img` is the **Watch 2** image                                          | **[VERIFIED]** | Footer `google/monaco/monaco:13/TWR7.231113.001`, patch 2025-05                                                                 |
| Dump kernel is 5.15.170, older than A.165 (5.15.185)                                         | **[VERIFIED]** | Local kernel `5.15.170-android14-11-maybe-dirty`                                                                                |
| Wear data-layer RFCOMM UUID `5e8945b0-…`                                                     | **[VERIFIED]** | `ro.cw.bt.proxy_service` in `build.prop`                                                                                        |
| `secure_frp_mode` global setting exists                                                      | **[VERIFIED]** | Present in `ClockworkSettings.apk`, `services.jar`                                                                              |
| `GetAccounts`/`RemoveAccounts`/`onMigrationSucceeded` in watch GMS                           | **[VERIFIED]** | Present in `PrebuiltGmsCoreForClockworkWearable.apk`                                                                            |
| Stock kernel exports **6,746** symbols                                                       | **[VERIFIED]** | 6,746 `__ksymtab_` entries in A.127 kernel                                                                                      |
| Custom 5.15.185 build: 7,609/7,609 module checksums, not booted                              | **[REPORTED]** | Boyan's own build; needs a spare watch                                                                                          |
| Low battery can enter coprocessor MCU low-power mode while Android hangs on the OnePlus logo | **[REPORTED]** | Observed by `anto426`; not an EDL/unlock path                                                                                   |

---

## 2. Bootloader unlock & first boot

Standard, official unlock path:

```bash
fastboot flashing unlock
```

- Data is wiped by the unlock (cryptographic factory reset of `/data`).
- On the first boot after unlock the device may show **"Can't load Android system"**;
  a single **Factory data reset** from recovery is expected and resolves it.
- This matches the repository's finding that ABL prints
  `Device is unlocked, Skipping boot verification` and therefore accepts modified
  `init_boot` / custom GKI kernels.

---

## 3. Fastboot command surface: no `boot`, no `fetch`

The ABL fastboot command table (22 registered commands) contains:

```text
flash:  erase:  set_active  flashing get_unlock_ability  flashing unlock
flashing lock  oem enable-charger-screen  oem disable-charger-screen
oem off-mode-charge  oem select-display-panel  oem set-hw-fence-value
oem set-gpu-preemption  oem device-info  continue  reboot  reboot-bootloader
getvar:  download:  oem audio-framework  reboot-recovery  reboot-fastboot
snapshot-update
```

There is **no `boot:`** and **no `fetch:`**. Consequences, confirmed by the reporter:

- `fastboot boot x.img` → `FAILED (remote: 'unknown command')` — **no temporary boot**.
- **No** way to read images back over fastboot (`fetch` absent).
- `fastbootd` (userspace fastboot) exposes **no `max-fetch-size`**.

So a custom kernel or `init_boot` **must be flashed** to the `init_boot` partition;
it cannot be test-booted without committing.

---

## 4. Partition layout

| Image             |          Size | Header        | Layout                                               |
| ----------------- | ------------: | ------------- | ---------------------------------------------------- |
| `boot.img`        | 100,663,296 B | v4            | kernel 43,493,888 B, **ramdisk 0** → raw kernel only |
| `init_boot.img`   |   8,388,608 B | v4            | kernel 0, ramdisk ≈ 1.45 MB                          |
| `vendor_boot.img` | 100,663,296 B | `VNDRBOOT` v4 | vendor ramdisk + DTB                                 |

- **Single slot.** The fstab has no `slotselect` and no `_a`/`_b` suffixes; partitions
  are plain `by-name/init_boot`, `by-name/boot`, `by-name/vendor_boot`, …
- `init_boot` **does exist** on the Watch 3 (8 MB), contrary to some FAQ claims that
  likely originate from the **Watch 2**.
- The Android boot flow is: `boot` = raw kernel, `init_boot` = generic ramdisk,
  `vendor_boot` = vendor ramdisk. Magisk patches `init_boot`.

---

## 5. 32-bit userspace — KernelSU vs Magisk

The A.127 properties are explicit:

```properties
ro.system.product.cpu.abilist=armeabi-v7a,armeabi
ro.system.product.cpu.abilist32=armeabi-v7a,armeabi
ro.system.product.cpu.abilist64=
ro.product.cpu.abi=armeabi-v7a
ro.product.cpu.abi2=armeabi
```

- **Userspace is 32-bit only** (`abilist64` empty), even though the **kernel is 64-bit**
  (`vermagic … aarch64`, 137 `vendor_dlkm` modules, 6,746 exported symbols).
- **KernelSU will not work:** its userspace daemon `ksud` is a 64-bit binary and there
  is no 32-bit userspace ABI to run it.
- **Magisk should work:** its `armeabi-v7a` binaries match the 32-bit userspace.
  (Reported as expected; not yet verified on hardware here.)

---

## 6. ⚠️ The circulated `init_boot.img` is the Watch 2 image

A widely shared `init_boot.img` (from a root/Magisk channel) is **not** a Watch 3 image.
Its footer reads:

```text
google/monaco/monaco:13/TWR7.231113.001/34:user/release-keys
```

with security patch **2025-05**. That is a **Watch 2 / `monaco` Android 13** build.
A Watch 2 `init_boot.img` (8,388,608 B) is present locally at
`/home/zek/Pobrane/opw2_extracted/690ef27e9b28ab76add006e2c35b9fed045fa6da/init_boot.img`.

> **Do not flash it on a Watch 3.** Flashing the wrong `init_boot` on a single-slot,
> no-`fastboot boot` device means a recovery that only EDL can fix — and EDL is the
> very path this repository is still researching.

---

## 7. Kernel version: A.127 5.15.170 vs A.165 5.15.185

- The main repository corpus is **A.127 / Linux 5.15.170**
  (`vermagic 5.15.170-android14-11-maybe-dirty`, `aarch64`, `modversions`).
- A.165 runs **5.15.185** and is incremental-only, so it cannot be dumped from the OTA
  (see [`firmware_versions.md`](firmware_versions.md)). A partial device-side dataset
  and live telemetry are documented separately.
- The 6,746 exported-symbol count reported for the stock A.165 kernel matches the
  **6,746 `__ksymtab_` entries** measured in the A.127 kernel here — the export set is
  apparently unchanged between the two builds.

---

## 8. Using the watch without OHealth or Google Play (microG / /e/OS)

Reported working setup: a phone with **microG, no Play services**, and a small custom
app instead of OHealth.

- The watch's Wear **data layer** runs over **Bluetooth RFCOMM** with UUID
  **`5e8945b0-9525-11e3-a5e2-0800200c9a66`**. In the firmware this is the property:

  ```properties
  ro.cw.bt.proxy_service=5e8945b0-9525-11e3-a5e2-0800200c9a66
  ```

  (Clockwork = Wear OS; `cw` = Clockwork.)

- The custom app answers the watch's **Connect** as the _old_ phone would, then performs
  the account match: **`GetAccounts` → `RemoveAccounts` with an empty list** (i.e. keep
  all accounts). The watch then reports **`onMigrationSucceeded`**.
  All three identifiers are present in the watch's
  `PrebuiltGmsCoreForClockworkWearable.apk`.
- Worked twice for the reporter.

### Settings → "Transfer watch" closes immediately

Fix (setting exists in `ClockworkSettings.apk` / `services.jar`):

```bash
adb shell settings put global secure_frp_mode 0
```

The value was stuck at `1`.

### One-time Play-services requirement

A **fresh** setup still needs a phone **with Play services once**: the Google-account
handover is not plain data-layer messaging. After that, the microG phone can take over.
The reporter has a full Bluetooth HCI capture of a setup session.

### Bugreport tip

OHealth's **"generate report"** saves a full Android **bugreport** of the watch to the
phone (`Download/bugreports`) — useful to grab diagnostics **before** ADB is enabled.

---

## 9. Custom 5.15.185 kernel — build status

Reported build: Google **`android14-5.15-2025-07_r2` (5.15.185)** compiled with the
watch's own `/proc/config.gz` and the same release string.

- All **6,746** symbols exported by the stock kernel are present.
- **7,609 / 7,609** vendor-module symbol checksums match, including `module_layout`.
- **Not booted yet** — with no `fastboot boot`, testing requires flashing, so it waits
  for a spare watch.

The 6,746-symbol figure is corroborated by this repository (§7).

---

## 10. Open question: can EDL **read** work with VIP on recent firmware?

Boyan's question: has anyone actually **read** partitions over EDL from a Watch 3 with
VIP enabled on recent firmware? From the royka write-up the signed table appears to
cover only the stock flash sequence, which would block reads too.

Current answer:

- **In principle, yes.** EDL `read`/`printgpt` use the same Firehose session as writes;
  there is no separate cryptographic gate for reads beyond the VIP session handshake.
- **In practice, unconfirmed on recent firmware.** A full VIP session needs the signed
  digest table **and** the per-(chip, loader) sign blob. Whether the programmer also
  authorizes `read` commands after `<verify>` has not been demonstrated on SW5100.
- **Important distinction:** the missing blobs block **writes** (and, if reads are gated
  too, reads). For a bricked watch the write path is what matters; for a working watch,
  a plain EDL read is the low-risk way to find out whether reads are gated.
- See [`../edl/edl_readonly_session_2026-12-09.md`](../edl/edl_readonly_session_2026-12-09.md)
  and [`../edl/edl_sw5100_constraints.md`](../edl/edl_sw5100_constraints.md) for the
  latest local EDL observations (D+/GND cable disabled in PBL, `fh_mcu.elf` limits,
  VIP packet requirements).

> Bottom line: EDL read **should** be possible, but it is gated by the same VIP session
> as writes. No confirmed successful read on recent (A.1xx) firmware has been reported.

---

## 11. Additional community reports

- **Low-battery MCU low-power fallback (`anto426`):** even when Android hangs on the
  OnePlus logo, a low battery can still trigger entry into the coprocessor MCU
  low-power mode. **[REPORTED]** This is a power-state fallback, not a USB/EDL entry
  or unlock mechanism; see [`../edl/edl_sw5100_constraints.md`](../edl/edl_sw5100_constraints.md).

_No other community reports are currently recorded in this repository. When adding a
new entry, include the source/date, the exact build and kernel, the observed result,
and whether it was verified locally._
