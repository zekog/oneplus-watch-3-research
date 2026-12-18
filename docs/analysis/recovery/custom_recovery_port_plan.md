# Custom Recovery Port Plan — OnePlus Watch 3

## Cel

Przenieść menu recovery z projektu `sn0wbite` z OnePlus Watch 2 (`OPWWE231`) na
OnePlus Watch 3 (`OPWWE251`) w sposób odwracalny i możliwy do zweryfikowania na
stockowym obrazie recovery.

Punktem wyjścia jest recovery `sn0wmenu9`, które zastępuje usługę stockowego
`/system/bin/recovery` własnym statycznym programem ARM32. Stockowy kernel,
polityka SELinux i binarny program recovery pozostają w obrazie, a menu może
przekazać sterowanie do stockowego recovery. Źródła, packer, verifier i testy
znajdują się w [`../../../tools/opwwe251/recovery-menu/`](../../../tools/opwwe251/recovery-menu).

## Co już wiemy

| Obszar                  | Watch 3                                                                                                                                                                                                                | Znaczenie dla portu                                                                                                                                                     |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Platforma               | Snapdragon W5+ Gen 1 / SW5100 / `monaco`                                                                                                                                                                               | Zgodna rodzina SoC, ale nie zakładamy identyczności wszystkich urządzeń peryferyjnych                                                                                   |
| Firmware w workspace    | `OPWWE251_11_A.127`, Linux `5.15.170`                                                                                                                                                                                  | Główny korpus to A.127; pierwszy cel portu to A.165                                                                                                                     |
| Użytkownicy Androida    | 32-bit ARM, `armeabi-v7a`                                                                                                                                                                                              | Statyczny program ARM32 z Watch 2 jest właściwym punktem wyjścia                                                                                                        |
| Sloty                   | Single-slot, brak `_a` / `_b`                                                                                                                                                                                          | Recovery nie może opierać się na drugim kernelu ani `kexec`                                                                                                             |
| Obraz `boot`            | v4, sam kernel, ramdisk `0`                                                                                                                                                                                            | Recovery korzysta z kernela z `boot`                                                                                                                                    |
| `init_boot`             | v4, 8 MiB                                                                                                                                                                                                              | Nie jest miejscem dla tego recovery                                                                                                                                     |
| `vendor_boot`           | v4                                                                                                                                                                                                                     | Dostarcza vendor ramdisk i DTB dla kernela                                                                                                                              |
| ABL                     | Rozpoznaje `boot-recovery` i `boot-fastboot` w `misc`; zaobserwowane stringi: `keyPressed LP 5s, entry recovery`, `boot-fastboot`, `reboot-fastboot`                                                                   | Wejście przez `adb reboot recovery` / `fastboot reboot recovery` jest dostępne                                                                                          |
| Fastboot                | Brak `boot:` i `fetch:`                                                                                                                                                                                                | Testy obrazów wymagają flashowania, bez tymczasowego bootowania                                                                                                         |
| Panel (live A.165)      | Pojedynczy tryb `466x466 @ 60.000004 Hz`, 320 dpi, panel `FT2390` (`0x108004`), `FLAG_ROUND` promień `233`, środek `(233, 233)`                                                                                        | UI musi mieścić się w okręgu wpisanym. Tryb Androida znany; tryb recovery `/dev/dri`/CRTC/connector nadal wymaga pomiaru                                                |
| Wejścia (live A.165)    | `event1` `qpnp_pon`: klik koronki = `KEY_VOLUMEDOWN` (114), dolny przycisk = `KEY_POWER` (116); `event3` `oplus_crown`: `EV_REL REL_WHEEL` ~65 Hz; `event0` `gpio-keys` milczy; `event2` `fts_ts` touch                | Menu musi obsługiwać klawisze `qpnp_pon`; obrót koronki wymaga sumowania signed `int32_t`, progu kroku i tłumienia recoil; numeracja węzłów w recovery do potwierdzenia |
| Stockowe UI recovery    | `librecovery_ui_ext.so` to pusty stub; AOSP `RecoveryUI::CheckKey` obsługuje tylko `KEY_UP` (103), `KEY_VOLUMEUP` (115), `KEY_POWER` (116); stockowe "No command" jest fizycznie nieosiągalne i auto-rebootuje (~60 s) | Potrzebne własne menu zamiast polegania na stockowym menu AOSP                                                                                                          |
| USB stockowego recovery | `init.recovery.qcom.rc` ustawia `sys.usb.configfs 1`, controller, `peripheral`, `MaxPower 900`, ale nie startuje automatycznie USB/ADB; USB stockowego recovery nie enumeruje na sprzęcie                              | Nie zakładać dostępności ADB w stockowym recovery; autoryzacja `adbd` w zmodyfikowanym recovery nadal wymaga weryfikacji na sprzęcie                                    |

### Zweryfikowane na dostarczonym A.165 `recovery.img`

