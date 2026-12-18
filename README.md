# YT Player

Přehrávač hudby z YouTube. Tři verze, build skripty a hotové programy na jednom místě.

## Co je v této složce

```
ytplayer/
├── README.md         – tento soubor
├── android/          – Android aplikace v Kotlinu (Jetpack Compose)
├── python/           – desktopová verze v Pythonu (PySide6)
├── microbit/         – verze v Pythonu s podporou micro:bitu
└── build/            – skripty, které staví programy pro Windows a Linux
```

## Hotové programy

Leží ve složce `~/projects/dist/` (mimo tento projekt):

| Soubor | Co to je | Jak spustit |
|---|---|---|
| `YTPlayer-android.apk` | Android aplikace | `adb install -r YTPlayer-android.apk` |
| `YTPlayer-linux-x86_64.AppImage` | Linux, desktop verze | `./YTPlayer-linux-x86_64.AppImage` |
| `YTPlayer-microbit-linux-x86_64.AppImage` | Linux, verze s micro:bitem | `./YTPlayer-microbit-linux-x86_64.AppImage` |
| `YTPlayer-windows-x64.exe` | Windows 64-bit, desktop verze | dvojklik na soubor |

Soubory už mají právo spouštění. Když ne, spusť `chmod +x <soubor>`.

## Android

Zdrojový kód: `android/app/src/main/java/com/ytplayer/app/`

- `Ui.kt` – celé uživatelské rozhraní
- `PlayerVm.kt` – stav aplikace a přehrávání (ExoPlayer)
- `Net.kt` – hledání a stahování (NewPipeExtractor), texty písní

Sestavení (release, zmenšený R8, podepsaný debug klíčem):

```bash
cd android
export JAVA_HOME=/home/roman/android-build/jdk-21.0.13.1+2
export PATH=$JAVA_HOME/bin:$PATH
./gradlew :app:assembleRelease --console=plain
cp app/build/outputs/apk/release/app-release.apk ~/projects/dist/YTPlayer-android.apk
```

Požadavky: Android 8.0 (API 26) a novější, JDK 21, Android SDK v `/home/roman/android-sdk`.
Sestavení s výchozím `java` (verze 27) nefunguje.
Soubor `android/local.properties` (`sdk.dir=/home/roman/android-sdk`) není v gitu, vytvoř ho, když chybí.

## Python (desktop)

Soubor: `python/yt_library_player.py`

Spuštění ze zdrojáku:

```bash
cd python
python3 yt_library_player.py
```

Požadavky: Python 3, `PySide6`, `yt-dlp`, `yt-dlp-ejs` (stahování).

Knihovna a obaly se ukládají do `~/Music/YTPlayer/`
(`library.json`, složka `covers/`).

## Python s micro:bitem

Složka: `microbit/`

- `yt_library_player.py` – přehrávač s podporou micro:bitu
- `index.py` – program pro micro:bit (tlačítka A/B, naklopení, zatřesení)

Virtuální prostředí `.venv/` se necommituje. Když chybí, vytvoř ho:

```bash
cd microbit
python3 -m venv .venv
.venv/bin/pip install PySide6 pyserial yt-dlp yt-dlp-ejs
```

Spuštění ze zdrojáku:

```bash
cd microbit
.venv/bin/python yt_library_player.py
```

Požadavky navíc: `pyserial`, připojený micro:bit.

## Jak postavit programy (`build/`)

Build používá PyInstaller a wine. Nástroje jsou v `/home/roman/build-desktop/`
(venv s PyInstallerem, wine s Pythonem 3.12, AppImage nástroj, UPX v `tools/upx`).

```bash
cd build
./build_linux.sh      # → ~/projects/dist/YTPlayer-linux-x86_64.AppImage
./build_microbit.sh   # → ~/projects/dist/YTPlayer-microbit-linux-x86_64.AppImage
./build_windows.sh    # → ~/projects/dist/YTPlayer-windows-x64.exe
```

Každý skript vždy zkopíruje aktuální zdrojový soubor, takže build je vždy z poslední verze.

- `app.spec` – jeden PyInstaller spec pro všechny buildy
  (proměnné `YTP_APP`, `YTP_MAIN`, `YTP_ONEDIR`, `YTP_UPX`)
- `launcher.py` – vstupní bod desktop verze
- `launcher_microbit.py` – vstupní bod verze s micro:bitem
- `pyfilter.py` – vyhazuje nepoužité Qt moduly a yt-dlp extraktory (jen YouTube),
  aby byl soubor menší

Kontrola buildu bez okna: nastav `YTP_SELFTEST=<soubor>`. Program zapíše, zda funguje
`yt-dlp` a YouTube extraktor (u micro:bit verze i `pyserial`), a hned skončí.

```bash
YTP_SELFTEST=/tmp/test.txt ~/projects/dist/YTPlayer-linux-x86_64.AppImage --appimage-extract-and-run
cat /tmp/test.txt
```

## Co zůstalo jinde

- `~/projects/build-desktop/` – nástroje pro build (venv, wine, AppImage, UPX)
- `~/projects/dist/` – hotové programy
- `~/Music/YTPlayer/` – knihovna a obaly aplikace
