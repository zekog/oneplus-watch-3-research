# CVE-2026-25302 — OnePlus Watch 3 (OPWWE251) Vulnerability Analysis

**Analysis date:** 2026-11-08  
**Analyzed build:** `OPWWE251_11_A.127` (SPL `2025-05-01`, build date 2025-05-20)  
**SoC:** Snapdragon W5+ Gen 1 (`SW5100` / `monaco`), project code 24965  
**CVE source:** Qualcomm Security Bulletin, October 2026

---

## 1. What the CVE says

| Field          | Value                                                                                                                                                                        |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| ID             | CVE-2026-25302                                                                                                                                                               |
| Title          | Improper Verification of Cryptographic Signature in Boot                                                                                                                     |
| Description    | Cryptographic issue when processing non-ELF partitions: authentication and signature checks are bypassed, allowing unsigned or corrupted images to be mounted and processed. |
| CWE            | CWE-347 — Improper Verification of Cryptographic Signature                                                                                                                   |
| CVSS 3.1       | **7.1 HIGH** — `AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:H`                                                                                                                         |
| Area           | **Boot**                                                                                                                                                                     |
| Reported       | 2026-01-11 (credited to Samsung Security)                                                                                                                                    |
| Reserved       | 2026-02-02                                                                                                                                                                   |
| Published      | 2026-10-06 (Qualcomm), 2026-11-01 (Android ASB, ref. `A-532130009`, High, closed-source component)                                                                           |
| Public exploit | None found (EPSS ≈ 0.06–0.1%; SSVC exploitation: none)                                                                                                                       |

The reported issue concerns the image-loading path for images **not in ELF format**, such as MBN, hash-table, and raw images used for DSP, modem, or coprocessor firmware. It is distinct from `boot.img` / `vendor_boot.img` handled by AVB. The source report describes a possible “type dispatch” error in which signature verification is associated with the ELF branch and not called for non-ELF images.

---

## 2. Is the watch's SoC on the affected list?

Yes. The CVE record (CISA Vulnrichment, `2026/25xxx/CVE-2026-25302.json`) lists these among 286 affected products:

- `Snapdragon W5+ Gen 1 Wearable Platform`
- `SW5100`
- `SW5100P`
- `Monaco_IOT`

These match the OnePlus Watch 3 platform (`ro.separate.soft=24965`, `ro.product.hardware=XK929`, SoC `SW5100` / `monaco`). The report therefore places the watch within the CPE scope.

---

## 3. Does build A.127 contain the fix?

The original report answers **no**, based on the timeline:

- Firmware build date: **2025-05-20**, SPL **2025-05-01**.
- Vulnerability reported **2026-01-11**, reserved **2026-02-02**, and fix published in October/November 2026.

The report places the fix in Qualcomm's bootloader components (XBL/TZ), delivered by OPPO/OnePlus in `firmware-update/*` OTA packages. A.127 predates the CVE report by eight months.

For A.165, the report says the public update is incremental. The available device dump (`OPWWE251-A.165-dump.zip`) contains selected Android partitions but **not XBL/TZ**, so it cannot establish whether A.165 fixes the CVE.

---

## 4. Firmware evidence related to the CVE's described architecture

### 4.1 XBL delegates image authentication to TZ (`SecImgAuth`)

The report found Qualcomm source-file strings in `firmware-update/xbl.elf` (base `0x0c119000`):

| Address                  | String                                                                                                                                   |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `0x0c28c8d8`             | `boot_authenticator.c`                                                                                                                   |
| `0x0c28c458`             | `boot_hash_buffer.c`                                                                                                                     |
| `0x0c28f830`             | `boot_elf_loader.c`                                                                                                                      |
| `0x0c28f842`             | `Auth Metadata`                                                                                                                          |
| `0x0c28f850`             | `Segments hash check`                                                                                                                    |
| `0x0c28a685/6ca/6ec/70b` | `bl_hash_seg_auth_timestamp`, `bl_elf_segs_hash_verify_timestamp`, `bl_sec_hash_seg_auth_timestamp`, `bl_sec_segs_hash_verify_timestamp` |

Secure Monitor (SCM) calls identified by the analysis:

| XBL function   | SCM ID       | Label                           |
| -------------- | ------------ | ------------------------------- |
| `FUN_0c265350` | `0x82000210` | `Auth Metadata`                 |
| `FUN_0c265490` | `0x82000211` | `Segments hash check`           |
| `FUN_0c265514` | `0x82000212` | Authentication-data preparation |
| `FUN_0c265590` | `0x82000213` | Image-entry authentication      |