| Właściwość               | Wynik                                                                         |
| ------------------------ | ----------------------------------------------------------------------------- |
| SHA-256 pliku            | `a0659108a5f96cb175dfac2e9287c7785015e3963f53de8523e075e7ea09ff4e`            |
| Rozmiar pliku            | `71,303,168` bajtów                                                           |
| Boot image               | Android header v4, `ANDROID!`                                                 |
| Rozmiar nagłówka boot    | `1,584` bajtów                                                                |
| Kernel                   | `0` bajtów                                                                    |
| Offset / format ramdisku | `0x1000`, gzip                                                                |
| Ramdisk (skompresowany)  | `12,077,901` bajtów                                                           |
| Ramdisk (po dekompresji) | `23,258,112` bajtów, CPIO `070701`                                            |
| AVB signed image size    | `12,083,200` bajtów                                                           |
| AVB offset               | `12,083,200` bajtów                                                           |
| AVB footer               | RSA-4096, SHA-256, partycja `recovery`                                        |
| Build fingerprint        | `google/monaco/monaco:14/AW2A.240903.001.A3/1:user/release-keys`              |
| Recovery service         | `/system/bin/recovery`, SELinux `u:r:recovery:s0`                             |
| Recovery init            | `/system/etc/init/hw/init.rc` importuje `/init.recovery.${ro.hardware}.rc`    |
| Qualcomm init            | `init.recovery.qcom.rc` istnieje i ustawia backlight oraz USB configfs        |
| Block devices            | `boot`, `vendor_boot`, `init_boot`, `recovery` i `misc` są w `recovery.fstab` |
| DRM                      | `ueventd.rc` tworzy `/dev/dri` i nadaje `/dev/dri/*` grupę `graphics`         |
| Input                    | `ueventd.rc` tworzy `/dev/input` i nadaje `/dev/input/*` grupę `input`        |
| Target identity          | `OPWWE251`, project `24965`, hardware `XK929`, OnePlus Watch 3                |

> [!WARNING]
> **Nie mieszać dumpów recovery.** Lokalny backup EDL `recovery.img` i
> `recovery.img` z pakietu serwisowego mają różne SHA-256 i różne identyfikatory
> kluczy AVB. Wybrać jeden zweryfikowany obraz stockowy, zapisać dokładne źródło,
> SHA-256 i AVB key ID, i używać wyłącznie jego jako bazy do packowania i przywracania.

## Co można odziedziczyć z Watch 2

- Struktura programu menu, watchdog i testy symulacyjne.
- Obsługa legacy DRM, dwóch buforów dumb buffer i page flip.
- Obsługa przycisków przez `/dev/input/event*`; dla Watch 3 dodać obsługę
  koronki `EV_REL REL_WHEEL` z sumowaniem signed `int32_t`, progiem kroku oraz
  tłumieniem recoil/idle.
- Czyszczenie BCB przed wejściem w menu i przed każdym wyjściem.
- Handoff do stockowego recovery, fastboot i normalnego Wear OS przez
  `sys.powerctl`.
- Flight recorder w wolnym obszarze `misc`, po potwierdzeniu mapy tej partycji
  (offsety OPW2 `0x8000` / `0x9000` nie są zweryfikowane dla OPWWE251).
- Packer i verifier obrazu v4, po usunięciu wartości specyficznych dla Watch 2.
- Układ bezpiecznego obszaru okrągłego panelu: treść w okręgu o promieniu `233`
  wokół `(233, 233)`.

## Rzeczy, których nie wolno skopiować bez pomiaru

- Potwierdzić tożsamość wybranego dumpa stockowego i zachować limit
  `12,083,200` bajtów oraz margines 64 KiB dla obrazu recovery.
- Ścieżki i nazwy plików w ramdisku (sprawdzone raz dla wybranego dumpa; verifier
  ma wymuszać identyczność bajtową).
- Dokładna linia usługi `recovery` w plikach init.
- Lista plików możliwych do usunięcia z ramdisku.
- Ścieżka urządzenia DRM, numer connectora, numer CRTC, format pikseli oraz
  zachowanie `SETCRTC` przy aktywnym splash screenie w trybie recovery (live
  telemetry dało tryb Androida, ale `/dev/dri` był zablokowany bez roota).
- Potwierdzić numerację węzłów input w recovery i przetestować timing przycisków
  oraz koronki. Live telemetry potwierdziło mapowanie `qpnp_pon` i `oplus_crown`,
  ale enumeracja urządzeń w recovery nadal wymaga sondy sprzętowej.
- Ścieżki `misc`, battery sysfs i urządzeń blokowych; odczyt bloków na żywo
  wymaga roota.
- Wolne offsety `0x8000` i `0x9000` w `misc` (niezweryfikowane na OPWWE251; brak
  pliku `*misc*` w `/home/zek/opw3_edl_backup` do głębokości 2).
- Uprawnienia domeny SELinux recovery do DRM, input, `misc`, sysfs i
  `sys.powerctl`.
- Zachowanie `install-recovery.sh`, które może nadpisać zmodyfikowane recovery
  po powrocie do Androida.
