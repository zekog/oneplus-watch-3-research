# Czy istnieje jakikolwiek bypass EDL/VIP na OPWWE251? — audyt ścieżek

**Data:** 2026-11-09
**Pytanie:** „nie ma żadnego CVE, żadnego bypassa, kompletnie nic, żeby to obejść?"

Odpowiedź krótka: **są cztery realne ścieżki, o których wcześniej nie pisałem** — i żadna
nie jest „CVE". Ale są też trzy, które wyglądają obiecująco i **nie działają**. Poniżej
rozdział, bo mieszanie ich to właśnie źródło mitów.

---

## A. Ścieżki, które NIE działają (i dlaczego)

### A1. „Packet 8 to hash CDT z OFP" — ODRZUCONE

```
sha256(oppo24965.bin) = 9fd4b3a2…  ≠  4672bd0f…  (packet 8)
```

Sliding-window 1024 B po wszystkich 84 plikach OFP — brak trafienia.

### A2. „Padding do 8192 naprawi `Verifying signature failed with 3`" — WĄTPLIWE

Sprawdziłem kryptograficznie: podpis pokrywa prefiks 1896 B (`0xa8 hdr + 0x6c0 digests`),
więc dopchnięcie zerami do 8192 **nie psuje** podpisu (potwierdzone dla obu długości).
Ale to znaczy też, że **pad nie jest przyczyną błędu 3** — gdyby framing był jedynym
problemem, edl 3.62 zwracałby „label cannot be null", nie „signature failed".
Błąd 3 = odrzucenie kryptograficzne, nie transportowe.

### A3. „Podmienić tablicę na własną" — ODRZUCONE

Tablica jest podpisana ECDSA P-384 kluczem, którego `SHA-384(ROOT CA) = fdf004e3…`
jest wblokowany w eFuse Twojego egzemplarza. Bez klucza prywatnego OPPO nie da się
stworzyć akceptowalnej tablicy.

### A4. CVE-2026-25302 — NIE JEST bypassem EDL

To luka w weryfikacji obrazów **nie-ELF w boot chainie** (XBL/TZ `SecImgAuth`), nie w VIP.
Dotyczy ładowania `dspso.bin`/`NON-HLOS.bin` przy **bootowaniu**, nie zapisu przez EDL.
Nie pomoże w EDL, bo EDL jest przed boot chainem.

---

## B. Ścieżki, które SĄ realne (i których wcześniej nie wymieniłem)

### B1. Leak Firehose + Digest/Sign — **najbardziej obiecujące**

Listopad 2025: były pracownik OPPO wyciekł loadery Firehose dla większości modeli
Qualcomm, razem z plikami **Digest i Sign**. Narzędzia:
`z4g7298d6b/OP_Flash_Tool`, `salokrwhite/OplusEdlTool`, `stanley-fork/OP_Flash_Tool`.
Procedura (XDA, autor `rasheed9999`):

```
1. wyślij programmer
2. wyślij digest
3. <verify value="ping" EnableVip="1"/>
4. wyślij sign file
5. po "INFO: verify passed" -> <sha256init Verbose="1"/>
6. teraz read/write/erase działają (z label= i filename=)
```

**Problem dla Ciebie:** publiczne listy pokrycia obejmują Snapdragon 8 Elite / 8 Gen 1-4 /
888 / 695 / 710 / 765G / 845 / 662 / 460. **SW5100 / monaco nie występuje na żadnej
liście.** Co gorsza, w bkerler/edl #426 (dokładnie Twój SoC, `HWID 0x001a50e1…`, Monaco,
TicWatch Pro 5) explicitnie napisano: _„There are currently no SDW5100 & SWP5100 Loaders
at this time"_ (2024). To było przed leakiem, ale nadal: **nie widziałem dowodu, że
leak obejmuje wearable W5.**

**Warto sprawdzić — to jedna komenda.** Jeśli w leaked bundle jest
`*_1a50e1*` albo `*SW5100*`, to jest Twoje wyjście. Jeśli nie — nie.

### B2. „free off-VIP" na starszych programmerach (bug, nie CVE)

bkerler/edl #439 udokumentował to wprost dla sm8550:

> _„This is a vulnerability in `prog_firehose_sm8550_ddr.elf`, which has been fixed in
> new versions, such as OnePlus ACE3, but can still be implemented with older versions"_

Sekwencja: `getsigndata` → `verify` → **`--signeddigests=<cokolwiek>`** → `sha256init`.
Na podatnym programmerze `verify` przechodzi **bez** prawdziwego podpisu.

**Problem dla Ciebie:** Twoje trzy stock loadery (`ddr`, `fwupdate`, `mcuupdate_bes`)
są **zaszyfrowane** (entropia 7.93–7.99, brak ELF magic, brak stringów) i pochodzą
z A.1xx — czyli **najprawdopodobniej już po łatce**. To pasuje do „Verifying signature
failed with 3" zamiast „verify passed".

### B3. Plaintext devprg **jest** w XBL — nowy trop

Odkryłem, że `xbl.elf` zawiera **drugi, nieszyfrowany obraz ELF** pod offsetem `0x279000`
(`xbl_embed_devprg.elf`, 163 840 B, AArch64, entry `0x0c353000`). To embedded programmer /
Sahara agent. Jest **czysty** — Ghidra go parsuje, są stringi.

Dodatkowo XOR trzech zaszyfrowanych programmerów pokazuje strukturę: **1637 identycznych
bloków 16 B** między `ddr` a `fwupdate`, oraz wspólny 24-bajtowy prefiks z różnicami
na `+0x18` (jak `e_entry`). To znaczy, że szyfrowanie jest **deterministyczne z tym samym
kluczem** — czyli to nie AES-CBC z losowym IV, a coś w rodzaju ECB/CTR z kluczem
siedzącym w XBL/PBL. **Jeśli klucz jest w `xbl.elf`, można odszyfrować loadery.**

To najlepszy techniczny trop, jaki widzę, i nikt go nie zbadał. Ale to **research projekt**,
nie „obejście na dziś".

### B4. Twoje własne OFP A.119 / A.131 — nierozstrzygnięte

Masz dwa OFP, ja mam tylko jeden (`Project="24900"`, build 2025-01-15). **Nie sprawdziłem**,
czy tablice `DigestsToSign` różnią się między buildami. To jest darmowy test:

```bash
# w obu rozpakowanych OFP
python3 -c "
import glob,hashlib
for f in sorted(glob.glob('DigestsToSign_*_all.bin.mbn')):
    d=open(f,'rb').read()
    print(f, hashlib.sha256(d).hexdigest()[:16], 'digest[4]=',d[0xa8+128:0xa8+160].hex()[:16])
"
```

Jeśli `digest[4]` różni się między A.119 i A.131 → potwierdza „per-firmware packet 4".
Jeśli jest taki sam → cała teoria „per-firmware" upada i trzeba szukać dalej.

### B5. OSIG (druga warstwa) — **czy w ogóle istnieje na SW5100?**

Jack Summers (LinkedIn, 2026-09) opisał na SM8850 drugą warstwę po VIP:

> _„Strings in OPPO's own programmer: `devprg_svip_check_permission`, `AUTH_INTRANET`,
> `AUTH_INTERNET`, `OSIG`, rights model ProjectWrite/ProjectRead/DigestWrite/DigestRead.
> The device generates a nonce, emits a challenge, and expects a blob signed by OPPO's
> server — verified against an RSA public key compiled into the programmer."_

