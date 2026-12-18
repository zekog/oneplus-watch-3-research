# Verification of an External EDL/VIP Post (OWWE251) Against Local Artifacts

**Date:** 2026-11-08  
**Context:** An external post describes a full EDL teardown for OPWWE251. This report checks its figures and claims against `/home/zek/Pobrane/OWWE251_extracted` (one OFP, `Project="24900"`, `Version=OWWE251_M55C0_2501152224`).

---

## 1. Claims confirmed byte for byte

| Claim from the post                                                                                                               | Verification                                                                                  |
| --------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `DigestsToSign_24965_all.bin.mbn` = 4,880 B = 168-byte header + 1,728-byte payload + 104-byte signature + 2,880-byte certificates | **CONFIRMED:** `0xa8=168`, `0x6c0=1728`, `0x68=104`, `0xb40=2880`, total `0x1310=4880`        |
| Header is 168 B, payload is 1,728 B                                                                                               | **CONFIRMED**                                                                                 |
| `ChainedTableOfDigests_24965_*.bin` contains 8,192-byte hash-linked chunks                                                        | **CONFIRMED:** `len = 1 + 17·8192 + 107·32 = 142689`                                          |
| Chain: 17 chunks × 256 slots, last slot is the link                                                                               | **CONFIRMED:** for k=0..15, `chunk[k][-32:] == sha256(chunk[k+1])` — 16/16                    |
| A.94 total = **4,495 digests** = 53 + 17×255 + 107                                                                                | **CONFIRMED exactly:** `17·255+107 = 4442`, `+53 = 4495`                                      |
| `digest[53]` links to the first chained chunk                                                                                     | **CONFIRMED:** `entry[53] == sha256(chained[0:8192])` (excluding the 1-byte header)           |
| Certificate chain is “OPPO ROOT CA”                                                                                               | **CONFIRMED:** `leaf(SecTools) ← OPPO Attestation CA ← OPPO ROOT CA`; root is self-signed     |
| `PK_HASH fdf004e3…` and Secure Boot fused                                                                                         | **CONFIRMED:** `SHA-384(DER ROOT CA) = fdf004e3…d8ad7384e7`                                   |
| `445b937d…` and `4672bd0f…` are present in the signed table                                                                       | **CONFIRMED:** raw 32-byte values occur in `DigestsToSign_24965_all.bin.mbn` (and only there) |
| `ProFile` `sha256` for CDT = `4672bd0f…`                                                                                          | **CONFIRMED**                                                                                 |

**Conclusion:** the post is precise. Its verifiable figures are reproducible and match the measurements byte for byte.

---

## 2. Where the previous correction was wrong

In `edl_vip_packets_correction.md` §7, the author said “packet 8 is just the SHA-256 of the CDT payload from the OFP, so nothing needs to be obtained.” **That was wrong.**

```text
sha256(oppo24965.bin)       = 9fd4b3a21869662175c8fa99742b3a4616d440bd…
ProFile / digest[8]         = 4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82
equal                       = False
```

The post is right: `4672bd0f…` is **not** the hash of `oppo24965.bin`. The checked variants did not produce it:

| Candidate                                      | Result                                    |
| ---------------------------------------------- | ----------------------------------------- |
| Raw `oppo24965.bin`                            | `9fd4b3a2…` ✗                             |
| Padded with `0x00` to 1,024 / 2,048 / 4,096    | `40d7d428…` / `e69ccb77…` / `f79481f2…` ✗ |
| Padded with `0xff` to 1,024 / 2,048 / 4,096    | `9ed729ec…` / `8d445c15…` / `bea106a5…` ✗ |
| `chained[:1024]`, `DigestsToSign[:1024]`       | ✗                                         |
| 1,024-byte sliding window across all OFP files | **No match**                              |

`ProFile.xml` also argues against this being a content hash: for CDT it declares `num_partition_sectors="4"` (2,048 B), `SizeInByteInSrc="792"` (792 B file), and a `sha256` value that cannot be calculated from either. `sha_file_match=False` also occurs for `xbl.elf`, `tz.mbn`, `super.img`, and others. Thus the `sha256` field in `ProFile` is **not a file hash**; it is a value copied from the signed table. This matches the external post.

