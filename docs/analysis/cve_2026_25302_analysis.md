# CVE-2026-25302 — analiza podatności OnePlus Watch 3 (OPWWE251)

**Data analizy:** 2026-11-08
**Analizowany build:** `OPWWE251_11_A.127` (SPL `2025-05-01`, build 2025-05-20)
**SoC:** Snapdragon W5+ Gen 1 (`SW5100` / `monaco`), kod projektu 24965
**Źródło CVE:** Qualcomm Security Bulletin, October 2026

---

## 1. Co dokładnie mówi CVE

| Pole              | Wartość                                                                                                                                                                        |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| ID                | CVE-2026-25302                                                                                                                                                                 |
| Tytuł             | Improper Verification of Cryptographic Signature in Boot                                                                                                                       |
| Opis              | _Cryptographic Issue when processing non-ELF partitions, authentication and signature checks are bypassed, allowing unsigned or corrupted images to be mounted and processed._ |
| CWE               | CWE-347 — Improper Verification of Cryptographic Signature                                                                                                                     |
| CVSS 3.1          | **7.1 HIGH** — `AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:H`                                                                                                                           |
| Obszar            | **Boot**                                                                                                                                                                       |
| Zgłoszono         | 2026-01-11 (credit: Samsung Security)                                                                                                                                          |
| Zarezerwowano     | 2026-02-02                                                                                                                                                                     |
| Opublikowano      | 2026-10-06 (Qualcomm), 2026-11-01 (Android ASB, ref. `A-532130009`, High, _closed-source component_)                                                                           |
| Exploit publiczny | brak (EPSS ≈ 0.06–0.1 %, SSVC: Exploitation = none)                                                                                                                            |

**Ważne:** podatność dotyczy konkretnie ścieżki ładowania obrazów, które **nie są w formacie ELF** —
czyli obrazów typu MBN / hash-table / raw (DSP, modem, firmware coprocessora), a nie `boot.img`/
`vendor_boot.img` obsługiwanych przez AVB. To klasyczny błąd „type dispatch”: weryfikacja podpisu
jest przywiązana do gałęzi ELF, a gałąź non-ELF jej nie wywołuje.

---

## 2. Czy SoC zegarka jest na liście podatnych

Tak. W rekordzie CVE (CISA Vulnrichment, `2026/25xxx/CVE-2026-25302.json`) na liście
286 podatnych produktów znajdują się bezpośrednio:

- `Snapdragon W5+ Gen 1 Wearable Platform`
- `SW5100`
- `SW5100P`
- `Monaco_IOT`

To dokładnie platforma OnePlus Watch 3 (`ro.separate.soft=24965`, `ro.product.hardware=XK929`,
SoC `SW5100`/`monaco`). **Zegarek jest w zakresie CPE.**

---

## 3. Czy build A.127 zawiera poprawkę

**Nie.** Ciąg zdarzeń jest jednoznaczny:

- firmware zbudowano **2025-05-20**, SPL **2025-05-01**;
- podatność zgłoszono **2026-01-11**, zarezerwowano **2026-02-02**, poprawka wyszła w
  październiku/listopadzie 2026.

Poprawka dla CVE-2026-25302 leży w komponencie bootloadera Qualcomma (XBL/TZ), czyli w tym samym
obszarze, który OPPO/OnePlus dostarcza w `firmware-update/*` OTA. Build A.127 powstał **8 miesięcy
przed zgłoszeniem** podatności, więc fizycznie nie może jej zawierać.

Uwaga: A.165 jest publikowany jako OTA przyrostowa. Dostępny jest jednak zrzut wybranych partycji
Androida z urządzenia (`OPWWE251-A.165-dump.zip`); **nie zawiera on XBL/TZ**, więc nie pozwala
sprawdzić, czy A.165 łata CVE-2026-25302. To ograniczenie pozostaje aktualne mimo dostępności
zrzutu Androida.

---

## 4. Dowody z firmware — architektura, której dotyczy CVE

### 4.1 XBL: cała weryfikacja obrazów jest delegowana do TZ (SecImgAuth)

W `firmware-update/xbl.elf` (baza `0x0c119000`) występują nazwy plików źródłowych Qualcomma
odpowiadające ścieżce uwierzytelniania obrazów:

