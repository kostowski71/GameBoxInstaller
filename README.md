<div align="center">
  <img src="resources/gamebox-installer.png" alt="GameBox Installer" width="112">
  <h1>GameBox Installer</h1>
  <p>Instaluj i zarządzaj grami Windows na Linuksie — także tymi z pudełkowych wydań CD i DVD.</p>
  <p><a href="README.en.md">English</a> · <a href="LICENSE">GPLv3</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/releases">Wydania</a> · <a href="https://github.com/kostowski71/GameBoxInstaller/issues">Zgłoś problem</a></p>
  <p><a href="https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml"><img src="https://github.com/kostowski71/GameBoxInstaller/actions/workflows/ci.yml/badge.svg" alt="CI tests"></a>
    <a href="https://github.com/kostowski71/GameBoxInstaller/releases/latest"><img src="https://img.shields.io/github/v/release/kostowski71/GameBoxInstaller" alt="Latest release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-blue" alt="GPL-3.0-only"></a>
    <img src="https://img.shields.io/badge/status-public%20beta-orange" alt="Public beta"></p>
</div>

> **Publiczna beta 0.9.0.** Projekt niezależny od Lutris. To wydanie testowe, nie stabilne 1.0. Przed operacjami na ważnych danych wykonaj kopię zapasową.

