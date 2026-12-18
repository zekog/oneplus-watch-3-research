# OPWWE251 EDL Read-Only Session Record — 2026-12-09

## Scope

This report records the device interaction and research carried out on 2026-12-09. The goal was to check whether the supplied SW5100 programmer could be started and whether the available VIP material permitted read-only UFS access. No flash, erase, partition repair, unlock, or security-setting operation was performed.

The watch was running Wear OS build `OPWWE251_11_A.165` before the EDL test. It later booted Wear OS again; the user confirmed normal boot after the test.

## Device and host observations

- The user had previously reported that `fastboot oem edl` worked on this watch. In the fastboot check during this session, it returned `FAILED (remote: 'unknown command')`.
- `adb reboot bootloader` entered fastboot, where the watch enumerated as `22d9:2024`.
- The user then entered EDL with `adb reboot edl`. Linux enumerated the device as Qualcomm Sahara/QDL `05c6:9008`.
- Sahara reported HWID `0x001a50e100510000` and PK hash `fdf004e36bc379e92fbc82c59c79d8318d944dbd2b70d248910d64ba88d878840ab9178fa3e6b101796ea0d8ad7384e7`.
- The user observed the watch switch into a low-power/coprocessor mode during the session. The host initially continued to see `05c6:9008` while Android was absent from ADB; a later passive USB check found the watch absent from enumeration. The cause was not established. The user later confirmed that Wear OS had booted again.
- ADB inspection after reboot reported Android 14 / SDK 34, security patch `2026-08-01`, build `OPWWE251_11_A.165.260910`, and kernel `5.15.185-android14-11-maybe-dirty`. The bootloader remained locked (`ro.boot.flash.locked=1`); verified boot was reported as green in the earlier device check.

## Programmer and VIP probe

The bkerler EDL client with PR #829 was installed in an isolated environment at `/home/zek/.local/share/edl-pr829` (commit `06ecb73a087ff672edb7ab2242ebd3715634bbc0`). The programmer was `/home/zek/Pobrane/elf1_xbl_15phdr.elf`, SHA-256 `3ee652754efaf7ef8f61ca0d68112aeb3a4f135212a045be43749db0231baa7d`.

The attempted command was limited to `printgpt` and supplied the project 24965 digest table, without `--vip-sign`:

```sh
uv run --project /home/zek/.local/share/edl-pr829 edl printgpt \
  --loader=/home/zek/Pobrane/elf1_xbl_15phdr.elf \
  --memory=ufs --lun=0 --vip \
  --vip-digest=/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/DigestsToSign_24965_all.bin.mbn \
  --skipinitialread --debugmode
```

Observed sequence:

1. Sahara accepted and transferred the ELF. Firehose reported build date May 1, 2023.
2. Firehose announced `VIP is enabled, receiving the signed table of size 8192`.
3. The client sent the 4,880-byte `DigestsToSign_24965_all` file. The transfer received `ACK`; the host client then logged `VIP: authentication completed`.
4. Firehose rejected the subsequent `configure` request. It reported expected hash `720BB4FB06A3B790AE0259CF0560BA01455B6A82B59254E83A00BDB7B0804D21` and calculated hash `22BA847D8C43011C24D355C1C992848CEA817E5793F0E0470A7E2E06EBDC40C3`, followed by `Verifying signature failed with 3`, `Authentication of signed hash failed 0`, and NAK.
5. GPT was not read. No partition read was attempted.

The client-side `authentication completed` line is not evidence that the target accepted VIP authorization: the target rejected `configure`. The test establishes that this ELF starts on this device and that the digest-only sequence used here does not get through configuration. It does not establish whether the rejection was caused by a missing authorization blob, an incompatible client handshake, a mismatched configuration digest, or another protocol requirement.

The only storage-directed Firehose request was `configure`. No `program`, `erase`, `patch`, `fixgpt`, `setbootablestoragedrive`, `reset_to_edl`, raw write, or `rawprogram*.xml` operation was issued. No bootloader unlock or critical unlock command was issued.

The complete host log is outside this repository at `/tmp/opw3-edl-readonly.log`.

## Protocol audit after the probe

The local PR #829 source was inspected after the failed session. Its VIP path:

1. Sends `--vip-digest` exactly as read from disk; it does not pad the 4,880-byte
   table to the 8,192-byte size announced by this programmer.
