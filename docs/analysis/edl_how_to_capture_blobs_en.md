# How to Obtain the Missing Blobs with a Working Watch

**Date:** 2026-11-09  
**Situation:** You have a working Watch 3 and want to obtain two blobs from your own device before anything fails. The source report says this changes the situation because it might avoid needing someone else's files.

---

## 0. Key distinction

The source distinguishes three items with different requirements:

| Item | What it is              | Size      | Dependency          | Source report says |
| ---- | ----------------------- | --------- | ------------------- | ------------------ |
| A    | Digest table            | 4,880 B   | Per project (24965) | Present in the OFP |
| B    | `.verify` / sign blob   | **256 B** | Per (chip + loader) | Must be obtained   |
| C    | Signed CDT (“packet 8”) | 1,024 B   | Per project         | Must be obtained   |

The external post calls B and C “packet 4 / packet 8.” They are distinct. The report says `edl` PR #829 expects `--vip-sign=Sign.bin` to be 256 B (item B).

---

## 1. Method 1 — USBPcap

**The source says this requires:** Windows, USBPcap, Wireshark, OplusFlashTool, and the watch.

```text
1. Install USBPcap (the Wireshark installer includes it).
2. Run USBPcapCMD or start a Wireshark capture on the USB root hub.
3. In OplusFlashTool, select your OFP package and start a flash session.
   The source suggests stopping after “verify passed,” before writes begin.
4. In Wireshark, filter with usb.data_len == 4123, or look for the first packet >4000 B
   after the <verify> command.
5. The payload is said to contain the 256-byte blob (item B).
```

The cited post (#439) says: _“If you want to figure out your own, record a capture, and look for first 4123 sized packet in wireshark.”_

The report describes the benefit as not needing an OPPO login, and the limitation as requiring Windows and a physical EDL session. Treat this procedure as historical notes: the later live-session report did not validate these packet interpretations.

---

## 2. Method 2 — MITM `/api/tools/sign`

**The source says this requires:** Windows, mitmproxy/Burp, OplusFlashTool, and an **OCSM/WCSM account**.

The report says OplusFlashTool has no certificate pinning (referencing `pinning_analysis.md`) and proposes intercepting traffic after installing the proxy CA in the Windows certificate store.

```python
# mitmproxy addon (example from the source report)
from mitmproxy import http
import json

def response(flow: http.HTTPFlow):
    if "/api/tools/sign" in flow.request.path:
        # The response is said to contain "encrypt" / "signedDataStr".
        # Base64-decode it to obtain the 256-byte blob (item B).
        print("CAPTURED:", flow.response.text)
```

Example response format cited in the report:

```json
{
  "Data": {
    "response": {
      "encrypt": "GgvlEC4ke0ceqvlNiJ+P/4c8GpwfZ1gh...",
      "isAllowDegraded": false,
      "message": "0000",
      "status": "0",
      "unlock": ""
    }
  },
  "ErrorCode": 0
}
```

The report says the Base64 `encrypt` field decodes to 256 B. It cautions that an OPPO account may be needed; a regular OnePlus account may authenticate but lack flashing permissions.

---

## 3. Would a blob from another Watch 3 work?

The report quotes #439: _“Verify blobs are chip (and the associated loader used) specific.”_ It interprets this as applying per (chip, loader), not per individual unit, and claims a blob from another Watch 3 would work if the loader build matched. It suggests comparing `fastboot getvar version-bootloader` or build numbers.

This is an attributed claim from the source report. It has not been established for OPWWE251 by the translation or the later live probe.

---

## 4. Challenge-binding condition

The report quotes: _“The 'encrypt' field can be reused on vulnerable loaders due to broken binding to signdata challenge, while for others, you need to retrieve it from OPPO's servers.”_

It proposes testing whether a captured blob can be reused. **Do not interpret this as proof that a reusable authorization blob exists for SW5100.** The report's claimed outcomes (“reusable” versus “per session”) require independent validation against the actual loader and service flow.

---

## 5. Suggested order in the source report

The original document proposed:

1. Back up all partitions through EDL while the watch still works.
2. Try `edl` PR #829 with the VIP table and sign blob.
3. Capture through USBPcap.
4. If that requires an account, investigate the MITM route.
5. Test repeatability and share findings.

**Current status:** the 2026-12-09 session did not read GPT or any partition and did not write storage. Its detailed result and limitations are in `edl_readonly_session_2026-12-09.md`. Do not treat this older guide as a validated procedure for the present device or firmware.

---

## 6. What the source report advised against

- It advised against flashing a working watch before a complete backup.
- It said the inspected `temblast.com` loader catalogue did not list `1a50e1` / `SW5100` / `monaco`.
- It advised against buying the available OplusFlashTool copy, which it said was from 2024, focused on MTK/realme, and did not recognize project 24965.

---

## 7. Answer recorded in the source report

The report said cryptographic forgery was not an option, but proposed USBPcap as a no-cost capture route, MITM as a potentially account-dependent route, and a blob from another Watch 3 as another possibility.

## Translation note

This is a faithful translation of an older proposal, not a recommendation to run it. Its packet interpretation and claims about blob reuse conflict with later evidence and remain unresolved. The 2026-12-09 report records that no GPT/partition read or storage write was performed.