| Adres                    | String                                                                                                                                   |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `0x0c28c8d8`             | `boot_authenticator.c`                                                                                                                   |
| `0x0c28c458`             | `boot_hash_buffer.c`                                                                                                                     |
| `0x0c28f830`             | `boot_elf_loader.c`                                                                                                                      |
| `0x0c28f842`             | `Auth Metadata`                                                                                                                          |
| `0x0c28f850`             | `Segments hash check`                                                                                                                    |
| `0x0c28a685/6ca/6ec/70b` | `bl_hash_seg_auth_timestamp`, `bl_elf_segs_hash_verify_timestamp`, `bl_sec_hash_seg_auth_timestamp`, `bl_sec_segs_hash_verify_timestamp` |

Wywołania Secure Monitor (SCM) realizujące tę weryfikację:

| Funkcja XBL    | SCM ID       | Etykieta                    |
| -------------- | ------------ | --------------------------- |
| `FUN_0c265350` | `0x82000210` | `Auth Metadata`             |
| `FUN_0c265490` | `0x82000211` | `Segments hash check`       |
| `FUN_0c265514` | `0x82000212` | (przygotowanie danych auth) |
| `FUN_0c265590` | `0x82000213` | (auth wpisu obrazu)         |

Czyli XBL **nie weryfikuje niczego sam** — wysyła do QSEE/TZ listę segmentów `(offset, size)`
i to TZ (`SecImgAuth`) decyduje. To zgadza się z opisem CVE: błąd jest w komponencie
proprietary „Boot”, a nie w Androidzie.

### 4.2 XBL: parser nagłówka obrazu rozróżnia typy — i gubi jedną gałąź

`FUN_0c264640` (czytnik 0x40-bajtowego nagłówka obrazu):

```c
FUN_0c24f00c(&DAT_0c24c9c0, 0x40);      // wczytaj nagłówek
DAT_0c24c880 = DAT_0c24c9c4;            // byte @+0x04 = TYP nagłówka
if (DAT_0c24c9c4 == 0x02) {             // typ 2 -> wpisy 0x38 B (ELF64 / MBN v6)
    DAT_0c24c940 = &DAT_0c24cf00;
    DAT_0c24c8c0 = *(u16*)&DAT_0c24c9f8;
} else {                                // każdy inny typ -> wpisy 0x34 B
    DAT_0c24c940 = &DAT_0c24ca00;
    DAT_0c24c8c0 = *(u16*)&DAT_0c24c9ac;
}
```

`FUN_0c264e20` (`boot_elf_loader.c`) waliduje, że każda para `(offset, size)` segmentu mieści się
w obrazie — i **przy typie innym niż 1 i 2 ustawia `uVar2 = uVar3 = 0`**, czyli pomija sprawdzenie
zakresu. To jest dokładnie ten „type dispatch”, o którym mówi opis CVE.

`FUN_0c264808` buduje listę deskryptorów segmentów, wywołuje auth (`0x82000212`), a następnie szuka
w nagłówku wpisu z `p_type == PT_LOAD`:

```c
} while ((uVar2 & 0x7000000) != 0x2000000);   // PT_LOAD = 2
```

...czyli rozpoznawanie segmentów do załadowania jest **ELF-owe**. Dla obrazu non-ELF ten warunek
nigdy nie zajdzie i pętla przejdzie przez całą tablicę.

### 4.3 XBL: weryfikacja jest **per-obraz przełączalna** flagą

`FUN_0c261208` (główny loader obrazów boot chainu) i `FUN_0c264c9c` podejmują decyzję na podstawie
pola `+0x18` wpisu tablicy obrazów:

```c
uVar9 = *(uint *)(param_2 + 0x18);          // flaga "auth required" dla obrazu
if (uVar9 == 1) {
    ... FUN_0c25de04();  // -> SCM 0x82000210 "Auth Metadata"
    ... FUN_0c25de34();  // -> SCM 0x82000211 "Segments hash check"
}
FUN_0c264c9c(..., uVar9);                   // a tu: if (param_3 == 1) hash-check
```

W `FUN_0c264c9c`:

```c
if ((param_3 == 1) && (uVar3 = FUN_0c25de34(param_2), uVar3 != 0)) {
    ...  // błąd uwierzytelnienia
}
```

**Wniosek:** gdy flaga `+0x18` wpisu obrazu jest różna od 1, XBL nie wykonuje **żadnego** SCM
hash-check dla tego obrazu. Jest to mechanizm konfigurowalny per wpis — i to jest naturalne miejsce
wystąpienia luki z CVE (obraz nie-ELF, dla którego flaga/typ nie prowadzi do wywołania
`0x82000211`).

### 4.4 XBL: dodatkowa, producencka ścieżka „whitelist” (OPPO)

XBL zawiera własne, pozastandardowe funkcje OPPO modyfikujące ładowanie obrazów:

```
failed to read oppo ecdt_old image
failed to set oppo whitelist
failed to set img whitelist
failed to read oppo cdt image
failed to read bcdt info
failed to open oppo eng image / failed to set oppo eng whitelist
```

Funkcje: `FUN_0c261dd8`, `FUN_0c262174`, `FUN_0c261b9c`, `FUN_0c2634a4`.
To osobna, producencka warstwa decydująca o tym, które obrazy są akceptowane — kolejne miejsce,
w którym polityka uwierzytelniania może zostać rozluźniona.

### 4.5 Warstwa ABL (Android) — tu luka **nie** występuje

ABL (`LinuxLoader.efi`, PE32+ ARM64) ma kompletny, włączony `libavb`:

- `avb_slot_verify.c`, `avb_hash_descriptor.c`, `avb_hashtree_descriptor.c`, `avb_rsa.c`,
  `avb_footer.c`, `avb_chain_partition_descriptor.c`;
- `vbmeta.img`: AVB v1.1, `flags = 0x0` → **`VERIFICATION_DISABLED` = 0**,
  `HASHTREE_DISABLED` = 0, release `avbtool 1.3.0`, rollback_index 0;
- `vbmeta_system.img`: AVB v1.1, `flags = 0x0`, rollback_index `1746057600`;
- deskryptory `HASHTREE` dla `system`, `vendor`, `product`, `system_ext`, `vendor_dlkm`,
  `system_dlkm` + `HASH` dla `dtbo` — wszystkie algorytm `sha256`, flagi `2` (`DO_NOT_USE_AB`).

Czyli **partycje Androidowe (mimo że nie są ELF) są weryfikowane poprawnie.** Potwierdza to,
że CVE-2026-25302 nie dotyczy `boot`/`vendor_boot`/`dtbo`, a warstwy wcześniejszej (XBL/TZ)
i obrazów firmware ładowanych przed Androiddem.

W ABL istnieją też świadome obejścia, ale są to **normalne, projektowe** ścieżki Androida:

```
Device is unlocked, Skipping boot verification
: VERIFICATION_DISABLED bit is set.
LoadBootImageNoAuth / LoadImageNoAuthWrapper / NoAVBLoadReqImage
```

### 4.6 Które obrazy w tym urządzeniu są realnie „non-ELF”

| Plik                                                                                                                                                                                                    | Format                              | `\x7fELF`?                |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- | ------------------------- |
| `xbl.elf`, `abl.elf`, `tz.mbn`, `hyp.mbn`, `keymint.mbn`, `uefi_sec.mbn`, `devcfg_msm_ddr.mbn`, `rpm.mbn`, `storsec.mbn`, `apdp.mbn`, `xbl_config.elf`, `qupv3fw.elf`, `imagefv.elf`, `multi_image.mbn` | ELF (32/64-bit, ARM/AArch64)        | **tak**                   |
| **`dspso.bin`**                                                                                                                                                                                         | ext4 filesystem (`UUID=af32c008-…`) | **nie**                   |
| **`NON-HLOS.bin`**                                                                                                                                                                                      | FAT / MBR (`OEM-ID "MSDOS5.0"`)     | **nie**                   |
| **`static_nvbk.bin`**                                                                                                                                                                                   | raw/nieznany, brak ELF              | **nie**                   |
| `dtbo.img`, `vbmeta*.img`                                                                                                                                                                               | DTBO / AVB                          | **nie** (ale pokryte AVB) |

`dspso.bin` (firmware Hexagon DSP) i `NON-HLOS.bin` (modem) to **realne obrazy non-ELF**
przetwarzane przez boot chain, nieobjęte AVB. To najlepszy materialny cel dla tej klasy błędu —
i pokrywa się z profilem CVSS (`C:H` — odczyt zawartości DSP/modem, `A:H` — możliwość wysypania,
`I:N` — integralność systemu głównego nietknięta).

---

## 5. Werdykt

| Pytanie                                          | Odpowiedź                                                                                                                                                                          |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Czy SoC jest na liście podatnych?                | **TAK** — `SW5100`, `Snapdragon W5+ Gen 1`, `Monaco_IOT`                                                                                                                           |
| Czy build A.127 zawiera poprawkę?                | **NIE** — firmware 2025-05-20, CVE zgłoszony 2026-01-11                                                                                                                            |
| Czy mechanizm opisany w CVE istnieje w firmware? | **TAK** — ścieżka `boot_authenticator.c` / `boot_elf_loader.c`, delegacja do TZ (SCM `0x82000210`–`0x82000213`) oraz **warunkowe** wywołanie „Segments hash check” per wpis obrazu |
| Czy potwierdzono exploitem / PoC?                | **NIE** — brak publicznego PoC, SSVC: exploitation = none, EPSS ≈ 0.1 %                                                                                                            |
| Czy da się to potwierdzić dynamicznie z repo?    | **NIE** — brak urządzenia i zrzutu runtime; wymagany test na sprzęcie                                                                                                              |

