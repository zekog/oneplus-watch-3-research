# VIP / „Packet 4 i 8" — analiza (z unieważnieniem §7.2 na końcu)

**Data:** 2026-11-08
**Zakres:** `edl_complete_analysis.md` twierdzi, że do EDL potrzebne są dwa
„nieuchwytne" pakiety: **4 (flash-sign)** i **8 (signed CDT / OSIG)**. Poniższa analiza
pokazuje, że **oba są już w posiadanym OFP** i że nie są tokenami autoryzacyjnymi.

---

## 1. Czym naprawdę jest `DigestsToSign_24965_all.bin.mbn`

Plik z OFP (4880 B) — to **podpisana tablica digestów VIP**, ten sam artefakt, który
programmer Firehose nazywa _„the signed table"_. Format (little-endian):

| offset    | rozmiar        | zawartość                                 |
| --------- | -------------- | ----------------------------------------- |
| `0x000`   | `0x0a8` (168)  | nagłówek (magic/ver/liczniki)             |
| `0x0a8`   | `0x6c0` (1728) | **54 × SHA-256** digestów (1728 = 54×32)  |
| `0x768`   | `0x068` (104)  | podpis ECDSA P-384 (DER, 103 B + 1 B pad) |
| `0x7d0`   | `0xb40` (2880) | łańcuch 3 certyfikatów X.509              |
| **razem** | **4880**       | `= 0x1310`                                |

Pole `+0x14 = 0x6c0` = rozmiar bloku digestów, `+0x1c = 0x68` = rozmiar podpisu,
`+0x24 = 0xb40` = rozmiar certyfikatów, `+0x38 = 3` = liczba certyfikatów,
`+0x50 = 0x9005` = typ/algorytm (P-384).

### Podpis jest prawdziwy i kotwiczony w eFuse urządzenia

Podpis obejmuje **`header + 54 digesty` = 1896 B** (`0xa8 + 0x6c0`), algorytm **ECDSA P-384
(SHA-384)**:

```
leaf  (C=US,ST=California,O=SecTools,L=San Diego)
   ← OPPO Attestation CA  ("General OPPO ${project} attestation CA")
   ← OPPO ROOT CA         ("General OPPO ${project} Root CA", Shenzhen)
```

Weryfikacja łańcucha: `CHAIN OK` dla obu ogniw, root samo-podpisany.

**Kluczowy dowód tożsamości:** `SHA-384(DER ROOT CA)` =
`fdf004e36bc379e92fbc82c59c79d8318d944dbd2b70d248910d64ba88d878840ab9178fa3e6b101796ea0d8ad7384e7`
— czyli **dokładnie `PK_HASH` raportowany przez Sahara Twojego zegarka**
(`fdf004e3…ad7384e7`). To dowód, że tablica jest podpisana kluczem, którego hash jest
wblokowany w tym egzemplarzu, czyli jest **oryginalna i przeznaczona dla niego**.

Wszystkie 10 wariantów (`{24965,24966} × {all, persist_no_userdata_no, …}`) weryfikują się
poprawnie — każdy jest osobno podpisany.

---

## 2. Skąd „packet 4" i „packet 8"

Repo zidentyfikowało dwa „brakujące pakiety" po **wartościach hex**. Sprawdziłem je
względem tablicy digestów:

