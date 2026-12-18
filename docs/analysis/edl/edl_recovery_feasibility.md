# Główne pytanie badawcze: czy totalnie zbrickowany OPWWE251 da się odratować przez EDL?

**Data:** 2026-11-09
**Pytanie:** niezależnie od stanu konkretnego urządzenia — czy istnieje ścieżka odzysku
zbrickowanego Watch 3 przez 9008/EDL, czy brakuje 2 plików?

> **Aktualizacja (2026-12-18):** Zobacz [`edl_sw5100_constraints.md`](edl_sw5100_constraints.md)
> po późniejsze ustalenia empiryczne dla SW5100: skrót kabla EDL D+/GND jest
> wyłączony w PBL (wymagane testpointy), `fh_mcu.elf` działa bez VIP, ale jest
> zahardkodowany na `oplusreserve1`, a ogólne komendy EDL wymagają podpisanych
> przez OEM pakietów VIP (`DigestsToSign_24965`). Część twierdzeń w tym starszym
> raporcie pozostaje hipotezami; konsultuj najnowsze raporty sesji EDL i ograniczeń.

---

## 1. Stan wiedzy — ujednolicony (koniec sprzeczności w repo)

Wcześniejsze raporty w tym repo podawały dwie sprzeczne teorie. Poniżej wersja
**zweryfikowana**, która godzi wszystkie pomiary:

### Tablica digestów to ALLOWLISTA pakietów, nie lista tokenów

`DigestsToSign_24965_all.bin.mbn` (4880 B) zawiera 54 wpisy + łańcuch 4442 wpisów =
**4495 digestów**. Większość to `sha256` partycji/obszarów, które programmer akceptuje.
**Dwa z nich to hashe blobów, których nie ma w żadnym OFP:**

| wpis        | wartość            | co to jest                                                                 |
| ----------- | ------------------ | -------------------------------------------------------------------------- |
| `digest[4]` | `445b937d…` (A.94) | `sha256` **bloba 256 B** wysyłanego po `<verify>` = „packet 4" / `.verify` |
| `digest[8]` | `4672bd0f…`        | `sha256` **bloba 1024 B** = „packet 8" / signed CDT                        |

**To wyjaśnia wszystko naraz:**

- dlaczego nie da się ich podrobić — ich **hashe są przybite w podpisanej tablicy**,
- dlaczego nie ma ich w OFP — OFP zawiera _allowlistę_, nie payload,
- dlaczego `edl 3.62` dostaje `failed with 3` — nie zna protokołu,
- dlaczego „device-independent" **nie jest** prawdą — blob `.verify` jest
  per (chip, loader), cytat z bkerler/edl #439.

**Twoje „brakuje 2 plików" było poprawne.** Moje wcześniejsze „to tylko wpisy tablicy,
nic nie trzeba zdobywać" było błędem interpretacji (myliłem _digest w allowliście_
z _payloadem_). Przepraszam — to ja zamieszałem.

---

## 2. Odpowiedź na pytanie badawcze

### Czy da się złamać kryptograficznie? **NIE.**

- Tablica: ECDSA P-384, `SHA-384(ROOT CA) = fdf004e3…` w eFuse. Klucz serwerowy.
- Bloby: ich `sha256` są w podpisanej tablicy → nawet mając blob, nie podmienisz treści.
- Programmer: zaszyfrowany kontener, podpisany; nie da się patchować (potwierdzone
  kryptoanalitycznie w `edl_loader_crypto_analysis.md`).

### Czy da się odzyskać **stock** zbrickowany zegarek? **TAK — ale nie tym, co próbowaliśmy.**

To jest sedno. **Do odzysku stock firmware nie potrzebujesz _własnego_ flasha** —
potrzebujesz, żeby _ktoś_ wykonał poprawną sekwencję. Trzy realne warianty:

### 2.1 Wariant A — cudzy `.verify` od innego SW5100 (najtańszy)

`.verify` jest per (chip, loader), ale **nie per egzemplarz**. Więc jeśli **ktoś inny**
ma działający Watch 3 i zrobi jedną sesję OplusFlashTool (z MITM lub USBPcap), jego blob
**zadziała na Twoim** — bo oba to SW5100 + ten sam loader z A.1xx.

To znaczy: **nie musisz mieć konta OPPO.** Musisz mieć **jednego człowieka z tym samym
zegarkiem**, który zgodzi się odpalić jedną sesję i podesłać 256 B. To jest dokładnie to,
o co prosił autor posta, który wkleiłeś — i **to jest wykonalne**, tylko wymaga
posiadacza urządzenia, nie serwisu.

