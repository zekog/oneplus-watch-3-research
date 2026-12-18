# XBL Forced EDL (FEDL) Findings

> **Status note (2026-12-18):** This document describes static XBL code paths.
> On SW5100 hardware, the PBL deep-flash D+/GND shortcut is **disabled**;
> empirical hardware EDL entry requires motherboard testpoints. Do not rely on
> an EDL cable. See [`../edl_sw5100_constraints.md`](../../edl/edl_sw5100_constraints.md).

## 1. Location of `qusb_pmi_charger_detect_forced_edl`

- **Virtual address:** `0x0c2834c0`–`0x0c2838bc` (reported size: 1,024 bytes)
- **Binary segment:** XBL main executable segment (`0x0c24e000`–`0x0c283a04`, R-E)
- **Role:** Early hardware detection for forced EDL entry through the USB PHY and PMIC/charger.

## 2. Reconstructed function pseudocode (Ghidra decompilation)

The following is reconstructed and annotated pseudocode from Ghidra:

```c
/* Address: 0x0c2834c0 */
uint64_t qusb_pmi_charger_detect_forced_edl(void)
{
    bool is_ufs;
    byte *sn_ptr;
    char phy_status;
    int err;
    uint32_t len;
    long part_handle;
    uint64_t ret_val = 0;
    char *err_str;
    uint32_t reg_val;
    uint32_t timeout_val = 0x61945374;
    char vbus_is_high[4];
    uint64_t charger_type_buf;
    uint8_t pmic_info[28];
    uint32_t serial_num;
    uint8_t serial_len;
    uint8_t serial_bytes[310];
    long stack_cookie = DAT_0c11c000;

    // Step 1: Read a serial number from UFS/eMMC for the USB descriptor.
    if (_DAT_0c125150 != 0x61945374) {
        part_handle = qusb_get_partition_handle(2, 1, &charger_type_buf); // UFS
        if (part_handle == 0) {
            part_handle = qusb_get_partition_handle(1, 1, &charger_type_buf); // eMMC
            if (part_handle == 0) {
                qusb_log(s_emmc_parti_unavail_0c29c17d, 0);
                part_handle = qusb_get_partition_handle(1, 0, &charger_type_buf);
                if (part_handle == 0) {
                    qusb_log(s_sdc_parti_unavail_0c29c190, 0);
                    serial_num = qusb_read_default_serial();
                } else if (qusb_read_storage_info(part_handle, pmic_info) != 0) {
                    qusb_log(s_emmc_sdc_info_fail_0c29c1a2, 0);
                    serial_num = qusb_read_default_serial();
                }
            } else if (qusb_read_storage_info(part_handle, pmic_info) != 0) {
                qusb_log(s_emmc_sdc_info_fail_0c29c1a2, 0);
                serial_num = qusb_read_default_serial();
            }
            is_ufs = false;
        } else {
            if (qusb_read_storage_info(part_handle, pmic_info) != 0) {
                qusb_log(s_ufs_info_fail_0c29c15b, 0);
                // Fallback to eMMC.
            } else if (serial_len < 3) {
                qusb_log(s_ufs_ser_strlen_fail_0c29c169, 0);
            } else {
                serial_num = calculate_serial_crc(serial_bytes, serial_len);
            }
            is_ufs = true;
        }
        qusb_format_serial_string(0xc1250cc, 0x80, serial_num, is_ufs);
    }

    // Step 2: Check PMIC and VBUS state.
    if (qusb_is_charger_detection_disabled() == 1)
        return 0;

    vbus_is_high[0] = 0;
    charger_type_buf = 7; // PM_SCHG_CHGR_TYPE_INVALID / DETECTING

    if (pm_get_pmic_info(0, pmic_info) != 0) {
        qusb_log("fedl, pmi_not_detected", 0);
        charger_type_buf = 7;
        goto check_chgr_type;
    }

    int retry_cnt = -99;
    do {
        err = pm_chg_is_vbus_valid(vbus_is_high);
        if (err != 0) {
            qusb_log("fedl, vbus_det_err", 0);
            qusb_record_error(0xdd, 0, err);
            goto check_chgr_type;
        }
        if (vbus_is_high[0] == 0) {
            qusb_log("fedl, vbus_low", 0);
            qusb_record_error(0xdf, 0, 1);
            goto check_chgr_type;
        }
        err = pm_chg_get_charger_type(&charger_type_buf);
        if (err != 0) {
            qusb_log("fedl, chgr_type_det_err", 0);
            qusb_record_error(0xdd, 0, err);
            goto check_chgr_type;
        }
        if ((int)charger_type_buf != 7)
            break;
        boot_delay_milliseconds(5);
        retry_cnt++;
    } while (retry_cnt != 0);

    qusb_log("usb: chgr: %s", qusb_get_charger_name((int)charger_type_buf));
    if ((int)charger_type_buf == 7) {
        qusb_log("fedl, chgr_det_timeout", 0);
        qusb_record_error(0xdd, 0, 0);
    }

check_chgr_type:
    // Forced EDL is eligible only for CDP (2), or SDP (0) when DAT_0c29c038 is set.
    if ((int)charger_type_buf != 2 &&
        ((int)charger_type_buf != 0 || DAT_0c29c038 == 0))
        goto exit_fn;

    // Step 3: Inspect USB D+/D- lines through QUSB PHY.
    qusb_phy_init_sequence();
    qusb_phy_enable();
    if (qusb_check_phy_connected() == 0) {
        qusb_phy_reset();
        qusb_phy_configure_cdp();
        boot_delay_microseconds(10);
        if (qusb_phy_read_linestate() != 0) {
            if ((int)charger_type_buf == 2) {
                qusb_phy_toggle_dp(200);
                qusb_log("usb: dp toggled for cdp", 200);
            } else if (qusb_pmi_check_edl_pin_trigger() != 0) {
                qusb_log("enter forced EDL", 0);
                boot_delay_microseconds(5000);
                ret_val = 1;
                goto exit_fn;
            }
        }
    }

exit_fn:
    return ret_val;
}
```

