# EDL / VIP — Consolidated Analysis (session 2026-12-14)

This document collects **everything**: findings, corrections, tests, tooling changes, open questions, and the plan.
It is not a replacement for git history — it is the local, readable state of knowledge. **Nothing has been committed or pushed.**

---

## 0. Metadata and legend

| Field             | Value                                                                                                                 |
| ----------------- | --------------------------------------------------------------------------------------------------------------------- |
| Device            | OnePlus Watch 3 (OPWWE251), SoC SW5100 "Atherton", project 24965                                                      |
| Goal              | **read-only** UFS access over Firehose (`printgpt`) as the AsteroidOS failsafe                                        |
| Programmer        | `/home/zek/Pobrane/elf1_xbl_15phdr.elf`, 573440 B                                                                     |
| Programmer sha256 | `3ee652754efaf7ef8f61ca0d68112aeb3a4f135212a045be43749db0231baa7d`                                                    |
| Status            | VIP not bypassed; no confirmed route; overflow audit in progress                                                      |
| Hard rule         | **ZERO write operations over EDL** (`program`, `erase`, `patch`, `fixgpt`, `setbootablestoragedrive`, raw UFS writes) |

Legend:

- **[F]** — fact verified in this session (readelf / objdump / hash / file structure).
- **[F\*]** — fact from the earlier session, not re-verified here (to confirm when convenient).
- **[C]** — conclusion inferred from facts.
- **[H]** — hypothesis, needs a test.
- **[?]** — unknown.
- **[K]** — correction invalidating an earlier finding.

---

## 1. TL;DR — eight points

1. **[F]** The OPW3 programmer is a **plaintext ELF64 AArch64 with no sections** (15 program headers). Therefore `objdump -d` on the ELF prints no code — only cutting the segment and using `objdump -b binary` works.
2. **[F]** The Watch 2 programmers (A117 and A125) are **encrypted**, **byte-identical**, and **573440 B — exactly the size of our plaintext**. [C] That is almost certainly the same file → the "another programmer without VIP" route is **closed**.
3. **[F]** Dispatch table: **25 commands**, va `0xc296608` (file `0x55608`), 16-byte entries `{name, handler}`, scan bound `0x190` (400 = 25×16).
4. **[F]** The real dispatcher `0xc23f550` looks the name up (`0xc26d16c`) and calls the handler via `blr`, passing **x0 = the XML document object**.
5. **[F]** `configure` (real body `0xc23c800`) writes into the struct at **`0xc101140`**: `+0` gate, `+16` flag, `+24` memory type, `+32` `MaxPayloadSize` (cap 1 MiB).
6. **[F]** `read` (real body `0xc23e840`) checks the gate `ldrb [0xc101140]`; value 0 → error.
7. **[K]** The earlier patch addresses (`0xc245f8c`, `0xc245f98`, `0xc23e2cc`) are **wrong**: the first two are inside SHA-256 code, and the gate is at `0xc23e85c` (`cbz` to `0xc23e860`/`0xc23e940`). `/tmp/prog_vip_skip.elf` is **invalid — do not use**.
8. **[F]** In the RX segment, the gate `0xc101140` is **only ever zeroed** (`0xc23f68c: strb wzr, [x8, #320]`) and **no non-zero store** was found in immediate form → an open contradiction (sections 4.10 and Q1).

---

## 2. Hardware, firmware, source files

### 2.1 Device in EDL mode — [F]

- VID:PID `05c6:9008`, product string `QUSB_BULK_CID:0435_SN:FCD8E6A2`.
- Serial: `4242073250` = `0xFCD8E6A2` (matches `edl_config.json`).
- USB port: `2-4`; `bMaxPower = 2 mA`; `bmAttributes = 0xa0`.
- `qcserial` holds `2-4:1.0` (libusb detaches it).
- Battery > 50% — the "dead battery" theory is **disproven** [F\*].
- ACL: `user:zek:rw-` on `/dev/bus/usb/002/044`; `/dev/ttyUSB0` has no ACL.
- **[F] `USBDEVFS_RESET` (ioctl `0x5514`) can wedge the target USB stack** → `error -71`, "unable to enumerate", the device disappears. Recovery only via a **physical replug**.
- "WARNING! power/level is deprecated" comes from the kernel, not our code (grep over edl is empty) [F\*].

### 2.2 OPW3 programmer — [F]

| Property        | Value                                                              |
| --------------- | ------------------------------------------------------------------ |
| File            | `/home/zek/Pobrane/elf1_xbl_15phdr.elf`                            |
| Size            | 573440 B (`0x8c000`)                                               |
| sha256          | `3ee652754efaf7ef8f61ca0d68112aeb3a4f135212a045be43749db0231baa7d` |
| Magic           | `7f 45 4c 46` (ELF)                                                |
| Class           | ELF64, little-endian, AArch64                                      |
| Type            | EXEC, `e_entry = 0xc2333d8`                                        |
| Sections        | **NONE** ("There are no sections in this file")                    |
| Program headers | 15                                                                 |

Segments (`readelf -lS`):

| File off  | VirtAddr     | FileSiz   | MemSiz     | Flags | Content / note                                 |
| --------- | ------------ | --------- | ---------- | ----- | ---------------------------------------------- |
| `0x2000`  | `0xc227000`  | `0x50fe4` | `0x50fe4`  | R E   | main RX code                                   |
| `0x53000` | `0xc223000`  | 0         | `0x3000`   | RW    | BSS                                            |
| `0x53000` | `0xc294000`  | `0x939c`  | `0x939c`   | RW    | data/strings + **dispatch table `0xc296608`**  |
| `0x5d000` | `0xc2b2000`  | 0         | `0x244e4`  | RW    | BSS                                            |
| `0x5d000` | `0xc219000`  | 0         | `0xa000`   | RW    | BSS                                            |
| `0x5d000` | `0x45e11000` | 0         | `0x219c80` | RW    | large BSS (Sahara strings live here)           |
| `0x5d000` | `0xc119000`  | `0x1b0c`  | `0x1b0c`   | R E   | **TEE stub segment**                           |
| `0x5f000` | `0xc11c000`  | 0         | 0          | R     | —                                              |
| `0x5f000` | `0xc11e000`  | 0         | `0x294`    | RW    | BSS                                            |
| `0x5f000` | `0xc100000`  | 0         | `0xd083`   | RW    | **BSS: config `0xc101140`, table `0xc101548`** |
| `0x5f000` | `0xc2da000`  | `0x34`    | `0x34`     | RWE   | —                                              |
| `0x5f034` | `0xc2da034`  | `0x4d64`  | `0x4d64`   | RWE   | —                                              |
| `0x64000` | `0xc351000`  | `0x28000` | `0x28000`  | R E   | code/data RX                                   |