**Konkluzja: OnePlus Watch 3 na buildzie A.127 jest podatny na CVE-2026-25302
(w zakresie CPE + brak patcha), ale podatność nie została potwierdzona exploitowo.**
Nie jest to „niepodatny” jak CVE-2026-25262 (gdzie luka siedzi w niedostępnym PBL ROM) — tutaj
podatny komponent (XBL + TZ `SecImgAuth`) **jest** w firmware i ścieżka ładowania obrazów
nie-ELF z warunkową weryfikacją **jest** obecna.

---

## 6. Ograniczenia analizy

1. **Brak A.165 XBL/TZ.** Lokalny zrzut A.165 obejmuje obrazy Androida, lecz nie zawiera XBL/TZ.
   Nie da się sprawdzić statycznie, czy nowszy build łata CVE.
2. **Brak danych runtime.** Flagi `auth required` per obraz (`+0x18` wpisu tablicy obrazów) są
   budowane w runtime z `xbl_config` / GPT / configu flashless — statycznie nie da się
   wyliczyć, które konkretnie obrazy mają auth wyłączony na tym egzemplarzu.
3. **CVE nie podaje funkcji.** Bulletin Qualcomma nie wskazuje komponentu/pliku; powyższa
   identyfikacja `SecImgAuth` + `boot_elf_loader.c` to dopasowanie architektury do opisu,
   a nie potwierdzenie 1:1.

---

## 7. Rekomendacje

1. **Aktualizacja:** wgraj build OPPO/OnePlus z `ro.build.version.security_patch >= 2026-11-01`
   (Android ASB 2026-11-01 zawiera `CVE-2026-25302`, ref. `A-532130009`) i sprawdź bump
   wersji bootloadera (`fastboot getvar version-bootloader`) — sama aktualizacja kernela
   nie wystarczy, bo luka jest w XBL/TZ.
2. **Weryfikacja po update:** `getprop ro.boot.verifiedbootstate` (oczekiwane `green`),
   `ro.boot.flash.locked` = `1`, `ro.build.version.security_patch` ≥ 2026-11-01.
3. **Higiena:** nie zostawiaj odblokowanego bootloadera (wtedy i tak `Device is unlocked,
Skipping boot verification` — dużo większa dziura niż to CVE).
4. **Nie testować przez podmianę firmware.** Zmodyfikowanie `dspso.bin`, `NON-HLOS.bin` lub
   innego obrazu boot chainu może uniemożliwić start urządzenia. Preferować oficjalną aktualizację
   i analizę oryginalnych obrazów XBL/TZ; SPL nie jest samodzielnym dowodem wersji tych obrazów.

---

## 8. Pliki źródłowe analizy (artefakty)

Wygenerowane dekompilacje i zrzuty (poza repo, w `~/opw3-re/CVE-2026-25302/`):

| Plik                                             | Zawartość                                               |
| ------------------------------------------------ | ------------------------------------------------------- |
| `xbl_authpath.md`                                | funkcje wokół stringów auth + dekompilacje              |
| `xbl_authtree.md`                                | drzewo wywołań `0x82000210`/`0211` w górę do loadera    |
| `xbl_funcs.md`, `xbl_funcs2.md`                  | dekompilacje `FUN_0c264640/808/b3c/c9c`, `FUN_0c261208` |
| `xbl_magicbytes.md`                              | skan porównań magicznych bajtów (ELF/MBN)               |
| `xbl_boottable.md`                               | zrzut `boot_config_data_table` (flagi per-wpis)         |
| `abl_auth.md`, `abl_noauth.md`, `abl_callers.md` | ścieżka AVB / no-auth w `LinuxLoader.efi`               |
| `tz_secimgauth.md`                               | skan TZ pod kątem SCM `0x210`–`0x213`                   |
| `~/opw3-re/CVE-2026-25302/xbl_authdispatch.md`   | referencje do `Auth Metadata` / `Segments hash check`   |

Rekord CVE: `/tmp/opencode/cve.json` (CISA Vulnrichment, pełna lista 286 produktów).

---

## 9. Aktualizacja: stan urządzenia A.165 i publiczny status CVE (2026-12-09)