## 3. Exact `vbus_low` check

In this Qualcomm PMIC architecture, early XBL does not measure VBUS in millivolts or perform an ADC conversion. It queries a digital comparator in the PMIC (PM5100).

### A. Assembly instructions

In `qusb_pmi_charger_detect_forced_edl` (address `0x0c283700`):

```arm64
0x0c2836fc:  add   x0, sp, #0xc        ; pointer to &vbus_is_high on the stack
0x0c283700:  bl    0xc2bff14           ; call pm_chg_is_vbus_valid()
0x0c283704:  cbnz  w0, 0xc2837d0       ; SPMI bus error -> "fedl, vbus_det_err"
0x0c283708:  ldrb  w8, [sp, #12]       ; read returned vbus_is_high flag
0x0c28370c:  cbz   w8, 0xc2837e0       ; exact check: if w8 == 0 (VBUS low/absent), branch
...
0x0c2837e0:  adrp  x0, 0xc29c000
0x0c2837e4:  mov   w1, wzr
0x0c2837e8:  add   x0, x0, #0x210      ; pointer to "fedl, vbus_low"
0x0c2837ec:  bl    0xc259314           ; boot_log("fedl, vbus_low", 0)
```

Inside the PMIC SPMI driver (`0x0c2c42bc` / `0x0c2c4348`):

```arm64
0x0c2c4348:  bl    0xc265810           ; read PMIC register through SPMI
0x0c2c434c:  ldrb  w8, [sp, #28]       ; byte from PMIC status register
0x0c2c4350:  cmp   w8, #0x0            ; bit/status comparison
0x0c2c4354:  mov   w8, w0
0x0c2c4358:  cset  w9, ne              ; boolean: 1 if VBUS valid, 0 if low
0x0c2c435c:  strb  w9, [x19]           ; store to output vbus_is_high
```

## 4. VBUS read parameters

- **VBUS-reading functions:**
  - High-level wrapper: `pm_chg_is_vbus_valid` at `0x0c2bff14`.
  - Physical PMIC SPMI driver: `pm_comm_read_byte_mask` at `0x0c2c42bc` (calls `0x0c265810`).
- **PMIC register:**
  - PMIC 0: Qualcomm PM5100.
  - Bus: SPMI (System Power Management Interface).
  - Peripheral: Charger / USB-IN (peripheral ID `0x13` / `0x53`).
  - Register: `INT_RT_STS` (real-time status, offset `0x10`).
  - Bit read: bit 0 (`USBIN_PLUGIN_RT_STS` / `VBUS_VALID_RT_STS`).
