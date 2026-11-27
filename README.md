# GameBox Installer v0.8.4.1

Wersja rozwojowa v0.8.4.1. Niezależne narzędzie wspomagające natywny Lutris; nie jest oficjalnym projektem Lutris. [English README](README.en.md).

GameBox Installer ułatwia instalowanie gier Windows z EXE/MSI i nośników CD/DVD/BD/ISO, import istniejących gier, zarządzanie bibliotekami i prefiksami Wine, runnerami oraz Winetricks.

## Instalacja (Linux)

Po udostępnieniu repozytorium publicznie zainstaluj jednym poleceniem (wymaga Git):

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatywnie pobierz i rozpakuj wydanie, otwórz terminal w katalogu zawierającym pliki projektu i wykonaj:

```bash
bash install.sh
```

Nie uruchamiaj całego skryptu przez `sudo`. Skrypt wykrywa dystrybucję, sprawdza wymagania i pyta o zgodę na użycie systemowego menedżera pakietów, jeżeli brakuje zależności. Wspiera rodziny Fedora/Nobara (dnf), Arch/CachyOS/Manjaro (pacman), Debian/Ubuntu/Mint (apt) i openSUSE (zypper), jeśli wymagane pakiety są dostępne w skonfigurowanych repozytoriach. Na starszych systemach PySide6 może nie być dostępny w repozytorium; w takim przypadku należy zapewnić go dla systemowego Pythona ręcznie. Skrypt nie dodaje repozytoriów, nie używa sudo pip i nie wykonuje aktualizacji całego systemu. Na Archu przed instalacją pakietów zadbaj o aktualny system (unikaj częściowych aktualizacji). Natywny Lutris i jego API muszą działać z `/usr/bin/python3`; Flatpak Lutris nie wystarcza. Nie instalujemy automatycznie opcjonalnych narzędzi Wine, UMU, Winetricks i obsługi nośników — skrypt informuje o ich braku.

Po instalacji uruchom **GameBox Installer** z menu aplikacji lub:

```bash
~/.local/bin/gamebox-installer
```

Jeśli `~/.local/bin` jest w PATH, wystarczy `gamebox-installer`. Program instaluje się w `~/.local/opt/gamebox-installer`. Dane znajdują się w `$XDG_DATA_HOME/gamebox-installer` (domyślnie `~/.local/share/gamebox-installer`). Skrót i ikona noszą nazwę `gamebox-installer`. Zamknij wszystkie wersje aplikacji przed instalacją lub aktualizacją.

Aktualizacja ze starszych wersji: najpierw uruchom `bash install.sh`, nie uruchamiaj nowej kopii deweloperskiej przed migracją. Instalator przenosi poprzedni katalog danych do nowego miejsca, migruje ustawienia Qt, wymienia rozpoznaną starą instalację i usuwa jej stare polecenia oraz skróty. Kopia dawnego skrótu deweloperskiego pozostaje jako plik `gamebox-installer.desktop.previous-development`, nie jest ponownie aktywowana w menu. Jeśli istnieją oba katalogi danych, instalator przerywa pracę zamiast je automatycznie łączyć. Istniejące katalogi gier i prefiksów nie są przenoszone. Dla nowych użytkowników bez wcześniejszego katalogu gier domyślna lokalizacja to `~/Games/GameBox`.
```bash
bash install.sh --check     # tylko wymagania, bez instalacji
bash install.sh --no-deps   # nie instaluj pakietów systemowych
bash install.sh --yes       # zgoda na wywołanie menedżera pakietów (jego pytania pozostają)
```

Aktualizacja: rozpakuj nową wersję i ponownie uruchom `bash install.sh`. Podmieniane są wyłącznie pliki programu i jego integracji. Deinstalacja:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Możesz też wybrać **Ustawienia → Odinstaluj GameBox Installer…** w zainstalowanej aplikacji. Dostępne są dwa checkboxy: usunięcie skrótu i ikony (domyślnie włączone) oraz usunięcie ustawień aplikacji i listy bibliotek (domyślnie wyłączone). Zachowany skrót będzie ponownie działał po reinstalacji. Kopie zapasowe i historia operacji są zawsze zachowane; gry, prefiksy, runnery i pakiety systemowe pozostają nietknięte. Odpowiedniki terminalowe: `--keep-shortcut` i `--remove-settings`. Po potwierdzeniu program zamknie okno i przekaże deinstalację do niezależnego procesu bez Qt. Wynik zapisuje w `uninstall.log` w katalogu danych i, jeśli dostępne, pokazuje powiadomienie. Przycisk jest wyłączony w wersji źródłowej. Nie przechowuj osobistych plików w katalogu instalacji programu.

## Uruchamianie

```sh
python3 main.py
# lub dotychczasowy plik startowy:
python3 gamebox_installer.py
```

