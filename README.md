<div align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="112">
  <h1>GameBox Installer</h1>
  <p>Instaluj i zarządzaj grami Windows na Linuksie — także tymi z pudełkowych wydań CD i DVD.</p>
  <p><a href="README.en.md">English</a> · <a href="LICENSE">GPLv3</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/releases">Wydania</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/issues">Zgłoś problem</a></p>
</div>

> **Wersja rozwojowa 0.8.4.2.** Projekt niezależny od Lutris. Testowany głównie na Nobara Linux z KDE; zgodność z innymi dystrybucjami wymaga dalszych testów. Repozytorium i wydania mogą jeszcze nie być publicznie dostępne.

## Czym jest GameBox?

GameBox Installer to graficzne narzędzie, które ułatwia instalowanie lokalnych gier Windows i dodawanie ich do biblioteki natywnego Lutris. Powstało z myślą o klasycznych grach i fizycznych nośnikach, ale obsługuje również współczesne instalatory oraz runnery. Nie zastępuje Lutris, Wine ani Protona — korzysta z nich.

## Funkcje

| Instalowanie | Zarządzanie |
| --- | --- |
| Import istniejących gier | Biblioteki na różnych dyskach |
| Instalatory EXE i MSI | Przenoszenie plików gier i prefiksów |
| CD, DVD, Blu-ray i obrazy ISO | Kopie zapasowe środowisk Wine |
| Instalacja z wielu płyt | Usuwanie wpisów i starych kopii |
| Mody, dodatki i patche | Osobne kafelki we wspólnym prefiksie |

**Wine i Proton:** pobieranie i usuwanie runnerów, profile zgodności, DXVK, VKD3D, ESYNC/FSYNC, zmienne środowiskowe, Winetricks i narzędzia Wine.

**Interfejs:** polski i angielski, zwijane menu boczne, domyślne ustawienia instalacji oraz dziennik operacji.

## Zrzuty ekranu

![Kreator dodawania gry](docs/screenshots/add-game.png)

<details>
<summary>Winetricks i zarządzanie grami</summary>

![Biblioteki Winetricks](docs/screenshots/winetricks.png)

![Menedżer gier](docs/screenshots/my-games.png)

</details>

*Zrzuty z wersji 0.8.4, z zanonimizowanymi ścieżkami. W aktualnej wersji ustawienia Wine i rejestr Windows są w Moje gry; panel narzędzi zaawansowanych w Winetricks został usunięty.*

## Instalacja

Wymagane: Linux, Git (do klonowania), Python 3.10+, PySide6, PyYAML i **natywny Lutris** dostępny dla systemowego Pythona. Lutris zainstalowany wyłącznie przez Flatpak nie jest obsługiwany.

Gdy repozytorium będzie publiczne, wystarczy jedno polecenie:

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatywnie pobierz archiwum z [Releases](https://github.com/kostowski71/GameBoxInstaller/releases), rozpakuj je i wykonaj `bash install.sh` w jego katalogu.

Instalator sprawdza zależności i proponuje doinstalowanie brakujących pakietów. **Nie uruchamiaj całego skryptu przez sudo.** Obsługiwane rodziny menedżerów pakietów: Fedora/Nobara (`dnf`), Debian/Ubuntu/Mint (`apt`), Arch/CachyOS/Manjaro (`pacman`), openSUSE (`zypper`). Dostępność pakietów i działanie GUI zależą od wersji systemu. Na Archu unikaj częściowych aktualizacji. Wine, UMU, Winetricks i narzędzia nośników mogą być potrzebne do konkretnych funkcji; instalator informuje o ich braku.

Uruchom GameBox Installer z menu aplikacji lub terminala:

```bash
~/.local/bin/gamebox-installer
```

Jeśli `~/.local/bin` jest w PATH, wystarczy `gamebox-installer`.

## Pierwsze kroki

1. Otwórz **Dodaj grę** i wybierz sposób instalacji lub importu.
2. Wskaż EXE, MSI, nośnik albo katalog gry; wybierz runner oraz bibliotekę docelową.
3. Po instalacji potwierdź wynik i wybierz właściwy plik wykonywalny gry.
4. Uruchamiaj grę z Lutris; w GameBox zarządzaj plikami, dodatkami i bibliotekami Winetricks.

Biblioteki można dodawać w **Biblioteki gier…**. Pliki gier mogą znajdować się na NTFS, ale zarządzane prefiksy Wine wymagają odpowiedniego linuksowego systemu plików (np. Btrfs lub ext4). Przed usunięciem starej kopii sprawdź działanie gry i zapisy.

## Aktualizacje i odinstalowanie

W **Ustawienia → Sprawdź aktualizacje** można sprawdzić opublikowane wydania i pobrać ZIP z weryfikacją SHA-256, o ile GitHub udostępnia sumę kontrolną. Na razie instalacja aktualizacji jest ręczna: zamknij program, rozpakuj paczkę do nowego katalogu i uruchom `bash install.sh`. Mechanizm nie obsługuje prywatnych repozytoriów bez uwierzytelnienia, nie instaluje aktualizacji automatycznie ani nie sprawdza ich w tle.

Aby odinstalować aplikację, wybierz odpowiedni przycisk w ustawieniach lub wykonaj:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Gry, prefiksy, runnery i kopie zapasowe pozostają na dysku. Ustawienia i lista bibliotek są domyślnie zachowywane. Możesz zdecydować, czy usunąć je oraz skrót z ikoną.

## Rozwój projektu

Chcesz pomóc? Zgłoś błąd w [Issues](https://github.com/kostowski71/GameBoxInstaller/issues) lub przygotuj pull request. Do zgłoszenia dołącz wersję GameBox, dystrybucję, wersję Lutris i kroki odtworzenia problemu. Usuń prywatne dane z logów i zrzutów ekranu.

Szczegóły uruchamiania ze źródeł, testów, migracji i aktualizacji: [DEVELOPMENT.md](DEVELOPMENT.md).

## Licencja i podziękowania

GameBox Installer jest udostępniany na warunkach **GNU General Public License, version 3 (GPL-3.0-only)**. Zobacz [LICENSE](LICENSE). Program jest dostarczany bez gwarancji, zgodnie z licencją.

Dziękujemy twórcom Lutris, Wine, Proton, GE-Proton, Wine-GE, Kron4ek Wine-Builds, UMU, Winetricks oraz Qt for Python i PyYAML. Bez tych projektów GameBox nie mógłby działać. Informacje o wykorzystaniu, autorach i odrębnych licencjach: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). GameBox nie jest oficjalnym produktem ani forkiem Lutris. Nie dostarcza gier ani licencji do nich.
