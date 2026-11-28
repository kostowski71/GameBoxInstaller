<p align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="96">
</p>

# GameBox Installer

[![Release](https://img.shields.io/github/v/release/kostowski71/GameBoxInstaller)](https://github.com/kostowski71/GameBoxInstaller/releases/latest)
[![CI](https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml/badge.svg)](https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0--only-blue)](LICENSE)

[English](README.en.md)

GameBox Installer to graficzne narzędzie do instalowania gier Windows na Linuksie i zarządzania biblioteką [Lutris](https://lutris.net/). Powstało przede wszystkim z myślą o grach z płyt CD/DVD i lokalnych instalatorów.

![GameBox Installer](docs/screenshots/add-game.png)

## Funkcje

- Instalacja z EXE, MSI, CD, DVD, Blu-ray i ISO, również z wielu płyt.
- Dodawanie istniejących gier do Lutris.
- Instalacja modów, dodatków i patchy w istniejących prefiksach.
- Osobne biblioteki gier i prefiksów Wine, także na różnych dyskach.
- Przenoszenie plików gier i prefiksów z weryfikacją danych, zarządzanie starymi kopiami.
- Kopie zapasowe i przywracanie prefiksów, eksport konfiguracji oraz wykrywanie niepowiązanych katalogów.
- Zarządzanie runnerami Wine i Proton, Winetricks, Winecfg i Regedit.
- Ustawienia DXVK, VKD3D, ESYNC, FSYNC i zmiennych środowiskowych.
- Aktualizacje z GitHub Releases, interfejs w języku polskim i angielskim.

<details>
<summary>Więcej zrzutów ekranu</summary>

![Moje gry](docs/screenshots/my-games.png)

![Winetricks](docs/screenshots/winetricks.png)

</details>

## Instalacja

Wymagania: Linux, Python 3.10+, PySide6, PyYAML i natywny Lutris (wersja Flatpak nie jest obsługiwana). W zależności od używanych funkcji potrzebne są też Wine, Winetricks, UMU i narzędzia obsługi nośników.

Pobierz paczkę instalacyjną ZIP z [Releases](https://github.com/kostowski71/GameBoxInstaller/releases/latest), rozpakuj ją i w jej katalogu uruchom:

```bash
bash install.sh
```

Instalator sprawdza zależności i proponuje instalację brakujących pakietów. Nie uruchamiaj całego skryptu przez `sudo`.

### Instalacja ze źródeł

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git
cd GameBoxInstaller
bash install.sh
```

Po instalacji uruchom GameBox z menu aplikacji lub poleceniem `~/.local/bin/gamebox-installer`.

Instrukcje dla poszczególnych dystrybucji i konfiguracji Wine/Proton: [poradnik użytkownika](docs/user-guide.md#instalacja).

## Kompatybilność

| Dystrybucja | Zakres testów |
| --- | --- |
| Nobara 44 / KDE | Testy aplikacji i GUI |
| Ubuntu 26.04.1 / GNOME | Testy wcześniejszych wersji w maszynie wirtualnej |
| Fedora 44, Ubuntu 26.04 | Automatyczne testy CI |

Inne dystrybucje nie zostały dokładnie przetestowane. Na Ubuntu 24.04 i starszych może brakować wymaganych pakietów PySide6. Wydanie jest nadal w fazie beta.

Pliki gier można trzymać na NTFS, ale prefiksy Wine powinny znajdować się na linuksowym systemie plików, np. ext4 lub Btrfs. Przed usunięciem starej kopii gry sprawdź działanie nowej i zapisy; ważne dane warto wcześniej zarchiwizować.

## Aktualizacje i odinstalowanie

Aktualizacje są dostępne w **Ustawienia → Sprawdź aktualizacje**. Po instalacji aktualizacji uruchom aplikację ponownie. Jeżeli używasz v0.8.8 i aktualizator nie działa, zainstaluj nowszą wersję ręcznie.

Aplikację można odinstalować w ustawieniach lub poleceniem:

```bash
bash ~/.local/opt/gamebox-installer/uninstall.sh
```

Gry, prefiksy, runnery i kopie zapasowe pozostają na dysku.

## Dokumentacja

- [Instalacja, NTFS i rozwiązywanie problemów](docs/user-guide.md)
- [Dokumentacja deweloperska](DEVELOPMENT.md)
- [Historia zmian](CHANGELOG.md)
- [Współtworzenie](CONTRIBUTING.md) i [zgłaszanie luk](SECURITY.md)

Błędy i propozycje zmian można zgłaszać w [Issues](https://github.com/kostowski71/GameBoxInstaller/issues).

## Licencja

[GPL-3.0-only](LICENSE). GameBox jest niezależnym projektem, nie jest częścią ani forkiem Lutris. Informacje o wykorzystanych projektach: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Kod, testy, dokumentacja i ikona powstawały przy wsparciu ChatGPT; decyzje projektowe i testy praktyczne należą do opiekuna projektu.
