# YT Player

Přehrávač hudby z YouTube. Tři verze, build skripty a hotové programy na jednom místě.

## Co je v této složce

```
ytplayer/
├── README.md         – tento soubor
├── android/          – Android aplikace v Kotlinu (Jetpack Compose)
├── python/           – desktopová verze v Pythonu (PySide6)
├── microbit/         – verze v Pythonu s podporou micro:bitu
├── build/            – skripty, které staví programy pro Windows a Linux
├── dist/             – hotové programy ke spuštění a instalaci
├── android_apk/      – starý pokus o Android (Python, buildozer)
├── desktop_app/      – staré build skripty pro desktop
├── YTPlayer-release/ – samostatné git repo se starší verzí a vlastním README
└── yt_player_rs/     – starší verze v Rustu
```

## Hotové programy (`dist/`)

| Soubor | Co to je | Jak spustit |
|---|---|---|
| `YTPlayer-android-debug.apk` | Android aplikace | `adb install -r YTPlayer-android-debug.apk` |
| `YTPlayer-linux-x86_64.AppImage` | Linux, desktop verze | `./YTPlayer-linux-x86_64.AppImage` |
| `YTPlayer-microbit-linux-x86_64.AppImage` | Linux, verze s micro:bitem | `./YTPlayer-microbit-linux-x86_64.AppImage` |
| `YTPlayer-windows-x64.exe` | Windows 64-bit, desktop verze | dvojklik na soubor |

Soubory už mají právo spouštění. Když ne, spusť `chmod +x <soubor>`.

`dist/old/` obsahuje starší buildy z 12. 12. 2025. Nejsou potřeba, jen se nekopírovaly pryč.

## Android

Zdrojový kód: `android/app/src/main/java/com/ytplayer/app/`

- `Ui.kt` – celé uživatelské rozhraní
- `PlayerVm.kt` – stav aplikace a přehrávání (ExoPlayer)
- `Net.kt` – hledání a stahování (NewPipeExtractor), texty písní

Sestavení:

```bash
cd android
export JAVA_HOME=/home/roman/android-build/jdk-21.0.13.1+2
export PATH=$JAVA_HOME/bin:$PATH
./gradlew :app:assembleDebug --console=plain
cp app/build/outputs/apk/debug/app-debug.apk ../dist/YTPlayer-android-debug.apk
```

Požadavky: Android 8.0 (API 26) a novější, JDK 21, Android SDK v `/home/roman/android-sdk`.
Sestavení s výchozím `java` (verze 27) nefunguje.

## Python (desktop)

Soubor: `python/yt_library_player.py`

Spuštění ze zdrojáku:

```bash
cd python
python3 yt_library_player.py
```

Požadavky: Python 3, `PySide6`, `numpy` (bez něj vizualizér nemá sloupce), `yt-dlp` (stahování).

Knihovna a obaly se ukládají do `~/Music/YTPlayer/`
(`library.json`, složka `covers/`).

## Python s micro:bitem

Složka: `microbit/`

- `yt_library_player.py` – přehrávač s podporou micro:bitu
- `index.py` – program pro micro:bit (tlačítka A/B, naklopení, zatřesení)
- `venv/` – připravené prostředí (PySide6, pyserial, numpy, yt-dlp)

Spuštění ze zdrojáku:

```bash
cd microbit
venv/bin/python yt_library_player.py
```

Požadavky navíc: `pyserial`, připojený micro:bit.

## Jak postavit programy (`build/`)

Build používá PyInstaller a wine. Nástroje jsou v `/home/roman/build-desktop/`
(venv s PyInstallerem, wine s Pythonem 3.12, AppImage nástroj).

```bash
cd build
./build_linux.sh      # → dist/YTPlayer-linux-x86_64.AppImage
./build_microbit.sh   # → dist/YTPlayer-microbit-linux-x86_64.AppImage
./build_windows.sh    # → dist/YTPlayer-windows-x64.exe
```

Každý skript vždy zkopíruje aktuální zdrojový soubor, takže build je vždy z poslední verze.

- `app.spec` – jeden PyInstaller spec pro všechny buildy
  (proměnné `YTP_APP`, `YTP_MAIN`, `YTP_ONEDIR`)
- `launcher.py` – vstupní bod desktop verze
- `launcher_microbit.py` – vstupní bod verze s micro:bitem
- `pyfilter.py` – vyhazuje nepoužité Qt moduly, aby byl soubor menší

Kontrola buildu bez okna: nastav `YTP_SELFTEST=<soubor>`. Program zapíše, zda funguje
`yt-dlp` (u micro:bit verze i `pyserial`), a hned skončí.

```bash
YTP_SELFTEST=/tmp/test.txt ./dist/YTPlayer-linux-x86_64.AppImage --appimage-extract-and-run
cat /tmp/test.txt
```

## Staré build skripty

`desktop_app/` má ještě staré skripty `build_appimage.sh` a `build_windows_exe.sh`.
Ukazují na starou cestu `~/projects/python/yt_library_player.py`, proto už nefungují.
Použij `build/`.

## Co zůstalo jinde

- `~/projects/build-desktop/` – nástroje pro build (venv, wine, AppImage)
- `~/Music/YTPlayer/` – knihovna a obaly aplikace
