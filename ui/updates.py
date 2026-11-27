"""Manual update check and download, using a separate non-Qt worker."""
import json
from pathlib import Path
import sys
import webbrowser
from core.i18n import t, tf
from core.updates import VERSION, repository, OFFICIAL_REPOSITORY
from ui.qt import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                   QPlainTextEdit, QProcess, QFileDialog, QMessageBox)


class UpdatesDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t('Aktualizacje GameBox Installer')); self.resize(620, 460)
        self.settings = parent.parent().settings
        self.info = None; self.action = None
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tf('Zainstalowana wersja: {1}', {1: VERSION})))
        hint = QLabel(t('Aktualizacje pochodzą z oficjalnego repozytorium GitHub. Sprawdzanie działa po publikacji publicznego wydania.'))
        hint.setWordWrap(True); layout.addWidget(hint)
        self.repo = QLineEdit('https://github.com/' + OFFICIAL_REPOSITORY)
        self.repo.setReadOnly(True); layout.addWidget(self.repo)
        self.check_button = QPushButton(t('Sprawdź aktualizacje')); layout.addWidget(self.check_button)
        self.check_button.clicked.connect(self.check)
        self.status = QLabel(t('Nie sprawdzono aktualizacji.')); self.status.setWordWrap(True); layout.addWidget(self.status)
        self.notes = QPlainTextEdit(); self.notes.setReadOnly(True); layout.addWidget(self.notes, 1)
        row = QHBoxLayout(); layout.addLayout(row)
        self.page_button = QPushButton(t('Otwórz wydanie na GitHubie')); row.addWidget(self.page_button)
        self.download_button = QPushButton(t('Pobierz zweryfikowany ZIP…')); row.addWidget(self.download_button)
        self.close_button = QPushButton(t('Zamknij')); row.addWidget(self.close_button)
        self.close_button.clicked.connect(self.reject); self.download_button.clicked.connect(self.download)
        self.page_button.clicked.connect(self.open_page)
        self.proc = QProcess(self); self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.process_error)
        self.repo.textChanged.connect(self.invalidate); self.invalidate()

    def invalidate(self, *_):
        self.info = None
        self.page_button.setEnabled(False); self.download_button.setEnabled(False)

    def busy(self, value):
        self.repo.setEnabled(not value); self.check_button.setEnabled(not value)
        self.close_button.setEnabled(not value)
        self.page_button.setEnabled(not value and bool(self.info))
        self.download_button.setEnabled(not value and bool(self.info and self.info['newer'] and self.info['asset']))

    def start(self, action, *args):
        self.action = action; self.busy(True)
        self.proc.setWorkingDirectory(str(Path(__file__).resolve().parent.parent))
        self.proc.start(sys.executable, ['-m', 'core.updates', action, *args])

    def check(self):
        try: repo = repository(self.repo.text())
        except ValueError:
            QMessageBox.warning(self, t('Aktualizacje'), t('Podaj prawidłowy adres repozytorium GitHub.')); return
        self.invalidate(); self.notes.clear()
        self.status.setText(t('Sprawdzanie wydań GitHub…')); self.start('check', repo)

    def open_page(self):
        if self.info: webbrowser.open(self.info['page'])

    def download(self):
        if not self.info or not self.info['newer'] or not self.info['asset']: return
        path, _ = QFileDialog.getSaveFileName(self, t('Zapisz aktualizację'), str(Path.home()/self.info['asset']['name']), 'ZIP (*.zip)')
        if not path: return
        if Path(path).exists() or Path(path).is_symlink():
            QMessageBox.warning(self, t('Aktualizacje'), t('Plik już istnieje. Wybierz inną nazwę.')); return
        self.status.setText(t('Pobieranie i weryfikacja SHA-256…'))
        self.start('download', self.info['repository'], self.info['tag'], path)

    def process_error(self, *_):
        if self.proc.state() == QProcess.ProcessState.NotRunning and self.action:
            self.action = None; self.busy(False)
            self.status.setText(t('Nie udało się uruchomić procesu aktualizacji.'))

    def finished(self, code, *_):
        action, self.action = self.action, None
        try:
            message = json.loads(bytes(self.proc.readAllStandardOutput()).decode('utf-8'))
            if code != 0 or not message['ok']: raise ValueError(message.get('error', 'Worker failed'))
            data = message['result']
            if action == 'check':
                self.info = data; self.notes.setPlainText(data['notes'])
                text = tf('Dostępna wersja: {1}', {1:data['tag']}) if data['newer'] else t('Masz aktualną wersję (lub nowszą).')
                if data['newer'] and not data['asset']: text += '\n' + t('Brak ZIP z dostępną sumą SHA-256. Otwórz wydanie na GitHubie.')
                self.status.setText(text)
            elif action == 'download':
                self.status.setText(tf('Zweryfikowano i zapisano: {1}', {1:data['path']}))
                QMessageBox.information(self, t('Aktualizacje'), t('Zamknij aplikację, rozpakuj ZIP do nowego folderu i uruchom bash install.sh. Pobrany kod nie został uruchomiony.'))
        except Exception as exc:
            self.status.setText(tf('Błąd aktualizacji: {1}', {1:str(exc)}))
        finally: self.busy(False)

    def reject(self):
        if not self.action: super().reject()

    def closeEvent(self, event):
        if self.action: event.ignore()
        else: super().closeEvent(event)
