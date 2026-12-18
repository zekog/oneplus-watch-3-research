# OPW3 read-only EDL test runbook for `elf1_xbl_15phdr.elf`

## Goal

Determine whether the supplied SW5100 programmer can be loaded by the OPWWE251
Sahara/PBL path, start Firehose, identify UFS, report VIP/project permissions,
and read data matching the A.165 dump. This procedure deliberately stops before
any UFS-changing command. A read-only run cannot prove that a later write will
be accepted.

## Current host state

- Programmer: `/home/zek/Pobrane/elf1_xbl_15phdr.elf`
- Expected SHA-256: `3ee652754efaf7ef8f61ca0d68112aeb3a4f135212a045be43749db0231baa7d`
- Static analysis: AArch64/SW5100-marked Firehose with UFS read/write handlers,
  TrustZone/VIP handling, and a command/data authentication path.
- The bkerler/edl client with PR #829 is installed in an isolated environment
  at `/home/zek/.local/share/edl-pr829` (commit
  `06ecb73a087ff672edb7ab2242ebd3715634bbc0`). Its CLI exposes VIP options.
- During the 2026-12-09 session the watch was initially in Wear OS ADB, then
  Fastboot (`22d9:2024`). `fastboot oem edl` was rejected with `unknown command`.
  The user then entered EDL with `adb reboot edl`, and the watch enumerated as
  `05c6:9008`; the read-only Firehose attempt is recorded below.
- `/home/zek/Pobrane/OWWE251_extracted_SERVICE.zip` is extracted to
  `/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/`.
  It contains project 24965/24966 `DigestsToSign` and
  `ChainedTableOfDigests` variants, but the package version is `Unknown Version`
  and its boot images do not match the A.165 dump.
- The ZIP has 85 entries and none is 256 or 1,024 bytes; no entry is named
  `Sign.bin` or `.verify`. The two runtime VIP blobs identified by the current
  OPWWE251 analysis (256-byte `.verify`, 1,024-byte signed CDT) are not present
  under alternate filenames. The project digest/chained-table files do not
  substitute for those blobs.
- A live read-only attempt confirmed that this programmer reaches Firehose, but
  the tested digest-only sequence does not pass `configure`. Do not repeat the
  same sequence. The precise cause of rejection and the relationship between
  the missing VIP material described in prior reports remain unresolved; see
  `edl_readonly_session_2026-12-09.md` and the VIP correction reports.
- The generic bkerler/edl PR #829 implements a partition-digest VIP handshake
  documented as tested on SM8650. Do not assume it implements this ELF's exact
  VIP/auth flow.
- Source audit of PR #829 shows that the client sends the 4,880-byte digest table
  unchanged, and sends the fixed `<verify EnableVip="1"/>` command plus a raw
  256-byte sign blob only when `--vip-sign` is supplied. The prior probe omitted
  `--vip-sign`; its client-side `VIP: authentication completed` message therefore
  does not establish target authorization. The target's expected hash matched
  table entry `digest[0]`, while the calculated hash came from the later
  `configure` XML, so padding the table alone is not a sufficient fix.
- Read-only probe inputs selected for a first compatibility attempt:
  `/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/DigestsToSign_24965_all.bin.mbn`
  (SHA-256 `b2676097c23190318fccd0e5e8144687f76a26f5704e8feb91711f8aabda0898`).
  Project 24965 is selected because it is the OPWWE251-named package profile;
  acceptance by this watch remains unverified.

## Hard stop conditions

For the initial compatibility probe, the only allowed storage operation is
`printgpt` using the command below. It uploads the ELF to RAM and attempts the
VIP digest-table step without `--vip-sign`; it must not issue any UFS-changing
command. Stop immediately on an unexpected prompt, a request for signing
material, or any proposed write/reset action. Do not try another table or add
authentication blobs during this first attempt.

For this read-only run, never issue `program`, `erase`, `patch`, `fixgpt`,
`setbootablestoragedrive`, `reset_to_edl`, GPT writes, raw writes, or an OFP
`rawprogram*.xml` workflow. Do not run a generic `flash`, `download`, `restore`,
or `factory` action.

