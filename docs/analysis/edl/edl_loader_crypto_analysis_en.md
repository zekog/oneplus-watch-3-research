# Path ③ — Are EDL Loaders Encrypted? Cryptographic Analysis

**Date:** 2026-11-09  
**Goal:** Check whether `prog_firehose_*.elf` files from the OFP can be decrypted using a key from XBL.  
**Result:** **Hypothesis rejected** — these files are not an encrypted loader, though the analysis produced one useful new fact.

---

## 1. Measurements

### 1.1 It is not compression

There are no zlib/gzip/xz/lzma/bzip2/lz4 headers at the beginning. The same 16-byte block occurs **2,787 times over a distance up to `0x82ff0`**; no compression dictionary reaches 500 KB backward.

### 1.2 Statistically, it resembles ciphertext

```text
loader chi-square      = 69,320.8   (df=255)
AES-ECB chi-square     = 67,883.9   (control)
entropy                = 7.9305
unique bytes           = 256/256
```

Statistically, the loader is **indistinguishable from AES-ECB**. This corroborates the earlier `entropy 7.93` observation in `cve_2026_25262_analysis.md`.

### 1.3 But the block distribution contradicts ECB

```text
identical blocks (a vs b):  4.9%
completely different (16 B): 89.4%
partially different:         5.7%
```

For pure ECB, nearly 100% of blocks should be either identical or completely different. Here, 5.7% fall in between.

### 1.4 The blocks differ by exactly one byte

```text
0x3a0 : e4743035 fd 9a2f17 0e835546 84690aad
0x1000: e4743035 fb 9a2f17 0e835546 84690aad
                    ^^ only byte 4 differs
```

In AES-ECB, changing one plaintext byte causes an avalanche affecting roughly 50% of the ciphertext bytes. Here, **exactly one byte** changes. This rules out ECB and any block cipher with an avalanche effect.

The values of byte 4 in “block A” are `fd` × 2,787, `fc` × 2, `fb` × 1, and `e5` × 1 — so this is a **counter**, not ciphertext.

### 1.5 A keystream derived from the ELF header does not fit

```text
known ELF64 plaintext : 7f454c4602010100 0000000000000000 0200b70001000000
ciphertext            : 982a75029d8e0e51 f0ed006679d12ddd ccd646dc6c2bb577
keystream             : e76f39449f8f0f51 f0ed006679d12ddd ced6f1dc6d2bb577
```

Repeating the keystream with a period of 16 and XORing it with the whole file leaves the entropy at **7.925**; it still looks like ciphertext and contains no strings. This is not simple XOR with a short period.

### 1.6 There are no shared fragments with the plaintext image

`prog_firehose_ddr.elf` (573,440 B) versus `xbl_embed_devprg.elf` (163,840 B): **zero shared 32-byte fragments**. These are **not the same image**.

---

## 2. Why the hypothesis in §B3 fails

The assumption was: “XBL contains a plain ELF at `0x279000`; if the loaders are encrypted with the same key, that key must be in XBL and they can be decrypted.” There were three errors in that assumption:

1. **`xbl_embed_devprg.elf` is not Firehose.** `firehose_search/REPORT.md` and `fhloaderparse_xbl.log` identify it as **XBLRamDump** (`XBLRamDump.dll`, entry `0xC353000`), implementing the **Sahara memory-dump** protocol. It is a different program, format, and purpose.
2. **The loaders have a different structure from ELF.** There are no shared fragments, no ELF header even after XOR, and the entropy resembles ciphertext, but blocks differ by a single byte. These are **not encrypted ELF files**, but a **container or patched image**.
3. **`md_encr_key_aes.BIN` in XBL is not the key for the loaders.** These are names of files XBL **loads from a partition** (`md_encr_key_aes.BIN`, `md_encr_key_iv.BIN`, `md_encr_key_mac.BIN`) for **modem metadata encryption**. The key itself is not in XBL.

### 2.1 What the files probably are

Most likely they are a **QC devprg container**: a binary with an encrypted section and an **explicit counter/structure** in the “A” regions (runs up to 14,800 B). The “A” regions are not data but **padding** — a counter pattern every 16 bytes. This fits 140 pages × 4 KiB = 560 KiB and entropy regions of 4.0–5.5 at page boundaries.

**Consequence:** there is no “key to extract,” because this is not a single ciphertext to decrypt. It is a closed, signed vendor container.

---

## 3. What remains as a practical route

Although §B3 was rejected, one observation became stronger.

### 3.1 A.1xx loaders are “new,” so B2 (an old vulnerable programmer) also appears unlikely

Issue #439 says “free off-VIP” was a bug in an **old** `prog_firehose_sm8550_ddr.elf`, fixed in newer versions. The loaders here come from A.1xx, have ciphertext-like statistics, and use a container format — suggesting they are **post-fix**. That is consistent with `Verifying signature failed with 3` instead of `verify passed`.

### 3.2 The key remaining route: a leak would need to include SW5100

Since the loader cannot be decrypted, the report lists these routes:

1. Check whether the November 2025 leaked bundle contains `1a50e1` / `SW5100` (see `edl_bypass_audit.md` §B1).
2. Find an older, unpatched SW5100 loader in an earlier OFP/OTA.
3. Use OPPO service (described as the only guaranteed option).

### 3.3 A useful fact for testing route B2

The “free off-VIP” bug requires an **old loader**. Since these loaders are newer, there is no point in trying `getsigndata → verify → --signeddigests` with the current files; it is likely a waste of time. Instead, find an SW5100 loader from an **earlier** build.

---

## 4. Conclusion

| Hypothesis                                       | Result                                                                    |
| ------------------------------------------------ | ------------------------------------------------------------------------- |
| Loaders are AES-ECB with the key in XBL          | **REJECTED** — blocks differ by one byte; no avalanche                    |
| Loaders are compressed                           | **REJECTED** — no headers; 2,787 repeated blocks over 500 KB              |
| Loaders use simple short-period XOR              | **REJECTED** — a period of 16 does not produce plaintext                  |
| `xbl_embed_devprg.elf` is Firehose               | **REJECTED** — it is XBLRamDump (Sahara dump)                             |
| `md_encr_key_aes.BIN` is the loader key          | **REJECTED** — it is modem metadata encryption; the key is on a partition |
| A.1xx loaders are patched against “free off-VIP” | **CONFIRMED** in the source report, consistent with the observed error    |

**Path ③ is closed.** There is no key to extract: these loaders are closed vendor containers, not individual ciphertexts.

The report says two routes remain: check whether the November 2025 leak covers SW5100, or find an older SW5100 loader. OPPO service is another option.
