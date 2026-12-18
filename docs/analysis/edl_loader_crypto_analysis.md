# Ścieżka ③ — czy loadery EDL są zaszyfrowane? Analiza kryptograficzna

**Data:** 2026-11-09
**Cel:** sprawdzić, czy `prog_firehose_*.elf` z OFP da się odszyfrować kluczem z XBL.
**Wynik:** **hipoteza obalona** — te pliki nie są zaszyfrowanym loadrem, a mimo to ścieżka
daje jeden nowy, użyteczny fakt.

---

## 1. Co ustaliłem (pomiary)

### 1.1 To nie jest kompresja

Brak nagłówków `zlib/gzip/xz/lzma/bzip2/lz4` na początku. Dodatkowo powtarzający się
blok 16 B występuje **2787 razy na dystansie do 0x82ff0** — żaden słownik kompresji nie
sięga 500 KB w tył.

### 1.2 To jest szyfrogram (statystycznie)

```
chi-square loadera      = 69 320.8   (df=255)
chi-square AES-ECB      = 67 883.9   (kontrola)
entropia                = 7.9305
unikalne bajty          = 256/256
```

Loader jest statystycznie **nieodróżnialny od AES-ECB**. To potwierdza wcześniejszy
`entropy 7.93` z `cve_2026_25262_analysis.md`.

### 1.3 ALE: rozkład bloków przeczy ECB

```
bloki identyczne (a vs b):  4.9%
bloki całkiem różne (16 B): 89.4%
bloki częściowo różne:      5.7%
```

Dla czystego ECB oczekiwałbym ~100% w (0 lub 16). Tu jest 5.7% „pomiędzy".

### 1.4 Rozstrzygnięcie: bloki różnią się **jednym bajtem**

```
0x3a0 : e4743035 fd 9a2f17 0e835546 84690aad
0x1000: e4743035 fb 9a2f17 0e835546 84690aad
                    ^^ tylko bajt 4
```

W AES-ECB zmiana 1 bajtu plaintextu daje **lawinę** (~50% bajtów ciphertextu). Tu zmienia
się **dokładnie 1 bajt**. To wyklucza ECB **i** każdy szyfr blokowy z lawiną.

Warianty bajtu 4 w „bloku A": `fd` ×2787, `fc` ×2, `fb` ×1, `e5` ×1 — czyli to **licznik**,
nie kryptogram.

### 1.5 Keystream z nagłówka ELF nie pasuje

```
znany plaintext ELF64 : 7f454c4602010100 0000000000000000 0200b70001000000
ciphertext            : 982a75029d8e0e51 f0ed006679d12ddd ccd646dc6c2bb577
keystream             : e76f39449f8f0f51 f0ed006679d12ddd ced6f1dc6d2bb577
```

Powtórzenie keystreamu (okres 16) i XOR całego pliku → entropia **7.925** (nadal szyfrogram,
brak stringów). Czyli to nie prosty XOR z krótkim okresem.

### 1.6 Brak wspólnych fragmentów z plaintextem

`prog_firehose_ddr.elf` (573 440 B) vs `xbl_embed_devprg.elf` (163 840 B):
**0 wspólnych fragmentów 32-bajtowych**. To **nie są** te same obrazy.

---

## 2. Dlaczego hipoteza z §B3 upada

Założyłem: „skoro w XBL jest czysty ELF (`0x279000`), a loadery są zaszyfrowane tym samym
kluczem, to klucz jest w XBL i da się je odszyfrować". Trzy błędy w tym założeniu:

1. **`xbl_embed_devprg.elf` to nie Firehose.** `firehose_search/REPORT.md` i
   `fhloaderparse_xbl.log` identyfikują go jako **XBLRamDump** (`XBLRamDump.dll`,
   entry `0xC353000`), z protokołem **Sahara memory dump**, nie Firehose.
   To inny program, inny format, inny cel.
2. **Loadery mają inną strukturę niż ELF.** Brak wspólnych fragmentów, brak nagłówka ELF
   nawet po XOR, entropia jak ciphertext, ale bloki różnią się bajtem → to **nie jest**
   zaszyfrowany ELF, a **kontener/patchowany obraz**.