### Where the correction was right

`445b937d…` occurs **only** in the `_all` variant, not in the four `persist_*` variants. This remains true and suggests dependence on the set of partitions being flashed. The post does not contradict this: it says packet 4 is per-firmware (A.94 = `445b937d`, A.108 = `6d56a50f`, A.131 = `37fe070e`). This is consistent with the `_all` variant in this OFP coming from A.94 and the `persist_*` variants from a different set.

### Claims beyond what could be confirmed

- `6d56a50f…` (A.108) and `37fe070e…` (A.131) do **not appear** in the available artifacts. This does not contradict the post: only one OFP (build dated 2025-01-15) was available, not A.108 or A.131.
- “4,233/4,235 byte-reproducible” could not be verified without the pipeline, although 4,235 and the `packets0..4234` structure are internally consistent with 4,495 digests.

---

## 3. Correction to `edl_vip_packets_correction.md`

Sections 1–6 of that report remain valid for the signature, certificate chain, and PK_HASH. **Section 7.2 is wrong about packet 8** and needs this correction:

- ~~“`4672bd0f…` (packet 8) is the ordinary SHA-256 of the CDT payload”~~ → **WRONG**. `sha256(oppo24965.bin) = 9fd4b3a2…` ≠ `4672bd0f…`. No 1,024-byte blob with that hash occurs in the OFP (checked with a sliding window over all files).
- Conclusion: **packet 8 is a separate blob absent from the OFP**, as the post claims, contrary to §7.2.

What remains true from §7.2: `445b937d…` and `4672bd0f…` are present as bytes in the signed digest table. That does not mean their corresponding **payloads** are in the OFP. The digests are in the table; the payloads are absent.

---

## 4. Implications for device recovery

The post is consistent with the artifacts, and its conclusion is stronger than the earlier report:

1. **The report says flashing is impossible without OPPO service files.** Both missing items (packets 4 and 8) occur before the first destructive packet, so the pipeline would stop safely, but would not write anything.
2. **The post says they are device-independent.** The tables are per project (`24965` / `24966` in one OFP), not per individual unit; it claims one set unlocks all Watch 3 units.
3. **The post says packet 8 is firmware-independent** (`4672bd0f…` across builds), while packet 4 is per-firmware.
4. **An OPPO service account is said to be required** to generate both blobs, or alternatively a capture/leak from a real session. The report says they cannot be calculated from public data because the signature uses an ECDSA P-384 server private key that is not public. It notes that `nv_ecdsa.pub` in OplusFlashTool is **not** the table's leaf key; their P-384 points differ.

These are claims recorded from the source post/report. Later evidence and the 2026-12-09 live session leave some details unresolved; see `edl_readonly_session_2026-12-09.md`.

---

## 5. One claim in the post that can be clarified

The post says: _“qdl (bkerler) handles the OPPO VIP table correctly. We added one directive `W <path>`.”_ This is consistent with public PR #829 (VIP digest-table handshake: `--vip --vip-digest --vip-sign`). PR #829 does **not** support the “command-hash” variant, while `digest[0] = 720bb4fb…` (the `configure` hash) suggests that variant is used on this device. The author's pipeline must therefore do more than PR #829; the report says it would be useful to ask how it handles `configure` matching.

An attempt to reproduce `configure` from `digest[0]` tested 806,400 combinations of attributes, orderings, and XML wrappers and found no match. The report treats this as an unresolved formatting/parameter issue.

---

## 6. Final status (as recorded in the source report)

| Question                                        | Answer in source report                                                                               |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Is the post credible?                           | **YES** — all verifiable figures match byte for byte                                                  |
| Is packet 8 in the OFP?                         | **NO** — `sha256(oppo24965.bin)=9fd4b3a2…` ≠ `4672bd0f…`; no 1,024-byte blob with that hash was found |
| Is packet 4 in the OFP?                         | **NO** as a payload; only its digest is in the signed table                                           |
| Is an OPPO account required?                    | **YES**, according to the source report, or a capture from a real session                             |
| Was the previous correction wrong?              | **YES**, in §7.2 on packet 8                                                                          |
| Do the post's details bypass the missing files? | **NO** — they provide structural detail, not the key                                                  |