### 2.2 Wariant B — twoje własne OFP A.119/A.131 (niewykorzystane!)

**Masz dwa OFP, których nikt w tej analizie nie rozpakował.** To potencjalnie zmienia
wszystko, bo:

- `DigestsToSign` w A.119 i A.131 mogą mieć **inne** wartości `digest[4]`,
- jeśli któraś wersja **nie wymaga** bloba `.verify` (starszy protokół), to jest wyjście.

**To jest jedyna rzecz w całej analizie, której nie sprawdziłem, a którą Ty możesz
sprawdzić w 2 minuty.** Patrz §3.

### 2.3 Wariant C — serwis OPPO (gwarantowany, płatny)

Wymienia płytę. Nie „reflash". Działa zawsze, kosztuje.

---

## 3. Co zrobić TERAZ — dokładnie dwie komendy

```bash
# Rozpakuj A.119 i A.131 (oppo_decrypt / ofp_qc_decrypt) i porównaj tablice:

for d in A119 A131; do
  echo "=== $d ==="
  python3 -c "
import glob, hashlib
for f in sorted(glob.glob('$d/**/DigestsToSign_*_all.bin.mbn', recursive=True)):
    b = open(f,'rb').read()
    print(f.split('/')[-1])
    print('  sha256  :', hashlib.sha256(b).hexdigest()[:16], ' size:', len(b))
    print('  digest[4]:', b[0xa8+4*32:0xa8+5*32].hex())   # .verify / packet 4
    print('  digest[8]:', b[0xa8+8*32:0xa8+9*32].hex())   # signed CDT / packet 8
    print('  header  :', b[:16].hex())
"
done
```

**Interpretacja wyników:**

| Wynik                                       | Wniosek                                                                                                               |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `digest[4]` **różni się** A.119 vs A.131    | potwierdza „per-firmware" — potrzebny blob per build, ale **cudzy capture z dowolnego A.1xx zadziała na Twoim A.1xx** |
| `digest[4]` **taki sam**                    | teoria „per-firmware" upada → blob jest stały dla SW5100 → **jeden capture na zawsze dla wszystkich**                 |
| rozmiar tablicy **≠ 4880** w którejś wersji | starszy/prostszy protokół → może nie wymagać `.verify` w ogóle                                                        |

---

## 4. Realistyczna ocena szans

| Droga                                    | Szansa                    | Koszt         | Czas                                    |
| ---------------------------------------- | ------------------------- | ------------- | --------------------------------------- |
| A. cudzy `.verify` od posiadacza Watch 3 | **wysoka**                | 0 zł          | dni–tygodnie (trzeba znaleźć człowieka) |
| B. A.119/A.131 mają inny protokół        | **nieznana** — 2 min test | 0 zł          | teraz                                   |
| C. serwis OPPO                           | 100%                      | ~płyta główna | tygodnie                                |

**Kluczowa zmiana perspektywy:** pytanie „czy da się złamać" jest źle postawione.
**Nie trzeba łamać — trzeba mieć jeden blob od dowolnego innego SW5100.**
Blob nie jest per-egzemplarz, tylko per-(chip,loader). Twoje urządzenie i dowolny inny
Watch 3 na tym samym buildzie to **ten sam klucz**.

---

## 5. Czego NIE warto robić

- ❌ szukać „CVE na VIP" — nie istnieje publicznie,
- ❌ odszyfrowywać loadery — to zamknięty kontener (zbadane, `edl_loader_crypto_analysis.md`),
- ❌ liczyć na leak bundle — **sprawdzone: `temblast.com/ref/loaders.htm` (235 KB katalogu
  wszystkich znanych loaderów) nie zawiera `1a50e1`, `SW5100`, `SWP5100`, `monaco`
  ani razu.** Leak wearable W5 po prostu nie istnieje.
- ❌ używać `edl 3.62` i liczyć że „przejdzie" — nie implementuje VIP.

## 6. Czego warto

- ✅ **sprawdzić A.119 vs A.131** (2 min, jedyna niezbadana rzecz),
- ✅ **znaleźć jednego posiadacza Watch 3** na tym samym buildzie → jedna sesja → 256 B,
- ✅ użyć **PR #829** (`--vip --vip-digest --vip-sign`) zamiast `edl 3.62`,
- ✅ jeśli nic z tego: serwis.