- **Voltage threshold:**
  - Software sees a boolean `0`/`1` from the hardware comparator.
  - The PM5100 comparator is reported as nominally **4.40 V**, with a stated detection range of **4.25–4.45 V**. Below 4.25 V it returns `0`, producing `"fedl, vbus_low"`.
- **Comparison instructions:** `cmp w8, #0x0` in the PMIC driver (`0x0c2c4350`) and `cbz w8, 0xc2837e0` in FEDL logic (`0x0c28370c`).

## 5. Execution path to `enter forced EDL`

The reconstructed instruction path from function entry to the log message and 9008 fallback is:

```mermaid
flowchart TD
    A["Entry: qusb_pmi_charger_detect_forced_edl (0x0c2834c0)"] --> B["Read PMIC info: 0x0c26310c (pm_get_pmic_info)"]
    B -->|Error| B1["Log: fedl, pmi_not_detected"]
    B -->|Success| C["Read VBUS: 0x0c2bff14 (pm_chg_is_vbus_valid)"]
    C -->|w8 == 0| C1["Log: fedl, vbus_low; exit"]
    C -->|w8 == 1| D["Read charger type: 0x0c2bff64 (pm_chg_get_charger_type)"]
    D --> E{"charger_type == SDP (0) or CDP (2)?"}
    E -->|No| E1["Exit: normal boot"]
    E -->|Yes| F["Initialize/test QUSB2 PHY"]
    F --> G["Check EDL cable: 0x0c2831cc"]
    G --> H["Read PHY register 0x01613038, bit 5 (D+ line state)"]
    H -->|No D+ short| H1["Exit: return 0"]
    H -->|D+ short detected| I["Log: enter forced EDL"]
    I --> J["Delay 5000 us"]
    J --> K["Return 1"]
    K --> L["Return to boot_dload_check (0x0c260e84)"]
    L --> M["Call sbl1_enter_forced_edl_target (0x0c260df8)"]
    M --> N["Set TCSR cookie: *0x003D3000 |= 1"]
    N --> O["Hardware reset; PBL starts in Sahara EDL 9008"]
```

Assembly-level steps:

1. `0x0c2834c0`: enter `qusb_pmi_charger_detect_forced_edl`.
2. `0x0c2836d4`: call `pm_get_pmic_info` at `0x0c26310c`.
3. `0x0c283700`: call `pm_chg_is_vbus_valid` at `0x0c2bff14`.
4. `0x0c283708`: load `vbus_is_high`; a nonzero value avoids the `vbus_low` branch.
5. `0x0c283714`: call `pm_chg_get_charger_type` at `0x0c2bff64`; this can identify type 0 (SDP / PC USB).
6. `0x0c28383c`–`0x0c283848`: check whether FEDL is enabled (`DAT_0c29c038 != 0`).
7. `0x0c2838dc`: inspect USB PHY data-line state.
8. `0x0c283910`: call the QUSB2PHY D+ loop test at `0x0c2831cc`:
   - PHY register: `0x01613038` (`QUSB2PHY_PORT_TEST` / `LINESTATE`).
   - `tbnz w8, #5, 0xc283254` checks whether D+ is pulled low, as by an EDL cable.
   - The loop tries 50 times with 1 ms delays (`cmp w8, #0x31`).
9. `0x0c28391c`: after PHY confirms the EDL-cable signal, log `"enter forced EDL"` and wait 5 ms:

   ```arm64
   0x0c28391c:  adrp  x0, 0xc29c000
   0x0c283920:  mov   w1, wzr
   0x0c283924:  add   x0, x0, #0x105      ; pointer to "enter forced EDL"
   0x0c283928:  bl    0xc259314           ; boot_log("enter forced EDL", 0)
   0x0c28392c:  mov   w0, #0x1388         ; 5000 microseconds (5 ms)
   0x0c283930:  bl    0xc283024           ; boot_delay_microseconds(5000)
   0x0c283934:  mov   w0, #0x1            ; return 1 (EDL triggered)
   0x0c283938:  b     0xc283898           ; return from function
   ```

10. `0x0c260e84`: the parent function receives `w0 == 1` and calls `sbl1_enter_forced_edl_target` at `0x0c260df8`.
11. `sbl1_enter_forced_edl_target` sets cookie `*0x003D3000 |= 1` and resets the processor. The Primary Bootloader ROM then enumerates as Qualcomm HS-USB QDLoader 9008 (`05c6:9008`).
