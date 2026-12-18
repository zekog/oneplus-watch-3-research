# VIP / “Packet 4 and 8” — Analysis (with §7.2 superseded below)

**Date:** 2026-11-08  
**Scope:** `edl_complete_analysis.md` says two “elusive” packets are needed for EDL: **4 (flash-sign)** and **8 (signed CDT / OSIG)**. The initial sections below argued that both were already in the OFP and were not authorization tokens. Later sections correct parts of that interpretation; §8 explicitly supersedes §7.2.

---

## 1. What `DigestsToSign_24965_all.bin.mbn` contains

The 4,880-byte OFP file is a **signed VIP digest table**, the artifact the Firehose programmer calls “the signed table.” Format (little-endian):

| Offset    | Size            | Content                                          |
| --------- | --------------- | ------------------------------------------------ |
| `0x000`   | `0x0a8` (168)   | Header (magic/version/counts)                    |
| `0x0a8`   | `0x6c0` (1,728) | **54 SHA-256 digests**                           |
| `0x768`   | `0x068` (104)   | ECDSA P-384 signature (DER, 103 B + 1 B padding) |
| `0x7d0`   | `0xb40` (2,880) | Chain of 3 X.509 certificates                    |
| **Total** | **4,880**       | `0x1310`                                         |

Fields: `+0x14 = 0x6c0` digest-block size, `+0x1c = 0x68` signature size, `+0x24 = 0xb40` certificate size, `+0x38 = 3` certificate count, and `+0x50 = 0x9005` type/algorithm (P-384).

### Signature and device trust anchor

The signature covers **header + 54 digests = 1,896 B** (`0xa8 + 0x6c0`) and uses **ECDSA P-384 (SHA-384)**:

```text
leaf  (C=US,ST=California,O=SecTools,L=San Diego)
   ← OPPO Attestation CA  ("General OPPO ${project} attestation CA")
   ← OPPO ROOT CA         ("General OPPO ${project} Root CA", Shenzhen)
```

The report says both certificate-chain links validate (`CHAIN OK`) and the root is self-signed.

**Identity evidence cited:** `SHA-384(DER ROOT CA)` = `fdf004e36bc379e92fbc82c59c79d8318d944dbd2b70d248910d64ba88d878840ab9178fa3e6b101796ea0d8ad7384e7`, matching the device's Sahara-reported `PK_HASH` (`fdf004e3…ad7384e7`). The report interprets this as evidence that the table is signed by a key whose hash is fused in this device and that the table is intended for it.

All 10 variants (`{24965,24966} × {all, persist_no_userdata_no, …}`) reportedly verify independently.

---

## 2. Where “packet 4” and “packet 8” came from

The repository identified two hexadecimal values and matched them to digest-table entries:

| Value                                                 | Location reported          |
| ----------------------------------------------------- | -------------------------- |
| `445b937d961b24639d3faf8003631b32…` (“A.94 packet 4”) | `digest[4]` in `24965_all` |
| `4672bd0f78688267e0e581520f1fcaed…` (“packet 8 OSIG”) | `digest[8]` in `24965_all` |

They are entries #4 and #8 in the same digest table, rather than separate signed tables. The initial analysis associated entry #8 with CDT (`oppo24965.bin`, 792 B, 4 sectors), based on this `ProFile.xml` value:

```xml
<program filename="oppo24965.bin" label="CDT" num_partition_sectors="4"
         sha256="4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82" />
```

However, `sha256(oppo24965.bin)` is `9fd4b3a2…`, not `4672bd0f…`. The later correction establishes that `ProFile.xml` copies the digest-table value; it is not necessarily the payload's file hash.

### Entry #0 and the “command-hash” interpretation

`digest[0] = 720bb4fb06a3b790ae0259cf0560ba01455b6a82b59254e83a00bdb7b0804d21`. The report notes that the same value appears in public bkerler/edl issue #439 as the expected hash when the host sends a `configure` command that does not match the image. The initial report inferred that the table includes hashes of Firehose commands/regions rather than authorization tokens. This does not, by itself, establish the meaning or origin of every entry.

---

## 3. Why the programmer reported `Verifying signature failed with 3`

The initial analysis observed that 4,880 is not a multiple of 4,096 and rounds up to 8,192:

```text
firehose - INFO: VIP is enabled, receiving the signed table of size 8192
```

It proposed that the programmer expects an 8,192-byte table and that `edl 3.62` might send only 4,880 bytes or fail to send the digest table because VIP was not implemented. Since the signature covers the 1,896-byte prefix, the report reasoned that zero-padding to 8,192 would not invalidate it. This was an interpretation, not a demonstrated fix for error 3.

---

## 4. Initial practical conclusions

The initial report claimed that packet 4 and packet 8 were already represented by the original table and proposed using PR #829 with the table padded to 8,192 B and `label="<partition>"` on read/write/erase operations. It said `edl 3.62` did not implement this and therefore error 3 was expected. Later evidence below corrects the claim that the relevant payloads were present.

---

## 5. Questions the initial analysis left open

- **Digest definitions:** 54 entries were present, but the report could reproduce only `digest[10] = sha256(gpt_main2.bin)` and an association between `digest[8]` and CDT via XML. The rest were not simple file hashes or padded-file hashes; GPT ranges or normalized images were proposed.
- **Why `_all` has `445b937d…`:** the report compared claimed A.94/A.131 values but had only one OFP; build labels or cross-build sharing were uncertain.
- **Whether 8,192 is `MaxDigestTableSizeInBytes`:** the size fit the rounded table length, but required confirmation on hardware.

