# Main Research Question: Can a Completely Bricked OPWWE251 Be Recovered Through EDL?

**Date:** 2026-11-09  
**Question:** Regardless of an individual device's condition, is there a recovery path for a bricked Watch 3 through 9008/EDL, or are two files missing?

> **Update (2026-12-18):** See [`edl_sw5100_constraints.md`](edl_sw5100_constraints.md)
> for the subsequent empirical SW5100 constraints: the D+/GND EDL cable shortcut is
> disabled in PBL (testpoints required), `fh_mcu.elf` is usable without VIP but
> hardcoded to `oplusreserve1`, and general EDL commands require OEM-signed VIP
> packets (`DigestsToSign_24965`). Some claims in this older report remain
> hypotheses; consult the latest EDL session and constraint documents.

---

## 1. State of knowledge — reconciled

Earlier reports in this repository presented two conflicting theories. The following is the **verified** interpretation intended to reconcile the measurements.

### The digest table is an allowlist of packages, not a list of tokens

`DigestsToSign_24965_all.bin.mbn` (4,880 B) contains 54 entries plus a chain of 4,442 entries, for **4,495 digests**. Most are SHA-256 digests of partitions or regions accepted by the programmer. **Two entries are hashes of blobs not present in any OFP:**

| Entry       | Value              | Interpretation                                                             |
| ----------- | ------------------ | -------------------------------------------------------------------------- |
| `digest[4]` | `445b937d…` (A.94) | SHA-256 of a **256 B blob** sent after `<verify>` = “packet 4” / `.verify` |
| `digest[8]` | `4672bd0f…`        | SHA-256 of a **1,024 B blob** = “packet 8” / signed CDT                    |

The source report proposes that this explains why the blobs cannot be forged (their hashes are pinned in the signed table), why they are absent from the OFP (the OFP contains an allowlist, not their payloads), why `edl 3.62` reports `failed with 3` (it does not know the protocol), and why “device-independent” may be inaccurate (bkerler/edl #439 describes `.verify` blobs as chip- and loader-specific).

The report says the user's statement that “two files are missing” was correct and acknowledges that its earlier claim that nothing needed to be obtained confused an allowlist digest with its payload.

---

## 2. Answer to the research question

### Can it be broken cryptographically? **NO.**

- Table: ECDSA P-384; `SHA-384(ROOT CA) = fdf004e3…` is fused in eFuse. The signing key is server-side.
- Blobs: their SHA-256 hashes are in the signed table, so their contents cannot be substituted even if the blobs are obtained.
- Programmer: a signed, encrypted container; the report says cryptanalysis found no way to patch it (see `edl_loader_crypto_analysis.md`).

### Can a stock, bricked watch be recovered? **YES — but not with what was tried.**

The report's central point is that stock recovery does not require the owner to perform the flash personally; someone must execute the correct sequence. It lists three possible routes:

### 2.1 Option A — another SW5100 device's `.verify` (lowest cost)

The report says `.verify` is specific to the chip and loader, but **not to an individual unit**. It claims that if another person with a working Watch 3 captures an OplusFlashTool session (using MITM or USBPcap), their 256 B blob will work on this watch when both use SW5100 and the same A.1xx loader.

On that premise, an OPPO account would not necessarily be required; another Watch 3 owner would need to run a session and share the blob. This is a claim in the source report, not a result established by this translation.

### 2.2 Option B — the owner's A.119/A.131 OFPs (not yet examined at the time)

The report says two OFPs, A.119 and A.131, had not yet been unpacked or compared. It proposes that their `DigestsToSign` tables might have different `digest[4]` values, or that one might use an older protocol without `.verify`.

It proposes comparing the tables with:

```bash
for d in A119 A131; do
  echo "=== $d ==="
  python3 -c "
import glob, hashlib
for f in sorted(glob.glob('$d/**/DigestsToSign_*_all.bin.mbn', recursive=True)):
    b = open(f,'rb').read()
    print(f.split('/')[-1])
    print('  sha256  :', hashlib.sha256(b).hexdigest()[:16], ' size:', len(b))
    print('  digest[4]:', b[0xa8+4*32:0xa8+5*32].hex())
    print('  digest[8]:', b[0xa8+8*32:0xa8+9*32].hex())
    print('  header  :', b[:16].hex())
"
done
```

The source suggests that a changed `digest[4]` would support a per-firmware blob; an unchanged value might mean it is constant for SW5100; and a table size other than 4,880 B might indicate a different protocol. These are hypotheses, not conclusions established here.

### 2.3 Option C — OPPO service (guaranteed, paid)

The report describes this as a mainboard replacement rather than a reflash. It says this works but costs money.

---

## 3. Realistic assessment of the odds

| Route                             | Chance (as assessed by the source) | Cost                      | Time                            |
| --------------------------------- | ---------------------------------- | ------------------------- | ------------------------------- |
| Another Watch 3 owner's `.verify` | **High**                           | 0                         | Days to weeks (finding someone) |
| A.119/A.131 use another protocol  | **Unknown** — quick comparison     | 0                         | Immediate                       |
| OPPO service                      | 100%                               | Approximately a mainboard | Weeks                           |

The report reframes the question: breaking the cryptography may be unnecessary if a blob can be obtained from another SW5100. It claims the blob is per (chip, loader), not per unit.

---

## 4. Things the report says are not worth doing

- Do not look for a “VIP CVE”; the report says none is publicly known.
- Do not decrypt the loaders; see `edl_loader_crypto_analysis.md`.
- Do not rely on a leaked bundle: the report says it checked `temblast.com/ref/loaders.htm` (235 KB catalogue) and found no `1a50e1`, `SW5100`, `SWP5100`, or `monaco` entries.
- Do not expect `edl 3.62` to work; the report says it lacks VIP support.

## 5. Suggested actions in the source report

- Compare A.119 and A.131.
- Find a Watch 3 owner on the same build who can capture one authorized session.
- Use PR #829 (`--vip --vip-digest --vip-sign`) instead of `edl 3.62`.
- If none of these work, contact service.

## Translation note

This translation preserves the original report's claims. Later investigation and live testing documented in `edl_readonly_session_2026-12-09.md` leave important details about VIP packet names, protocol behavior, and PR #829 compatibility unresolved. Consult that report and `edl_vip_external_post_verification.md` before treating older claims as established facts.