- Bringup USB/ADB w recovery oraz autoryzacja `adbd` (`ro.adb.secure` /
  `libadbd_auth.so`) przy uruchomieniu zmodyfikowanego recovery.
- Akceptacja zmodyfikowanego recovery przez zablokowany bootloader: obecnie
  **nieudowodniona**; zmodyfikowany obraz z doklejonym stockowym AVB footer nie
  przechodzi weryfikacji digestu względem zmodyfikowanego ramdisku.

## Brakujący materiał wejściowy

Materiał wejściowy dla A.165 jest już dostępny poza workspace jako
`/home/zek/Pobrane/recovery.img` i został rozpakowany do analizy. Należy jednak
pamiętać o rozbieżności dumpów: przed użyciem potwierdzić, czy to backup EDL,
czy recovery z pakietu serwisowego. Nie ma jeszcze dumpa `recovery` A.127, ale
nie jest potrzebny do pierwszej wersji portu A.165. Do porównania wersji i
późniejszego wsparcia A.127 będzie potrzebny osobny obraz.

Minimalna akwizycja na odblokowanym i zrootowanym zegarku:

```sh
adb shell su -c 'readlink -f /dev/block/by-name/recovery'
adb shell su -c 'blockdev --getsize64 /dev/block/by-name/recovery'
adb shell su -c 'dd if=/dev/block/by-name/recovery of=/sdcard/opw3-recovery-a127.img bs=4096'
adb pull /sdcard/opw3-recovery-a127.img .
sha256sum opw3-recovery-a127.img
```

Przed flashowaniem trzeba zachować także osobny odczyt stockowego obrazu oraz
sumę SHA-256. Na tym urządzeniu nie ma `fastboot boot`, więc pierwszy test
obrazu będzie testem flashowanym.

## Kolejność prac

1. Zdobyć i zarchiwizować stockowy `recovery.img` oraz rozmiar partycji; zapisać
   SHA-256 i AVB key ID oraz zweryfikować pochodzenie dumpa.
2. Rozpakować nagłówek boot image, ramdisk CPIO i AVB footer.
3. Porównać strukturę recovery Watch 3 z założeniami packera `sn0wmenu9`.
4. Zidentyfikować init rc, service recovery, SELinux domain i dostępne węzły
   urządzeń.
5. Zbudować hostowy probe dla DRM i input, który zapisze obserwacje do flight
   logu albo użyje kontrolowanej binarki diagnostycznej.
6. Zastąpić stałe Watch 2 profilem Watch 3 (okrągły safe area, węzły input,
   obsługa koronki) i dodać walidację obrazu.
7. Uruchomić hostowe testy renderera i symulator menu.
8. Wygenerować obraz bez flashowania, sprawdzić rozmiar, alignment, niezmienione
   pliki stockowe i AVB tail.
9. Wykonać pierwszy test na zegarku z działającą ścieżką przywrócenia stockowego
   recovery.
10. Dopiero po potwierdzeniu menu dodać payload runner i flight recorder.

## Kryteria pierwszego sukcesu

- Obraz jest przyjęty przez ABL i uruchamia ramdisk recovery.
- Menu rysuje ekran bez zawieszenia na boot splash i mieści się w okrągłym
  bezpiecznym obszarze.
- Oba fizyczne przyciski oraz obrót koronki generują oczekiwane akcje bez
  przeskoków wywołanych zdarzeniami recoil.
- `WEAR OS`, `FASTBOOT` i stock recovery wracają do właściwych trybów.
- Crash lub timeout menu czyści BCB i nie tworzy pętli recovery.
- Stock recovery i polityka SELinux są byte-identical względem dumpa wejściowego.
- Obraz po powrocie do Androida nie jest automatycznie zastępowany przez stockowy
  mechanizm instalacji recovery.

## Stan i ryzyka

Port recovery jest technicznie prawdopodobny, ponieważ dostarczony obraz A.165
potwierdza zgodny header, pusty kernel, ramdisk gzip, granicę AVB i strukturę
init oczekiwaną przez packer `sn0wbite`. Stockowe menu "No command" nie jest
użyteczne na tym sprzęcie: `librecovery_ui_ext.so` to pusty stub, AOSP
`RecoveryUI::CheckKey` obsługuje tylko `KEY_UP`/`KEY_VOLUMEUP`/`KEY_POWER`, a
zegarek udostępnia `KEY_VOLUMEDOWN`/`KEY_POWER`. USB stockowego recovery również
nie enumeruje.

Nie ma jeszcze dowodu działania menu na fizycznym Watch 3. Tryb ekranu/DPI/safe
area oraz mapowanie wejść są już znane z live telemetry A.165, ale największe
pozostałe nieznane to zachowanie DRM/CRTC w recovery, uprawnienia domeny
`recovery` SELinux, offsety `misc`, autoryzacja `adbd`/bringup USB oraz akceptacja
zmodyfikowanego recovery przez zablokowany bootloader.