3. **`md_encr_key_aes.BIN` w XBL to nie klucz do loaderów.** To nazwy plików, które XBL
   **wczytuje z partycji** (`md_encr_key_aes.BIN`, `md_encr_key_iv.BIN`,
   `md_encr_key_mac.BIN`) — mechanizm **modem metadata encryption**, nie Firehose.
   Sam klucz nie jest w XBL.

### 2.1 Co to więc jest

Najbardziej prawdopodobne: **obraz typu „QC devprg container"** — binarka z zaszyfrowaną
sekcją i **jawnym licznikiem/strukturą** w regionach `A` (runy do 14 800 B). Regiony
`A` to nie dane, a **wypełnienie** (wzór z licznikiem co 16 B), czyli tablice/padding.
To pasuje do 140 stron × 4 KiB = 560 KiB i do regionów entropii 4.0–5.5 na granicach stron.

**Konsekwencja: nie ma „klucza do wyciągnięcia", bo nie ma tu jednego szyfrogramu do
odszyfrowania.** To zamknięty, podpisany kontener producenta.

---

## 3. Co z tego zostaje jako realna ścieżka

Mimo obalenia §B3, jedna rzecz się **wzmocniła**:

### 3.1 Loadery A.1xx są „nowe" — więc B2 (stary podatny programmer) też odpada

`/439` mówi, że „free off-VIP" to bug **starego** `prog_firehose_sm8550_ddr.elf`,
naprawiony w nowszych. Twoje loadery pochodzą z A.1xx, mają statystykę ciphertextu
i są w kontenerze — czyli **po łatce**. To spójne z Twoim `Verifying signature failed with 3`
(zamiast `verify passed`).

### 3.2 Kluczowa pozostała ścieżka: **leak musi zawierać SW5100**, nie obejść

Skoro loadera nie da się odszyfrować, jedyne sensowne drogi to:

1. **leaked bundle z listopada 2025** — sprawdzić, czy zawiera `1a50e1` / `SW5100`
   (5 minut, patrz `edl_bypass_audit.md` §B1),
2. **starszy, niezałatany loader dla SW5100** — jeśli istnieje w jakimkolwiek OFP/OTA
   sprzed łatki,
3. **serwis OPPO** (jedyna droga gwarantowana).

### 3.3 Nowy fakt użyteczny dla testu B2

Bug „free off-VIP" wymaga **starego loadera**. Skoro Twoje są nowe, **nie ma sensu**
próbować sekwencji `getsigndata → verify → --signeddigests` na obecnych plikach —
to strata czasu. Zamiast tego: znaleźć loader SW5100 z **wcześniejszego** builda.

---

## 4. Wniosek

| Hipoteza                                    | Wynik                                                         |
| ------------------------------------------- | ------------------------------------------------------------- |
| Loadery są AES-ECB, klucz w XBL             | **OBALONA** — bloki różnią się 1 bajtem, brak lawiny          |
| Loadery są kompresją                        | **OBALONA** — brak nagłówków, 2787 powtórzeń na 500 KB        |
| Loadery są prostym XOR-em z krótkim okresem | **OBALONA** — okres 16 nie daje plaintextu                    |
| `xbl_embed_devprg.elf` to Firehose          | **OBALONA** — to XBLRamDump (Sahara dump)                     |
| `md_encr_key_aes.BIN` to klucz do loaderów  | **OBALONA** — to modem metadata encryption, klucz na partycji |
| Loadery A.1xx są po łatce „free off-VIP"    | **POTWIERDZONA** (spójne z objawem)                           |

**Ścieżka ③ jest zamknięta.** Nie ma klucza do wyciągnięcia, bo loadery to zamknięty
kontener producenta, a nie pojedynczy szyfrogram.

Realnie zostają **dwie** drogi: leak z listopada 2025 (sprawdzić pokrycie SW5100) albo
starszy loader SW5100. Plus serwis OPPO.