**[Pobierz najnowsze wydanie](https://github.com/kostowski71/GameBoxInstaller/releases/latest)** · Wybierz paczkę `gamebox_installer_v0_9_0.zip` dla wersji 0.9.0, a nie automatyczne archiwum Source code. Rozpakuj i uruchom `bash install.sh` jako zwykły użytkownik.

[Historia zmian](https://github.com/kostowski71/GameBoxInstaller/blob/main/CHANGELOG.md) · [Współtworzenie](https://github.com/kostowski71/GameBoxInstaller/blob/main/CONTRIBUTING.md) · [Bezpieczeństwo](https://github.com/kostowski71/GameBoxInstaller/blob/main/SECURITY.md)

## Czym jest GameBox?

GameBox Installer to graficzne narzędzie, które ułatwia instalowanie lokalnych gier Windows i dodawanie ich do biblioteki natywnego Lutris. Powstało z myślą o klasycznych grach i fizycznych nośnikach, ale obsługuje również współczesne instalatory oraz runnery. Nie zastępuje Lutris, Wine ani Protona — korzysta z nich.

**Rozwój wspomagany przez AI:** projekt powstał z wykorzystaniem ChatGPT (OpenAI) do tworzenia i poprawiania kodu, dokumentacji oraz testów. Ikona aplikacji również powstała z pomocą AI. Kierunek rozwoju, decyzje projektowe i praktyczne testy na Linuksie należą do opiekuna projektu.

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

Poniższe polecenia są przeznaczone dla komputerów x86_64 (AMD/Intel) i instalują wymagane zależności, systemowe Wine, Winetricks oraz narzędzia obsługi nośników. Uruchom je jako zwykły użytkownik; `sudo` służy wyłącznie do instalacji pakietów systemowych.

### Fedora / Nobara (44 i nowsze)

```bash
sudo dnf install git python3 python3-pyside6 python3-pyyaml lutris \
  wine winetricks glib2 util-linux udisks2 psmisc && \
git clone https://github.com/kostowski71/GameBoxInstaller.git && \
cd GameBoxInstaller && bash install.sh
```

### Ubuntu 26.04 LTS (amd64)

Pakiety PySide6 i Wine wymagają repozytorium Universe, a Lutris — Multiverse. Dodanie architektury i386 umożliwia instalację 32-bitowego Wine potrzebnego wielu starszym grom.

```bash
sudo apt update && \
sudo apt install software-properties-common && \
sudo add-apt-repository -y universe && \
sudo add-apt-repository -y multiverse && \
sudo dpkg --add-architecture i386 && \
sudo apt update && \
sudo apt install git python3 python3-pyside6.qtwidgets python3-yaml lutris \
  wine wine64 wine32:i386 winetricks libglib2.0-bin util-linux udisks2 eject psmisc \
  libgl1:i386 libvulkan1:i386 libgnutls30t64:i386 && \
git clone https://github.com/kostowski71/GameBoxInstaller.git && \
cd GameBoxInstaller && bash install.sh
```

**Ubuntu 24.04 LTS i starsze:** standardowe repozytoria tych wydań nie zawierają wymaganych pakietów PySide6. Powyższa instrukcja nie jest dla nich przeznaczona; ich obsługa wymaga osobnego rozwiązania i testów.

Na Ubuntu 26.04 amd64 instalator `bash install.sh` wykrywa brakujące pakiety i386 i proponuje ich instalację po osobnym potwierdzeniu. Można też jawnie wybrać `bash install.sh --with-i386`. `--check` i `--no-deps` nie zmieniają konfiguracji APT; samo `--yes` nie włącza i386. W razie błędu można ponowić instalację; skrypt nie cofa automatycznie zmian APT. Sterowniki GPU pozostają zależne od sprzętu.

### Proton / UMU (opcjonalnie)

Do bezpośredniego uruchamiania instalatorów i narzędzi z Protonem GameBox potrzebuje UMU. GameBox najpierw sprawdza `umu-run` w PATH, a następnie wykonywalny plik `~/.local/share/lutris/runtime/umu/umu-run` (z uwzględnieniem XDG_DATA_HOME). Uruchom Lutris i pozwól mu pobrać runtime, jeżeli nie ma jeszcze UMU. Sprawdź wykrywanie poleceniem `bash install.sh --check`. Nie jest ono konieczne przy korzystaniu wyłącznie ze zwykłego Wine.

Na Fedorze/Nobarze, jeśli pakiet jest dostępny w skonfigurowanych repozytoriach, zainstaluj go poleceniem `sudo dnf install umu-launcher`. W przeciwnym razie (również na Ubuntu) skorzystaj z [oficjalnej instrukcji UMU](https://github.com/Open-Wine-Components/umu-launcher#readme) lub odpowiedniego pakietu RPM/DEB dla swojej dystrybucji z [UMU Releases](https://github.com/Open-Wine-Components/umu-launcher/releases). Nie instaluj pakietu przeznaczonego dla innej wersji systemu.

Wymagane sterowniki GPU oraz biblioteki Vulkan/OpenGL (także 32-bitowe, zależnie od gry i runnera) należy dobrać do sprzętu. Instrukcje: [Lutris – instalacja sterowników](https://github.com/lutris/docs/blob/master/InstallingDrivers.md).

### Inne dystrybucje lub istniejąca instalacja zależności

```bash
git clone https://github.com/kostowski71/GameBoxInstaller.git && cd GameBoxInstaller && bash install.sh
```

Alternatywnie pobierz archiwum z [Releases](https://github.com/kostowski71/GameBoxInstaller/releases), rozpakuj je i wykonaj `bash install.sh` w jego katalogu.

Instalator sprawdza zależności i proponuje doinstalowanie brakujących pakietów. Rozpoznaje również Debian/Mint (`apt`), Arch/CachyOS/Manjaro (`pacman`) i openSUSE (`zypper`). Na Archu unikaj częściowych aktualizacji. **Nie uruchamiaj całego skryptu przez sudo.** Nazwy pakietów zweryfikowano w dokumentacji dystrybucji; instalator oraz podstawowe funkcje sprawdzono na Nobarze i Ubuntu 26.04.1 LTS (VMware), w tym instalację Torchlight z płyty, Winetricks oraz Winecfg i Regedit. Pełne polecenie instalacyjne z README na czystym Ubuntu, osobne ścieżki instalacji EXE/MSI i ISO oraz czysta Fedora wymagają jeszcze niezależnych testów.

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

## Dyski NTFS współdzielone z Windows (dual boot)

GameBox może przechowywać pliki gier na istniejącej partycji NTFS bez jej formatowania. **Prefiksy Wine/Proton, w tym `drive_c`, rejestr i dowiązania, trzymaj na Btrfs, ext4 lub innym obsługiwanym linuksowym systemie plików.** Nie każdy instalator lub gra będzie poprawnie działać na NTFS; w razie problemów użyj biblioteki linuksowej.

Przykładowy układ: `/mnt/games/GAMES` dla plików gier na NTFS oraz osobny katalog prefiksów na linuksowym dysku (np. domyślny katalog GameBox w `~/Games`).

### Montowanie dysku na stałe (Ubuntu / Fedora / Nobara)

1. Jeżeli dysk jest używany w Windows, wyłącz szybkie uruchamianie (Fast Startup) oraz nie pozostawiaj Windows w hibernacji. Opcjonalnie w terminalu administratora Windows wykonaj `powercfg /h off` (wyłącza także hibernację), a następnie całkowicie zamknij Windows. Zrób kopię ważnych danych.
2. W Linuksie sprawdź UUID właściwej partycji NTFS oraz identyfikatory swojego użytkownika:

   ```bash
   lsblk -f
   id -u
   id -g
   ```

   Zamknij gry, Lutris i GameBox; jeżeli partycja jest już zamontowana przez menedżer plików, odmontuj ją przed zmianą punktu montowania. Upewnij się, że wybierasz partycję danych, nie partycję EFI lub odzyskiwania.
3. Utwórz pusty punkt montowania i kopię konfiguracji, a następnie otwórz `/etc/fstab`:

   ```bash
   sudo mkdir -p /mnt/games
   sudo cp -a /etc/fstab "/etc/fstab.gamebox-backup-$(date +%Y%m%d-%H%M%S)"
   sudo nano /etc/fstab
   ```

   Dodaj poniższy wpis (lub zmień istniejący wpis tej samej partycji; nie dodawaj duplikatu):

   ```fstab
   UUID=TWOJ_UUID /mnt/games ntfs3 rw,exec,uid=1000,gid=1000,umask=022,windows_names,nofail 0 0
   ```

   Zastąp `TWOJ_UUID` rzeczywistym UUID, a `1000` wartościami z `id -u` i `id -g`. `uid`/`gid` przypisują pliki użytkownikowi, `umask=022` pozwala mu na zapis, `windows_names` zapobiega tworzeniu nazw niedozwolonych w Windows, a `nofail` pozwala systemowi wystartować bez dysku. Jeśli `ntfs3` nie jest dostępny, alternatywą jest `ntfs-3g` (pakiet `sudo apt install ntfs-3g` na Ubuntu lub `sudo dnf install ntfs-3g` na Fedorze/Nobarze); wtedy zmień typ systemu plików we wpisie na `ntfs-3g`.
4. Zweryfikuj konfigurację i zamontuj **tylko ten dysk**:

   ```bash
   sudo findmnt --verify --verbose
   sudo systemctl daemon-reload
   sudo mount /mnt/games
   findmnt --mountpoint /mnt/games -o TARGET,SOURCE,FSTYPE,OPTIONS
   ```

   Jeśli weryfikacja lub montowanie zgłosi błąd, popraw konfigurację przed restartem. Nie wymuszaj montowania (`force`) ani zapisu na partycji zahibernowanej lub uszkodzonej. Uruchom Windows, sprawdź dysk w razie potrzeby i zamknij system prawidłowo. Jeśli trzeba, przywróć kopię `/etc/fstab`.
5. Dopiero po potwierdzeniu, że dysk jest zamontowany w trybie `rw`, wykonaj jako zwykły użytkownik:

   ```bash
   mkdir -p /mnt/games/GAMES
   test -w /mnt/games/GAMES && echo "OK: zapis dostępny"
   ```

   W GameBox otwórz **Biblioteki gier…**, dodaj `/mnt/games/GAMES` (lub istniejący osobny folder gier na dysku) i nadaj mu nazwę. Nie wybieraj całego punktu montowania. Folder musi należeć do bieżącego użytkownika i pozwalać na zapis. Nie uruchamiaj GameBox przez `sudo`.

GameBox zapamiętuje punkt montowania, typ systemu plików i UUID (lub źródło, gdy UUID jest niedostępny). Jeśli zmienisz ścieżkę lub sterownik NTFS, biblioteka może zostać oznaczona jako niedostępna. Sprawdź montowanie i ponownie skonfiguruj bibliotekę w razie potrzeby; nie usuwaj plików gier. Nie instaluj gier do katalogu montowania, gdy dysk jest odłączony.

Źródła: [dokumentacja NTFS3 w jądrze Linux](https://www.kernel.org/doc/html/latest/filesystems/ntfs3.html), [podręcznik ntfs-3g](https://manpages.ubuntu.com/manpages/resolute/man8/ntfs-3g.8.html).

## Stan testów i ograniczenia bety

| Środowisko | Zakres weryfikacji |
| --- | --- |
| Nobara 44 / KDE | 114 testów automatycznych (w tym migracje), testy smoke oraz 15 ręcznych scenariuszy GUI na kodzie poprzedzającym betę |
| Ubuntu 26.04.1 / GNOME (VMware) | Wcześniejsze testy instalatora, instalacji gry z płyty i narzędzi Wine |
| Ubuntu 26.04 i Fedora 44 | Automatyczne testy CI bez rzeczywistego środowiska Lutris/Wine |
| Ubuntu 24.04 (CI) | Testy regresji PySide6 w trybie offscreen; nie jest to potwierdzenie obsługi instalacji aplikacji |
| Inne dystrybucje | Wymagają dalszych testów |

- Nie wszystkie gry, instalatory i runnery działają poprawnie. Zgodność zależy od Wine/Protona, sterowników i gry.
- Natywny Lutris jest wymagany; instalacja wyłącznie przez Flatpak nie jest obsługiwana.
- Przenoszenie plików nie zastępuje kopii zapasowej. Przed usunięciem starej kopii sprawdź grę i zapisy.
- Aktualizacje wymagają ręcznego sprawdzenia w ustawieniach. Po aktualizacji uruchom aplikację ponownie. Użytkownicy v0.8.8 z błędem wykrywania aktualizacji mogą zainstalować nowsze wydanie ręcznie.
- Wyniki testów nie gwarantują braku błędów. Zgłaszaj problemy w Issues, bez prywatnych danych.

## Rozwiązywanie problemów

### GNOME (Ubuntu): „msiexec.exe is not responding” podczas instalacji

Niektóre instalatory Windows uruchamiane przez Wine lub Proton mogą chwilowo nie odpowiadać na komunikaty okna, mimo że nadal kopiują pliki. Zjawisko zaobserwowano podczas instalacji Torchlight z płyty na Ubuntu 26.04.1 LTS w VMware. Jeżeli widać postęp instalacji lub aktywność dysku/nośnika, wybierz **Wait** zamiast **Force Quit** i sprawdź, czy instalacja postępuje.

W GNOME można wydłużyć limit oczekiwania na odpowiedź okna do 60 sekund (bez `sudo`):

```bash
gsettings get org.gnome.mutter check-alive-timeout
gsettings set org.gnome.mutter check-alive-timeout 60000
```

Opcjonalnie można całkowicie wyłączyć wykrywanie braku odpowiedzi (niezalecane na stałe):

```bash
gsettings set org.gnome.mutter check-alive-timeout 0
```

Przywrócenie ustawienia domyślnego:

```bash
gsettings reset org.gnome.mutter check-alive-timeout
```

Jeżeli wcześniej używano własnej wartości, przywróć ją poleceniem `gsettings set` zamiast resetowania. Ustawienie dotyczy wszystkich okien w sesji GNOME bieżącego użytkownika, nie tylko GameBox. Nie naprawia rzeczywiście zawieszonych instalatorów. GameBox nie zmienia go automatycznie. Źródło: [schemat ustawień GNOME Mutter](https://github.com/GNOME/mutter/blob/main/data/org.gnome.mutter.gschema.xml.in).

## Aktualizacje i odinstalowanie

W **Ustawienia → Sprawdź aktualizacje** można sprawdzić publiczne wydania i pobrać ZIP zweryfikowany przez SHA-256 lub wybrać **Pobierz i zainstaluj** (wersja zainstalowana przez `install.sh`). Po potwierdzeniu i pobraniu program zamknie się, a osobny proces podmieni pliki bez `sudo`. Uruchom ponownie GameBox z menu. Ustawienia, gry i prefiksy pozostają na miejscu. Poprzednie pliki programu są zachowywane, a ścieżka i polecenie przywrócenia znajdują się w `~/.local/share/gamebox-installer/update.log` (lub w odpowiednim katalogu XDG). W razie błędu transakcji instalator próbuje przywrócić poprzednią wersję; nie sprawdza jednak automatycznie działania nowego GUI. Prywatne repozytorium nie jest dostępne bez uwierzytelnienia. Aktualizacje nie są sprawdzane w tle. Wydania zmieniające strukturę pakietu lub zależności mogą wymagać ręcznego `install.sh`. Sprawdzanie wydania ma limit 15 sekund; można je anulować, zamykając okno. Pobieranie ZIP można również anulować przed rozpoczęciem podmiany aplikacji; limit całego pobierania to 15 minut.

Menedżer runnerów: lista wydań ma limit 30 s, pobieranie i rozpakowywanie łącznie 2 godziny. Można je anulować przyciskiem Anuluj; istniejące runnery nie są nadpisywane. Przy wymuszonym zakończeniu procesu mogą pozostać ukryte katalogi tymczasowe `.lgi-runner-*` lub pliki `.gamebox-download-*`; sprawdź je po zamknięciu aplikacji przed ręcznym usunięciem.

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