2. Sends the fixed XML command
   `<?xml version="1.0" ?><data><verify value="ping" EnableVip="1"/></data>`
   only when `--vip-sign` is supplied.
3. Sends the file supplied by `--vip-sign` as the following raw packet, then waits
   for `verify passed`.
4. Sends the normal `configure` XML after the VIP helper returns success.

The tested command supplied no `--vip-sign`, so it exercised only the digest-table
branch. The host log line `VIP: authentication completed` is emitted by the client
after the digest-only branch and does not mean that the target accepted the later
`configure` command. The target's expected hash matches `digest[0]` in the project
table, while the calculated hash was for the XML emitted by this client. This is
consistent with a command-hash or vendor-specific configure requirement. Padding
the table alone cannot make that later XML hash match.

A local inventory search found no `Sign.bin`, `.verify`, A.119 table, or A.131 table.
The only OPW3 digest tables available locally are the 24965/24966 variants in the
service ZIP. Another device session should therefore wait until a compatible
256-byte sign blob or a vendor-session trace is available. The next safe probe must
stop before GPT or any partition operation unless the target explicitly accepts the
VIP handshake and `configure`.

## Service ZIP findings

The supplied archive `/home/zek/Pobrane/OWWE251_extracted_SERVICE.zip` has SHA-256 `67a9d086de87aee0cb478821270c26710877286e15653d9a034d58aa57628849`. It is extracted outside this repository at `/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/`.

The package contains project 24965/24966 `DigestsToSign` and `ChainedTableOfDigests` variants. Its metadata says `Unknown Version`, and the inspected boot-image hashes do not match the separately supplied A.165 Android dump. The archive inventory contains 85 entries; no entry is 256 or 1,024 bytes, and none is named `Sign.bin` or `.verify`.

Prior notes use “packet 4,” “packet 8,” “`.verify`,” and “signed CDT” for related VIP material, but those names and protocol layers have not been reconciled conclusively. The archive inventory proves only that the stated filenames and entry sizes are absent; it does not by itself prove the exact wire format or cause of the configure rejection. See the correction history in `edl_vip_packets_correction.md` and `edl_vip_external_post_verification.md` before relying on older packet descriptions.

`oppo_decrypt` was not run on this archive: it is already a ZIP service package, while that decryptor handles encrypted `.ofp`/`.ops` inputs.

## Bootloader, security, and vulnerability questions

- OEM unlocking being enabled is distinct from an unlocked bootloader. The device remained locked during this session. The user asked what `unlock_critical` does; we discussed its purpose, but did not execute it.
- No method to bypass or forge the VIP authorization was found or tested. No exploit was run, and secure boot was not disabled or modified.
- The A.165 Android build reports patch level `2026-08-01`, earlier than the Qualcomm/Android publication of CVE-2026-25302 in October/November 2026. This date comparison alone does not prove the boot-chain component is vulnerable. The available A.165 device dump contains selected Android partitions but not XBL/TZ, so the patched state of those components remains unknown.
- No public working exploit or proof of concept for the CVE applicable to this device was established in the research recorded here.

## Conclusions and open questions

- EDL entry with `adb reboot edl` worked in this session. The previously reported fastboot OEM route was not reproducible with the current fastboot check.
- The supplied ELF is accepted by Sahara and starts Firehose on this OPWWE251.
- The tested digest-only VIP/configure sequence fails, so read-only GPT or partition access was not demonstrated.
- No persistent storage write was attempted. The watch returned to Wear OS, as confirmed by the user.
- The exact missing VIP inputs, packet meanings, and compatibility of PR #829 with this SW5100 programmer remain unresolved. Do not treat the host log phrase `VIP: authentication completed` as authorization success.

## Related reports

- `edl_readonly_test_runbook.md` — command and stop conditions, with the detailed probe result.
- `elf1_xbl_15phdr_analysis.md` — static analysis of the supplied ELF.
- `opwwe251_service_zip_vip_analysis.md` — service ZIP inventory and hashes.
- `edl_vip_packets_correction.md` and `edl_vip_external_post_verification.md` — evolving VIP interpretation and corrections.
- `cve_2026_25302_analysis.md` — CVE analysis; distinguish A.127 artifact findings from A.165 runtime patch-level observations.