### Odczyt bez restartu urządzenia

Odczytano właściwości przez ADB, gdy zegarek działał w Wear OS:

| Pole                              | Odczyt                                                                                          |
| --------------------------------- | ----------------------------------------------------------------------------------------------- |
| Model/build                       | `OPWWE251`, `OPWWE251_11_A.165.260910`                                                          |
| Android                           | 14, SDK 34                                                                                      |
| `ro.build.version.security_patch` | `2026-08-01`                                                                                    |
| `ro.vendor.build.security_patch`  | `2026-08-01`                                                                                    |
| Kernel                            | `5.15.185-android14-11-maybe-dirty`                                                             |
| `ro.bootloader`                   | `unknown` / brak użytecznej wersji                                                              |
| Build fingerprint                 | `OnePlus/OPWWE251/OPWWE251:14/AW2A.240903.001.A3.OPWWE251_11_A.165.260910/01:user/release-keys` |

ADB observation Evidence ID: `ev_a9e0877ad15197c1b0d7e3a804c2a2edf9464e1680c9becba73723b296da36eb`.
Tożsamość builda i poziom SPL są obserwacją urządzenia. Nie ujawniają wersji XBL/TZ ani nie dowodzą, że ich poprawka jest obecna.

### Co zawiera lokalny zrzut A.165

`/home/zek/Pobrane/OPWWE251-A.165-dump.zip` zawiera obrazy `boot`, `vendor_boot`, `dtbo`, `recovery`, `vbmeta`, `vbmeta_system`, `system`, `system_ext`, `product`, `vendor`, `system_dlkm` i `vendor_dlkm`. Nie zawiera `xbl.elf`, `tz.mbn` ani innych obrazów boot chainu Qualcomm, które pozwoliłyby porównać ścieżkę uwierzytelniania A.165 z A.127. Wcześniejsza analiza XBL/TZ w tym raporcie dotyczy wyłącznie firmware A.127.

### Zewnętrzny status i ocena

- Rekord CVE Qualcomma wymienia `Snapdragon W5+ Gen 1 Wearable Platform` i `SW5100` jako produkty affected. Opis CVE dotyczy weryfikacji podpisów przy przetwarzaniu partycji non-ELF.
- Android Security Bulletin z listopada 2026 wymienia `CVE-2026-25302` jako problem closed-source Qualcomm o wysokiej wadze, ref. `A-532130009`.
- SPL urządzenia (`2026-08-01`) jest wcześniejszy niż poziom z listopada 2026. Jest to przesłanka, że poprawka nie dotarła w tym buildzie, ale sam SPL Androida nie pozwala stwierdzić, czy OnePlus nie dostarczył poprawki bootloadera osobno.
- W publicznych źródłach sprawdzonych 2026-12-09 nie znaleziono PoC ani potwierdzenia wykorzystania w praktyce. To nie dowodzi, że prywatny exploit nie istnieje.

**Wniosek dla A.165: status nierozstrzygnięty, z podwyższonym podejrzeniem braku poprawki.** Platforma jest na liście Qualcomma, a SPL urządzenia wyprzedza publikację poprawki. Nie ma jednak A.165 XBL/TZ ani identyfikowalnej wersji bootloadera, więc nie wolno opisywać zegarka jako potwierdzenie podatnego albo załatanego firmware. Statyczne potwierdzenie wymagałoby oryginalnych A.165 obrazów XBL/TZ oraz porównania z wersją poprawioną wskazaną przez Qualcomm/OnePlus.

### Bezpieczny następny krok

Nie testować tego przez podmianę `dspso.bin`, `NON-HLOS.bin` ani żadnej partycji: taki eksperyment może uszkodzić boot chain lub współpracujące firmware. Bezpieczna weryfikacja użytkowa to sprawdzić dostępność oficjalnej aktualizacji OnePlus i po jej zainstalowaniu ponownie odczytać `ro.build.version.security_patch`, fingerprint i dostępne, nieinwazyjne informacje o bootloaderze. Sam odczyt nowszej daty SPL będzie przesłanką, nie bezpośrednim dowodem poprawki XBL/TZ.

### Źródła publiczne

- [CVE Record — CVE-2026-25302](https://www.cve.org/CVERecord?id=CVE-2026-25302)
- [Android Security Bulletin — November 2026](https://source.android.com/docs/security/bulletin/2026/2026-11-01)
- [Qualcomm Security Bulletin — October 2026](https://docs.qualcomm.com/product/publicresources/securitybulletin/october-2026-bulletin.html)
