# ABL Findings — `abl.elf` / `LinuxLoader.efi`

### 1. `abl.elf` structure (UEFI Firmware Volume)

`abl.elf` is a 32-bit ELF executable containing a **UEFI Firmware Volume (FV)**:

- **Entry point:** `0x9fa00000`
- **Firmware Volume header:** offset `0x1000` (`_FVH` magic at `0x1028`; volume size 256 KB / `0x40000`).
- **Internal format:** the volume contains an EDK2 LZMA-compressed section (GUID `ee4e5898-3914-4259-9d6e-dc7bd79403cf`) with an inner volume containing the boot application:
  - **UI name:** `LinuxLoader`
  - **Type:** EFI application, **PE32+ (ARM64 / AArch64)**
  - **File GUID:** `f536d559-459f-48fa-8bbc-43b554ecae8d`
  - **Decompressed size:** **593,920 bytes (~580 KB)**
  - **Extracted binary:** `/home/zek/Pobrane/opw3-re/LinuxLoader.efi` (`.text` RVA base `0x1000`; file offset equals RVA).

---

### 2. String-search results

| Searched string        | Address (VMA/offset in `LinuxLoader.efi`)                                                                              | Occurrences                                          | Status                          |
| ---------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- | ------------------------------- |
| **`boot-fastboot`**    | `0x05bb65`                                                                                                             | 1 (and `reboot-fastboot` at `0x06acd1`)              | **Found**                       |
| **`boot-recovery`**    | `0x05c464`                                                                                                             | 1 (and `reboot-recovery` at `0x069251`)              | **Found**                       |
| **`boot-bootloader`**  | —                                                                                                                      | 0 (`reboot-bootloader` occurs at `0x0603ce`)         | **Not present in BCB handling** |
| **`misc`**             | `0x05911b`, `0x059197`, `0x06137d`, `0x068eba`, `0x06aa26`                                                             | 6 diagnostic strings                                 | **Found**                       |
| **`BCB`**              | —                                                                                                                      | 0 (no literal; ABL uses `struct bootloader_message`) | **No literal**                  |
| **`androidboot.mode`** | `0x05cdbe`, `0x05ec38`, `0x06250e`, `0x062de5`, `0x062f4b`, `0x064ec3`, `0x066c94`, `0x0676b9`, `0x069641`, `0x069dec` | 10 kernel command-line variants                      | **Found**                       |

Additional observed ABL recovery string (2026-12-18): `keyPressed LP 5s, entry recovery`.

---

### 3. Cross-references and related functions

#### A. `boot-fastboot` (`0x05bb65`)

1. **`0x02b4cc` and `0x02b4e4` in `RecoveryInit()` (`0x02b35c`):** compares the `command` field in the BCB structure read from the `misc` partition.
2. **`0x057818` in `FastbootRebootFastbootHandler()` (`0x05780c`):** handles `fastboot reboot fastboot`, writes `boot-fastboot` to `misc`, and reboots the watch.
3. _(Related string)_ **`reboot-fastboot` (`0x06acd1`):** referenced at `0x053d64` in the fastboot command-registration table.

#### B. `boot-recovery` (`0x05c464`)

1. **`0x02b28c`, `0x02b4a4`, `0x02b918`, and `0x02bad0` in `RecoveryInit()` (`0x02b35c`):** checks the BCB for a recovery-boot request (`*BootIntoRecovery = TRUE`).
2. **`0x057780` in `FastbootRebootRecoveryHandler()` (`0x057774`):** handles `fastboot reboot recovery` and writes `boot-recovery` to the BCB in `misc`.
3. _(Related string)_ **`reboot-recovery` (`0x069251`):** referenced at `0x053d50` in the fastboot command-registration table.

#### C. `boot-bootloader` versus `reboot-bootloader` (`0x0603ce`)

- The string `boot-bootloader` **does not exist** in ABL; ABL does not check for this command in the `misc` partition.
- The fastboot command **`reboot-bootloader`** (`0x0603ce`) is present. It is referenced at **`0x056974`** (`FastbootRebootBootloaderHandler`), which calls UEFI Runtime `ResetSystem()` with `ResetType = 2` (`FASTBOOT_MODE`) and sets the PMIC/TCSR reboot-reason cookie before rebooting.

#### D. `misc` partition diagnostics

- **`0x068eba`** (`"Error in loading Data from misc partition\n"`): references at `0x02b1bc`, `0x02b544`, and `0x02b9d0` in `RecoveryInit()` (`0x02b35c`).
- **`0x05911b`** (`"Read misc partition failed: %r\n"`): reference at `0x028e74` in the main boot-mode selection procedure (`BootLinux`).
- **`0x06137d`** (`"Failed to get devinfo from misc: %r\n"`): reference at `0x02ab64` (reads the `devinfo` lock structure).

#### E. `androidboot.mode` kernel command-line values

Generated while constructing the Linux kernel command line (`0x019550`–`0x019800`):

- `" androidboot.mode=normal"` (`0x05cdbe`) → references at `0x0195e0`, `0x01964c`
- `" androidboot.mode=recovery"` (`0x069dec`) → reference at `0x019658`
- `" androidboot.mode=charger"` (`0x062de5`) → references at `0x0110d0`, `0x012230`, `0x0197d8`
- `" androidboot.mode=reboot"` (`0x05ec38`) → reference at `0x0195b8`
- `" androidboot.mode=rtc"` (`0x06250e`) → reference at `0x019664`
- `" androidboot.mode=kernel"` (`0x066c94`) → reference at `0x01957c`
- `" androidboot.mode=modem"` (`0x069641`) → reference at `0x019594`
- `" androidboot.mode=smpl"` (`0x062f4b`) → reference at `0x0197bc`
- `" androidboot.mode=android"` (`0x064ec3`) → reference at `0x019670`

