# `elf1_xbl_15phdr.elf` — static EDL loader assessment

## Artifact identity

- Path: `/home/zek/Pobrane/elf1_xbl_15phdr.elf`
- SHA-256: `3ee652754efaf7ef8f61ca0d68112aeb3a4f135212a045be43749db0231baa7d`
- Size: 573,440 bytes
- Format: ELF64, little-endian, AArch64, static executable, no section table
- Entry point: `0x0c2333d8`
- Program headers: 15
- Relocations: none
- REA artifact identity confirmed the same SHA-256 and arm64 ELF format. Ghidra 12.1.4 was installed locally and used through REA for static function analysis. The ELF was imported for analysis only; it was not run.

The filename's `15phdr` suffix matches the observed 15 ELF program headers. The file is a genuine plaintext ELF and differs from both standard encrypted `prog_firehose_ddr.elf` files in Watch X A.117/A.125 and their XBL images.

## Strong static evidence that this is a Firehose programmer

The binary contains Firehose command and storage strings, including:

- Commands: `configure`, `program`, `erase`, `verify`, `reset_to_edl`, `reset`, `fixgpt`, `programcust`, `erasebackupgpt`, and `eraseuserdata`.
- UFS storage initialization, LUN/capacity information, sector reads, writes, and erase handling.
- Firehose XML fields such as `physical_partition_number` and `num_partition_sectors`.
- VIP/digest handling: `VIP is enabled, receiving the signed table`, `Number of VIP hashes`, `VIP hash table accepted`, `VIP data verified table`, and `Authentication of signed hash failed`.
- Permission/status fields: `ProjectWrite`, `ProjectRead`, `DigestWrite`, and `DigestRead`.
- Platform strings: `SW5100` and `SW5100_C`.

This is strong evidence that the ELF contains an OPPO/Qualcomm Sahara-loaded Firehose programmer for SW5100-family hardware. It is not the generic `XBLRamDump` agent embedded in the Watch X/Watch 3 XBL images.

## What the secure-boot strings do and do not prove

The image includes:

- `Secure Boot is not enabled on the HW, so no need to check the sign data`
- `Secure Boot *not* enabled BUT VIP *is* enabled. Therefore will *not* check digital signature on Digest Table. This allows easier testing on non-secure targets`
- `SecureBoot:enable` and `SecureBoot:disable`
- VIP table authentication and hash failure messages.

Ghidra confirms the relevant branches rather than just the presence of strings:

- `handle_verify` calls a hardware secure-boot predicate. If it reports secure boot disabled, the handler logs that the signature data need not be checked and marks its verify state successful. Otherwise it builds an OPPO verification request containing `SW5100` and can return `verify failed`.
- VIP digest-table authentication first calls a TrustZone/SCM-facing routine. If that call fails and secure boot is reported disabled, the code accepts the table bytes from the request without checking their digital signature. The subsequent VIP state machine still processes the table, caps the initial table at 54 hashes, checks later table chunks against expected hashes, and reports hash mismatches as errors.
- The `program` handler checks a global verified/authenticated state and compares two values returned by its auth-context helper before proceeding. Its data loop calls the VIP processing routine and the UFS read/write dispatchers, then checks the resulting data hash. The disassembly does not establish that the Watch 3 will grant the required project permissions or accept a particular digest table.
- The data-hash helper at `0xc245790` computes a 32-byte digest for received data, compares it with the expected digest table, and reports `Hash of data doesn't match the expected hash %d`. A mismatch clears the active hash state, records packet counters, and completes with error code `7`; it is not a permissive logging-only check.
- The receive path at `0xc24605c` clears RX bookkeeping, rounds the requested length up to the USB bulk block size, and returns error code `6` when bulk reception fails. The wrapper at `0xc246184` refuses to return received data when that stage fails. These functions describe transport handling and do not provide an alternate authorization route.
- The main `handle_verify` routine at `0xc240d68` has a distinct signed-data branch in addition to the digest-table branch. It rejects a received buffer smaller than `0x200` bytes, constructs a `SW5100_C` verification request, and calls the signature verifier before setting its success state. The observed `verify passed` log is emitted only after that verifier succeeds, or after the hardware secure-boot-disabled fallback in the other branch.
- The signed-data path at `0xc241278` independently requires a received buffer of at least `0x200` bytes, copies the first `0x100` bytes into the verification input, includes `SW5100_C`, and passes the remaining signed material to the crypto verifier. It emits `verify passed` only when the verification and subsequent device/status handling succeed. This is evidence that the missing runtime auth material cannot safely be modeled as an arbitrary 256-byte token.

These branches do **not** prove that this Watch 3 reports secure boot disabled, that the loader bypasses PBL/Sahara image authentication, or that Firehose `program` is accepted without project/VIP authorization. “No digital signature check on the digest table” is not equivalent to “no write authorization.”

## Assessment for OnePlus Watch 3

This is a much stronger lead than the standard OFP programmer payloads:

1. It is plaintext and explicitly contains SW5100-family markers.
2. It implements real Firehose write/erase operations, rather than only Sahara RAM dump.
3. It has a separate auth-context gate, VIP digest-table processing, and per-data hash checks, so the exact VIP and project behavior matters.

It is a **candidate loader**, not yet a demonstrated Watch 3 EDL write solution. Remaining compatibility questions include the precise hardware/platform ID, PBL/Sahara acceptance, UFS configuration, project 24965 profile and digest table, and whether this build grants `ProjectWrite` on Watch 3. The presence of `SW5100` alone does not establish all of these.

## Safe next checks

- Ask the supplier for provenance and the exact device/session where this file was used, plus a complete Sahara/Firehose transcript.
- Record the loader's reported `Version`, `Platform`, `Mode`, `Rand`, `ProjectWrite`, `ProjectRead`, `DigestWrite`, and `DigestRead` values from that session.
- On a working Watch 3, first perform only Sahara identification and Firehose `configure`/GPT or partition reads. Do not issue `erase`, `program`, `fixgpt`, `reset_to_edl`, or other write/reset commands during compatibility discovery.
- Compare the returned hardware/project identity with Watch 3 project 24965 and verify whether read access and write permission are separate.
- Treat any first write as a later, separately planned hardware test, after preserving device-specific backups and validating a recovery path.

## Conclusion

The artifact is a real SW5100-marked Firehose-capable ELF candidate, and Ghidra confirms that it contains working Firehose command handlers and UFS write/read paths. It is not evidence of an authentication bypass: its own code contains TrustZone/VIP and auth-context checks. Static analysis cannot establish that the Watch 3 accepts this ELF through Sahara, how its hardware secure-boot predicate evaluates, or whether project 24965 receives write permission. Read-only runtime identification and a Firehose session log are needed to resolve those points before considering a write.

The additional helper analysis strengthens the negative assessment. Data transfer is followed by an actual digest comparison with a distinct failure result, while the USB receive helpers only normalize and validate packet reception. No analyzed helper turns a failed VIP/auth condition into an authorized read or write path. The remaining useful static target is the actual `configure` dispatcher and its project/permission fields; the prior live session already showed that the tested digest-only sequence fails before GPT access.

For the bypass objective, the most useful remaining question is whether the signed-data branch and the digest-table branch converge on the same global authorization state, and whether the storage handlers check that state together with project permissions. The current evidence shows two cryptographic gates and a separate data-hash gate; it does not yet show a controllable parser or status-confusion condition that would grant read/write access after a failed verification.

## Ghidra evidence

All records below refer to the ELF SHA-256 above and the Ghidra 12.1.4 analysis profile:

- `ev_277cf4f9ad86d82220380d88dee05e45f4a1edb31be05062138ee68d8b45e669` — Firehose `handle_verify` handler at `0xc240d68`.
- `ev_000cef77bd99a5857f3732cb97d0c2d4e5148274fd571815d4762441f37e75a4` — VIP digest-table signature/authentication branch at `0xc245484`.
- `ev_f23f7fc1897bb1719e912aa9c8acddf58a46b7fb6c9b0077607971e6e9aaf9bd` — VIP table state machine at `0xc24593c`.
- `ev_4acc14c7eb4d1b719e2919eda404fcf2e5132acffc26646779a5a8c6c9ae2075` — Firehose `program` handler at `0xc23e028`.
- `ev_f3d5afbc2fbf49c77f8c62087ce61fdf307fb1efe674416011cd0fb61cfe7177` — data hash verification helper at `0xc245790`.
- `ev_e516bd02e480f3b5a61df9202058f31b6082ede22bc08f7b90918bd17bc4f2c6` — USB receive and block-alignment helper at `0xc24605c`.
- `ev_46e4079d122408aa2cec9804b42b8db84ad081a134df12f9190ffbe35795a790` — VIP receive wrapper at `0xc246184`.
- `ev_b1de7f25669d398ba14c54848c46a133dc15058a764bb3b2cfc8a6275ca10cec` — VIP state transition helper at `0xc2458e0`.
- `ev_1c385132af6054a1efbda5ce239317bfc5e30c023f136a279b59400ac66e177e` — complete `handle_verify` routine, including the secure-boot fallback and signed-data branch at `0xc240d68`.
- `ev_6d5c11b281acd5017081032891c819a2914f76fe0fecffadae096c56b643d579` — signed-data verification path at `0xc241278`; the requested interior address `0xc2414b8` resolves to this procedure.

## Benchmark and storage-path audit

The loader contains a benchmark handler at `0xc23f244`. It parses the XML
flags `TestDigestPerformance`, `TestWritePerformance`, and
`TestReadPerformance`, with a default `trials` value of 10000. The read path
opens a storage handle through `0xc23dc24`, obtains device information through
the backend table used by `0xc243340`, and then calls the read wrapper
`0xc2431d8` repeatedly for increasing chunk sizes. The wrapper only prepares
the transfer, dispatches through `0xc24352c`, logs a read error, and closes the
transfer. No VIP or project-permission check is present in these functions.

