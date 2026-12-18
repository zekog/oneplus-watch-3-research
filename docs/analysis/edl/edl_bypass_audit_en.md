# Is There Any EDL/VIP Bypass for OPWWE251? — Route Audit

**Date:** 2026-11-09  
**Question:** “Is there no CVE, no bypass, absolutely nothing to get around this?”

The original report's short answer was that it had identified four possible routes not previously discussed, but that several promising-looking routes did not work. Part II later closes the loader-decryption route and introduces additional `.verify` hypotheses. Some claims were subsequently corrected in `edl_vip_packets_correction.md` and `edl_vip_external_post_verification.md`; see the live-session record for current observations.

---

## A. Routes the original report rejected

### A1. “Packet 8 is the CDT hash from the OFP” — rejected

```text
sha256(oppo24965.bin) = 9fd4b3a2…  ≠  4672bd0f… (packet 8)
```

The report said a 1,024-byte sliding-window search across 84 OFP files found no match. The later external-post verification likewise says the packet-8 payload was not found in the OFP.

### A2. “Padding to 8,192 fixes `Verifying signature failed with 3`” — doubtful

The signature covers a 1,896-byte prefix (`0xa8` header + `0x6c0` digests), so the report says zero-padding to 8,192 does not invalidate the signature. It reasons that padding alone is unlikely to explain error 3: if framing were the only issue, it expected a “label cannot be null” error instead. This is the report's interpretation, not a confirmed protocol diagnosis.

### A3. “Replace the table with our own” — rejected

The table is signed with ECDSA P-384; the report associates `SHA-384(ROOT CA) = fdf004e3…` with a value fused in the device's eFuse. Without OPPO's private key, it says a replacement acceptable table cannot be created.

### A4. CVE-2026-25302 — not an EDL bypass

The CVE concerns verification of non-ELF images in the boot chain (XBL/TZ `SecImgAuth`), not VIP. The report says it concerns loading `dspso.bin` / `NON-HLOS.bin` during boot, not writing through EDL. It therefore would not help with EDL, which runs before the normal boot chain.

---

## B. Routes the original report considered plausible

### B1. Firehose + Digest/Sign leak

The report describes a November 2025 leak of Qualcomm Firehose loaders and Digest/Sign files, and names `z4g7298d6b/OP_Flash_Tool`, `salokrwhite/OplusEdlTool`, and `stanley-fork/OP_Flash_Tool`. It cites this workflow from an XDA post:

```text
1. send programmer
2. send digest
3. <verify value="ping" EnableVip="1"/>
4. send sign file
5. after “INFO: verify passed” -> <sha256init Verbose="1"/>
6. read/write/erase operations use label= and filename=
```

The report says public device lists covered several Snapdragon phone SoCs but did not list SW5100 / monaco. It also cites bkerler/edl #426, which said there were no SDW5100/SWP5100 loaders at that time. The report had not found evidence that the later leak included wearable W5. It proposed checking the bundle for `*_1a50e1*` or `*SW5100*`.

### B2. “Free off-VIP” on older programmers

The report cites bkerler/edl #439 describing a “free off-VIP” vulnerability in an older `prog_firehose_sm8550_ddr.elf`, fixed in newer versions. The documented sequence was `getsigndata` → `verify` → `--signeddigests=<anything>` → `sha256init`, with verification reportedly passing without a real signature on a vulnerable programmer.

The report says the three stock loaders (`ddr`, `fwupdate`, `mcuupdate_bes`) have entropy 7.93–7.99, no ELF magic, and no strings, and come from A.1xx. It inferred they were probably post-fix, consistent with the error observed at that time. This does not establish vulnerability or patch status for every loader build.

### B3. Plaintext devprg embedded in XBL — later closed

The initial report found an unencrypted ELF at XBL offset `0x279000` (`xbl_embed_devprg.elf`, 163,840 B, AArch64, entry `0x0c353000`) and initially described it as an embedded programmer / Sahara agent. XOR comparisons of three encrypted programmers showed 1,637 identical 16-byte blocks between `ddr` and `fwupdate`, plus a common 24-byte prefix with differences at `+0x18`. The initial hypothesis was deterministic encryption using a key in XBL/PBL.

The report called this a research lead, not an immediate bypass. **Part II later rejects the decryption hypothesis:** the embedded image is XBLRamDump, not Firehose; the loader structures do not support the proposed simple decryption model. See `edl_loader_crypto_analysis.md`.

### B4. Compare the A.119 and A.131 OFPs

At the time, the author had only one OFP (`Project="24900"`, build dated 2025-01-15) and had not compared the other tables. The report proposed:

```bash
python3 -c "
import glob,hashlib
for f in sorted(glob.glob('DigestsToSign_*_all.bin.mbn')):
    d=open(f,'rb').read()
    print(f, hashlib.sha256(d).hexdigest()[:16], 'digest[4]=',d[0xa8+128:0xa8+160].hex()[:16])
"
```

It said differing `digest[4]` values would support a per-firmware packet-4 hypothesis, while equal values would challenge it. Later evidence in `edl_vip_external_post_verification.md` still notes that the available local OFP set did not include A.108 or A.131; treat this as a proposed comparison, not a completed result.

### B5. OSIG as a second authorization layer

The report cites a 2026-09 LinkedIn post about a second layer after VIP on SM8850, mentioning strings `devprg_svip_check_permission`, `AUTH_INTRANET`, `AUTH_INTERNET`, `OSIG`, ProjectWrite/ProjectRead/DigestWrite/DigestRead rights, and a nonce/challenge signed by OPPO's server and verified with an RSA public key in the programmer.