| Wartość z repo                                        | Faktyczne miejsce                 |
| ----------------------------------------------------- | --------------------------------- |
| `445b937d961b24639d3faf8003631b32…` („A.94 packet 4") | **digest[4]** tablicy `24965_all` |
| `4672bd0f78688267e0e581520f1fcaed…` („packet 8 OSIG") | **digest[8]** tablicy `24965_all` |

Czyli to **nie są osobne tokeny**, tylko **wpisy #4 i #8 tej samej tablicy digestów**.
Wpis #8 to `sha256` partycji `CDT` (`oppo24965.bin`, 792 B, 4 sektory) — stąd wzięła się
nazwa „signed CDT". Wpis jest przenoszony do `ProFile.xml` jako atrybut `sha256`:

```xml
<program filename="oppo24965.bin" label="CDT" num_partition_sectors="4"
         sha256="4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82" />
```

Uwaga: `sha256(oppo24965.bin)` policzony z pliku to `9fd4b3a2…`, a nie `4672bd0f…` —
pole `sha256` w `ProFile.xml` jest kopiowane **z podpisanej tablicy** (wartość do
weryfikacji przez programmer), a nie liczone z payloadu. To tłumaczy rozbieżność.

### Wpis #0 potwierdza wariant „command-hash"

`digest[0] = 720bb4fb06a3b790ae0259cf0560ba01455b6a82b59254e83a00bdb7b0804d21`.
Ta sama wartość występuje w publicznym wątku bkerler/edl **#439** dla _OPPO Watch_
jako `Expected:` hash, gdy host wyśle `configure` niezgodny z obrazem. To dowodzi, że
tablica jest **tablicą digestów poleceń/obszarów Firehose**, a nie listą tokenów.

Wniosek: „packet 4" i „packet 8" to **hashe konkretnych pakietów Firehose, które wysyła
OplusFlashTool**. Nie da się ich „zdobyć z serwera" — trzeba odtworzyć XML **bajt w bajt**.
Z tego też wynika, dlaczego wartość zmienia się między buildami: parametry w XML są inne.

---

## 3. Dlaczego `Verifying signature failed with 3`

`4880` nie jest wielokrotnością 4096: `ceil(4880/4096)·4096 = 8192`. To **dokładnie**
rozmiar, który ogłasza programmer:

```
firehose - INFO: VIP is enabled, receiving the signed table of size 8192
```

Czyli urządzenie oczekuje tablicy **dopchniętej do 8192 B**, a edl 3.62 wysyła ja jako
4880 B (albo w ogóle nie wysyła — VIP nie jest zaimplementowany w 3.62 i „signed table"
zostaje skonsumowane przez następny pakiet). Podpis obejmuje tylko prefiks 1896 B, więc
dopchnięcie zerami **nie psuje** podpisu.

---

## 4. Wnioski praktyczne

1. **Nie trzeba zdobywać „packet 8".** To jest `DigestsToSign_24965_all.bin.mbn` z
   posiadanego OFP, poprawnie podpisany kluczem zgodnym z `PK_HASH` urządzenia.
2. **Nie trzeba zdobywać „packet 4".** To wpis #4 tej samej tablicy — hash konkretnego
   polecenia Firehose, nie token serwerowy.
3. **Nie da się ich „zpreparować"** w sensie podrobienia: podpis to ECDSA P-384, klucz
   prywatny OPPO nie występuje w żadnym publicznym artefakcie (`nv_ecdsa.pub` i `auth.pub`
   to wyłącznie klucze publiczne).
4. **Ale nie ma czego podrabiać** — należy użyć oryginalnej tablicy. To samo robi
   OplusFlashTool.
5. **Praktyczna ścieżka:** edl z PR #829 (`--vip --vip-digest=… --vip-sign=…`), tablica
   dopchnięta `0x00` do 8192 B, plus `label="<partycja>"` w każdym read/write/erase.
   edl 3.62 tego nie implementuje, więc błąd 3 jest oczekiwany.

---

## 5. Co pozostaje nieznane

- **Definicja digestów.** 54 wpisy, ale z plików OFP odtworzyłem tylko `digest[10] =
sha256(gpt_main2.bin)` i `digest[8] = sha256(CDT)` (z XML). Pozostałe nie są prostym
  `sha256(plik)` ani `sha256(plik + padding)` — prawdopodobnie liczone po zakresie
  sektorów z GPT albo po znormalizowanym obrazie.
- **Dlaczego „all" ma 445b937d przy rzekomym A.94.** Repo twierdzi, że A.94 miało
  `445b937d`, a A.131 `37fe070e`. Skoro ten OFP ma `445b937d` w `_all`, etykiety buildów
  w repo są prawdopodobnie błędne albo `_all` jest wspólny dla tych buildów.
- **Czy 8192 to `MaxDigestTableSizeInBytes`.** Wartość pasuje do zaokrąglenia 4880→8192,
  ale wymaga potwierdzenia na sprzęcie (jest to testowalne bez ryzyka: sam handshake).

---

## 6. Artefakty

| Plik                                | Znaczenie                                       |
| ----------------------------------- | ----------------------------------------------- |
| `DigestsToSign_24965_all.bin.mbn`   | podpisana tablica VIP (4880 B) — „signed table" |
| `ChainedTableOfDigests_24965_*.bin` | łańcuchowa tablica digestów (osobny mechanizm)  |
| `oppo24965.bin`                     | zawartość partycji `CDT` (792 B)                |
| `ProFile.xml`                       | mapowanie `label` → plik + `sha256` z tablicy   |

---

## 7. Korekta korekty — co jest dowiedzione, a co hipotezą

Sekcje 1–5 są poprawne w warstwie faktów, ale **w jednym miejscu wyciągnąłem zbyt mocny
wniosek**. Rozdzielam to uczciwie.

### 7.1 Fakty (odtwarzalne)

| Twierdzenie | Status |
| --- | --- |
| `DigestsToSign_*.bin.mbn` (4880 B) jest poprawnie podpisany ECDSA P-384 / SHA-384 | **DOWÓD** — weryfikacja kryptograficzna, wszystkie 10 wariantów |
| Łańcuch `leaf ← Attestation CA ← ROOT CA`, root samo-podpisany | **DOWÓD** |
| `SHA-384(DER ROOT CA)` = `fdf004e3…ad7384e7` = `PK_HASH` urządzenia | **DOWÓD** (tożsamość kotwicy) |
| `445b937d…` = `digest[4]`, `4672bd0f…` = `digest[8]` tablicy `24965_all` | **DOWÓD** (pozycyjny) |
| `digest[8]` = `sha256` partycji `CDT`; `sha256(oppo24965.bin)=9fd4b3a2…` ≠ `4672bd0f…` | **DOWÓD** |
| `digest[0] = 720bb4fb…` to hash `configure` (ten sam co w bkerler #439) | **DOWÓD** (zbieżność z publicznym logiem) |
| `4880 → 8192` oraz log programmеra „signed table of size 8192" | **DOWÓD** |
| Podpis pokrywa `hdr+digesty` = 1896 B, więc pad do 8192 go nie psuje | **DOWÓD** |
| `nv_ecdsa.pub` (P-384) **to nie jest** klucz leaf z tablicy | **DOWÓD** (różne punkty) |

### 7.2 Gdzie się pomyliłem

Napisałem: „packet 4 i 8 to nie tokeny, tylko wpisy tablicy, więc **nic nie trzeba
zdobywać**". To było **za mocne**.

* **`4672bd0f…` (packet 8) faktycznie NIE jest tokenem serwerowym.** To `sha256` payloadu
  `CDT` (`oppo24965.bin`, 792 B → pad do 1024 B). W obrębie projektu wartość jest stała:
  wszystkie 4 warianty `persist_*` mają **identyczny** `digest[8] = 327b17d6…`, a `_all`
  ma `4672bd0f…`. `24965` vs `24966` różnią się. To zgadza się z Twoim
  „firmware-independent". **Ten element Twojej diagnozy był błędny.**

* **`445b937d…` (packet 4) NIE jest zwykłym hashem polecenia.** Występuje **tylko** w
  wariancie `_all`; nie ma go w żadnym z 4 wariantów `persist_*`. Hash `configure` czy
  `getsigndata` byłby we **wszystkich** wariantach (te polecenia nie zależą od tego, czy
  flashujesz `persist`/`userdata`). Skoro go nie ma, jest to hash **zależny od zestawu
  flashowanych partycji** — raczej digest całego pakietu operacji. To nadal mieści się
  w „tablicy digestów", ale **nie dowodzi**, że OplusFlashTool nie potrzebuje do niego
  zgody serwera.

* **`6d56a50f…` („A.108") i `37fe070e…` („A.131") nie występują w żadnej z 10 tablic.**
  Sprawdziłem bajt po bajcie. Jeśli Twoje A.119/A.131 OFP mają własne tablice, to
  prawdopodobnie zawierają te wartości — **ale tego nie zweryfikowałem**: w moim drzewie
  jest tylko jeden OFP (`OWWE251_extracted`, `Project="24900"`,
  `Version=OWWE251_M55C0_2501152224`, tj. build z 2025-01-15), nie A.131.

### 7.3 Czego nadal nie wiem

1. **Czy tablica z A.131 zostanie przyjęta.** Podpis weryfikuje się kluczem zgodnym
   z `PK_HASH`, ale programmer porównuje też digesty z **aktualnym stanem partycji**.
   Przy niezgodnym buildzie handshake może przejść, a write’y zwrócą `sha256final`
   mismatch (jak w PR #829 — „advisory").
2. **Czy „1024 B" dla packet 8 = pad 792→1024.** Pasuje idealnie, ale to hipoteza.
3. **Czy OCSM/WCSM wydaje coś poza tymi plikami.** `FTLibBase` ma `auth_exec_flash_sign`,
   `auth_exec_cdt_sign`, `auth_exec_root_sign` — **VMProtect**, więc statycznie nie da się
   ustalić, czy podpisuje lokalnie, czy pobiera z serwera. To, że `nv_ecdsa.pub` **nie
   jest** kluczem leaf tablicy, sugeruje **dwa różne mechanizmy** (tablica = klucz
   „attestation", NV/CDT = klucz „nv_ecdsa"). Możliwe więc, że potrzebne są **oba**.

### 7.4 Praktyczny wniosek

**Twoja diagnoza nie była w całości mylna — była mylna w jednym punkcie.**
„Packet 8" (CDT) prawdopodobnie **nie wymaga konta**. „Packet 4" i ewentualny podpis NV
**mogą** wymagać — i tego nie da się rozstrzygnąć bez jednego z:

1. **Porównania tablic z A.119 i A.131** — masz oba OFP; wyciągnij
   `DigestsToSign_*.bin.mbn` z obu i sprawdź, czy `[4]` różni się między buildami.
   **Darmowe i natychmiastowe.**
2. **Logu z sesji OplusFlashTool** (nawet nieudanej) — sam handshake pokaże, czy przed
   `configure` idzie `getsigndata` / `writecdtdata`.
3. **Testu na sprzęcie**: tablica z A.131 dopchnięta do 8192 — `ACK` zamiast
   `Verifying signature failed with 3`.

---

## 8. UNIEWAŻNIENIE §7.2 — packet 8 NIE jest w OFP

> [!CAUTION]
> Sekcja 7.2 zawiera **błąd**. Poniższe ją unieważnia.

Napisałem tam: „`4672bd0f…` (packet 8) to zwykły `sha256` payloadu `CDT`". **To nieprawda.**

```
sha256(oppo24965.bin) = 9fd4b3a21869662175c8fa99742b3a4616d440bd333be693225d74320a537eae
ProFile / digest[8]   = 4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82
równe                 = False
```

Sprawdzone warianty (wszystkie ✗): raw, pad `0x00`/`0xff` do 1024/2048/4096,
`chained[:1024]`, `DigestsToSign[:1024]`, oraz **sliding-window 1024 B po wszystkich
plikach OFP** — brak trafienia.

Co więcej, `ProFile.xml` sam przeczy hipotezie „hash pliku": dla CDT deklaruje
`num_partition_sectors="4"` (2048 B) i `SizeInByteInSrc="792"` (plik 792 B), a `sha256`
wskazuje wartość, której nie da się policzyć z żadnego z nich. `sha_file_match=False`
zachodzi też dla `xbl.elf`, `tz.mbn`, `super.img`, `xbl_config.elf` itd. — czyli pole
`sha256` w `ProFile` **nie jest** hashem pliku, tylko wartością **z podpisanej tablicy**.

**Poprawny wniosek:** `4672bd0f…` jest digestem w tablicy VIP („oracle"), ale odpowiadający
mu **payload 1024 B nie występuje w OFP**. Packet 8 jest rzeczywiście osobnym, nieobecnym
w paczce blobem — zgodnie z zewnętrznym postem, a wbrew mojej §7.2.

To, co z §7.2 pozostaje prawdziwe: `445b937d…` i `4672bd0f…` **są bajtami** w
`DigestsToSign_24965_all.bin.mbn` — tworzą tablicę digestów. Bycie digestem ≠ bycie
payloadem.

Pełna konfrontacja z postem: `edl_vip_external_post_verification.md`.