Wymagane: Linux, Python 3.10 lub nowszy, PySide6, PyYAML, natywny Lutris dostępny dla tego samego interpretera Pythona. Wine, UMU, Winetricks, UDisks, gio, findmnt i eject zależnie od używanej funkcji. Nie uruchamiać jako root. Nie instalować Lutris przez pip.

Ustawienia i dane pozostają w `$XDG_DATA_HOME/gamebox-installer` (domyślnie `~/.local/share/gamebox-installer`). Ustawienia Qt są migrowane przy instalacji; lokalizacje istniejących gier i prefiksów nie są zmieniane.

## Język

W ustawieniach aplikacji wybierz Automatycznie (język systemu), Polski lub English, zapisz i uruchom aplikację ponownie. Angielski jest domyślny dla systemów innych niż polskie. Preferencja `language` jest zapisywana w dotychczasowym pliku `settings.json`. Własne komunikaty aplikacji są tłumaczone, ale logi Wine/Lutris oraz błędy zewnętrznych narzędzi pozostają oryginalne. Standardowe dialogi Qt zależą też od zainstalowanych tłumaczeń Qt.

Katalog angielski to `translations/en.json`; polskie teksty źródłowe są kluczami i tekstem zapasowym. Parametry `{1}`, `{3}` itd. w komunikatach dynamicznych muszą zostać zachowane.

## Struktura

- `core/settings.py`, `libraries.py`: preferencje i biblioteki.
- `core/runner_discovery.py`, `runners.py`: wykrywanie, pobieranie i usuwanie runnerów.
- `core/lutris.py`, `games.py`: integracja z Lutris i operacje menedżera gier.
- `core/media.py`, `install_session.py`, `wine_tools.py`: nośniki, sesje instalacji i narzędzia Wine.
- `core/paths.py`, `cli.py`: funkcje ścieżek i procesy pomocnicze.
- `ui/`: okno główne, menedżer gier, dialogi i importy Qt.
- `main.py`: start aplikacji i obsługa procesów pomocniczych przed importem Qt.
- `gamebox_installer.py`: alternatywny plik startowy.

## Aktualizacje z GitHuba

Ustawienia → Sprawdź aktualizacje…: aplikacja korzysta z oficjalnego repozytorium [kostowski71/GameBoxInstaller](https://github.com/kostowski71/GameBoxInstaller). Prywatne repozytorium nie jest dostępne dla niezalogowanego mechanizmu aktualizacji. Program sprawdza najnowsze opublikowane wydanie bez prerelease. Obsługuje numery wersji z trzema lub czterema częściami, np. v0.8.4.1 i v0.8.3.4. ZIP musi nosić nazwę `gamebox_installer_v0_8_4_1.zip` odpowiednią dla tagu i mieć sumę SHA-256 w metadanych GitHub Releases. Pobieranie sprawdza rozmiar i sumę, nie nadpisuje plików, nie rozpakowuje ani nie uruchamia kodu. Suma kontrolna wykrywa uszkodzenia, nie potwierdza niezależnie tożsamości autora. Po pobraniu zamknij aplikację, rozpakuj do nowego katalogu i uruchom `bash install.sh`. Instalacja aktualizacji z GUI pozostaje planowana. Nie ma sprawdzania w tle.

## Testy

```sh
python3 -m compileall -q main.py gamebox_installer.py core ui
python3 tests/i18n_test.py
GAMEBOX_UI_LANGUAGE=pl python3 tests/smoke_test.py
GAMEBOX_UI_LANGUAGE=en python3 tests/smoke_test.py
python3 tests/deployment_test.py
python3 tests/sidebar_test.py
python3 tests/updates_test.py
```

Testy smoke wykorzystują atrapę Qt i Lutris, nie zastępują testu rzeczywistego GUI. Instalator sprawdzono na odizolowanym koncie; testy rzeczywistej instalacji pakietów i GUI na dystrybucjach pozostają do wykonania. Publikacja i licencja pozostają do ustalenia.

## English quick start

Run `python3 main.py` or `python3 gamebox_installer.py`. Native Lutris and its Python dependencies must be available to the same interpreter, along with PySide6 and PyYAML. Do not run the application as root. Select the application language in Settings and restart. Existing games, prefixes and runner installations stay in place. The installer migrates legacy application data and Qt preferences. Run install.sh before launching a new source checkout when upgrading. For a per-user installation, run `bash install.sh` in the extracted project. It checks the native Lutris Python API and offers system package installation if dependencies are missing. Launch from the application menu or `~/.local/bin/gamebox-installer`. Uninstall with `bash ~/.local/opt/gamebox-installer/uninstall.sh`; games, prefixes, runners and backups remain intact. Settings are retained by default; pass --remove-settings to remove preferences and the library list, or --keep-shortcut to retain the menu shortcut and icon.