**Main RX mapping: `va = file_offset + 0xc225000`** (for `file 0x2000…0x53000`).

Build banner string: `Binary build date: May 1 2023 @ 11:05:47` [F\*].

### 2.3 OFP 24965/24966 package — relevant files — [F] / [F\*]

| File                                   | Size            | Magic / note                                                             |
| -------------------------------------- | --------------- | ------------------------------------------------------------------------ |
| `prog_firehose_ddr.elf`                | 573440 B        | `98 2a 75 02 9d 8e 0e 51 f0 ed 00 66` = **encrypted container, not ELF** |
| `prog_firehose_ddr_fwupdate.elf`       | —               | same container family                                                    |
| `prog_firehose_ddr_mcuupdate_bes.elf`  | —               | same container family                                                    |
| `programmer.bin`                       | ~70604 B        | `fb 83 6e fa 9e 8f 0a 51 f0 ed 00 66` (different family)                 |
| `DigestsToSign_*.bin.mbn`              | 4880 B          | expected hash @ `0xa8`                                                   |
| `ChainedTableOfDigests_*`              | 129–143 KB      | contains the same hash in the middle                                     |
| `xbl.elf`                              | 2969600 B       | **plaintext ELF64**, sha `54ef1e98837abb677d10428b…`                     |
| `abl.elf`                              | 269744 B        | plaintext (W2: ELF32)                                                    |
| `boot.img`                             | 100663296 B     | boot image                                                               |
| `init_boot.img`                        | 8388608 B       | in workspace                                                             |
| `gpt_main0/2.bin`, `gpt_backup0/2.bin` | 17408 / 16896 B | GPT                                                                      |
| `rawprogram0/2.xml`, `patch0/2.xml`    | —               | flash descriptions                                                       |
| `ProFile.xml`, `edl_config.json`       | —               | configuration                                                            |

`edl_config.json` in workspace: `{"programmer": "/home/zek/Pobrane/elf1_xbl_15phdr.elf", "serial": 4242073250}` [F\*].

### 2.4 Watch 2 (A117 / A125) — comparison — [F]

> Actual paths: `/home/zek/Pobrane/opluswatch2/OWWE231-A117-extracted` and `…-A125-extracted`.
> The `/home/zek/Pobrane/OWWE231-…` paths given by the user ceased to exist during the session (moved).

| File                                  | A117                                                                                  | A125                                                            | OPW3                                                        | Conclusion                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ----------------------------------------------------------- | -------------------------------------------------------------- |
| `prog_firehose_ddr.elf`               | 573440 B, enc, sha `10e08deeb05628c6c3e25bc827f54b33fb2a4e512c017609cefd50c04be1f897` | **identical** (same sha)                                        | 573440 B, **plaintext**, sha `3ee65275…`                    | same programmer in both W2; size identical to our plaintext    |
| `programmer.bin`                      | 60832 B, `fb836efa9e8f0b51f0ed0066`, sha `4985d05a…`                                  | identical                                                       | different family/size                                       | side file                                                      |
| `prog_firehose_ddr_mcuupdate_bes.elf` | 552960 B, sha `b4aa5a61…`                                                             | identical                                                       | —                                                           | —                                                              |
| `xbl.elf`                             | 2969824 B, **plaintext ELF64**, sha `16c4fc6ca85eba93f7eb0e11…`                       | 2969824 B, **plaintext ELF64**, sha `fc45c62d1035a6c4aa9dfd19…` | 2969600 B, plaintext ELF64, sha `54ef1e98837abb677d10428b…` | **A117 ≠ A125** (different FW versions), both differ from OPW3 |
| `abl.elf`                             | 269744 B, ELF**32**                                                                   | 269744 B                                                        | —                                                           | UEFI/ABL 32-bit                                                |
| `DigestsToSign_*`                     | 4880 B                                                                                | 4880 B                                                          | 4880 B                                                      | same format                                                    |
| `ChainedTableOfDigests_*`             | 133–150 KB                                                                            | 136–150 KB                                                      | 129–143 KB                                                  | different sets                                                 |

**Most important conclusion:** [F] both W2 devices ship the **same** `prog_firehose_ddr.elf` (identical sha) despite different `xbl.elf`. [C] The programmer is shared across firmware versions and — given the identical size with our plaintext — is probably exactly the same binary programmer. Therefore **there is no "clean" W2 programmer to use**.

**New, valuable observation:** `xbl.elf` of **both** W2 and OPW3 are **plaintext** → the Saharan image validation / VIP logic can be compared without a decompiler (objdump works on those ELFs, either natively if they have sections or via segment extraction). This is a separate, cheap route (section 8.E).

---

## 3. Analysis methodology (and why the earlier addresses were wrong)

### 3.1 objdump does not work "normally" on this ELF — [F]

`readelf -lS` states plainly: **"There are no sections in this file"**. Hence:

```
aarch64-linux-gnu-objdump -d --start-address=... --stop-address=... elf1_xbl_15phdr.elf
```

prints only the file-format header and **zero instructions**.

The working method (used in this session):

