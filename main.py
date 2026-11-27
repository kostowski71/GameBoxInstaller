#!/usr/bin/env python3
"""Main entry point; workers do not require Qt."""
import os
import sys
from core.i18n import language


def handoff_uninstall(*, remove_shortcut=True, remove_settings=False):
    """Replace the finished GUI process with a fresh, Qt-free interpreter.

    Do not remove live Qt resources or run PySide's atexit handlers during
    self-uninstallation. The deployment backend still checks other processes.
    """
    from deployment import installed_here, SOURCE
    if not installed_here():
        raise RuntimeError('No managed installation at the running program location.')
    sys.stdout.flush()
    sys.stderr.flush()
    args=[sys.executable, str(SOURCE / 'deployment.py'), 'uninstall-gui']
    if not remove_shortcut: args.append('--keep-shortcut')
    if remove_settings: args.append('--remove-settings')
    os.execv(sys.executable,args)


def main():
    os.environ['GAMEBOX_UI_LANGUAGE'] = language()
    from core.cli import run_worker
    run_worker()
    from ui.qt import QApplication
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    from PySide6.QtGui import QIcon
    from pathlib import Path
    from ui.main_window import Window
    app = QApplication(sys.argv)
    app.setApplicationName('GameBox Installer')
    app.setDesktopFileName('gamebox-installer')
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / 'resources/gamebox-installer.png')))
    QLocale.setDefault(QLocale('pl_PL' if language() == 'pl' else 'en_US'))
    # Qt handles standard dialog button translations when its language files exist.
    translator = QTranslator(app)
    if translator.load('qtbase_' + language(), QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    w = Window()
    w.show()
    result = app.exec()
    if w.update_requested:
        from core.update_install import handoff
        from ui.qt import QMessageBox
        from core.i18n import t
        try:
            handoff(w.update_requested)
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.critical(None, t('Aktualizacje'), str(exc))
            return 1
    if w.uninstall_requested:
        from ui.qt import QMessageBox
        from core.i18n import t
        try:
            handoff_uninstall(**w.uninstall_requested)
        except (OSError, RuntimeError) as exc:
            QMessageBox.critical(None, t('Nie udało się odinstalować aplikacji'), str(exc))
            return 1
    return result


if __name__ == '__main__':
    sys.exit(main())