## Preparation

1. Use a known-working, unlocked OPWWE251 on A.165. Do not use the only device
   whose recovery depends on this EDL path.
2. Keep its battery charged and use a direct USB port/cable. Avoid hubs.
3. Preserve the existing A.165 archive and verify its checksum manifest. Also
   preserve the supplied programmer without modifying or renaming its bytes.
4. Verify the programmer before every session:

   ```sh
   sha256sum /home/zek/Pobrane/elf1_xbl_15phdr.elf
   ```

   It must print the expected hash above.

5. Prepare a host-side capture directory and start the USB/Sahara/Firehose log
   capture before entering EDL. Keep the host client in manual/read-only mode;
   disable any automatic package flashing or rawprogram execution.
6. Confirm the exact client version and that its documentation explicitly
   supports this programmer's VIP handshake. PR #829's presence of VIP CLI
   options is not sufficient evidence of compatibility. The service ZIP's
   project tables are not proof that the missing runtime blobs or this exact
   ELF's authentication sequence are supported. If compatibility remains
   undocumented, stop and ask Andrei for the client/branch and authentication
   artifacts used with this exact ELF.

## Run sequence

### Stage 1 — enter EDL and verify USB identity

From a working Wear OS boot, confirm normal ADB/fastboot access. During the
2026-12-09 test, `fastboot oem edl` was rejected by this OPWWE251 ABL with
`unknown command`, while the user successfully entered EDL with `adb reboot
edl`. A previous user-reported successful `fastboot oem edl` attempt was not
reproduced in that session.

```sh
adb reboot bootloader
fastboot devices
```

The test session established that `adb reboot bootloader` succeeds and Fastboot
enumerates as `22d9:2024`. The user then entered EDL with `adb reboot edl`, which
enumerated as `05c6:9008`. Have the host capture and client ready before entering
EDL. If it times out, let the watch return to Wear OS; do not send undocumented
button or power sequences.

Confirm EDL enumeration on Linux:

```sh
lsusb -d 05c6:9008
```

If the ID differs, capture it and stop. Do not choose a programmer by guessing.

### Stage 2 — Sahara load only

With the watch confirmed as `05c6:9008`, run only this read-only GPT probe. This
executes the programmer in RAM; the selected Firehose operation is `printgpt`.
The command omits `--vip-sign` deliberately, to learn whether this loader accepts
the digest-only stage or requires the additional signature. It does not request
flash programming or erasure:

```sh
uv run --project /home/zek/.local/share/edl-pr829 edl printgpt \
  --loader=/home/zek/Pobrane/elf1_xbl_15phdr.elf \
  --memory=ufs --lun=0 \
  --vip \
  --vip-digest=/home/zek/Pobrane/OWWE251_extracted_SERVICE_contents/OWWE251_extracted/DigestsToSign_24965_all.bin.mbn \
  --skipinitialread --debugmode
```

Capture the complete terminal output. Expected checkpoints are successful
Sahara transfer, Firehose startup, VIP digest response, then a GPT listing. A
failure at any step ends this attempt; do not add sign data or try `program`,
`erase`, `patch`, `fixgpt`, reset, provisioning, QFIL, or raw XML commands.

Expected checkpoint: successful programmer transfer followed by Firehose
startup/`HELLO`. If Sahara rejects the ELF, reports a HWID/platform mismatch, or
the device resets, stop and retain the log. Do not try a different XBL, ABL or
OFP programmer as a substitute.

### Stage 3 — Firehose setup and capability report

The first attempt is limited to the exact command above. Record platform/HWID,
memory type, sector size, LUN count, VIP response, and any reported
`ProjectRead`/`ProjectWrite`/`DigestRead`/`DigestWrite` fields. A successful
Firehose banner alone does not show that the table was accepted. A GPT listing
would establish read-only GPT access under the selected table; it would not
establish write permission or that missing signature material can be bypassed.

### Stage 4 — read-only UFS confirmation

If `configure` succeeds and the tool reports read permission, request only:

1. GPT display/read on LUN 0 (and other LUNs only if the target reports them).
2. A small read from a known A.165 partition, preferably the first MiB of the
   `recovery` partition, using the GPT-derived LUN/start/length and a named VIP
   label if the protocol requires it.
3. Compare the returned bytes with the same offset in
   `/home/zek/Pobrane/recovery.img` or the corresponding A.165 archive member.

Do not guess sector size, LUN, partition start, or VIP label. Get them from the
read-only GPT and the exact VIP table accepted in this session. If a read is
denied, times out, or returns bytes that do not match the A.165 dump, stop; do
not retry with writes or another project's digest table.

## How to interpret the result

| Observation                                  | What it establishes                                                               |
| -------------------------------------------- | --------------------------------------------------------------------------------- |
| USB `05c6:9008`                              | Device entered Sahara/EDL mode                                                    |
| Sahara accepts ELF                           | PBL/Sahara accepted and loaded this ELF on this device                            |
| Firehose `HELLO`                             | Programmer started and exposed its Firehose protocol                              |
| `configure` + UFS information                | Firehose initialized storage sufficiently for reported queries                    |
| GPT/read succeeds and matches A.165          | Read path, UFS mapping and selected VIP label work                                |
| `ProjectWrite`/`DigestWrite` reports allowed | Programmer reports a write permission state; not proof a selected write will pass |
| No write command sent                        | Persistent partition contents were not intentionally changed by this procedure    |

Only a separately planned write to a recoverable test target could establish
write acceptance. That is outside this runbook and is not needed to answer
whether this read-only compatibility test passed.

## Stop and return to Wear OS

At any failure, send no further Firehose commands. Close the host session and
preserve logs. The 2026-12-09 session showed that the USB/EDL watchdog behavior
did not reliably correspond to an immediate Wear OS return: the user observed a
coprocessor power-saving mode, and a later passive check found no USB device.
Do not assume a timeout proves the watch has booted. Confirm normal Wear OS boot
before any further test; if the state is unclear, stop and let the owner recover
the device using the known device-specific procedure.

## Host limitation

The PR #829 EDL client is installed. Its compatibility with this SW5100 ELF
remains unknown. No flash command is included in this probe.

## Read-only probe attempt (2026-12-09)

- The watch entered EDL via `adb reboot edl` and enumerated as `05c6:9008`.
- Sahara identified HWID `0x001a50e100510000`, PK_HASH
  `0xfdf004e36bc379e92fbc82c59c79d8318d944dbd2b70d248910d64ba88d878840ab9178fa3e6b101796ea0d8ad7384e7`
  and serial `0xfcd8e6a2`.
- Sahara accepted and transferred `/home/zek/Pobrane/elf1_xbl_15phdr.elf`;
  Firehose reported build date May 1, 2023.
- Firehose announced `VIP is enabled, receiving the signed table of size
8192`. The host sent the 4,880-byte project 24965 `DigestsToSign_all` table.
  The table transfer returned `ACK`. The client then printed
  `VIP: authentication completed`, but this was not a target `verify passed`
  response and must not be treated as completed VIP authentication.
- The following `configure` request was rejected: expected hash
  `720BB4FB06A3B790AE0259CF0560BA01455B6A82B59254E83A00BDB7B0804D21`,
  calculated hash `22BA847D8C43011C24D355C1C992848CEA817E5793F0E0470A7E2E06EBDC40C3`,
  followed by `Verifying signature failed with 3`,
  `Authentication of signed hash failed 0`, and NAK. GPT was not read.
- No `program`, `erase`, `patch`, `fixgpt`, provisioning, or raw write command
  was sent. The storage-directed request was Firehose `configure` only.
- The user observed the watch enter a coprocessor power-saving mode during this
  attempt. Initially the host continued to see `05c6:9008` and ADB did not see
  Android; on a later passive check the watch was absent from USB enumeration
  entirely. Causality and current recovery state are unresolved. Stop EDL/loader
  attempts until normal boot is confirmed.
- Full verbose client log: `/tmp/opw3-edl-readonly.log`.
- The user subsequently confirmed that Wear OS booted again; ADB identified the
  running build as `OPWWE251_11_A.165`.