```
dd if=/home/zek/Pobrane/elf1_xbl_15phdr.elf of=/tmp/rx.bin \
   bs=1 skip=$((0x2000)) count=$((0x51000)) status=none
aarch64-linux-gnu-objdump -D -b binary -m aarch64 -M reg-names-raw \
   --adjust-vma=0xc225000 /tmp/rx.bin > /tmp/rx2.asm
```

Result: **82235 lines**, addresses consistent with va (because `va = off + 0xc225000`).

### 3.2 String xref reconstruction — [F]

The script `/tmp/xref.py` reads `/tmp/rx2.asm`, tracks `adrp xN, 0x...`, then `add xD, xN, #imm`, computes the va and prints the string at that address from `/tmp/rx.bin`.

Core:

```python
m2 = re.match(r'adrp\s+(x\d+),\s+0x([0-9a-f]+)', ins)
m3 = re.match(r'add\s+(x\d+),\s+(x\d+),\s+#0x([0-9a-f]+)', ins)
if m3 and m3.group(2) in adrp:
    tgt = adrp[m3.group(2)] + int(m3.group(3), 16)
```

Output: `/tmp/xrefs.txt`, **860 hits**. Sample (instruction address → string):

| Instruction                           | String                                                                        |
| ------------------------------------- | ----------------------------------------------------------------------------- |
| `0xc23c82c`                           | `MemoryName`                                                                  |
| `0xc23c8a0`                           | `Verbose`                                                                     |
| `0xc23c8c8`                           | `MaxPayloadSizeToTargetInBytes`                                               |
| `0xc23c8f0`                           | `NAK: MaxPayloadSizeToTargetInBytes sent by host %d larger than supported %d` |
| `0xc23c91c`                           | `AlwaysValidate`                                                              |
| `0xc23c4dc`                           | `filename`                                                                    |
| `0xc23bcf8`, `0xc23c540`, `0xc23cf04` | `SECTOR_SIZE_IN_BYTES`                                                        |
| `0xc23bc00`                           | `physical_partition_number`                                                   |
| `0xc23bdb8`, `0xc23fe6c`              | `start_sector`                                                                |
| `0xc23bd14`                           | `invalid SECTOR_SIZE_IN_BYTES result %d`                                      |
| `0xc23bd70`, `0xc23e71c`              | `invalid start_sector result %d`                                              |
| `0xc23d9b4`                           | `Tried to configure %s but memoryname is ufs`                                 |
| `0xc23d9e8`                           | `Tried to configure %s but memoryname is emmc`                                |
| `0xc23e2ec`                           | `check_sector_size error %c`                                                  |
| `0xc23e10c`                           | `opporeserve1_start_sector = 0 %c`                                            |

### 3.3 No decompiler available — [F]

`rea-safe doctor` → `healthy: false`, hopper: `missing_analysis_engine`.
`rea-safe decompile … --provider ghidra` → `{"ok":false,"error":{"code":"<STR>","message":"<STR>"}}`.

So **the entire analysis is manual (asm)**. This is the direct reason the earlier addresses (from a misaligned read) were wrong.

### 3.4 Method limitations

