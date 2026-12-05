# GameBox Installer — dokumentacja techniczna / developer notes

Publiczna beta v0.9.0. Niezależne narzędzie wspomagające natywny Lutris; nie jest oficjalnym projektem Lutris. [Polski README](docs/README.pl.md) · [English README](README.md).

GameBox Installer ułatwia instalowanie gier Windows z EXE/MSI i nośników CD/DVD/BD/ISO, import istniejących gier, zarządzanie bibliotekami i prefiksami Wine, runnerami oraz Winetricks.

## Instalacja (Linux)

Aby zainstalować wersję z gałęzi rozwojowej, użyj polecenia (wymaga Git):

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatywnie pobierz i rozpakuj wydanie, otwórz terminal w katalogu zawierającym pliki projektu i wykonaj:

```bash
bash install.sh
```

Nie uruchamiaj całego skryptu przez `sudo`. Skrypt wykrywa dystrybucję, sprawdza wymagania i pyta o zgodę na użycie systemowego menedżera pakietów, jeżeli brakuje zależności. Wspiera rodziny Fedora/Nobara (dnf), Arch/CachyOS/Manjaro (pacman), Debian/Ubuntu/Mint (apt) i openSUSE (zypper), jeśli wymagane pakiety są dostępne w skonfigurowanych repozytoriach. Na starszych systemach PySide6 może nie być dostępny w repozytorium; w takim przypadku należy zapewnić go dla systemowego Pythona ręcznie. Skrypt nie dodaje repozytoriów, nie używa sudo pip i nie wykonuje aktualizacji całego systemu. Na Archu przed instalacją pakietów zadbaj o aktualny system (unikaj częściowych aktualizacji). Natywny Lutris i jego API muszą działać z `/usr/bin/python3`; Flatpak Lutris nie wystarcza. Skrypt informuje o brakujących opcjonalnych narzędziach Wine, UMU, Winetricks i obsługi nośników; na Ubuntu 26.04 amd64 oferuje osobno instalację pakietów i386.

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

Ustawienia → Sprawdź aktualizacje…: oficjalne repozytorium [kostowski71/GameBoxInstaller](https://github.com/kostowski71/GameBoxInstaller), publiczne wydania bez prerelease. Obsługiwane są numery wersji z trzema lub czterema częściami. Nazwa ZIP musi odpowiadać tagowi, np. `gamebox_installer_v0_8_8.zip`, a metadane zasobu muszą zawierać SHA-256. Suma wykrywa uszkodzenia, nie jest niezależnym podpisem autora. Ręczne pobieranie nadal działa. Instalacja automatyczna w wersji zarządzanej: po zgodzie pobranie do prywatnego katalogu tymczasowego, ponowna weryfikacja SHA-256, kontrola ścieżek, rozmiaru, wersji i składni Pythona, zamiana procesu GUI przez helper bez Qt, instalacja za pomocą dotychczasowego backendu deployment. Błąd transakcji powoduje próbę rollbacku. Zachowywany jest katalog poprzedniej wersji pod `~/.local/opt/.gamebox-deploy-*/previous`; dokładne polecenie odzyskiwania jest w `update.log` w katalogu danych. Po instalacji użytkownik sam uruchamia aplikację. Nie ma automatycznego testu startu GUI, instalacji nowych zależności ani sprawdzania w tle. Nowe układy paczki wymagają ręcznego instalatora. Przed kolejnym wydaniem przetestuj aktualizację z poprzedniego publicznego wydania. Kopie poprzednich plików programu można usuwać ręcznie po testach; nie zawierają kopii gier. Sprawdzanie wydania: limit operacji sieciowej 10 s i niezależny limit QTimer 15 s dla procesu sprawdzającego; zamknięcie okna anuluje proces QProcess. Pobieranie ZIP nie podlega temu limitowi.

## Testy

```sh
python3 -m compileall -q main.py gamebox_installer.py core ui
python3 tests/i18n_test.py
GAMEBOX_UI_LANGUAGE=pl python3 tests/smoke_test.py
GAMEBOX_UI_LANGUAGE=en python3 tests/smoke_test.py
python3 tests/deployment_test.py
python3 tests/sidebar_test.py
python3 tests/updates_test.py
python3 tests/update_install_test.py
```

Testy smoke wykorzystują atrapę Qt i Lutris, nie zastępują testu rzeczywistego GUI. Instalator sprawdzono na odizolowanym koncie; testy rzeczywistej instalacji pakietów i GUI na dystrybucjach pozostają do wykonania. Licencja projektu: [GPLv3](LICENSE). Informacje o zależnościach: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).


### CI i paczki wydania

`bash scripts/test.sh` uruchamia wszystkie zestawy testowe oddzielnie, testy smoke w obu językach oraz kontrolę składni. Wymaga zwykłego użytkownika, Python 3.10+, PyYAML i standardowych narzędzi GNU. Izoluje HOME/XDG. Dwa opcjonalne testy migracji wymagają starszych źródeł wskazanych w `GAMEBOX_LEGACY_TEST_SOURCE` i `GAMEBOX_PREVIOUS_TEST_SOURCE`; bez nich są pomijane.

GitHub Actions uruchamia testy bez GUI w kontenerach Ubuntu 26.04 i Fedora 44 po pushu, pull requeście i ręcznym wyzwoleniu. Osobne zadania sprawdzają budowanie ZIP i regresje rzeczywistego PySide6 w trybie offscreen. Testy nie zastępują pełnego pulpitu z Lutris i Wine. Wypchnięcie pasującego tagu uruchamia workflow Release draft; publikacja szkicu wymaga ręcznej decyzji. Ręczne uruchomienie workflow na gałęzi służy wyłącznie próbie budowania.

Po zatwierdzeniu zmian wykonaj `python3 scripts/build_release.py`. Paczka w `dist/` pochodzi wyłącznie z zatwierdzonych plików HEAD, z listy zgodnej z aktualizatorami 0.8.5–0.8.7. Pliki organizacyjne repozytorium (np. `.github`, CHANGELOG, skrypty CI) nie są częścią paczki aktualizacyjnej; są dostępne w repozytorium. Przed publikacją postępuj według [checklisty](RELEASE_CHECKLIST.md).
