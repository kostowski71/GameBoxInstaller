# Changelog

This summarizes development versions, including versions developed before public GitHub releases. See the [release checklist](RELEASE_CHECKLIST.md) before publishing.

## 0.9.0 — Public Beta
- Hardened disc mapping against symlinked dosdevices, hardlinked marker files and unexpected marker types.
- Hardened prefix and old-copy scans, move verification and cleanup when destination directories change or become unavailable.
- Added filesystem and Qt regression coverage; all 114 automated tests and 15 manual GUI scenarios passed on Nobara before the version bump.
- Documented beta limitations and the scope of distribution testing in both READMEs.
- Added tag-triggered release drafts gated on CI, with updater-compatible ZIPs and SHA-256 checksums.
- Avoided collisions with QWidget.render and QWidget.size in the game library page.
- Added an automated Qt member-name audit to the real Qt regression tests.

## 0.8.9 — updater GUI fix
- Renamed the update worker completion handler to avoid overriding QDialog.finished.
- Added a real PySide6 regression test for QProcess completion and dialog closure.
- Updated CI checkout to Node.js 24 and added an offscreen Qt test job.

## 0.8.8 — release preparation
- Added headless CI on Ubuntu 26.04 and Fedora 44, plus release ZIP validation.
- Added contribution guidelines, security reporting guidance and issue/PR templates.
- Added a release builder that preserves compatibility with older automatic updaters.
- No intended changes to game installation or library management.

## 0.8.7 — safety and stability
- Cancellable runner downloads and update downloads, with operation deadlines.
- Hardened archive extraction, mount checks, temporary directory cleanup and move verification.
- Prevented overwriting existing runner installations.

## 0.8.6 — Ubuntu dependencies
- Optional, consent-based i386 dependency installation on Ubuntu 26.04 amd64.
- Dependency checking without installing packages.

## 0.8.5.3
- Discover Lutris-bundled UMU when no system executable is found.
- Documented Ubuntu compatibility, GNOME responsiveness workaround, AI assistance and NTFS libraries in subsequent documentation updates.

## 0.8.5.2
- Explicit GTK 3 and GDK 3 initialization before native Lutris API imports.
- Improved dependency diagnostics on Ubuntu.

## 0.8.5.1
- Cancellable release checks and a 15-second overall deadline.

## 0.8.5
- Verified automatic updates, transactional per-user deployment and manual recovery of the previous version.

## 0.8.4.x
- GitHub release checking and SHA-256 verification; official repository configuration.
- GPLv3 licensing, third-party notices, bilingual documentation and screenshots.
- Moved Winecfg and Regedit to the selected game's management page; simplified Winetricks.

## 0.8.0–0.8.3.x
- Modularized the Python application, added Polish/English translations, shell installer and uninstaller.
- GameBox Installer branding, desktop integration and collapsible sidebar.

## 0.6.x–0.7.x
- Game and prefix management, backups, verified moves, custom libraries and runner management.
- Simplified navigation and compatibility tools.

## 0.1–0.5.x
- Initial native Lutris integration and Windows game installation/import workflow.
- EXE/MSI, optical media and ISO support, multi-disc handling, add-ons and compatibility profiles.
- Experimental online compatibility database was not retained.