The report interprets this as XBL passing segment `(offset, size)` information to QSEE/TZ, where `SecImgAuth` makes the authentication decision. This is consistent with a boot-component issue, but does not by itself prove that this exact code path is the CVE.

### 4.2 XBL image-header parser distinguishes types

`FUN_0c264640` reads a 0x40-byte image header:

```c
FUN_0c24f00c(&DAT_0c24c9c0, 0x40);      // read header
DAT_0c24c880 = DAT_0c24c9c4;            // byte @+0x04 = header TYPE
if (DAT_0c24c9c4 == 0x02) {             // type 2 -> 0x38-byte entries (ELF64 / MBN v6)
    DAT_0c24c940 = &DAT_0c24cf00;
    DAT_0c24c8c0 = *(u16*)&DAT_0c24c9f8;
} else {                                // all other types -> 0x34-byte entries
    DAT_0c24c940 = &DAT_0c24ca00;
    DAT_0c24c8c0 = *(u16*)&DAT_0c24c9ac;
}
```

The report says `FUN_0c264e20` (`boot_elf_loader.c`) checks that each segment `(offset, size)` fits inside the image, but **sets `uVar2 = uVar3 = 0` for types other than 1 and 2**, thereby skipping that range check. It identifies this as matching the type-dispatch pattern described by the CVE.

`FUN_0c264808` builds segment descriptors, calls authentication (`0x82000212`), then searches the header for `p_type == PT_LOAD`:

```c
} while ((uVar2 & 0x7000000) != 0x2000000);   // PT_LOAD = 2
```

The report notes that this load-segment search is ELF-oriented. For a non-ELF image the condition may never occur, so the loop can traverse the full table.

### 4.3 Authentication is conditionally enabled per image

`FUN_0c261208` (main boot-chain image loader) and `FUN_0c264c9c` make a decision based on field `+0x18` in an image-table entry:

```c
uVar9 = *(uint *)(param_2 + 0x18);          // image “auth required” flag
if (uVar9 == 1) {
    ... FUN_0c25de04();  // -> SCM 0x82000210 “Auth Metadata”
    ... FUN_0c25de34();  // -> SCM 0x82000211 “Segments hash check”
}
FUN_0c264c9c(..., uVar9);                   // here: if (param_3 == 1), hash-check
```

In `FUN_0c264c9c`:

```c
if ((param_3 == 1) && (uVar3 = FUN_0c25de34(param_2), uVar3 != 0)) {
    ...  // authentication error
}
```

The report infers that when field `+0x18` is not 1, XBL does not make an SCM hash-check call for that image. It identifies this per-entry switch as a possible location for the CVE behavior, where a non-ELF image's type/flag could avoid `0x82000211`.

### 4.4 Additional OPPO “whitelist” path in XBL

XBL contains OPPO-specific strings related to image loading:

```text
failed to read oppo ecdt_old image
failed to set oppo whitelist
failed to set img whitelist
failed to read oppo cdt image
failed to read bcdt info
failed to open oppo eng image / failed to set oppo eng whitelist
```

Functions listed: `FUN_0c261dd8`, `FUN_0c262174`, `FUN_0c261b9c`, `FUN_0c2634a4`. The report describes this as a separate vendor policy layer that helps decide which images are accepted. It is not direct proof that the CVE affects this path.

### 4.5 ABL / Android layer — the report did not find the issue here

ABL (`LinuxLoader.efi`, PE32+ ARM64) contains a complete, enabled `libavb`, according to the analysis:

- `avb_slot_verify.c`, `avb_hash_descriptor.c`, `avb_hashtree_descriptor.c`, `avb_rsa.c`, `avb_footer.c`, `avb_chain_partition_descriptor.c`;
- `vbmeta.img`: AVB v1.1, `flags = 0x0`, `VERIFICATION_DISABLED = 0`, `HASHTREE_DISABLED = 0`, release `avbtool 1.3.0`, rollback index 0;
- `vbmeta_system.img`: AVB v1.1, `flags = 0x0`, rollback index `1746057600`;
- HASHTREE descriptors for `system`, `vendor`, `product`, `system_ext`, `vendor_dlkm`, `system_dlkm`, plus HASH for `dtbo`; all use SHA-256 and flags `2` (`DO_NOT_USE_AB`).

The report concludes Android partitions are verified correctly, and places the possible issue in an earlier XBL/TZ layer and firmware images loaded before Android. It also found these ABL strings, which describe intentional Android paths:

```text
Device is unlocked, Skipping boot verification
: VERIFICATION_DISABLED bit is set.
LoadBootImageNoAuth / LoadImageNoAuthWrapper / NoAVBLoadReqImage
```

### 4.6 Non-ELF images in the analyzed firmware

| File                                                                                                                                                                                                    | Format                              | `\x7fELF`?           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- | -------------------- |
| `xbl.elf`, `abl.elf`, `tz.mbn`, `hyp.mbn`, `keymint.mbn`, `uefi_sec.mbn`, `devcfg_msm_ddr.mbn`, `rpm.mbn`, `storsec.mbn`, `apdp.mbn`, `xbl_config.elf`, `qupv3fw.elf`, `imagefv.elf`, `multi_image.mbn` | ELF (32/64-bit, ARM/AArch64)        | Yes                  |
| `dspso.bin`                                                                                                                                                                                             | ext4 filesystem (`UUID=af32c008-…`) | No                   |
| `NON-HLOS.bin`                                                                                                                                                                                          | FAT / MBR (`OEM-ID "MSDOS5.0"`)     | No                   |
| `static_nvbk.bin`                                                                                                                                                                                       | Raw/unknown, no ELF                 | No                   |
| `dtbo.img`, `vbmeta*.img`                                                                                                                                                                               | DTBO / AVB                          | No (but AVB-covered) |

The report identifies `dspso.bin` (Hexagon DSP firmware) and `NON-HLOS.bin` (modem) as non-ELF boot-chain images not covered by AVB, and as plausible targets for this bug class. This is an architectural assessment, not an exploit demonstration.

---

## 5. Verdict in the original A.127 report

| Question                                                     | Answer recorded                                                                                                                                                                  |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Is the SoC on the affected list?                             | **YES** — `SW5100`, `Snapdragon W5+ Gen 1`, `Monaco_IOT`                                                                                                                         |
| Does A.127 include the fix?                                  | **NO**, based on its 2025-05-20 firmware date versus CVE report date 2026-01-11                                                                                                  |
| Is the described mechanism present in the analyzed firmware? | **YES, as an architectural match** — `boot_authenticator.c` / `boot_elf_loader.c`, TZ delegation (SCM `0x82000210`–`0x82000213`) and conditional per-image “Segments hash check” |
| Confirmed with an exploit / PoC?                             | **NO** — no public PoC found; SSVC exploitation none; EPSS ≈ 0.1%                                                                                                                |
| Can it be dynamically confirmed from the repository?         | **NO** — no runtime capture for this behavior; hardware testing would be needed                                                                                                  |

The report's conclusion was that A.127 is affected by scope and patch-timeline evidence, but not exploit-confirmed. It distinguishes this from CVE-2026-25262, whose relevant PBL ROM is not present in the available firmware images. The code-path match remains an inference rather than a one-to-one CVE confirmation.

---

## 6. Analysis limitations

1. **No A.165 XBL/TZ.** The local A.165 dump contains Android images, not XBL/TZ, so static comparison against a patched build was unavailable.
2. **No runtime state.** Per-image `auth required` flags (`+0x18` in the image-table entry) are constructed at runtime from `xbl_config` / GPT / flashless configuration. Static analysis cannot determine which images have authentication disabled on this device.
3. **The CVE does not name a function.** Qualcomm's bulletin does not identify a component/file. The `SecImgAuth` + `boot_elf_loader.c` identification is an architectural match to the description, not exact confirmation.

---

## 7. Recommendations in the original report

1. Install an OPPO/OnePlus build with `ro.build.version.security_patch >= 2026-11-01` (the 2026-11-01 Android Security Bulletin lists CVE-2026-25302, ref. `A-532130009`) and check the bootloader version using `fastboot getvar version-bootloader`. The report says a kernel update alone would not address an XBL/TZ issue.
2. After an update, inspect `ro.boot.verifiedbootstate` (expected `green`), `ro.boot.flash.locked` (`1`), and `ro.build.version.security_patch` (at least 2026-11-01). These are indicators, not direct proof of an XBL/TZ patch.
3. Avoid leaving the bootloader unlocked; the report notes that this produces “Device is unlocked, Skipping boot verification,” a separate and broader reduction in verification.
4. Do not test by substituting firmware. Modifying `dspso.bin`, `NON-HLOS.bin`, or another boot-chain image could prevent startup. Prefer official updates and analysis of original XBL/TZ images; SPL alone does not identify their versions.

---

## 8. Analysis source files / artifacts

Generated decompilations and dumps were reported outside the repository, under `~/opw3-re/CVE-2026-25302/`:

| File                                             | Contents                                                     |
| ------------------------------------------------ | ------------------------------------------------------------ |
| `xbl_authpath.md`                                | Functions around authentication strings and decompilations   |
| `xbl_authtree.md`                                | Call tree for `0x82000210` / `0x82000211` up to the loader   |
| `xbl_funcs.md`, `xbl_funcs2.md`                  | Decompilations of `FUN_0c264640/808/b3c/c9c`, `FUN_0c261208` |
| `xbl_magicbytes.md`                              | Scan of ELF/MBN magic-byte comparisons                       |
| `xbl_boottable.md`                               | `boot_config_data_table` dump (per-entry flags)              |
| `abl_auth.md`, `abl_noauth.md`, `abl_callers.md` | AVB / no-auth path in `LinuxLoader.efi`                      |
| `tz_secimgauth.md`                               | TZ scan for SCM IDs `0x210`–`0x213`                          |
| `xbl_authdispatch.md`                            | References to `Auth Metadata` / `Segments hash check`        |

CVE record: `/tmp/opencode/cve.json` (CISA Vulnrichment, full list of 286 products).

---

## 9. Update: A.165 device state and public CVE status (2026-12-09)

### Read while the device remained running

Properties were read over ADB while the watch was in Wear OS:

| Field                             | Observation                                                                                     |
| --------------------------------- | ----------------------------------------------------------------------------------------------- |
| Model/build                       | `OPWWE251`, `OPWWE251_11_A.165.260910`                                                          |
| Android                           | 14, SDK 34                                                                                      |
| `ro.build.version.security_patch` | `2026-08-01`                                                                                    |
| `ro.vendor.build.security_patch`  | `2026-08-01`                                                                                    |
| Kernel                            | `5.15.185-android14-11-maybe-dirty`                                                             |
| `ro.bootloader`                   | `unknown` / no useful version                                                                   |
| Build fingerprint                 | `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.165.260910/01:user/release-keys` |

ADB observation Evidence ID: `ev_a9e0877ad15197c1b0d7e3a804c2a2edf9464e1680c9becba73723b296da36eb`. Build identity and SPL are direct device observations. They do not reveal XBL/TZ versions or prove whether a fix is present.

### Contents of the local A.165 dump

`/home/zek/Pobrane/OPWWE251-A.165-dump.zip` contains `boot`, `vendor_boot`, `dtbo`, `recovery`, `vbmeta`, `vbmeta_system`, `system`, `system_ext`, `product`, `vendor`, `system_dlkm`, and `vendor_dlkm` images. It does not contain `xbl.elf`, `tz.mbn`, or other Qualcomm boot-chain images that would allow comparison of A.165 authentication with A.127. The earlier XBL/TZ analysis in this report applies only to A.127.

### External status and assessment

- Qualcomm's CVE record lists `Snapdragon W5+ Gen 1 Wearable Platform` and `SW5100` as affected products. The CVE description concerns signature verification while processing non-ELF partitions.
- The November 2026 Android Security Bulletin lists `CVE-2026-25302` as a high-severity closed-source Qualcomm issue, reference `A-532130009`.
- The watch's SPL (`2026-08-01`) predates the November 2026 bulletin. This is a reason to suspect the fix may not be in this build, but Android SPL alone cannot establish whether OnePlus supplied a separate bootloader fix.
- Public sources checked on 2026-12-09 contained no PoC or confirmed exploitation. This does not prove no private exploit exists.

**A.165 conclusion: unresolved, with increased suspicion that the fix may be absent.** The platform is on Qualcomm's affected list and the device SPL predates the bulletin, but A.165 XBL/TZ and an identifiable bootloader version are unavailable. The watch therefore cannot be described as confirmed vulnerable or patched. Static confirmation would require original A.165 XBL/TZ images and comparison with the fixed version identified by Qualcomm/OnePlus.

### Safe next step

Do not test by replacing `dspso.bin`, `NON-HLOS.bin`, or any partition; that could damage the boot chain or related firmware. A safe user-level check is to look for an official OnePlus update and, after installing it, reread `ro.build.version.security_patch`, the build fingerprint, and any available non-invasive bootloader information. A newer SPL date is an indicator, not direct proof of an XBL/TZ fix.

### Public sources

- [CVE Record — CVE-2026-25302](https://www.cve.org/CVERecord?id=CVE-2026-25302)
- [Android Security Bulletin — November 2026](https://source.android.com/docs/security/bulletin/2026/2026-11-01)
- [Qualcomm Security Bulletin — October 2026](https://docs.qualcomm.com/product/publicresources/securitybulletin/october-2026-bulletin.html)