This is a useful static observation but it is not an authorization bypass. The
storage-open routine `0xc242ff4` selects a physical-partition slot and calls an
indirect storage backend. It validates the storage type, slot, and partition
allocation, but does not establish that the Firehose command dispatcher will
allow the benchmark before `configure` or failed authentication. The storage
information helper `0xc243340` is also only an indirect backend call followed
by error logging.

The read/write dispatch at `0xc24352c` is an indirect branch through a table;
Ghidra could not recover the complete jump table or the runtime value of its
index. The read wrapper `0xc2431d8` and write wrapper `0xc243214` both reach
this dispatcher. Consequently, the absence of a gate in the wrappers does not
identify the selected backend or prove that it is reachable in the failed
authentication state.

The normal data-processing path provides an independent safety warning. The
handler at `0xc23e028` first requires the global `DAT_0c103140` state, opens
storage, reads device geometry, and then uses the data/auth state before its
processing loop. Its loop can call both `0xc243214` and `0xc2431d8`, followed by
the data-hash helper `0xc245790`. This is distinct from the benchmark handler,
but confirms that read and write backends are reused by protected paths and
that a wrapper-level read call does not imply authorization.

The configuration/hash-related path at `0xc23d878` also opens storage and
reads through `0xc2431d8` while computing a SHA-256 response. It is reached
from the command-processing layer, but the available static evidence does not
show that it is callable before the global initialization and authentication
state is established. The current indirect dispatcher analysis therefore
leaves command reachability and backend-table selection unresolved.

The follow-up analysis adds two constraints. The GPT initialization helper at
`0xc241fa8` first obtains storage information, derives the block-size and
capacity limits, stores them in the global GPT context (`DAT_0c103310`,
`DAT_0c103318`, `DAT_0c103328`, and `DAT_0c103338`), and then calls
`0xc242064(1, ..., 1)`. That helper performs a bounded single-sector read
through `0xc2431d8`, but it still depends on a successfully opened storage
handle and does not create an independent host-visible read command. The
benchmark therefore cannot be treated as a raw GPT read primitive merely
because its own function lacks a visible VIP test.

The benchmark's only observed code reference is an interior call site at
`0xc2966b0`; the available function inventory did not resolve that address to
a complete caller procedure. This leaves the XML command-to-handler gate
unresolved. There is consequently no static proof that `TestReadPerformance`
can be dispatched before `configure`, after a failed verification, or without
the loader's global initialization state. No runtime benchmark probe is
justified by the current evidence.

The benchmark warning string explicitly states that benchmark writes corrupt
the disk. `TestWritePerformance` remains prohibited. `fixgpt` is separately
write-capable and remains prohibited as well. No runtime benchmark probe was
sent because the static audit has not established a read-only pre-`configure`
entry point or a bounded single-read form; the previous live session failed at
`configure` before GPT access.

Additional Ghidra Evidence:

- `ev_ee346c7fc29fb78bc40bca0be3d63c56ec84341e207920c962cc0b317d91d82d` — `TestReadPerformance` string at `0xc22ba0e`.
- `ev_92750a52268486c626c7a4dccda352d53a0d210a39ea1d3bd89d27ff665fa4d3` — benchmark strings, including the disk-corruption warning.
- `ev_4ed6ea38bbade6eddf8c119c7660fc764b20e91ee4c107e3a57d3021c450a44c` — benchmark handler `0xc23f244`.
- `ev_62c5c12780d5a01f904817cd79151d627e5ed0f937fcf1df93df3cfd377a2e5a` — storage-open wrapper `0xc23dc24`.
- `ev_df46ed21598eac71bc95b49275fdb808693d06b8f342b77b2bfdebf32855ee38` — indirect storage dispatcher `0xc24352c`.
- `ev_38b3584079f60cddcc10cb1128de75585ac7777969f9db084bc05ea5c80e6903` — read wrapper `0xc2431d8`.
- `ev_bdd0d8c23a46e7e03175af3a4ce1707c9e6a8a607b7e298b3b817c904ac9a5a0` — write wrapper `0xc243214`.
- `ev_57e7740635b1b5a46532fe6a057f9d0d101a3aef0b1a31d9d1432c5e997d60c9` — GPT initialization helper `0xc241fa8`, including storage-info setup and the bounded read helper call.
- `ev_6036c94865119f2f625103a57830b5ccb5c772d2f26b52b11420be76a24368ad` — bounded GPT read helper `0xc242064`.
- `ev_9b678dec4f7a6b4b76fcf453e9cda8deadb463dbba889f07309eed4220f50b7f` — read/write indirect dispatcher `0xc24352c`.
- `ev_86843af5e29fb6f8d97bfd202a7358c6b4d59804f3593f85a36145cd79a42104` — observed interior reference to benchmark handler at `0xc2966b0`; caller procedure unresolved.
