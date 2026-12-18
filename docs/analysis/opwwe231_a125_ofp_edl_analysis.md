# OPWWE231 A.125 OFP: EDL and Watch 3 compatibility notes

## Input and extraction

- Input: `/home/zek/Pobrane/OWWE231_11_A.125_241210_d784fa8b_MCU_2412100111.ofp`
- OFP SHA-256: `19516fd59d61258a1da9c56d48475bee99745ae877361b408ddc503da5e8574d`
- Extracted with `/home/zek/Pobrane/oppo_decrypt/ofp_qc_decrypt.py`
- Output: `/home/zek/Pobrane/OWWE231-A125-extracted`
- OFP extraction completed. The tool reports verified hashes for most image files, but reports blank or bad SHA-256 checks for several encrypted firmware payloads, including XBL/ABL/TrustZone and `super`; retain their original package provenance and do not treat the tool's partial checks as full integrity verification.

## What this package contains

`ProFile.xml` identifies the package as a Qualcomm watch-device package. It contains:

- Models: `OWWE231`, `OPWWE231`, and `OPWWE234` MCU firmware variants.
- Project IDs in `Projectconfig.xml`: `23902`, `23911`, and `24960`, each described as 32G.
- Firehose payloads: `prog_firehose_ddr.elf` (573,440 bytes) and `prog_firehose_ddr_mcuupdate_bes.elf` (552,960 bytes).
- Boot-chain images: `xbl.elf`, `xbl_config.elf`, `abl.elf`, `tz.mbn`, `rpm.mbn`, `hyp.mbn`, `keymint.mbn`, `devcfg_msm_ddr.mbn`, `uefi_sec.mbn`, `storsec.mbn`, `imagefv.elf`, and related files.
- GPT images and rawprogram XML for physical partitions 0 and 2, plus multiple signed digest tables for the three listed project IDs.
- Standard Android images, including `boot`, `vendor_boot`, `init_boot`, `recovery`, `vbmeta`, and `super`.

The Watch 3 target is project `24965` (`OPWWE251`), as confirmed in its local A.165 image metadata. This A.125 package does not list project `24965`; its closest listed project is `24960`. Similar product naming and common SoC do not establish that project 24960's signed programming profile is accepted by project 24965.

## Firehose payload result

The extracted `prog_firehose_ddr.elf` is 573,440 bytes, SHA-256:

`10e08deeb05628c6c3e25bc827f54b33fb2a4e512c017609cefd50c04be1f897`

Despite the `.elf` filename, it does not begin with ELF magic and `readelf` rejects it. `file` identifies its leading bytes as an OpenPGP public-key-like format, and printable-string inspection shows mostly high-entropy data with a small `ufs` marker. The second programmer is similarly opaque. These OFP Firehose files are not the plaintext `elf1_xbl_15phdr.elf` mentioned in Andrei's message.

The extracted Watch 2 `xbl.elf` is a separate, readable AArch64 Qualcomm XBL image, SHA-256:

`fc45c62d1035a6c4aa9dfd19f1fd54780ae49dea311d3fc3e894924aa5d7d459`

It contains the generic embedded `XBLRamDump` agent described in the existing Watch 3 analysis. That agent is not Firehose. Do not confuse it with Andrei's named loader.

## What this says about EDL writes

The OFP proves that OPPO's Watch 2 software package ships Firehose programmers, rawprogram files, and signed project-specific digest tables. It does not prove that these extracted programmers can write Watch 3. The OFP programmers are opaque, their hash fields in the profile are blank, and no `elf1_xbl_15phdr.elf` is present.

The presence of signed digest tables for `24960` does not authenticate Watch 3 project `24965`. The Watch 3 A.127 OFP material in the existing workspace contains its own `24965` VIP tables, while this Watch 2 A.125 package uses different project IDs and images. A loader that starts on the shared Qualcomm SoC might still be rejected for project, digest, hardware configuration, storage topology, or write policy.

Andrei's claim remains promising but unverified for Watch 3:

1. If `elf1_xbl_15phdr.elf` is a plaintext or differently authenticated Sahara/Firehose agent, it may bypass a restriction that blocks the standard A.125/A.127 programmer path.
2. “Bypasses secure boot for Firehose” does not by itself prove that Firehose `program` commands are authorized. It may describe only successful agent loading or execution; write authorization must be confirmed separately.
3. The actual file, SHA-256, Sahara HWID log, Firehose log, project ID, and successful read/erase/program evidence are still needed.

## Safe conclusion and next evidence

This OFP increases confidence that a Watch-family EDL path exists and supplies useful Watch 2 GPT, programmer, and boot-chain comparison artifacts. It does **not** yet establish a working Watch 3 EDL write path.

The most useful follow-up from Andrei is the exact original `elf1_xbl_15phdr.elf`, its SHA-256 and size, the tool/command sequence, and a complete session log that distinguishes agent loading, GPT read, partition read, erase, and program. For Watch 3, first compare loader HWID/project assumptions and attempt read-only identification against the unlocked tester before any write. A write test should use a non-critical, restorable partition and a complete device-specific backup.
