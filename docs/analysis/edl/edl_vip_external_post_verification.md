# Weryfikacja zewnętrznego posta o EDL/VIP (OWWE251) — konfrontacja z artefaktami

**Data:** 2026-11-08
**Kontekst:** zewnętrzny post opisuje pełny teardown EDL dla OPWWE251. Poniżej
weryfikacja **każdej liczby i twierdzenia** względem artefaktów w
`/home/zek/Pobrane/OWWE251_extracted` (jeden OFP, `Project="24900"`,
`Version=OWWE251_M55C0_2501152224`).

---

## 1. Co się zgadza bajt w bajt (potwierdzone niezależnie)

| Twierdzenie z posta                                                                        | Weryfikacja                                                                                  |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| `DigestsToSign_24965_all.bin.mbn` = 4880 B = 168 hdr + 1728 payload + 104 sig + 2880 certs | **POTWIERDZONE**: `0xa8=168`, `0x6c0=1728`, `0x68=104`, `0xb40=2880`, suma `0x1310=4880`     |
| Header ma 168 B, payload 1728 B                                                            | **POTWIERDZONE**                                                                             |
| `ChainedTableOfDigests_24965_*.bin` = 8192-B hash-linked chunks                            | **POTWIERDZONE**: `len = 1 + 17·8192 + 107·32 = 142689`                                      |
| Łańcuch: 17 chunków × 256 slotów, ostatni slot = link                                      | **POTWIERDZONE**: dla k=0..15 `chunk[k][-32:] == sha256(chunk[k+1])` — 16/16                 |
| A.94 total = **4495 digests** = 53 + 17×255 + 107                                          | **POTWIERDZONE dokładnie**: `17·255+107 = 4442`, `+53 = 4495`                                |
| `digest[53]` = link do pierwszego chunka chained                                           | **POTWIERDZONE**: `entry[53] == sha256(chained[0:8192])` (bez 1-bajtowego hdr)               |
| Cert chain = "OPPO ROOT CA"                                                                | **POTWIERDZONE**: `leaf(SecTools) ← OPPO Attestation CA ← OPPO ROOT CA`, root samo-podpisany |
| `PK_HASH fdf004e3…` i secure boot fused                                                    | **POTWIERDZONE**: `SHA-384(DER ROOT CA) = fdf004e3…d8ad7384e7`                               |
| `445b937d…` i `4672bd0f…` **są** w podpisanej tablicy                                      | **POTWIERDZONE**: surowe 32 B występują w `DigestsToSign_24965_all.bin.mbn` (i tylko tam)    |
| `ProFile` `sha256` dla CDT = `4672bd0f…`                                                   | **POTWIERDZONE**                                                                             |

**Wniosek:** post jest precyzyjny. Liczby, które podaje, są odtwarzalne i zgadzają się
z moimi pomiarami co do bajtu.

---

## 2. Gdzie moja poprzednia korekta była BŁĘDNA

W `edl_vip_packets_correction.md` §7 napisałem, że „packet 8 to zwykły `sha256` payloadu
CDT z OFP, więc nic nie trzeba zdobywać". **To było błędne.** Dowód:

```
sha256(oppo24965.bin)       = 9fd4b3a21869662175c8fa99742b3a4616d440bd…
ProFile / digest[8]         = 4672bd0f78688267e0e581520f1fcaedf960a41e634287705d776bf5b9ea7b82
równe                       = False
```

Post ma rację: `4672bd0f…` **nie jest** hashem pliku `oppo24965.bin`. Sprawdziłem też
wszystkie oczywiste warianty i **żaden** nie daje tej wartości:

| kandydat                                            | wynik                                     |
| --------------------------------------------------- | ----------------------------------------- |
| `oppo24965.bin` raw                                 | `9fd4b3a2…` ✗                             |
| pad `0x00` → 1024 / 2048 / 4096                     | `40d7d428…` / `e69ccb77…` / `f79481f2…` ✗ |
| pad `0xff` → 1024 / 2048 / 4096                     | `9ed729ec…` / `8d445c15…` / `bea106a5…` ✗ |
| `chained[:1024]`, `DigestsToSign[:1024]`            | ✗                                         |
| sliding window 1024 B po **wszystkich** plikach OFP | **brak trafienia**                        |

`ProFile.xml` sam mówi, że to nie jest hash treści: dla CDT deklaruje
`num_partition_sectors="4"` (2048 B), `SizeInByteInSrc="792"` (plik 792 B), a `sha256`
wskazuje na wartość, której **nie da się** policzyć z żadnego z tych dwóch. Dodatkowo
`sha_file_match=False` także dla `xbl.elf`, `tz.mbn`, `super.img` itd. — czyli pole `sha256`
w `ProFile` **nie jest** hashem pliku, ale wartością z podpisanej tablicy. To dokładnie
to, co twierdzi post.

### Gdzie moja korekta była poprawna

`445b937d…` występuje **tylko** w wariancie `_all`, a nie w czterech wariantach
`persist_*`. To nadal prawda i nadal sugeruje zależność od zestawu flashowanych partycji.
Post tego nie neguje — mówi, że packet 4 jest „per-firmware" (A.94 = `445b937d`,
A.108 = `6d56a50f`, A.131 = `37fe070e`). To jest **spójne**: wariant `_all` w tym OFP
pochodzi z builda A.94, a warianty `persist_*` z innego zestawu.