---

## 6. Artifacts

| File                                | Meaning                                                          |
| ----------------------------------- | ---------------------------------------------------------------- |
| `DigestsToSign_24965_all.bin.mbn`   | Signed VIP table (4,880 B) — “signed table”                      |
| `ChainedTableOfDigests_24965_*.bin` | Chained digest table (separate mechanism)                        |
| `oppo24965.bin`                     | CDT partition content (792 B)                                    |
| `ProFile.xml`                       | Maps labels to files and carries a `sha256` value from the table |

---

## 7. Correction to the correction — evidence versus hypothesis

Sections 1–5 contain observations, but one inference was too strong.

### 7.1 Reproducible facts recorded

| Claim                                                                                   | Status in source report                                    |
| --------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| `DigestsToSign_*.bin.mbn` (4,880 B) has a valid ECDSA P-384 / SHA-384 signature         | **Evidence** — cryptographic verification, all 10 variants |
| Chain `leaf ← Attestation CA ← ROOT CA`, self-signed root                               | **Evidence**                                               |
| `SHA-384(DER ROOT CA)` = `fdf004e3…ad7384e7` = device `PK_HASH`                         | **Evidence** (trust-anchor identity)                       |
| `445b937d…` = `digest[4]`; `4672bd0f…` = `digest[8]` in `24965_all`                     | **Evidence** (position)                                    |
| `digest[8]` is listed for CDT in XML; `sha256(oppo24965.bin)=9fd4b3a2…` differs         | **Evidence**                                               |
| `digest[0] = 720bb4fb…` matches a `configure` hash in bkerler #439                      | **Evidence** of a match to that public log                 |
| 4,880 rounds to 8,192; programmer log says “signed table of size 8192”                  | **Evidence**                                               |
| Signature covers 1,896 B, so padding after that prefix does not change the signed bytes | **Evidence**                                               |
| `nv_ecdsa.pub` (P-384) is not the table's leaf key                                      | **Evidence** (different points)                            |

### 7.2 Where the report was mistaken — later superseded by §8

It said “packet 4 and 8 are table entries, so nothing needs to be obtained.” That was too strong.

- `4672bd0f…` is **not** the ordinary hash of the `CDT` payload. The four `persist_*` variants reportedly have `digest[8] = 327b17d6…`, while `_all` has `4672bd0f…`; `24965` and `24966` differ. The older report's suggestion that this agrees with “firmware-independent” was not established.
- `445b937d…` (packet 4) occurs only in `_all`, not in any of four `persist_*` variants. The report reasoned this may depend on the set of flashed partitions; it does **not** prove that OplusFlashTool needs no server authorization.
- `6d56a50f…` (“A.108”) and `37fe070e…` (“A.131”) were absent from the 10 inspected tables. The analysis had only one OFP (`OWWE251_extracted`, `Project="24900"`, `Version=OWWE251_M55C0_2501152224`, build dated 2025-01-15), not A.131.

### 7.3 Still unknown in the source report

1. Whether an A.131 table is accepted: signature validation may pass while the programmer compares digests with the current partition state.
2. Whether the 1,024-byte packet is related to padding the 792-byte CDT to 1,024; this was only a hypothesis.
3. Whether OCSM/WCSM provides anything beyond these files. The report notes VMProtect-protected functions `auth_exec_flash_sign`, `auth_exec_cdt_sign`, and `auth_exec_root_sign`, so static analysis did not establish whether signing is local or server-side. It hypothesizes that multiple signing mechanisms might be involved.

### 7.4 Practical conclusion at that stage

The report said the packet-8 interpretation might not require an account, while packet 4 and a possible NV signature might. It proposed comparing A.119 and A.131 tables, reviewing an OplusFlashTool session log, or making a hardware test. Later sections and the external-post verification revise these claims.

---

## 8. §7.2 superseded — packet 8 is not present in the OFP

> **Correction:** §7.2 contains an error. This section supersedes its claim about packet 8.

The earlier text said `4672bd0f…` was the ordinary hash of the CDT payload. **That is false.**

```text
sha256(oppo24965.bin) = 9fd4b3a21869662175c8fa99742b3a4616d440bd333be693225d74320a537eae
ProFile / digest[8]   = 4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82
equal                 = False
```

The report checked raw data; `0x00`/`0xff` padding to 1,024/2,048/4,096; `chained[:1024]`; `DigestsToSign[:1024]`; and a 1,024-byte sliding window across all OFP files. No match was found.

`ProFile.xml` gives CDT `num_partition_sectors="4"` (2,048 B) and `SizeInByteInSrc="792"` (792 B), yet its `sha256` is not derived from either. `sha_file_match=False` also occurs for `xbl.elf`, `tz.mbn`, `super.img`, `xbl_config.elf`, and others. The report concludes that `ProFile`'s `sha256` is a signed-table value, not a file hash.

**Corrected conclusion:** `4672bd0f…` is a digest in the VIP table, but the corresponding **1,024-byte payload was not found in the OFP**. Packet 8 is a separate absent blob, consistent with the external post and contrary to §7.2.

The values `445b937d…` and `4672bd0f…` are present in `DigestsToSign_24965_all.bin.mbn`; a digest in the table is not the same thing as its payload being present.

See `edl_vip_external_post_verification.md` for the byte-level comparison with the external post.