- No way to attach to an **already running** Firehose: `edl` in `doconnect` always calls `sahara.connect()`.
- No runtime traces from the device (no way to inspect the programmer's memory live).
- Any interrupted USB session can wedge the target port → replug.

---

## 4. Programmer architecture — findings

### 4.1 Dispatch table — [F]

Location: va `0xc296608` = **file `0x55608`** (segment `0xc294000`, off `0x53000`, size `0x939c`).
25 entries × 16 B: `{char *name; handler;}` (name @ +0, handler @ +8). The dispatcher scan ends at `0x190`.

| #   | Command                   | Handler     |
| --- | ------------------------- | ----------- |
| 0   | `program`                 | `0xc23e028` |
| 1   | `read`                    | `0xc23e2ac` |
| 2   | `nop`                     | `0xc23e430` |
| 3   | `patch`                   | `0xc23e478` |
| 4   | `configure`               | `0xc23e800` |
| 5   | `setbootablestoragedrive` | `0xc23eb14` |
| 6   | `erase`                   | `0xc23ebfc` |
| 7   | `power`                   | `0xc23ed20` |
| 8   | `firmwarewrite`           | `0xc23eecc` |
| 9   | `getstorageinfo`          | `0xc23f02c` |
| 10  | `benchmark`               | `0xc23f244` |
| 11  | `emmc`                    | `0xc23f920` |
| 12  | `ufs`                     | `0xc23f920` |
| 13  | `fixgpt`                  | `0xc23fd10` |
| 14  | `getsha256digest`         | `0xc23d878` |
| 15  | `programcust`             | `0xc23ff38` |
| 16  | `erasebackupgpt`          | `0xc240484` |
| 17  | `eraseuserdata`           | `0xc240624` |
| 18  | `move`                    | `0xc240844` |
| 19  | `getsigndata`             | `0xc2409f8` |
| 20  | `verify`                  | `0xc240d68` |
| 21  | `writever`                | `0xc24103c` |
| 22  | `writelockdata`           | `0xc2411e4` |
| 23  | `getbasicdata`            | `0xc2411ec` |
| 24  | `writecdtdata`            | `0xc241278` |

### 4.2 Dispatcher `0xc23f550` — [F]

```
c23f564: mov  x21, x1              ; command name
c23f568: bl   0xc2442ac            ; parse/lookup the XML document
c23f56c: cbz  x0, 0xc23f5b0        ; missing → -1
c23f570: mov  x19, x0              ; document object
c23f574: bl   0xc244584
c23f588: add  x24, x24, #0x608     ; x24 = 0xc296608
c23f58c: cmp  x23, #0x190          ; 400 = 25*16
c23f594: ldr  x1, [x24, x23]       ; name
c23f5a0: bl   0xc26d16c            ; name comparison
c23f5a4: cbz  w0, 0xc23f5b8        ; match
c23f5a8: add  x23, x23, #0x10
c23f5cc: mov  x0, x19              ; ← argument: XML document
c23f5d0: ldr  x8, [x8, #8]         ; handler
c23f5d4: blr  x8
```

**[C] Handlers receive `x0` = XML object.** That is the contract for every command.

**[?] Handler anomaly:** the `configure` entry is `0xc23e800`, but the real attribute-parsing body is at `0xc23c800` (it uses `x20` as the document, prologue `sub sp,sp,#0x70`). Likewise `read` = `0xc23e2ac`, while its real body is at `0xc23e840`. The build is **heavily thunked** (e.g. `0xc23fc44: mov x0,x20; b 0xc23b800`), so some "handlers" are most likely 3–4 instructions setting arguments and `b` to a shared worker — this must be confirmed on `0xc23e028`, `0xc23e2ac`, `0xc23e800` (Q2).

### 4.3 `configure` — [F]

Body `0xc23c800` (consumes `x20` = document):

1. `bl 0xc23ff24` — get the tag object.
2. `bl 0xc2445a0(x0, "MemoryName")` — attribute; `bl 0xc23b730` maps the name (`ufs`/`emmc`/…) to an int.
3. `str w0, [x23, #24]` — store the memory type; `x23 = 0xc101140`, so the field is `0xc101158`.
4. `"Verbose"` == `"1"` → `bl 0xc240d58(5)`.
5. `"MaxPayloadSizeToTargetInBytes"` → `bl 0xc23fc44` (parser) into `[sp+0x10]`; then:
   - `strb w21, [x23, #16]` → `0xc101150 = 1`,
   - `cmp x2, #0x100, lsl #12` → **1 MiB cap**,
   - on overflow log `NAK: MaxPayloadSizeToTargetInBytes sent by host %d larger than supported %d`,
   - `str x2, [x23, #32]` → `0xc101160`.
6. `"AlwaysValidate"` → `0xc243fa4(0/1)`; `bl 0xc243fbc` returns the "supported max"; comparison and possible NAK.
7. Response built via `0xc2447c4` / `0xc244768` / `0xc244844` (strings including `MaxPayloadSizeToTargetInBytesSupported`).

**Configuration struct `0xc101140`:**

| Offset | Type  | Meaning                        | Readers                                            |
| ------ | ----- | ------------------------------ | -------------------------------------------------- |
| `+0`   | byte  | **VIP gate**                   | `read`, `program`, `move`, `writever` (and others) |
| `+16`  | byte  | flag (MaxPayloadSize supplied) | configure                                          |
| `+24`  | word  | memory type (UFS = 3)          | read / configure                                   |
| `+32`  | qword | MaxPayloadSize (≤ 0x100000)    | configure / packet receive [?]                     |

### 4.4 `read` — [F]

Body `0xc23e840`:

```
c23e840: sub  sp, sp, #0x80
c23e850: bl   0xc23fd7c
c23e854: adrp x8, 0xc101000
c23e85c: ldrb w8, [x8, #320]      ; 0xc101140 → gate
c23e860: cbz  w8, 0xc23e940       ; 0 → w20 = -1 (error)
...      parsing: 0xc23fc4c, 0xc23fc78 → [sp+0x18] (words @ sp+24, sp+28, sp+32)
c23e88c: bl   0xc23bc24           ; memory-name validation
c23e898-8c0: 0xc23fc0c, 0xc23fd5c, 0xc23fdcc
c23e8c8: ldur x8, [x29, #-16]; ldr x9, [sp, #8]
c23e8d0: mul  x8, x8, x22 ; clamp to [sp+8] via udiv+...
c23e8fc: ldr  w23, [x9, #24]      ; memory type
c23e8f8-908: cmp x22, #0x25 (37) / #0xb5 (181), ccmp w23, #3
c23e914: bl   0xc2411d8           ; path A
c23e9dc: bl   0xc241214           ; path B
```

**Key point:** `read` **requires a non-zero gate** at `0xc101140`. Without it `printgpt` will not work (assuming `printgpt` really uses `read` — to be confirmed in edl).

### 4.5 Storage primitives — [F]

- `0xc2411d8`: `bl 0xc241510` (lock/enter), `w9 = [x0]`, table `0xc22b538`, `bl 0xc24152c` (operation), error log `0xc22b367`, `bl 0xc241500` (unlock/exit).
- `0xc241214`: as above, table `0xc22b560`, log `0xc22b390`.
- `0xc241250`: `x0 = [x0, #16]`, table `0xc22b588` indexed by `w9`, `blr x8` — **type-dependent dispatcher**, log `0xc22b3ba` with (x2, x3).
- `0xc241510` / `0xc241500` — entry/exit pair (mutex or context).
- `0xc24152c` — the actual operation.

**[C]** The storage layer is table-indirect; manually "driving" it requires understanding `0xc22b538/560/588` (plan Q4).

### 4.6 XML / attribute layer — [F]

**Document lookup:** `0xc2442ac`, `0xc244584`.

**Attribute lookup `0xc2445a0`:**

```
c2445a8: ldrb w8, [x0]; cmp w8, #1; b.ne 0xc2445f8   ; doc type == 1
c2445c4: add  x22, x0, #0x28                          ; attribute array
c2445cc: ldr  x8, [x19, #24]                          ; attribute count
c2445d0: cmp  x23, x8; b.hs 0xc244608
c2445d8: ldur x1, [x22, #-8]                          ; attribute name
c2445e0: mov  w2, #0x1000                             ; comparison bound 4096
c2445e4: bl   0xc237b74                               ; strncmp
c2445ec: add  x23, #1; add x22, #0x10                 ; step 0x10
```

**[F] Document layout:** `+0` type (1), `+24` attribute count, attributes from `+0x28`, stride `0x10`, name at `entry-8`, comparison bounded to **0x1000**.

**Number parser `0xc23f744` — [F] OVERFLOW-SAFE:**

- Handles `0x`/`0X` → hex path; otherwise decimal.
- Hex: `lsl x9, x9, #4`; `sub w14, w13, #0x30`; digit validation; **`cmp x9, x13; b.hi` → error** (overflow detection).
- Dec: `add x11, x11, x11, lsl #2`; `lsl x11, #1`; **`cmp w12, #9; ccmp x11, x13, #2, ls; b.hi` → error**.
- Success: `str x9/x11, [x1]`, `w0 = 0`; error: `w0 = -1`.

**[C] Path A1 (overflow in the number parser) is CLOSED.**

**Memory-name validator `0xc23bc24` — [K] NOT an allocator:**

```
c23bc34: cbz  x3, 0xc23bc90        ; no status pointer → error
c23bc48: str  wzr, [x3]
c23bc4c: bl   0xc240ff4
c23bc50: cbnz x0, 0xc23bcd8        ; return error
c23bc54: ldr  w5, [x22]; ... log, set 3
c23bc74: — memory type range 1..3 (table 0xc22a000+0xa08), 4 → special strings
c23bcbc: log "Tried to configure %s but memoryname is %s" (0xc228d1c / 0xc228d44)
```

**Transfer worker `0xc23b878`** (shared by program/read) — [F]:
`0xc23fc88`, `0xc23fc54` (with `w21=0x41` → `0xc2380a0(?, 0, 65)` ≈ memset), `0xc23bb9c` (struct into `[sp+0x18]`), `0xc23bc24`, `0xc23bce8`, `0xc23bd88`, `0xc23beb8`; then a chunk loop: `mul x25, x27, x24`, clamp vs `[sp+8]`, `bl 0xc240d94`, `bl 0xc2411d8`, `bl 0xc240dec` (32-byte digest), `sub x27,x27,x26` / `add x22,x26,x22`.

**[?] Size arithmetic** (`mul` + `cmp` + `udiv`+`mul` at `0xc23b938-0xc23b948` and `0xc23e8d0-0xc23e8e0`) — candidate for buffer under-allocation (section 8.A3).

### 4.7 `verify` and neighbours — [F]

- `0xc240d68` (the `verify` handler) is a **short stub**: `str w0, [x9, #1944]; b 0xc240d74; mov w0, w8; ret`.
- `0xc240d7c` — writes `w8` to `[0xc297798, #4]`.
- `0xc240d94` — creates an object at **`0xc101ff8`**: `strb 1`, `str xzr` at `0xc102000`, calls `0xc26c830` / `0xc26c840`.
- `0xc240dec` — argument validator (null `x0`/`x1` → `-1`; `bl 0xc26c93c`).
- `0xc240e30` — 32-byte digest path (`cmp w2, #0x20`; `0xc26c988` / `0xc26c8e8` / `0xc26c838`).

### 4.8 Table `0xc101548` — [F]

- `0xc241654` clears **8 slots** (stride `0x10`, up to `0x80`): `str xzr` + `strb wzr` at `+8`.
- `0xc241680` iterates to `0x90`, finds an empty slot, calls `0xc258d08(index, val)` and stores the pointer + flag `1`.
- [C] A registry of 8 objects/handles (probably buffers/operation contexts).

### 4.9 Gate `0xc101140` — full picture and the contradiction — [F]

**Reads `ldrb [xN, #320]` (adrp `0xc101000`):**
`0xc23c050`, `0xc23c2c8`, `0xc23cc14`, `0xc23cee4`, `0xc23dd40` (w9), `0xc23df78`, `0xc23e85c`, `0xc23f068` (w9), `0xc23fcac`, `0xc23fdf8`.

**Writes to `+320` in RX:** zeroing only —
`0xc23f68c: strb wzr, [x8, #320]`.

**[?] CONTRADICTION:** if `read` requires `≠0`, something must set that gate. There is **no** non-zero store with an immediate offset. Possible explanations (to settle):

1. A store through a **computed pointer** (`add xN, xM, #0x140`, then `strb w, [xN]`), which a grep for `#320` cannot see.
2. The gate is set **by hardware / TEE** (e.g. a shared memory map) and the programmer only reads it.
3. The semantics are **inverted** (0 = OK) and `cbz … error` refers to another variable — unlikely, since the address is the same and `read` really blocks.
4. `0xc101140` is not the gate but e.g. "storage ready", and `read` blocks for another reason (need to trace `0xc23e940` and the log).

**[K]** The earlier value `0xc103140` was wrong — the real address is **`0xc101140`**.

---

## 5. VIP — state of knowledge, corrections, evidence

### 5.1 What we previously believed (to be corrected)

| Claim                                                                                                                          | Status                                                                                                                                                            |
| ------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| VIP validation = a single TEE call `bl 0xc119000`, `w0=0x82000214`, `w1=0x8017`, `x2=table`, `x5=buf 0x38`                     | **[K]** `0xc245484` is **digest assembly code** (`ldrb w14,[x1,#18]`, `ldrb w10,[x1,#20]`, … building BE words), not a TEE stub. The claim needs re-verification. |
| VIP state machine: init `0xc245f78`, `[ctx+24]=0x2000`, `[ctx+16]=0x36`, `[ctx+40]=buf`                                        | **[K]** `0xc245f78` is **SHA-256 code** (`eor/ror/add` mixing on `w`). Addresses must be re-established.                                                          |
| Gate `0xc103140` zeroed in the main loop, set in `verify`                                                                      | **[K]** gate = `0xc101140`; the only visible write is **zeroing** at `0xc23f68c`; `verify` (`0xc240d68`) is a stub.                                               |
| Expected hash `720bb4fb06a3b790ae0259cf0560ba01455b6a82b59254e83a00bdb7b0804d21`, calculated `22ba847d…`, "Packets received 0" | **[F\*]** from the `--vip-digest` log; to confirm                                                                                                                 |
| "No path for empty table / zero digests"                                                                                       | **[?]** after the address correction — to re-check                                                                                                                |

### 5.2 What remains solid — [F] / [F\*]

- A **TEE stub segment** exists: `0xc119000`, `FileSiz 0x1b0c`, `R E` [F].
- The file contains the strings: `receiving the signed table`, `Expected hash (32)`, `Calculated hash (32)`, `Secure Boot not enabled BUT VIP is enabled`, `Sahara: Hello pkt sent`, `sbl1_sahara.c` [F\*].
- `read` **unconditionally** checks the gate → **every** `printgpt` over EDL requires satisfying VIP [F].
- `edl` cannot attach to a running Firehose (always `sahara.connect()`), so there is no "second chance" after the VIP prompt [F\*].

### 5.3 Table scan from the OFP — [F]

**49 small OFP files** were scanned (exact files, 4-byte windows, prefixes 4712/1728/2880/4096/8192):

- The expected hash `720bb4fb…804d21` does **not appear** as an 8192-byte window or prefix.
- It appears only in: `DigestsToSign_*.bin.mbn` @ `0xa8` and in the middle of `ChainedTableOfDigests_*`.
- **[C] The VIP table cannot be "assembled" from the OFP package.** It needs an OPPO key or an exploit.

### 5.4 Strategic conclusion

**[C]** VIP is beyond the reach of the programmer itself (validation probably in TEE / the trust chain), therefore:

- patching the validation logic **is not enough**;
- a **memory-corruption primitive** in the programmer (overflow) **or** an external secret (table/key) is required.

This is exactly the user's thesis: "the overflow is probably the only method".

---

## 6. Tests performed — matrix

| ID  | Test                            | Method                                                   | Result                                                                                        | Status                                                                                                    |
| --- | ------------------------------- | -------------------------------------------------------- | --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| T1  | Original programmer over Sahara | `edl --loader elf1_xbl_15phdr.elf --memory UFS printgpt` | Upload OK, device reached the VIP prompt (`receiving the signed table`)                       | **[F\*]** (`/tmp/edl_run2.log`)                                                                           |
| T2  | "vip_skip" patch (3 NOPs)       | `/tmp/prog_vip_skip.elf`                                 | Device disappeared after upload                                                               | **[?]** — contaminated run (kill/timeout, port wedged); **and the patch addresses were wrong anyway [K]** |
| T3  | One-byte control                | `/tmp/prog_onepad.elf` (0x3ec0: `May`→`Nay`)             | Device disappeared                                                                            | **[?]** — contaminated like T2                                                                            |
| T4  | `--vip-digest` from the OFP     | `--vip-digest DigestsToSign_24965_all.bin.mbn`           | `Expected hash (32)=72 0B B4 …` vs `Calculated hash (32)=22 BA 84 7D …`; `Packets received 0` | **[F\*]**                                                                                                 |
| T5  | Sahara trace                    | READ_DATA log                                            | 142 packets, offsets up to `0x8c000` = **full 573440 B transfer**                             | **[F\*]**                                                                                                 |
| T6  | OFP hash scan                   | script over 49 files, 4-byte windows, prefixes           | No 8192-byte match                                                                            | **[F]**                                                                                                   |
| T7  | USB reset                       | `USBDEVFS_RESET` (0x5514)                                | `error -71`, "unable to enumerate", device disappears                                         | **[F]**                                                                                                   |
| T8  | `readelf` on the W2 programmer  | `readelf -h …/prog_firehose_ddr.elf`                     | "Not an ELF file - wrong magic"                                                               | **[F]**                                                                                                   |
| T9  | W2 A117 vs A125 comparison      | `sha256sum` `prog_firehose_ddr.elf`                      | Identical (same file)                                                                         | **[F]**                                                                                                   |
| T10 | W2 vs OPW3 size comparison      | `ls -l`                                                  | 573440 B == 573440 B                                                                          | **[F]**                                                                                                   |
| T11 | `objdump -d` on OPW3            | `objdump -d --start-address …`                           | Header only, no instructions                                                                  | **[F]**                                                                                                   |
| T12 | `xbl.elf` / `abl.elf` magic     | `xxd` + `sha256sum`                                      | OPW3 and W2: plaintext ELF64; abl = ELF32; **A117 xbl ≠ A125 xbl**                            | **[F]**                                                                                                   |

**Note on T2/T3:** both are **invalid** as evidence that "XBL verifies the image", because they ended with the process being killed / the port wedging. A **clean** run after a replug is needed (section 10, P3).

---

## 7. Tooling — `edl` modifications (bgsync/edl PR829)

Implemented in `/home/zek/.local/share/edl-pr829/`:

| File                                             | Change                                                                                                                                                                                                  |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `edlclient/Library/Connection/usblib.py`         | `_count_fatal_read()`: after **3 consecutive** fatal read errors, `raise IOError("Device disappeared during USB transfer")`; counter reset after a successful read. Ends the ~2-million-line spam loop. |
| `edlclient/Library/firehose.py`                  | `vip_handshake()`, `VIP_PROMPTS` ("receiving the partition info / the signed table / the sign table"), `VIP_ERRORS`.                                                                                    |
| `edlclient/Library/firehose_client.py` (`71-77`) | options `--vip-digest`, `--vip-sign`, `--vip-label`.                                                                                                                                                    |

**Limitation [F]:** `edlclient/edl.py` → `doconnect` always calls `sahara.connect()`, so it is **impossible to attach** to an already running Firehose.

**Logging rule:** log to a **file only** (`> /tmp/x.log 2>&1`), no pipe through `tail` (buffering falsified results), timeout ~40 s.

---

## 8. Remaining routes (with priority)

### A. Overflow in the programmer (user's priority)

| Sub-route                         | State                                                                                                                                                                                                                                                                                                                |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **A1. Number parser `0xc23f744`** | **[F] CLOSED** — it detects overflow (`lsl`/`mul` with `cmp` + `b.hi`).                                                                                                                                                                                                                                              |
| **A2. Attribute value copies**    | **OPEN** — the whole RX has only **14** `ldrb wN, [xM], #1` loops: `0xc23f7e4`, `0xc23f838` (both are the parser), `0xc23ff88`, `0xc243704`, `0xc2438b8`, `0xc244384`, `0xc2570f8`, `0xc25a388`, `0xc25a3b0`, `0xc26ce44`, `0xc26f5c4`, `0xc271748`, `0xc27174c`, `0xc275f14`. To check: destination buffer + bound. |
| **A3. Transfer size arithmetic**  | **OPEN** — `mul` + `udiv`/`mul` clamp at `0xc23b938-0xc23b948` and `0xc23e8d0-0xc23e8e0`; check whether host `num_partitions`/`SECTOR_SIZE_IN_BYTES` can produce an undersized buffer.                                                                                                                               |
| **A4. XML receive buffer**        | **[?]** — location unknown. The `configure` limit (`0xc101160`, ≤ 1 MiB) suggests a 1 MiB buffer; the address must be found and the copy must be checked against the packet length.                                                                                                                                  |
| **A5. Log `%s`**                  | unlikely (formatting via `0xc240b90` with `w2` = length).                                                                                                                                                                                                                                                            |

**Methodological note:** [K] `0xc24bf5c` is **not** a buffer — it is **code bytes** (`e0031f2a…` = `mov w0,#1; ldp x29,x30,[sp],#16; ret`). The earlier note "buffer at 0xc24bf5c" was wrong.

### B. Another programmer (e.g. from Watch 2)

**[F] CLOSED.** Both W2 devices carry the same **encrypted** `prog_firehose_ddr.elf` (573440 B, sha `10e08dee…`), identical in size to our plaintext → almost certainly the same file. No alternative, unencrypted programmer for SW5100 exists in the packages we hold.

### C. Capture the VIP table from an official flash

[H] Using the official OPPO tool (e.g. `oplus_flashtool`/MSM download), capture the **8192-byte** table packet via `usbmon`/Wireshark and use `--vip-digest`. Requires access to the tool and the user's consent; no write to our watch.

### D. Fastboot as a real failsafe

**[H]** The OPW3 bootloader is unlocked, and auto-EDL kicks in after 2 failed boots [F\*]. Plan: `fastboot getvar all`, check `fetch`/`oem`, prepare a `fastboot flash boot/init_boot/vbmeta/dtb` procedure from the OFP (files in the workspace: `boot.img`, `init_boot.img`). This does **not** need EDL and is an independent bricking safeguard.

### E. NEW: XBL comparison, OPW3 vs Watch 2

**[F]** `xbl.elf` of OPW3 (`2969600`, sha `54ef1e98…`) and **both** W2 (`2969824`, sha `16c4fc6c…` and `fc45c62d…`) are **plaintext ELF**.
[H] Comparing the Saharan image validation / VIP functions and strings in XBL will:

1. establish **whether** XBL verifies the uploaded programmer (settles T2/T3 without waiting for a replug),
2. reveal the **expected VIP signature format**,
3. check whether W2 has a looser condition (e.g. no VIP for the same SoC).

This is the cheapest valuable route: the files are local, plaintext, and zero risk to the device.

---

## 9. Open questions (with resolution criteria)

| ID  | Question                                                                                                              | Closure criterion                                                                              |
| --- | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Q1  | Who sets the gate `0xc101140 ≠ 0`?                                                                                    | A store found (including through a pointer) **or** proof that `read` blocks for another reason |
| Q2  | Are `0xc23e028`/`0xc23e2ac`/`0xc23e800` thunks (`b` to a worker)?                                                     | Disassemble those three addresses; check whether they end in `b` with no prologue              |
| Q3  | Where is the packet receive buffer, and does it respect ≤ 1 MiB?                                                      | Address found + copy-length analysis                                                           |
| Q4  | Does XBL verify the Sahara image?                                                                                     | Clean one-byte test after replug: presence/absence of `Loader successfully uploaded`           |
| Q5  | Is VIP validation really in TEE (`0xc119000`)?                                                                        | Re-analyse `0xc119000` and its callers (who calls it, with what arguments)                     |
| Q6  | Does W2 XBL have different VIP conditions than OPW3?                                                                  | Diff XBL functions/strings (route E)                                                           |
| Q7  | Does any command allow reading without the gate? (`getbasicdata`, `getstorageinfo`, `getsha256digest`, `getsigndata`) | Analyse the handlers for `0xc101140`; read-only test on the device                             |
| Q8  | Does edl's `printgpt` use `read` or another command?                                                                  | Review `firehose_client.py`/`edl.py` (no guessing)                                             |

---

## 10. Action plan (order + acceptance criteria)

| Prio   | Step                                                                                                         | Acceptance criterion                                                                                               | Risk                      |
| ------ | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------ | ------------------------- |
| **P1** | Finish the A2/A3/A4 audit: each of the 12 remaining copy loops + size arithmetic + locate the receive buffer | For each copy: source, destination, bound; a candidate list with a full path from a host attribute                 | none (static)             |
| **P2** | Settle Q1 and Q2                                                                                             | The mechanism that sets the gate is known **or** another blocking condition is confirmed; handler thunks confirmed | none                      |
| **P3** | Clean one-byte Sahara test after replug                                                                      | Unambiguous: `Loader successfully uploaded` present/absent; no kills/timeouts                                      | medium (replug, no write) |
| **P4** | XBL comparison OPW3 ↔ W2 (route E)                                                                           | A list of differences in Sahara/VIP validation; a conclusion on whether XBL verifies the image                     | none                      |
| **P5** | Fastboot procedure (route D)                                                                                 | Working `getvar all` + a tested restore plan from the OFP                                                          | low                       |

**Rules for every iteration:** no `program`/`erase`/`patch`/`fixgpt`; only `printgpt`/`r`/`peek`; log to a file; replug after `-71`; no commits/pushes.

---

## 11. Safety rules (hard)

1. **No writes over EDL.** Permitted only: `printgpt`, `r`/`peek`, `gpt` (read).
2. After any interrupted USB session — **physical replug** before the next attempt.
3. Logs to files only; no pipes through `tail`/`head` (buffering falsifies the result).
4. Timeout ~40 s; after a timeout do **not** kill the process before reading the log (otherwise the port wedges).
5. Do not commit, push, or publish without explicit consent.
6. sudo only with the user's password.

---

## 12. Appendices

### A. Working commands

```bash
# RX extraction + disassembly
dd if=/home/zek/Pobrane/elf1_xbl_15phdr.elf of=/tmp/rx.bin \
   bs=1 skip=$((0x2000)) count=$((0x51000)) status=none
aarch64-linux-gnu-objdump -D -b binary -m aarch64 -M reg-names-raw \
   --adjust-vma=0xc225000 /tmp/rx.bin > /tmp/rx2.asm

# dispatch table (Python)
python3 - <<'EOF'
import struct
b=open('/home/zek/Pobrane/elf1_xbl_15phdr.elf','rb').read()
def va2off(va): return 0x53000+(va-0xc294000)
for i in range(25):
    o=0x55608+i*16
    name,h=struct.unpack_from('<QQ',b,o)
    s=b[va2off(name):b.find(b'\0',va2off(name))].decode()
    print(i,s,hex(h))
EOF

# W2 programmer comparison
sha256sum /home/zek/Pobrane/opluswatch2/OWWE231-*/prog_firehose_ddr.elf
```

### B. Hashes and sizes

| Object                                   | Size    | sha256 (prefix)                 |
| ---------------------------------------- | ------- | ------------------------------- |
| OPW3 `elf1_xbl_15phdr.elf`               | 573440  | `3ee652754efaf7ef…` (plaintext) |
| W2 `prog_firehose_ddr.elf` (A117=A125)   | 573440  | `10e08deeb05628c6…` (encrypted) |
| W2 `programmer.bin`                      | 60832   | `4985d05a3c215e3c…`             |
| W2 `prog_firehose_ddr_mcuupdate_bes.elf` | 552960  | `b4aa5a613462a5dd…`             |
| OPW3 `xbl.elf`                           | 2969600 | `54ef1e98837abb67…`             |
| W2 A117 `xbl.elf`                        | 2969824 | `16c4fc6ca85eba93…`             |
| W2 A125 `xbl.elf`                        | 2969824 | `fc45c62d1035a6c4…`             |
| W2 `abl.elf`                             | 269744  | `cc3892b81b1c1489…` (ELF32)     |

### C. Key addresses (summary)

| Address                      | Role                                         |
| ---------------------------- | -------------------------------------------- |
| `0xc2333d8`                  | entry                                        |
| `0xc23f550`                  | command dispatcher                           |
| `0xc296608` (file `0x55608`) | 25-command table                             |
| `0xc23c800`                  | real `configure` body                        |
| `0xc23e840`                  | real `read` body (checks the gate)           |
| `0xc23b878`                  | shared transfer worker                       |
| `0xc23f744`                  | number parser (hex/dec, overflow-safe)       |
| `0xc23bc24`                  | memory-name validator (**not an allocator**) |
| `0xc2445a0`                  | attribute lookup (bound 0x1000)              |
| `0xc2411d8` / `0xc241214`    | primitives: read / write                     |
| `0xc241250`                  | type dispatch (`blr` from table `0xc22b588`) |
| `0xc241510` / `0xc241500`    | entry/exit (lock)                            |
| `0xc240d94`                  | creates an object at `0xc101ff8`             |
| `0xc240dec` / `0xc240e30`    | 32-byte digest/validation                    |
| `0xc101140`                  | **configuration struct + VIP gate**          |
| `0xc101548`                  | 8-slot table                                 |
| `0xc119000`                  | TEE stub segment (`0x1b0c`, RX)              |

### D. Gate — reads and writes

**Reads:** `0xc23c050`, `0xc23c2c8`, `0xc23cc14`, `0xc23cee4`, `0xc23dd40`, `0xc23df78`, `0xc23e85c`, `0xc23f068`, `0xc23fcac`, `0xc23fdf8`.
**Writes:** only `0xc23f68c` (`strb wzr`) — zeroing.
**Open:** Q1 (mechanism that sets a non-zero value).

### E. Byte-copy loops (12 remaining to audit)

`0xc23ff88`, `0xc243704`, `0xc2438b8`, `0xc244384`, `0xc2570f8`, `0xc25a388`, `0xc25a3b0`, `0xc26ce44`, `0xc26f5c4`, `0xc271748`, `0xc27174c`, `0xc275f14`.
(Plus the two in the parser: `0xc23f7e4`, `0xc23f838` — already checked, safe.)

Bounded copy/memset helper: **`0xc237bb8`**, called with sizes `0x40`, `0x80`, `0x100`, `0x200`, `0x1000`, `0x10000`, `0x200000`, `0x4000000` (including `0xc234a28`, `0xc234a70`, `0xc23519c`, `0xc2351e8`, `0xc2351fc`, `0xc23524c`, `0xc235348`, `0xc2381e0`, `0xc2382b4`, `0xc23909c`, `0xc23fcfc`, `0xc23fe24`, `0xc2426ec`, `0xc2444c0`, `0xc2445e0`).

### F. Corrections relative to earlier notes

| Earlier                                       | Now                                                          |
| --------------------------------------------- | ------------------------------------------------------------ |
| `objdump -d` works on the ELF                 | **[K]** it does not (no sections); need `dd` + `-b binary`   |
| `0xc245484` = validation/TEE                  | **[K]** it is digest assembly (SHA)                          |
| `0xc245f78` = VIP init, `[ctx+24]=0x2000`     | **[K]** it is SHA-256 code                                   |
| gate `0xc103140`                              | **[K]** gate `0xc101140`                                     |
| `0xc23bc24` = allocator                       | **[K]** memory-name validator                                |
| `0xc24bf5c` = packet buffer                   | **[K]** code bytes (`mov w0,#1; ldp; ret`)                   |
| patches `0xc245f8c`, `0xc245f98`, `0xc23e2cc` | **[K]** wrong addresses; `/tmp/prog_vip_skip.elf` invalid    |
| `[ctx+16]=0x36`, `[ctx+40]=0xc24bf7c`         | **[?]** after the address corrections — to be re-established |

---

_End of document. Status: analysis in progress (P1/P2), no confirmed route to `printgpt`. Nothing has been published._