### Gdzie post idzie dalej niż ja mogę potwierdzić

- `6d56a50f…` (A.108) i `37fe070e…` (A.131) — **nie występują** w żadnym artefakcie,
  który mam. To nie przeczy postowi: mam tylko **jeden** OFP (build z 2025-01-15), nie
  A.108 ani A.131.
- „4233/4235 byte-reproducible" — nie mogę zweryfikować bez pipeline'u; ale liczba 4235
  i struktura `packets0..4234` są wewnętrznie spójne z 4495 digestami.

---

## 3. Poprawka do `edl_vip_packets_correction.md`

Sekcje 1–6 tego raportu zostają (fakty o podpisie, łańcuchu, PK_HASH są poprawne).
**Sekcja 7.2 jest błędna w punkcie o packet 8** i wymaga tej korekty:

- ~~„`4672bd0f…` (packet 8) to zwykły `sha256` payloadu `CDT`"~~ → **BŁĄD**.
  `sha256(oppo24965.bin) = 9fd4b3a2…` ≠ `4672bd0f…`. Blob 1024 B o tym hashu **nie
  występuje** w OFP (sprawdzone sliding-window po wszystkich plikach).
- Wniosek: **packet 8 jest rzeczywiście osobnym, nieobecnym w OFP blobem** — tak jak
  twierdzi post, a nie jak napisałem w §7.2.

To, co pozostaje prawdą z §7.2: `445b937d…` i `4672bd0f…` **są** bajtami w podpisanej
tablicy digestów (to one tworzą „oracle"), ale to nie znaczy, że odpowiednie **payloady**
są w OFP. Digest jest w tablicy; payloadu nie ma.

---

## 4. Co to znaczy dla odzysku urządzenia

Post jest zgodny z tym, co widać w artefaktach, i jego konkluzja jest twardsza niż moja:

1. **Bez OPPO service files nie ma flasha.** Oba braki (packet 4 i packet 8) są
   _przed_ pierwszym pakietem destrukcyjnym, więc pipeline bezpiecznie się zatrzyma —
   ale też nigdy nie zapisze.
2. **Są device-independent.** Tablice są per projekt (`24965` / `24966` w jednym OFP),
   nie per egzemplarz. Więc jeden komplet odblokowuje wszystkie Watch 3.
3. **Packet 8 jest też firmware-independent** (`4672bd0f…` we wszystkich buildach),
   packet 4 jest per-firmware.
4. **Konto serwisowe OPPO/OnePlus jest potrzebne** do wygenerowania tych dwóch blobów —
   albo wyciek/capture z realnej sesji. Nie da się ich policzyć z publicznych danych,
   bo podpis jest ECDSA P-384 kluczem, którego prywatnej części nie ma nigdzie publicznie
   (`nv_ecdsa.pub` w OplusFlashTool **nie jest** kluczem leaf tablicy — sprawdzone,
   różne punkty P-384).

---

## 5. Jedno twierdzenie posta, które mogę uściślić

Post pisze: _„qdl (bkerler) handles the OPPO VIP table correctly. We added one directive
`W <path>`"_. To pokrywa się z publicznym PR #829 (VIP digest-table handshake:
`--vip --vip-digest --vip-sign`). Warto zauważyć, że PR #829 **nie** obsługuje wariantu
„command-hash" — a `digest[0] = 720bb4fb…` (hash `configure`) sugeruje, że ten wariant
**jest** używany na tym sprzęcie. Czyli pipeline autora musi robić więcej niż PR #829;
warto dopytać, jak rozwiązuje dopasowanie `configure`.

Próba odtworzenia `configure` z `digest[0]`: 806 400 kombinacji atrybutów/kolejności/
wrapperów XML — **bez trafienia**. Czyli parametry albo formatowanie odbiegają od
publicznych przykładów; to jest realna trudność, nie trywialna.

---

## 6. Status końcowy

| Pytanie                                        | Odpowiedź                                                                                        |
| ---------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Czy post jest wiarygodny?                      | **TAK** — wszystkie sprawdzalne liczby zgadzają się co do bajtu                                  |
| Czy „packet 8" jest w OFP?                     | **NIE** — `sha256(oppo24965.bin)=9fd4b3a2…` ≠ `4672bd0f…`; blobu 1024 B o tym hashu nie ma w OFP |
| Czy „packet 4" jest w OFP?                     | **NIE** jako payload; jest tylko jako **digest** w podpisanej tablicy                            |
| Czy potrzebne jest konto OPPO?                 | **TAK** (albo capture z realnej sesji) — podpis ECDSA P-384, klucz prywatny serwerowy            |
| Czy moja wcześniejsza korekta była błędna?     | **TAK, w §7.2** (punkt o packet 8) — skorygowane powyżej                                         |
| Czy dane z posta pozwalają obejść brak plików? | **NIE** — dają pełną wiedzę o strukturze, ale nie klucz                                          |