**Sprawdziłem Twoje binaria:** `devprg_svip_check_permission`, `OSIG`, `AUTH_INTRANET`,
`AUTH_INTERNET` — **nie występują** ani w `xbl.elf`, ani w `tz.mbn`. (`xbl.elf` ma tylko
generic „Permission fault, first/second/third level" z MMU.) To sugeruje, że na SW5100
**nie ma drugiej warstwy OSIG** — czyli barierą jest tylko VIP.

To **dobra wiadomość** i jednocześnie argument, że B1/B2 mogłyby wystarczyć.

---

## C. Podsumowanie: co realnie zostało

| Ścieżka                                  | Status                                                | Wysiłek         |
| ---------------------------------------- | ----------------------------------------------------- | --------------- |
| A. CVE / krypto-bypass tablicy           | **nie istnieje**                                      | —               |
| B1. Leaked Digest+Sign dla SW5100        | **sprawdzić — 5 min**                                 | trywialny       |
| B2. Stary podatny programmer             | **mało prawdopodobne** (Twoje są zaszyfrowane, A.1xx) | średni          |
| B3. Odszyfrowanie loaderów kluczem z XBL | **realne, niezbadane**                                | duży (tygodnie) |
| B4. Porównanie tablic A.119 vs A.131     | **nierozstrzygnięte**                                 | trywialny       |
| B5. OSIG (druga warstwa)                 | **prawdopodobnie nie występuje** na SW5100            | —               |

**Odpowiedź na pytanie:** nie, to nieprawda, że „nie ma kompletnie nic". Są co najmniej
**dwie darmowe rzeczy do sprawdzenia dziś** (B1, B4) i **jedna poważna ścieżka badawcza**
(B3), której nikt nie tknął. Ale nie ma **gotowego** bypassu, a CVE-2026-25302 nim nie jest.

---

## D. Konkretne kroki na dziś

```bash
# 1) B4 - porównaj tablice z A.119 i A.131 (masz oba OFP)
for d in A119 A131; do
  python3 -c "
import glob,hashlib,sys
for f in sorted(glob.glob('$d/**/DigestsToSign_*_all.bin.mbn',recursive=True)):
    b=open(f,'rb').read()
    print(f.split('/')[-1], hashlib.sha256(b).hexdigest()[:12], b[0xa8+128:0xa8+144].hex())
"
done

# 2) B1 - sprawdz czy leak pokrywa SW5100 (HWID 0x001a50e1)
#    szukaj w OP_Flash_Tool / OplusEdlTool katalogow z "1a50e1", "SW5100", "monaco"
grep -riE "1a50e1|SW5100|SWP5100|monaco" OP_Flash_Tool/ OplusEdlTool/ 2>/dev/null

# 3) B3 - sprawdz czy klucz jest w XBL (punkt wyjscia)
#    xbl.elf @ 0x279000 = czysty ELF (xbl_embed_devprg.elf) - to agent Sahara/devprg
#    porownaj jego kod z zaszyfrowanymi loaderami
```

---

# CZĘŚĆ II — ścieżka ③ przebadana: wynik i NOWY, konkretny trop

**Data:** 2026-11-09 (kontynuacja)

## 5. Ścieżka ③ (klucz w XBL) — ZAMKNIĘTA

Szczegóły: `edl_loader_crypto_analysis.md`. Skrót:

| Test | Wynik |
| --- | --- |
| loadery = kompresja? | NIE (brak nagłówków, 2787 powtórzeń bloku na 500 KB) |
| loadery = AES-ECB? | **NIE** — bloki różnią się **1 bajtem**, brak lawiny |
| loadery = XOR z okresem? | NIE — okres 16 nie daje plaintextu (entropia 7.925) |
| `xbl_embed_devprg.elf` = Firehose? | **NIE** — to `XBLRamDump` (Sahara dump) |
| `md_encr_key_aes.BIN` = klucz do loaderów? | **NIE** — modem metadata encryption, klucz na partycji |

**Wniosek:** loadery to zamknięty kontener producenta, nie pojedynczy szyfrogram.
Nie ma „klucza do wyciągnięcia".

---

## 6. NOWY TROP (najważniejszy z całej analizy): `.verify` z serwera OPPO

Z publicznych źródeł (bkerler/edl #439, ezdiy/edl, XDA) wynika **dokładny protokół**,
który wyjaśnia objaw `Verifying signature failed with 3`:

### 6.1 Prawdziwa sekwencja VIP (nie to, co robi `edl 3.62`)

```
1. QSaharaServer -s 13:prog_firehose_ddr.elf      (loader)
2. digest table  (DigestsToSign_*.bin.mbn)       <-- MAMY z OFP
3. <verify value="ping" EnableVip="1"/>
4. sign blob (256 B, pad do 4096)                <-- TO JEST "packet 4"/.verify
5. "INFO: verify passed"
6. <sha256init Verbose="1"/>
7. read/write/erase z label=
```

### 6.2 `edl 3.62` tego NIE robi
README bkerler/edl: *„VIP is not yet supported"*. `edl` wysyła `configure` **zamiast**
digest table → programmer odrzuca kryptograficznie → **`Verifying signature failed with 3`**.
**Twój błąd nie musi być brakiem plików — to może być brak implementacji VIP w narzędziu.**

### 6.3 `.verify` to **256 B**, nie 4880 B, nie 8192 B
Az wprost z #439: *„1a0be5102e247b47… (256 bytes) -> prog_firehose_ddr.elf.verify"*.
Potwierdza: „The official flash tools also **don't use a 4K packet** for the sign data,
just 2K but I refer to a Sales flasher."

To **obala** hipotezę, że „packet 8" = 1024 B to ten sam blob. To dwa różne elementy:
- **packet 8** = 1024 B CDT (payload `oppo24965.bin` + pad) — Twoja diagnoza,
- **`.verify`** = 256 B blob z API `/api/tools/sign` — osobny mechanizm.

### 6.4 `.verify` **jest device- i loader-specific**
Cytat z #439:
> *„Verify blobs are chip (and the associated loader used) specific:*
> * SM8450: `831f51d4…`*
> * SM8550: `1a0be510…`"*

**To obala mit „device-independent, one capture unlocks every Watch 3".** Blob jest
związany z **parą (chip, loader)**, nie z projektem. Dla SW5100 trzeba **własnego**
bloba — nie da się użyć żadnego z publicznych.

### 6.5 Skąd go wziąć — dwie drogi
1. **MITM `/api/tools/sign`** w OplusFlashTool (nie ma cert pinningu — potwierdzone
   w `pinning_analysis.md`). Blob jest w polu `encrypt`/`signedDataStr`:
   ```python
   if "/api/tools/sign" in flow.request.path:
       flow.response = http.Response.make(200, json.dumps({...}))
   ```
2. **USBPcap** — pierwszy pakiet ~4123 B po `verify` (pcap w wątku #439).

### 6.6 Warunek użycia
> *„The 'encrypt' field can be reused on vulnerable loaders due to broken binding to
> signdata challenge, while for others, you need to retrieve it from OPPO's servers."*

Czyli: **jeśli Twój loader A.1xx ma złamane wiązanie challenge → jeden capture wystarczy
na zawsze.** Jeśli nie → blob jest jednorazowy i trzeba go pozyskiwać per sesja.

---

## 7. Zaktualizowana tabela ścieżek

| Ścieżka | Status po badaniach |
| --- | --- |
| ③ klucz szyfrowania w XBL | **ZAMKNIĘTA** — loadery nie są szyfrogramem |
| ⑦ `.verify` z MITM `/api/tools/sign` | **NOWA, NAJLEPSZA** — device/loader-specific, ale pozyskiwalny |
| ⑧ `edl` z PR #829 zamiast 3.62 | **NOWA** — błąd 3 może być tylko narzędziem |
| ① leaked bundle | **nadal warto** — sprawdzić pokrycie `1a50e1` |

## 8. Co zrobić TERAZ (kolejność)

```bash
# KROK 1 (5 min, darmowe): sprawdź czy to nie tylko brak VIP w edl 3.62
#   użyj PR #829 z digest table dopchniętą do 8192
edl printgpt --memory=ufs --lun=0 --skipinitialread \
  --vip --vip-digest=DigestsToSign_24965_all.bin.mbn --vip-sign=Sign.bin

# KROK 2: jeśli nadal 3 -> potrzebny .verify. MITM OplusFlashTool:
#   podmien /api/tools/sign response (patrz 6.5), albo USBPcap pierwszy pakiet 4123 B

# KROK 3: sprawdź leak pod 1a50e1/SW5100
grep -riE "1a50e1|SW5100|SWP5100|monaco" OP_Flash_Tool/ OplusEdlTool/ 2>/dev/null
```

**Najważniejsza zmiana wniosku:** `Verifying signature failed with 3` to **nie musi**
oznaczać „brak plików". To może być **`edl 3.62`, który nie umie VIP**. Zanim wydasz
pieniądze na serwis — sprawdź krok 1.
