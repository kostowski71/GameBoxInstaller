"""Update check, download and installation request using a separate worker."""
import json
from pathlib import Path
import sys
import webbrowser
from core.i18n import t, tf
from core.updates import VERSION, repository, OFFICIAL_REPOSITORY
from ui.qt import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                   QPlainTextEdit, QProcess, QFileDialog, QMessageBox, QTimer)

CHECK_DEADLINE_MS = 15000
DOWNLOAD_DEADLINE_MS = 900000


class UpdatesDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t('Aktualizacje GameBox Installer')); self.resize(800, 460)
        self.settings = parent.parent().settings
        self.info = None; self.action = None; self.update_requested = None
        self.check_stop = None
        from deployment import installed_here
        self.can_install = installed_here()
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
        self.install_button = QPushButton(t('Pobierz i zainstaluj…')); row.addWidget(self.install_button)
        self.install_button.clicked.connect(self.install_update)
        self.install_button.setToolTip(t('Dostępne tylko w wersji zainstalowanej przez install.sh.'))
        self.close_button = QPushButton(t('Zamknij')); row.addWidget(self.close_button)
        self.close_button.clicked.connect(self.reject); self.download_button.clicked.connect(self.download)
        self.page_button.clicked.connect(self.open_page)
        self.proc = QProcess(self); self.proc.finished.connect(self.worker_finished)
        self.proc.errorOccurred.connect(self.process_error)
        self.check_timer = QTimer(self); self.check_timer.setSingleShot(True)
        self.check_timer.timeout.connect(self.check_timeout)
        self.repo.textChanged.connect(self.invalidate); self.invalidate()

    def invalidate(self, *_):
        self.info = None
        self.page_button.setEnabled(False); self.download_button.setEnabled(False); self.install_button.setEnabled(False)

    def busy(self, value):
        self.repo.setEnabled(not value); self.check_button.setEnabled(not value)
        self.close_button.setEnabled(not value or not self.check_stop)
        self.page_button.setEnabled(not value and bool(self.info))
        self.download_button.setEnabled(not value and bool(self.info and self.info['newer'] and self.info['asset']))

        self.install_button.setEnabled(self.can_install and not value and bool(self.info and self.info['newer'] and self.info['asset']))

    def install_update(self):
        if not self.can_install or self.action or not self.info or not self.info['newer'] or not self.info['asset']: return
        if QMessageBox.question(self, t('Aktualizacje'), t('Pobrać i zainstalować aktualizację? Program zostanie zamknięty po pobraniu. Niezapisane zmiany ustawień zostaną odrzucone. Gry i dane pozostaną bez zmian.'), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        self.status.setText(t('Pobieranie i weryfikacja SHA-256…'))
        self.start('prepare', OFFICIAL_REPOSITORY, self.info['tag'])

    def start(self, action, *args):
        if self.action: return
        self.action = action; self.check_stop = None; self.busy(True)
        self.proc.setWorkingDirectory(str(Path(__file__).resolve().parent.parent))
        self.check_timer.start(CHECK_DEADLINE_MS if action == 'check' else DOWNLOAD_DEADLINE_MS)
        self.proc.start(sys.executable, ['-m', 'core.updates', action, *args])

    def check(self):
        if self.action: return
        try: repo = repository(self.repo.text())
        except ValueError:
            QMessageBox.warning(self, t('Aktualizacje'), t('Podaj prawidłowy adres repozytorium GitHub.')); return
        self.invalidate(); self.notes.clear()
        self.status.setText(t('Sprawdzanie wydań GitHub… (maks. 15 s)')); self.start('check', repo)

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

    def stop_check(self, reason):
        if not self.action: return
        if self.check_stop:
            if reason == 'close': self.check_stop = 'close'
            return
        self.check_timer.stop(); self.check_stop = reason
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            if self.action == 'check': self.proc.kill()
            else:
                self.status.setText(t('Anulowanie operacji…'))
                self.close_button.setEnabled(False)
                self.check_timer.start(10000)
                self.proc.terminate()
        else:
            self.finish_stopped_check()

    def check_timeout(self):
        if self.check_stop:
            if self.proc.state() != QProcess.ProcessState.NotRunning: self.proc.kill()
        elif self.action: self.stop_check('timeout')

    def finish_stopped_check(self):
        reason = self.check_stop; action = self.action
        self.action = None; self.check_stop = None
        self.check_timer.stop()
        self.proc.readAllStandardOutput(); self.proc.readAllStandardError()
        self.busy(False)
        if reason == 'close':
            super().reject()
        else:
            self.status.setText(t('Przekroczono czas oczekiwania na GitHub (15 s). Spróbuj ponownie.') if action=='check' else t('Przekroczono limit czasu operacji.'))

    def process_error(self, error):
        # A killed process also emits Crashed; finished owns that path.
        if error == QProcess.ProcessError.FailedToStart and self.action:
            self.check_timer.stop()
            if self.check_stop:
                self.finish_stopped_check(); return
            self.action = None; self.busy(False)
            self.status.setText(t('Nie udało się uruchomić procesu aktualizacji.'))

    def worker_finished(self, code, *_):
        self.check_timer.stop()
        if self.check_stop:
            self.finish_stopped_check(); return
        action, self.action = self.action, None
        if action is None: return
        try:
            message = json.loads(bytes(self.proc.readAllStandardOutput()).decode('utf-8'))
            if code != 0 or not message['ok']: raise ValueError(message.get('error', 'Worker failed'))
            data = message['result']
            if action == 'check':
                self.info = data; self.notes.setPlainText(data['notes'])
                text = tf('Dostępna wersja: {1}', {1:data['tag']}) if data['newer'] else t('Masz aktualną wersję (lub nowszą).')
                if data['newer'] and not data['asset']: text += '\n' + t('Brak ZIP z dostępną sumą SHA-256. Otwórz wydanie na GitHubie.')
                self.status.setText(text)
            elif action == 'prepare':
                self.update_requested = data
                self.accept()
            elif action == 'download':
                self.status.setText(tf('Zweryfikowano i zapisano: {1}', {1:data['path']}))
                QMessageBox.information(self, t('Aktualizacje'), t('Zamknij aplikację, rozpakuj ZIP do nowego folderu i uruchom bash install.sh. Pobrany kod nie został uruchomiony.'))
        except Exception as exc:
            error = str(exc)
            if action == 'check' and 'HTTP Error 404' in error:
                self.status.setText(t('GitHub: repozytorium jest prywatne, niedostępne lub nie ma publicznego wydania (HTTP 404).'))
            elif action == 'check' and 'timed out' in error.lower():
                self.status.setText(t('GitHub nie odpowiedział na czas. Spróbuj ponownie.'))
            else:
                self.status.setText(tf('Błąd aktualizacji: {1}', {1:error}))
        finally: self.busy(False)

    def reject(self):
        if self.action: self.stop_check('close')
        else: super().reject()

    def closeEvent(self, event):
        if self.action:
            event.ignore()
            self.stop_check('close')
        else: super().closeEvent(event)