---

### 4. Decompiled `boot-fastboot` handlers

Qualcomm ABL (`QcomModulePkg`) contains two functions that handle `boot-fastboot`.

#### 1. Read the `misc` BCB: `RecoveryInit()` (`0x02b35c`–`0x02b550`)

```c
EFI_STATUS RecoveryInit(BOOLEAN *BootIntoRecovery, BOOLEAN *BootIntoFastboot)
{
    EFI_STATUS Status;
    struct bootloader_message Msg; // 2048-byte (0x800) buffer

    // Read the BCB structure from the misc partition
    Status = ReadFromPartition(&Msg, sizeof(Msg), "misc");
    if (EFI_ERROR(Status)) {
        DEBUG((EFI_D_ERROR, "Error in loading Data from misc partition\n"));
        return Status;
    }

    // Ensure null termination at byte 31
    Msg.command[31] = '\0';

    if (Msg.command[0] != '\0') {
        // Check for "boot-recovery"
        if (AsciiStrnCmp(Msg.command, "boot-recovery", AsciiStrLen("boot-recovery")) == 0) {
            *BootIntoRecovery = TRUE;
        }
        // Check for "boot-fastboot" (requires dynamic-partition / fastbootd support)
        else if (IsDynamicPartitionSupported()) {
            if (AsciiStrnCmp(Msg.command, "boot-fastboot", AsciiStrLen("boot-fastboot")) == 0) {
                *BootIntoFastboot = TRUE; // Transition to fastbootd
            }
        }
    }

    return Status;
}
```

#### 2. Write the `misc` BCB: `FastbootRebootFastbootHandler()` (`0x05780c`)

Called after receiving `fastboot reboot fastboot`:

```c
VOID FastbootRebootFastbootHandler(VOID)
{
    EFI_STATUS Status;

    // Write "boot-fastboot" to Msg.command in the misc partition
    Status = WriteRecoveryMessageToMisc("boot-fastboot");
    if (Status == EFI_SUCCESS) {
        DEBUG((EFI_D_INFO, "rebooting the device to fastbootd\n"));
        RebootDevice(RECOVERY_MODE); // Reboot to the recovery kernel with fastbootd mode
    } else {
        DEBUG((EFI_D_ERROR, "Failed to reboot to fastboot mode\n"));
    }
}
```

---

### 5. Technical findings and answers

#### A. Does ABL read the BCB from `misc`?

**Yes.** `RecoveryInit()` at `0x02b35c` reads a 2,048-byte (`0x800`) `struct bootloader_message` from block 0 of `misc`:

- `command[32]` (offsets 0–31)
- `status[32]` (offsets 32–63)
- `recovery[768]` (offsets 64–831)

#### B. Which BCB commands does ABL handle?

In the `command` field read from `misc`, ABL interprets only:

1. **`boot-recovery`** — starts the recovery kernel (`androidboot.mode=recovery`).
2. **`boot-fastboot`** — starts the recovery kernel in userspace **Fastbootd** mode (dynamic-partition userspace fastboot).

All fastboot protocol commands registered in ABL (table at `0x76438`):

1. `flash:`
2. `erase:`
3. `set_active`
4. `flashing get_unlock_ability`
5. `flashing unlock`
6. `flashing lock`
7. `oem enable-charger-screen`
8. `oem disable-charger-screen`
9. `oem off-mode-charge`
10. `oem select-display-panel`
11. `oem set-hw-fence-value`
12. `oem set-gpu-preemption`
13. `oem device-info`
14. `continue`
15. `reboot`
16. `reboot-bootloader`
17. `getvar:`
18. `download:`
19. `oem audio-framework`
20. `reboot-recovery`
21. `reboot-fastboot`
22. `snapshot-update`

#### C. Can fastboot be forced by writing to `misc`?

- **Force Fastbootd (userspace fastboot):** **Yes.** The report says writing `boot-fastboot\0` into the first 32 bytes of `misc` makes ABL set `BootIntoFastboot` at startup and hand control to the recovery kernel with fastbootd support.
- **Force bootloader fastboot (ABL fastboot, VID:PID `22d9:2024`):** **Not directly through the `misc` BCB.** ABL does not parse `boot-bootloader` from the BCB. Entry into native bootloader fastboot depends on the Qualcomm reboot-reason cookie in RAM or PMIC/TCSR (reason 2), as set by `reboot-bootloader` or `adb reboot bootloader`, or on an AVB verification failure / damaged boot slot.

---

### 6. English addendum — no `boot` / `fetch` in the fastboot command table

**Verified locally (November 2026, A.127).** The registered fastboot command table in `abl.elf` (22 entries, see §5B) contains **no `boot:`** and **no `fetch:`** command. The complete list is given above.

Consequences reported and confirmed on an unlocked A.165 unit by community testing:

- `fastboot boot x.img` → `FAILED (remote: 'unknown command')` — no temporary boot.
- No `fetch` → images cannot be read back over fastboot.
- `fastbootd` exposes no `max-fetch-size`.

Therefore a custom `init_boot` or GKI kernel must be **flashed**, not test-booted. See [`../community_findings_nov2026.md`](../../reference/community_findings_nov2026.md) §3.
