# YT Player

Přehrávač hudby s karaoke textem a vizualizérem. Všechny soubory jsou v této složce.

## Co tu je

| Soubor | Pro co | Jak spustit |
| --- | --- | --- |
| `YTPlayer.exe` (66 MB) | Windows 10/11, 64 bit | Dvojklik na soubor |
| `YTPlayer-x86_64.AppImage` (89 MB) | Linux, 64 bit | Dvojklik, nebo `chmod +x YTPlayer-x86_64.AppImage && ./YTPlayer-x86_64.AppImage` |
| `YTPlayer-0.1-arm64-v8a-debug.apk` (45 MB) | Android 9 a novější, 64 bit (arm64) | Otevři v telefonu a nainstaluj (musíš povolit instalaci z neznámých zdrojů) |
| `yt_library_player.py` | Zdrojový kód aplikace | `python3 yt_library_player.py` (potřebuje PySide6) |
| `build/` | Skripty, kterými se soubory postaví | viz níž |

## Co aplikace umí

- Knihovna písniček z tvého počítače (nebo telefonu).
- Přehrávání, fronta, hledání.
- Karaoke text, který se posouvá s hudbou.
- Vizualizér (cava).
- Karta **🎧 Objevovat**: nabídne písničky podobné těm, které posloucháš. Skladby, které už máš, vynechá.

## Data a nastavení

- Linux/macOS: `~/Music/YTPlayer/`
- Windows: `%USERPROFILE%\Music\YTPlayer\`
- Android: privátní složka aplikace

Uvnitř najdeš `library.json` (knihovna), `plays.json` (historie poslechu), `focus.json`, složky `covers/` a `lyrics/`. Záloha = zkopíruj tuto složku.

## Android – důležité

- APK je **debug** build, není v Google Play. Android u něj zobrazí varování „neznámý zdroj" – to je normální, potvrď instalaci.
- Funguje jen na 64bitovém ARM telefonu (skoro všechny dnešní).
- Instalace ručně přes soubor, nebo `adb install YTPlayer-0.1-arm64-v8a-debug.apk`.
- Knihovna je po instalaci prázdná. Na telefon se hudba zatím musí dostat ručně. Import přímo v aplikaci zatím není.
- Na Androidu chybí `yt-dlp` i `numpy`. Aplikace to umí obejít (vizualizér kreslí náhradní sloupce), ale stahování skladeb na telefonu nefunguje.

## Windows EXE – důležité

- Build vznikl křížově na Linuxu (wine), na skutečném Windows nebyl spuštěný. Kdyby Windows ukázal „Windows protected your PC", dej **More info → Run anyway**.
- EXE je jeden soubor, nic dalšího nepotřebuje.

## Jak se zmenšila velikost

Původně: AppImage 129 MB, EXE 76 MB, APK 164 MB. Teď: 89 MB, 66 MB, 45 MB.

- **Qt moduly navíc**: aplikace používá jen Core, Gui, Widgets, Network, Concurrent a Multimedia. Všechno ostatní (Quick, Qml, 3D, Designer, Pdf, překlady, QML moduly) se z buildu vyhodí. Pravidla jsou v `build/pyfilter.py`.
- **GTK téma na Linuxu**: plugin `qgtk3` táhl do buildu celé GTK a druhou kopii ICU dat (34 MB). Odebráno, aplikace má vlastní vzhled.
- **Android wheel**: `build/make_trimmed_wheel.py` vyrobí z 90 MB wheelu 17 MB. Zbude 6 Qt knihoven a 6 Python modulů. Originál wheelu je v `~/android-build/wheels-orig/`.
- **AppImage**: místo jednoho velkého souboru se balí složka a komprimuje zstd. Je menší a startuje rychleji.

Co zůstalo: Python (3 MB), Qt (47 MB v Linux buildu), numpy kvůli FFT vizualizéru (11 MB) a yt-dlp (3 MB).

## Jak se to postaví znovu

Skripty jsou v `build/` a počítají s cestami na tomhle počítači (`/home/roman/...`).

- Android: `build/build_apk.sh` (PySide6 6.12.1, `pyside6-android-deploy`, NDK 28, build-tools 35.0.0)
- Linux AppImage: `build/build_appimage.sh` (PyInstaller + `appimagetool`, zstd)
- Windows EXE: `build/build_windows_exe.sh` (PyInstaller pod wine, Windows Python 3.12)

Zdroj pravdy je vždy `yt_library_player.py`. Skripty si ho samy zkopírují do build složky.

## Co je ověřené a co ne

- Ověřené: AppImage se spustí a `yt-dlp` v něm funguje (2026.12.06, 1753 extraktorů). Stejný test prošel u EXE pod wine. APK má všechny Qt knihovny, které potřebuje (kontrola závislostí).
- Neověřené: GUI na skutečném Windows, běh na skutečném telefonu (zvuk, rozvržení, vizualizér).