The author searched `xbl.elf` and `tz.mbn` and said those strings were absent (apart from generic MMU “Permission fault” strings in XBL). The report inferred that SW5100 might not have the OSIG layer. Absence of these strings is not proof that no such layer exists.

---

## C. Summary of routes in the initial report

| Route                                    | Initial status                                                |
| ---------------------------------------- | ------------------------------------------------------------- |
| CVE / cryptographic bypass of the table  | Said to be unavailable                                        |
| B1. Leaked Digest+Sign for SW5100        | Worth checking                                                |
| B2. Older vulnerable programmer          | Considered unlikely for the observed A.1xx loaders            |
| B3. Decrypt loaders using a key from XBL | Initially called plausible and unresearched; later **closed** |
| B4. Compare A.119 and A.131 tables       | Unresolved in the report                                      |
| B5. OSIG second layer                    | Speculated not to be present on SW5100                        |

The report's answer was that there were free checks and a research lead, but no ready bypass; it also said CVE-2026-25302 was not an EDL bypass.

---

## D. Follow-up checks proposed at the time

The original report suggested comparing A.119/A.131 tables, searching the leaked tools for `1a50e1` / `SW5100` / `SWP5100` / `monaco`, and analyzing the embedded XBL image. These were proposals in the historical report, not instructions validated by the later live session.

---

# Part II — Route ③ investigated; result and a new lead

**Date:** 2026-11-09 (continuation)

## 5. Route ③ (key in XBL) — closed

The companion crypto analysis reports:

| Test                                 | Result in source report                                   |
| ------------------------------------ | --------------------------------------------------------- |
| Loaders are compression?             | No — no headers; repeated block pattern over 500 KB       |
| Loaders are AES-ECB?                 | **No** — blocks differ by one byte; no avalanche          |
| Loaders are periodic XOR?            | No — period 16 does not produce plaintext (entropy 7.925) |
| `xbl_embed_devprg.elf` is Firehose?  | **No** — XBLRamDump (Sahara dump)                         |
| `md_encr_key_aes.BIN` is loader key? | **No** — modem metadata encryption; key is on a partition |

The report concludes that the loaders are closed vendor containers, not a single ciphertext with an extractable key.

---

## 6. “New lead” in the historical report: `.verify` from OPPO's server

The report cites public sources (bkerler/edl #439, ezdiy/edl, XDA) for a VIP sequence it said could explain `Verifying signature failed with 3`:

```text
1. QSaharaServer -s 13:prog_firehose_ddr.elf      (loader)
2. digest table (DigestsToSign_*.bin.mbn)
3. <verify value="ping" EnableVip="1"/>
4. sign blob (256 B, padded to 4096)              (called packet 4 / .verify)
5. “INFO: verify passed”
6. <sha256init Verbose="1"/>
7. read/write/erase with label=
```

### 6.1 The report's claim about `edl 3.62`

It quotes the bkerler/edl README as saying “VIP is not yet supported” and claims that `edl` sends `configure` instead of a digest table, causing cryptographic rejection and error 3. It suggests the error might reflect missing VIP support in the tool rather than missing files. Later work must be consulted for actual compatibility and observed behavior.

### 6.2 The report's `.verify` size and identity claims

It cites a 256-byte `.verify` file from issue #439 and distinguishes it from the 4,880/8,192-byte digest table. It also treats packet 8 (1,024 B) and `.verify` (256 B, said to come from `/api/tools/sign`) as separate items. The report says the cited verify blobs are chip- and loader-specific, then infers that SW5100 needs its own blob.

### 6.3 Proposed acquisition methods in the source

The historical report lists MITM inspection of `/api/tools/sign` and USBPcap capture as possible ways to observe a service session. It says the blob appears in `encrypt` / `signedDataStr` or in a USB packet after `verify`. These descriptions are unverified hypotheses for the OPWWE251 session; see `edl_how_to_capture_blobs_en.md` for the original proposal and its limitations.

### 6.4 Challenge binding

The report quotes a claim that an `encrypt` field might be reusable on vulnerable loaders due to broken binding to a signdata challenge, while other loaders require retrieval from OPPO's servers. It therefore hypothesizes one capture might be reusable on some builds. This has not been established for SW5100.

---

## 7. Updated route table in the original report

| Route                                  | Status recorded then                                                  |
| -------------------------------------- | --------------------------------------------------------------------- |
| ③ Encryption key in XBL                | **Closed** — loaders not a simple ciphertext                          |
| ⑦ `.verify` via MITM `/api/tools/sign` | New lead in that report; chip/loader-specific, potentially obtainable |
| ⑧ `edl` PR #829 instead of 3.62        | New lead; error 3 might be tool-related                               |
| ① Leaked bundle                        | Still worth checking for `1a50e1`                                     |

## 8. Proposed next steps in that historical report

The report suggested trying PR #829 with the digest table, then investigating `.verify` if error 3 remained, and checking leaked bundles for SW5100. These are historical proposals. The later 2026-12-09 report records a real read-only attempt, a Firehose/configure failure, no GPT read, and no storage writes. It does not validate all these proposed routes.

**Current interpretation:** do not treat this audit's early “bypass” hypotheses as verified. For the later corrections and direct device observations, see `edl_vip_external_post_verification_en.md`, `edl_vip_packets_correction_en.md`, `edl_readonly_test_runbook.md`, and `edl_readonly_session_2026-12-09.md`.
