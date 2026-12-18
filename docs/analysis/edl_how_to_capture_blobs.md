# Jak zdobyć brakujące bloby MAJĄC działający zegarek

**Data:** 2026-11-09
**Sytuacja:** masz działający Watch 3. Chcesz zdobyć 2 bloby **z własnego urządzenia**,
zanim cokolwiek się zepsuje. To zmienia wszystko — nie potrzebujesz cudzej łaski.

---

## 0. Kluczowe rozróżnienie (żeby nie tracić czasu)

Są **dwa różne** brakujące elementy, o różnych wymaganiach:

|       | co to                   | rozmiar   | zależność           | skąd              |
| ----- | ----------------------- | --------- | ------------------- | ----------------- |
| **A** | digest table            | 4880 B    | per projekt (24965) | **MASZ w OFP**    |
| **B** | `.verify` / sign blob   | **256 B** | per (chip + loader) | **musisz zdobyć** |
| **C** | signed CDT („packet 8") | 1024 B    | per projekt         | **musisz zdobyć** |

Post, który wkleiłeś, nazywa B i C „packet 4 / packet 8". To te dwa.

**Ważne:** B (`256 B`) i C (`1024 B`) są **różne** — nie pomyl ich. `edl` PR #829
oczekuje `--vip-sign=Sign.bin` = 256 B (element B).

---

## 1. Metoda 1 — USBPcap (najprostsza, bez konta)

**Wymaga:** Windows + USBPcap + Wireshark + OplusFlashTool + Twój zegarek.

```
1. Zainstaluj USBPcap (instalator Wireshark zawiera go).
2. Uruchom USBPcapCMD lub capture w Wireshark na root hubie USB.
3. W OplusFlashTool wybierz SWÓJ pakiet OFP i zacznij flash
   (możesz przerwać po "verify passed" — nic się nie zapisze przed tym).
4. W Wireshark filtr: usb.data_len == 4123   (albo szukaj pierwszego pakietu >4000 B
   po komendzie <verify>)
5. W payloadzie znajdziesz 256-bajtowy blob = element B.
```

Cytat z #439 (autor metody): _„If you want to figure out your own, record a capture,
and look for first 4123 sized packet in wireshark."_

**Zaleta:** nie potrzebujesz loginu OPPO. **Wada:** potrzebujesz Windows + fizycznego EDL.

---

## 2. Metoda 2 — MITM `/api/tools/sign` (bez USBPcap)

**Wymaga:** Windows + mitmproxy/Burp + OplusFlashTool + **login OCSM/WCSM**.

`OplusFlashTool` **nie ma cert pinningu** (potwierdzone w `pinning_analysis.md`),
więc MITM działa po zainstalowaniu CA w store Windows.

```python
# mitmproxy addon
from mitmproxy import http
import json

def response(flow: http.HTTPFlow):
    if "/api/tools/sign" in flow.request.path:
        # odpowiedź zawiera pole "encrypt" / "signedDataStr"
        # base64-decode -> 256 B blob (element B)
        print("CAPTURED:", flow.response.text)
```

Odpowiedź serwera (format z #439):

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

Pole `encrypt` (base64) → **256 B**.

**Uwaga:** Do MITM-a **potrzebujesz konta OPPO** (zwykłe konto OnePlus czasem wystarcza
do loginu, ale może nie mieć uprawnień do flasha). To jest właśnie ten „hajs", o którym
mówiłeś — ale **tylko jeśli** wybierzesz tę drogę.

---

## 3. Czy blob z innego Watch 3 zadziała na Twoim? **TAK — jeśli ten sam loader**

Z #439, wprost:

> _„Verify blobs are chip (and the associated loader used) specific"_

Czyli: **per (chip, loader)**, **nie per egzemplarz**. Wszystkie Watch 3 (SW5100) z tym
samym buildem loadera mają **ten sam** blob. Więc:

- blob od kolegi z Watch 3 na tym samym buildzie → **zadziała u Ciebie**,
- blob od Watch 3 na **innym** buildzie (inny loader) → **nie zadziała**.

**Wniosek praktyczny:** jeśli znajdziesz kogokolwiek z Watch 3, poproś o:

1. `fastboot getvar version-bootloader` (albo build number),
2. 256 B z jego sesji.

Jeśli buildy się zgadzają — masz swoje B.

---

## 4. Warunek: czy Twój loader ma złamane wiązanie challenge?

Z #439:

> _„The 'encrypt' field can be reused on **vulnerable loaders** due to broken binding to
> signdata challenge, while for others, you need to retrieve it from OPPO's servers."_

- **loader podatny** → jeden capture działa **wielokrotnie** (Twoje B i C są wieczne),
- **loader niepodatny** → blob jest jednorazowy, trzeba go zdobywać **per sesja**.

**Jak sprawdzić:** zrób capture raz, użyj go dwa razy. Jeśli drugi raz przejdzie →
loader podatny → **masz uniwersalny klucz do wszystkich Watch 3**.

To jest **najważniejszy test w całym projekcie** — bo rozstrzyga, czy odzysk jest
„jeden capture na zawsze" czy „per sesja".

---

## 5. Kolejność działań (rekomendowana)

```
KROK 0 (dziś, 0 zł):
  Zrób pełny zrzut partycji przez EDL, póki zegarek działa.
  Zachowaj: boot, init_boot, vendor_boot, dtbo, vbmeta, misc, persist,
            xbl, tz, abl, wszystkie *_dlkm, super.
  To Twoja polisa na przyszłość — nawet bez VIP masz kopię.

KROK 1 (0 zł):
  Sprawdź, czy edl 3.62 to tylko brak VIP:
    edl printgpt --memory=ufs --lun=0 --skipinitialread \
      --vip --vip-digest=DigestsToSign_24965_all.bin.mbn --vip-sign=Sign.bin
  (PR #829; bez --vip-sign przejdzie tylko do digest table)

KROK 2 (Windows, 0 zł):
  USBPcap + OplusFlashTool + Twój zegarek → capture 256 B (metoda 1).
  Jeśli przejdzie bez loginu OPPO — masz B za darmo.

KROK 3 (jeśli KROK 2 wymaga loginu):
  MITM /api/tools/sign (metoda 2). Tu może być potrzebne konto.

KROK 4:
  Test powtarzalności: użyj B dwa razy. Jeśli działa → podziel się z community,
  bo to odblokowuje WSZYSTKIE Watch 3.
```

---

## 6. Co odradzam

- ❌ **Nie flashuj niczego „na próbę"** na swoim działającym zegarku, dopóki nie masz
  pełnego zrzutu EDL. Utrata działającego urządzenia = utrata możliwości zdobycia blobów.
- ❌ **Nie czekaj na leak** — sprawdzone: katalog `temblast.com` (235 KB, wszystkie znane
  loadery) **nie zawiera `1a50e1`/`SW5100`/`monaco`** ani razu.
- ❌ **Nie kupuj OplusFlashTool „for Sales"** — egzemplarz na dysku jest z 2024, nastawiony
  na MTK/realme, **nie zna projektu 24965** (sprawdzone: brak `24965`, `0x6185`, `1a50e1`).

---

## 7. Odpowiedź na Twoje pytanie

> „czy złamać się nie da, wydawanie hajsu aby zcapture'ować ten pakiet odpada"

**Złamać — nie.** Ale **capture niekoniecznie kosztuje**:

- **Metoda 1 (USBPcap)** — 0 zł, tylko Windows. To jest Twoja pierwsza próba.
- **Metoda 2 (MITM)** — może wymagać konta; to jest ten „hajs".
- **Blob od kolegi z Watch 3** — 0 zł, jeśli build się zgadza.

Masz działający zegarek, więc **jesteś w uprzywilejowanej pozycji**: możesz zdobyć bloby
na własnym sprzęcie, zamiast czekać na cudzą łaskę. Zacznij od KROKU 0 (backup) i KROKU 2
(USBPcap) — oba za darmo.
