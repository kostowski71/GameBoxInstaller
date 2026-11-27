"""ui.main_window — GameBox Installer."""
from core.i18n import t, tf, library_display_name
import json
import os
import shutil
import subprocess
import sys
import uuid
import time
import tempfile
from pathlib import Path
from core import settings as app_state
from core.install_session import INSTALL_SESSION_ENV, active_prefix, cleanup_owned_prefix, installation_processes, installation_quiet, installation_wait_command, owned_prefix_identity
from core.libraries import known_prefix_roots, library_available, library_default, library_records, new_prefix, require_library_destination
from core.lutris import PROFILES, lutris_running, runner_command
from core.media import infer_media, installer_env, map_disc, media_devices, mount_device, mount_iso, mounted_root, optical_blockers, prefix_ready, scan_candidates, udisks
from core.paths import exe_path, path_from, slugify
from core.runner_discovery import runners
from core.settings import APPDATA, HOME, app_settings, ENTRYPOINT
from core.wine_tools import COMPONENTS, installed_verbs, tool_command
from ui.dialogs import AppSettingsDialog, CompatibilityDialog, RunnerDialog, StorageDialog
from ui.games import GamesPage
from ui.qt import QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProcess, QProcessEnvironment, QProgressBar, QPushButton, QScrollArea, QSettings, QStackedWidget, QTimer, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, Qt, QToolButton, QStyle, QSize, QIcon

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('GameBox Installer — v0.8.4.1')
        self.resize(1080, 790)
        self.settings = QSettings('LocalTools', 'GameBoxInstaller')
        try: library_default()
        except Exception as e: QMessageBox.warning(self,t('Biblioteki gier'),str(e))
        self.uninstall_requested = False
        self.operation = None
        self.pending = None
        self.selecting_exe = False
        self.install_monitor = None
        self.install_timer = QTimer(self); self.install_timer.setInterval(750); self.install_timer.timeout.connect(self.poll_installation)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read_log)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        outer = QVBoxLayout(self)
        header = QLabel('GameBox Installer  ·  v0.8.4.1'); header.setStyleSheet('font-size: 23px; font-weight: 700; padding: 6px;')
        header_row=QHBoxLayout(); header_row.addWidget(header,1); self.runner_manager_button=QPushButton(t('Wersje Wine / Proton…')); self.runner_manager_button.clicked.connect(lambda: self.open_runner_manager()); header_row.addWidget(self.runner_manager_button); self.storage_button=QPushButton(t('Biblioteki gier…')); self.storage_button.clicked.connect(self.open_storage_manager); header_row.addWidget(self.storage_button); self.app_settings_button=QPushButton(t('Ustawienia…')); self.app_settings_button.clicked.connect(self.open_app_settings); header_row.addWidget(self.app_settings_button); outer.addLayout(header_row)
        body = QHBoxLayout(); outer.addLayout(body, 1)
        self.build_sidebar(body)
        self.stack = QStackedWidget(); body.addWidget(self.stack, 1)
        self.build_wizard()
        self.tool_library = []
        self.tool_job = {}
        self.addon_session = None
        self.build_tools_page()
        logpage = QWidget(); loglayout = QVBoxLayout(logpage)
        loglayout.addWidget(QLabel(t('Dziennik operacji')))
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMaximumBlockCount(5000); loglayout.addWidget(self.log)
        row = QHBoxLayout(); copy = QPushButton(t('Kopiuj log')); copy.clicked.connect(lambda: QApplication.clipboard().setText(self.log.toPlainText())); row.addWidget(copy)
        save = QPushButton(t('Zapisz log…')); save.clicked.connect(self.save_log); row.addWidget(save)
        clear = QPushButton(t('Wyczyść widok')); clear.clicked.connect(self.log.clear); row.addWidget(clear); loglayout.addLayout(row)
        self.stack.addWidget(logpage)
        self.games_page=GamesPage(self); self.stack.addWidget(self.games_page)
        self.nav.currentRowChanged.connect(self.navigate)
        self.nav.setCurrentRow(0)
        self.open_after = QCheckBox(t('Otwórz Lutris po dodaniu nowej gry'))
        self.open_after.setChecked(self.settings.value('open_after', True, type=bool))
        self.open_after.toggled.connect(lambda value: self.settings.setValue('open_after', value))
        outer.addWidget(self.open_after)
        self.status = QLabel(t('Gotowy — wybierz sposób dodawania gry.')); self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.progress = QProgressBar(); self.progress.setTextVisible(False); self.progress.setFixedHeight(8)
        outer.addWidget(self.progress)
        self.swap_button = QPushButton(t('Zmień nośnik D: podczas instalacji…')); self.swap_button.clicked.connect(self.swap_disc); outer.addWidget(self.swap_button)
        self.eject_button = QPushButton(t('Wysuń płytę — wymiana CD / DVD / BD')); self.eject_button.clicked.connect(self.eject_disc); outer.addWidget(self.eject_button)
        self.resume_disc_button = QPushButton(t('Włożono następną płytę / wznów montowanie')); self.resume_disc_button.clicked.connect(self.resume_disc); outer.addWidget(self.resume_disc_button)
        self.finish_wait_button = QPushButton(t('Instalator jest już zamknięty — zakończ oczekiwanie…')); self.finish_wait_button.clicked.connect(self.manual_installation_end); outer.addWidget(self.finish_wait_button)
        self.pending_panel = QFrame(); self.pending_panel.setFrameShape(QFrame.Shape.StyledPanel)
        pending_layout = QVBoxLayout(self.pending_panel)
        self.pending_label = QLabel(); self.pending_label.setWordWrap(True); pending_layout.addWidget(self.pending_label)
        buttons = QHBoxLayout()
        self.retry = QPushButton(t('Dokończ dodawanie do Lutris')); self.retry.clicked.connect(self.resume_registration); buttons.addWidget(self.retry)
        self.cancel = QPushButton(t('Porzuć dodawanie')); self.cancel.clicked.connect(self.discard_pending); buttons.addWidget(self.cancel)
        pending_layout.addLayout(buttons); outer.addWidget(self.pending_panel)
        self.disc_timer=QTimer(self); self.disc_timer.setInterval(2500); self.disc_timer.timeout.connect(self.poll_disc); self.disc_timer.start()
        self.disc_process=QProcess(self); self.disc_process.finished.connect(self.disc_finished); self.disc_process.errorOccurred.connect(lambda e: self.disc_failed())
        self.disc_context=None; self.disc_retry=0; self.disc_dialog=False
        self.disc_watchdog=QTimer(self); self.disc_watchdog.setSingleShot(True); self.disc_watchdog.timeout.connect(self.disc_timeout)
        self.write(t('v0.8.4.1: Biblioteki gier i zarządzanie środowiskami Wine.'))
        self.update_controls()

    def build_sidebar(self, body):
        self.sidebar = QWidget(self)
        layout = QVBoxLayout(self.sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.sidebar_toggle = QToolButton(self.sidebar)
        self.sidebar_toggle.setFixedHeight(36)
        self.sidebar_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.sidebar_toggle.clicked.connect(self.toggle_sidebar)
        layout.addWidget(self.sidebar_toggle)
        self.nav = QListWidget(self.sidebar)
        self.nav.setIconSize(QSize(24, 24))
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setSpacing(2)
        self.nav_labels = [t('Dodaj grę'), t('Biblioteki (Winetricks)'), t('Logi i informacje'), t('Moje gry')]
        icons = [('list-add', QStyle.StandardPixmap.SP_FileDialogNewFolder),
                 ('package-x-generic', QStyle.StandardPixmap.SP_DirIcon),
                 ('text-x-generic', QStyle.StandardPixmap.SP_FileIcon),
                 ('applications-games', QStyle.StandardPixmap.SP_DirHomeIcon)]
        for label, (name, fallback) in zip(self.nav_labels, icons):
            item = QListWidgetItem(QIcon.fromTheme(name, self.style().standardIcon(fallback)), label)
            item.setToolTip(label)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, label)
            item.setSizeHint(QSize(0, 40))
            self.nav.addItem(item)
        layout.addWidget(self.nav, 1)
        body.addWidget(self.sidebar)
        self.set_sidebar_collapsed(self.settings.value('sidebar_collapsed', False, type=bool))

    def toggle_sidebar(self):
        self.set_sidebar_collapsed(not self.sidebar_collapsed)
        self.settings.setValue('sidebar_collapsed', self.sidebar_collapsed)
        self.settings.sync()

    def set_sidebar_collapsed(self, collapsed):
        self.sidebar_collapsed = bool(collapsed)
        self.sidebar.setFixedWidth(58 if collapsed else 226)
        for index, label in enumerate(self.nav_labels):
            self.nav.item(index).setText('' if collapsed else label)
        label = t('Rozwiń menu') if collapsed else t('Zwiń menu')
        self.sidebar_toggle.setText('' if collapsed else label)
        self.sidebar_toggle.setToolTip(label)
        self.sidebar_toggle.setAccessibleName(label)
        self.sidebar_toggle.setArrowType(Qt.ArrowType.RightArrow if collapsed else Qt.ArrowType.LeftArrow)
        self.sidebar_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if collapsed else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

    def update_controls(self):
        ejecting = bool(self.disc_context and self.disc_context[2] == 'eject')
        busy = self.operation is not None or self.selecting_exe or ejecting
        waiting = self.pending is not None and self.pending.get('ready', False) and not busy
        for f in self.pages:
            f['container'].setEnabled(not busy and self.pending is None)
        self.tools_page.setEnabled(not busy and self.pending is None)
        self.games_page.setEnabled(not busy and self.pending is None)
        self.open_after.setEnabled(not busy)
        self.open_after.setVisible(self.nav.currentRow() == 0 and self.wizard_mode != 3)
        self.runner_manager_button.setEnabled(not busy and self.pending is None)
        self.storage_button.setEnabled(not busy and self.pending is None)
        self.app_settings_button.setEnabled(not busy and self.pending is None)
        monitor = self.install_monitor
        self.finish_wait_button.setVisible(bool(monitor and monitor.get('result') is not None and time.monotonic()-monitor['ended_at'] >= 20))
        self.finish_wait_button.setEnabled(not ejecting and not self.disc_dialog)
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)  # instalator nie podaje wiarygodnego procentu
        self.pending_panel.setVisible(waiting)
        session = self.disc_session()
        p = session['payload'] if session else {}
        media_setup = bool(p.get('media'))
        self.swap_button.setVisible(media_setup); self.swap_button.setEnabled(not ejecting)
        self.eject_button.setVisible(media_setup and bool(p.get('media_device')))
        self.eject_button.setEnabled(not ejecting)
        self.resume_disc_button.setVisible(media_setup and bool(p.get('disc_paused')))
        self.resume_disc_button.setEnabled(not ejecting)
        cleanup = bool(waiting and self.pending.get('cleanup_only'))
        self.retry.setText(t('Ponów usuwanie prefiksu') if cleanup else t('Dokończ dodawanie do Lutris'))
        self.cancel.setText(t('Zachowaj pliki') if cleanup else t('Porzuć dodawanie'))
        if waiting:
            name = self.pending['payload']['name']
            if cleanup:
                self.pending_label.setText(t('Sprzątanie wstrzymane: ') + name + t('. Zakończ procesy Wine i ponów usuwanie lub zachowaj pliki.'))
            elif self.pending.get('confirm_setup_result'):
                self.pending_label.setText(t('Oczekuje: ') + name + t('. Potwierdź wynik instalacji przyciskiem Dokończ dodawanie do Lutris.'))
            else:
                self.pending_label.setText(t('Oczekuje: ') + name + t('. Prefiks jest gotowy. Dokończ wybór EXE lub zamknij Lutris i zapisz grę.'))

        self.wizard_sync(busy)

    def navigate(self, idx):
        # Navigation and stack share the same order: wizard, tools, logs, games.
        if idx not in range(4): return
        self.stack.setCurrentIndex(idx)
        busy = bool(self.operation or self.pending or self.selecting_exe)
        if not busy:
            if idx == 1: self.refresh_library()
            if idx == 3: self.games_page.load()
        if hasattr(self, 'open_after'):
            self.open_after.setVisible(idx == 0 and self.wizard_mode != 3)

    def sync_wizard_nav(self):
        blocked = self.nav.blockSignals(True)
        self.nav.setCurrentRow(0); self.nav.blockSignals(blocked)
        self.stack.setCurrentIndex(0)
        if hasattr(self, 'open_after'): self.open_after.setVisible(self.wizard_mode != 3)

    def heading(self, text, size=21):
        label = QLabel(text); label.setWordWrap(True)
        label.setStyleSheet(f'font-size: {size}px; font-weight: 600;')
        return label

    def wrap_scroll(self, widget):
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setWidget(widget)
        return scroll

    def build_wizard(self):
        self.wizard_mode = None; self.wizard_stage = 0
        self.wizard_active = False; self.wizard_tool_request = False
        self.wizard = QWidget(); outer = QVBoxLayout(self.wizard)
        self.wizard_heading=self.heading(t('Dodaj grę')); outer.addWidget(self.wizard_heading)
        bar = QHBoxLayout(); self.step_labels = []
        for i, name in enumerate((t('Metoda'),t('Źródło'),t('Ustawienia'),t('Instalacja'),t('Gotowe'))):
            label = QLabel(f'{i+1}. {name}'); label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bar.addWidget(label, 1); self.step_labels.append(label)
        outer.addLayout(bar)
        self.steps = QStackedWidget(); outer.addWidget(self.steps,1)
        home = QWidget(); lay = QVBoxLayout(home)
        lay.addWidget(self.heading(t('Jak chcesz dodać grę?'), 19))
        hint = QLabel(t('Wybierz metodę. Kreator pokaże tylko ustawienia potrzebne w danym przypadku.')); hint.setWordWrap(True); lay.addWidget(hint)
        grid = QGridLayout(); grid.setSpacing(12); lay.addLayout(grid)
        cards = [(t('Gra jest już na dysku'),t('Dodaj plik EXE istniejącej gry do Lutris. Bez kopiowania plików.')),
                 (t('Zainstaluj z pliku EXE / MSI'),t('Wybierz pobrany instalator nowej gry.')),
                 (t('Zainstaluj z płyty / ISO'),t('Użyj napędu CD, DVD, Blu-ray lub obrazu płyty.')),
                 (t('Mody, dodatki i patche'),t('Rozbuduj zainstalowaną grę z pliku lub płyty. Nie tworzysz nowej gry.'))]
        self.method_buttons = []
        for i,(title,desc) in enumerate(cards):
            card = QGroupBox(); cl = QVBoxLayout(card); cl.setContentsMargins(14,14,14,14)
            cl.addWidget(self.heading(title,17)); text=QLabel(desc); text.setWordWrap(True); cl.addWidget(text,1)
            button=QPushButton(t('Wybierz →')); button.setMinimumHeight(36); button.clicked.connect(lambda checked=False, m=i: self.select_method(m)); cl.addWidget(button)
            self.method_buttons.append(button); grid.addWidget(card,i//2,i%2)
        lay.addStretch(); self.steps.addWidget(home)
        self.source_stack=QStackedWidget(); self.steps.addWidget(self.source_stack)
        self.settings_stack=QStackedWidget(); self.steps.addWidget(self.settings_stack)
        self.pages=[self.build_page(i) for i in range(3)]
        self.build_dlc_page()
        running=QWidget(); rl=QVBoxLayout(running)
        rl.addWidget(self.heading(t('Operacja w toku'),19))
        self.wizard_details=QLabel(); self.wizard_details.setWordWrap(True); self.wizard_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); rl.addWidget(self.wizard_details)
        hint=QLabel(t('Jeżeli otworzy się instalator Windows, dokończ instalację w jego oknie. Przy wymianie płyty użyj przycisków pod kreatorem. Program sam przejdzie do kolejnego kroku.')); hint.setWordWrap(True); rl.addWidget(hint)
        self.live_toggle=QPushButton(t('Pokaż log na żywo')); self.live_toggle.setCheckable(True); rl.addWidget(self.live_toggle)
        self.live_log=QPlainTextEdit(); self.live_log.setReadOnly(True); self.live_log.setMaximumBlockCount(5000); self.live_log.hide(); rl.addWidget(self.live_log,1)
        self.live_toggle.toggled.connect(self.live_log.setVisible); self.live_toggle.toggled.connect(lambda v: self.live_toggle.setText(t('Ukryj log') if v else t('Pokaż log na żywo')))
        rl.addStretch(); self.steps.addWidget(running)
        done=QWidget(); dl=QVBoxLayout(done); dl.addStretch(); self.done_title=self.heading(t('Gotowe!'),24); dl.addWidget(self.done_title)
        self.done_text=QLabel(); self.done_text.setWordWrap(True); self.done_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); dl.addWidget(self.done_text)
        new=QPushButton(t('Wróć do menu głównego')); new.setMinimumHeight(40); new.clicked.connect(self.restart_wizard); dl.addWidget(new); dl.addStretch(); self.steps.addWidget(done)
        row=QHBoxLayout(); self.back_button=QPushButton(t('← Wstecz')); self.back_button.clicked.connect(self.wizard_back); row.addWidget(self.back_button)
        row.addStretch(); self.next_button=QPushButton(t('Dalej →')); self.next_button.setMinimumWidth(140); self.next_button.setMinimumHeight(36); self.next_button.clicked.connect(self.wizard_next); row.addWidget(self.next_button); outer.addLayout(row)
        self.stack.addWidget(self.wizard); self.set_stage(0)

    def select_method(self, mode):
        if self.operation or self.pending or self.selecting_exe: return
        self.wizard_mode=mode; self.source_stack.setCurrentIndex(mode); self.settings_stack.setCurrentIndex(mode)
        self.sync_wizard_nav()
        if mode==3: self.refresh_dlc_games()
        self.set_stage(1)

    def set_stage(self, stage):
        self.wizard_stage=stage; self.steps.setCurrentIndex(stage)
        self.wizard_heading.setText(t('Mody, dodatki i patche') if self.wizard_mode==3 and stage else t('Dodaj grę'))
        for i,label in enumerate(self.step_labels):
            label.setStyleSheet('font-weight: 700; padding: 9px 3px; background: palette(highlight); color: palette(highlighted-text); border-radius: 5px;' if i==stage else 'padding: 9px 3px; color: palette(text);')
        self.back_button.setVisible(stage in (1,2)); self.next_button.setVisible(stage in (1,2))
        self.next_button.setText(t('Dalej →') if stage==1 else (t('Dodaj do Lutris') if self.wizard_mode==0 else t('Zainstaluj dodatek') if self.wizard_mode==3 else t('Uruchom instalator')))

    def wizard_back(self):
        if self.operation or self.pending or self.selecting_exe: return
        if self.wizard_stage==1:
            self.wizard_mode=None; self.sync_wizard_nav(); self.set_stage(0)
        elif self.wizard_stage==2: self.set_stage(1)

    def wizard_next(self):
        if self.operation or self.pending or self.selecting_exe: return
        mode=self.wizard_mode
        if self.wizard_stage==1:
            try:
                if mode==3:
                    game=self.dlc_games.currentData() or {}; p=path_from(self.dlc_file.text())
                    if not game or game.get('error'): raise ValueError(t('Wybierz dostępną grę z Lutris.'))
                    if not p.is_file() or p.suffix.lower() not in ('.exe','.msi'): raise ValueError(t('Wybierz poprawny instalator EXE/MSI.'))
                    self.dlc_summary.setText(self.addon_summary(game, p))
                else:
                    f=self.pages[mode]; src=path_from(f['file'].text())
                    if not slugify(f['name'].text()): raise ValueError(t('Wpisz nazwę gry.'))
                    if not src.is_file() or src.suffix.lower() not in (('.exe','.msi') if mode else ('.exe',)): raise ValueError(t('Wybierz poprawny plik źródłowy.'))
                    if not f['work'].text().strip(): f['work'].setText(str(src.parent))
                self.set_stage(2)
            except (OSError,ValueError) as e: QMessageBox.warning(self,t('Źródło gry'),str(e))
        elif self.wizard_stage==2:
            if mode==3: self.start_dlc()
            else: self.start(self.pages[mode],mode)

    def restart_wizard(self):
        if self.operation or self.pending or self.selecting_exe: return
        # Preserve selected runner, options and disk, clear game-specific paths.
        if self.wizard_mode in (0,1,2):
            f=self.pages[self.wizard_mode]
            f['name'].clear(); f['file'].clear(); f['work'].clear()
            f['auto'].setChecked(True); f['prefix'].clear()
            if 'media' in f: f['media'].clear()
            if 'dest' in f: f['dest'].clear()
            self.apply_defaults(f)
        elif self.wizard_mode==3:
            self.dlc_file.clear(); self.dlc_media.clear(); self.dlc_source.setCurrentIndex(0)
        self.wizard_mode=None; self.sync_wizard_nav(); self.set_stage(0)
        self.status.setText(t('Gotowy — wybierz metodę dodawania gry.'))

    def build_dlc_page(self):
        source=QWidget(); lay=QVBoxLayout(source); lay.addWidget(self.heading(t('1. Wybierz grę, którą chcesz rozbudować'),19))
        note=QLabel(t('Tutaj zainstalujesz mod, oficjalny dodatek (DLC), aktualizację lub patch z instalatora Windows. Program użyje istniejącego środowiska gry — nie utworzy nowego.')); note.setWordWrap(True); lay.addWidget(note)
        form=QFormLayout(); lay.addLayout(form); self.dlc_games=QComboBox(); self.dlc_games.setMinimumContentsLength(18); self.dlc_games.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        row=QHBoxLayout(); row.addWidget(self.dlc_games,1)
        refresh=QPushButton(t('Odśwież gry')); refresh.clicked.connect(self.refresh_dlc_games); row.addWidget(refresh); form.addRow(t('Gra z Lutris:'),row)
        self.dlc_info=QLabel(t('Wybierz grę.')); self.dlc_info.setWordWrap(True); lay.addWidget(self.dlc_info)
        self.dlc_games.currentIndexChanged.connect(self.addon_game_changed)
        lay.addSpacing(16); lay.addWidget(self.heading(t('2. Skąd instalujesz dodatek?'),19))
        self.dlc_source=QComboBox(); self.dlc_source.addItems([t('Plik EXE / MSI na dysku'),t('Płyta CD / DVD / Blu-ray lub ISO')]); lay.addWidget(self.dlc_source)
        self.dlc_media_box=QGroupBox(t('Nośnik instalacyjny')); mf=QFormLayout(self.dlc_media_box)
        self.dlc_media=QLineEdit(); self.dlc_media.setReadOnly(True); self.path_row(mf,t('Płyta lub ISO:'),self.dlc_media,self.choose_dlc_disc)
        self.dlc_multi=QCheckBox(t('Instalator wymaga wymiany płyt')); self.dlc_multi.setChecked(False); self.dlc_multi.setToolTip(t('Włącz przy instalacji z kilku płyt. Start poza płytą ułatwia jej wysunięcie.')); mf.addRow(self.dlc_multi)
        self.dlc_auto=QCheckBox(t('Automatycznie montuj kolejne płyty')); self.dlc_auto.setChecked(app_settings()['auto_disc']); mf.addRow(self.dlc_auto)
        lay.addWidget(self.dlc_media_box); self.dlc_media_box.hide()
        ff=QFormLayout(); lay.addLayout(ff); self.dlc_file=QLineEdit(); self.path_row(ff,t('Instalator:'),self.dlc_file,self.choose_dlc_file)
        self.dlc_source.currentIndexChanged.connect(self.addon_source_changed)
        note=QLabel(t('W przypadku modów bez instalatora skopiuj pliki zgodnie z instrukcją autora. Ten kreator obsługuje instalatory EXE i MSI, nie wypakowuje modów ZIP.')); note.setWordWrap(True); lay.addWidget(note)
        lay.addStretch(); self.source_stack.addWidget(self.wrap_scroll(source))
        page=QWidget(); layout=QVBoxLayout(page); layout.addWidget(self.heading(t('Sprawdź przed instalacją'),19))
        self.dlc_summary=QLabel(); self.dlc_summary.setWordWrap(True); self.dlc_summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); layout.addWidget(self.dlc_summary)
        warn=QLabel(t('Zamknij Lutris i grę. Instalator może zmienić istniejące pliki, rejestr i zapisy gry. Kopia całego środowiska nie powstaje automatycznie. Nie usuwamy gry po błędzie.')); warn.setWordWrap(True); layout.addWidget(warn)
        layout.addStretch(); self.settings_stack.addWidget(self.wrap_scroll(page))

    def addon_game_changed(self, *_):
        game=self.dlc_games.currentData() or {}
        if not game: text=t('Nie znaleziono gry. Najpierw dodaj grę do Lutris.')
        elif game.get('error'): text=t('Gra niedostępna: ')+game['error']
        else: text=t('Użyjemy Wine / Proton: ')+game['version']
        self.dlc_info.setText(text)

    def addon_source_changed(self, idx):
        self.dlc_media_box.setVisible(idx==1)
        self.dlc_media.clear(); self.dlc_file.clear()

    def choose_dlc_disc(self):
        root=self.media_dialog()
        if not root: return
        self.dlc_media.setText(str(root)); self.dlc_file.clear()
        game=self.dlc_games.currentData() or {}
        path=self.candidate_dialog(scan_candidates([root],True,game.get('name','')), t('Wybierz instalator dodatku'),root,True)
        if path: self.dlc_file.setText(str(path))

    def addon_summary(self, game, p):
        text=tf('Gra: {1}\nWine / Proton: {3}\nInstalator: {5}\nŚrodowisko gry: {7}', {1: f"{game['name']}", 3: f"{game['version']}", 5: f'{p}', 7: f"{game['prefix']}"})
        if self.dlc_source.currentIndex()==1:
            root=mounted_root(self.dlc_media.text())
            if not p.is_relative_to(root): raise ValueError(t('Instalator musi znajdować się na wybranej płycie lub ISO.'))
            text+=t('\nNośnik: ')+str(root)+t(' (napęd D: w Wine)')
        return text+t('\n\nDodatek trafi do istniejącej gry. Nie powstanie drugi prefiks ani nowy kafelek.')

    def refresh_dlc_games(self):
        if self.operation or self.pending: return
        previous=(self.dlc_games.currentData() or {}).get('id')
        try:
            games=self.read_library(); self.dlc_games.clear()
            for game in games:
                self.dlc_games.addItem(game['name']+(t(' [niedostępna]') if game.get('error') else ''),game)
                if game['id']==previous: self.dlc_games.setCurrentIndex(self.dlc_games.count()-1)
            self.addon_game_changed()
        except Exception as e: self.dlc_games.clear(); self.addon_game_changed(); QMessageBox.warning(self,t('Biblioteka Lutris'),str(e))

    def choose_dlc_file(self):
        if self.dlc_source.currentIndex()==1 and not self.dlc_media.text():
            self.choose_dlc_disc(); return
        start=self.dlc_media.text() if self.dlc_source.currentIndex()==1 else self.last_dir('last_extra',HOME/'Pobrane' if (HOME/'Pobrane').is_dir() else HOME)
        path,_=QFileDialog.getOpenFileName(self,t('Wybierz instalator moda, dodatku lub patcha'),str(start),t('Instalatory (*.exe *.EXE *.msi *.MSI)'))
        if path: self.dlc_file.setText(path); self.remember_dir('last_extra',str(Path(path).parent))

    def start_dlc(self):
        if self.operation or self.pending: return
        try:
            game=self.dlc_games.currentData() or {}; p=path_from(self.dlc_file.text())
            if not game or game.get('error') or not p.is_file() or p.suffix.lower() not in ('.msi','.exe'): raise ValueError(t('Sprawdź grę i instalator.'))
            detail=self.addon_summary(game,p)
            if lutris_running() or active_prefix(game['prefix']): raise ValueError(t('Zamknij Lutris i uruchomioną grę przed instalacją dodatku.'))
            latest=next((g for g in self.read_library() if g['id']==game['id']),None)
            if latest!=game: raise ValueError(t('Konfiguracja gry zmieniła się. Wróć i odśwież listę gier.'))
            if QMessageBox.question(self,t('Zainstalować dodatek?'),detail+t('\n\nInstalator zmieni istniejącą grę. Kontynuować?'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            if lutris_running() or active_prefix(game['prefix']): raise ValueError(t('Gra lub Lutris zostały uruchomione. Zamknij je i ponów.'))
            if next((g for g in self.read_library() if g['id']==game['id']),None)!=game: raise ValueError(t('Konfiguracja gry zmieniła się. Odśwież listę.'))
            payload={'name':game['name'],'prefix':game['prefix']}
            cwd=str(p.parent)
            root=None
            if self.dlc_source.currentIndex()==1:
                root=mounted_root(self.dlc_media.text())
                if not p.is_relative_to(root): raise ValueError(t('Instalator musi znajdować się na wybranym nośniku.'))
                payload.update(media=str(root),auto_disc_enabled=self.dlc_auto.isChecked())
                row=next((d for d in media_devices() if d['type']=='rom' and d['mount']==str(root)),None)
                if row:
                    payload.update(media_device=row['device'],disc_label=row['label'])
                    if payload['auto_disc_enabled']: payload['auto_device']=row['device']
                if self.dlc_multi.isChecked(): cwd=game['prefix']
            if p.suffix.lower()=='.msi':
                tool='msiexec'; args=['/i', 'D:'+chr(92)+str(p.relative_to(root)).replace('/',chr(92)) if root else 'Z:'+str(p).replace('/',chr(92))]
            else: tool=str(p); args=[]
            command,env=tool_command(game,tool,args)
            job={'tool':tool,'verbs':[],'prefix':game['prefix'],'installer':True,'addon':True,'name':game['name']}
            if root:
                regcmd,regenv=tool_command(game,'reg',['add',r'HKLM\Software\Wine\Drives','/v','d:','/t','REG_SZ','/d','cdrom','/f'])
                map_disc(game['prefix'],root)
                job.update(phase='map',next_command=command,next_env=env,next_cwd=cwd)
                command,env,cwd=regcmd,regenv,game['prefix']
                self.addon_session={'payload':payload}; self.disc_retry=0
            self.tool_job=job; self.wizard_tool_request=True
            self.dlc_summary.setText(detail); self.write(detail)
            self.launch('tool',command,env,cwd)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
            self.addon_session=None; self.tool_job={}; QMessageBox.warning(self,t('Nie można zainstalować dodatku'),str(e))
        finally: self.wizard_tool_request=False

    def wizard_started(self, operation):
        if not self.wizard_active and (operation!='tool' and self.pending or operation=='tool' and self.wizard_tool_request):
            self.wizard_active=True; self.set_stage(3)
            self.live_log.clear()
            if self.pending:
                p=self.pending['payload']; self.wizard_details.setText(tf('Gra: {1}\nPrefiks: {3}\nRunner gry: {5}', {1: f"{p['name']}", 3: f"{p['prefix']}", 5: f"{p['runner']}"})+ (tf('\nŚcieżka w instalatorze: {1}', {1: f"{p['win_dest']}"}) if 'win_dest' in p else ''))
            else: self.wizard_details.setText(self.dlc_summary.text())

    def wizard_done(self, title, message):
        if not self.wizard_active: return
        self.wizard_active=False; self.done_title.setText(title); self.done_text.setText(message); self.set_stage(4); self.sync_wizard_nav()

    def wizard_sync(self, busy):
        if self.wizard_active and not busy and not self.pending:
            # No successful registration: retry without falsely reporting success.
            self.wizard_active=False; self.set_stage(2)
        for b in self.method_buttons: b.setEnabled(not busy and not self.pending)
        self.back_button.setEnabled(not busy and not self.pending); self.next_button.setEnabled(not busy and not self.pending)

    def discard_pending(self):
        if self.operation or self.selecting_exe or not self.pending:
            return
        if self.pending.get('cleanup_only'):
            self.pending = None
            self.status.setText(t('Sprzątanie anulowane — pozostałe pliki zachowano.'))
            self.update_controls()
            return
        if QMessageBox.question(self, t('Porzuć dodawanie'), self.cleanup_question(t('Porzucić oczekujący wpis?')), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.begin_cleanup(t('Anulowano dodawanie.'))

    def cleanup_question(self, message):
        return message + t('\n\nNowo utworzony prefiks i dane gry w jego wnętrzu zostaną usunięte. Pliki poza prefiksem pozostaną na dysku.')

    def begin_cleanup(self, reason):
        self.write(reason)
        job = self.pending
        self.operation = None
        if not job or not job.get('owned_prefix') or job.get('registration_attempted'):
            self.pending = None
            self.status.setText(t('Nie można bezpiecznie usunąć prefiksu — dane zachowano.'))
            self.update_controls()
            return
        job['cleanup_only'] = True
        job['ready'] = True
        self.operation = 'cleanup'
        self.status.setText(t('Sprzątanie po operacji — czekam na zakończenie procesów Wine…'))
        self.update_controls()
        self.cleanup_step(job, time.monotonic() + 30)

    def cleanup_step(self, job, deadline):
        if self.pending is not job or self.operation != 'cleanup': return
        try:
            removed = cleanup_owned_prefix(job)
        except Exception as e:
            self.cleanup_blocked(t('Nie udało się bezpiecznie usunąć prefiksu: ') + str(e))
            return
        if not removed:
            if time.monotonic() >= deadline:
                self.cleanup_blocked(t('Wine nadal korzysta z prefiksu. Zakończ procesy Wine dotyczące tej gry.'))
            else:
                QTimer.singleShot(500, lambda: self.cleanup_step(job, deadline))
            return
        p = job['payload']
        self.write(t('Usunięto nowy prefiks: ') + p['prefix'])
        self.operation = None; self.pending = None
        msg = t('Usunięto prefiks — możesz ponowić instalację pod tą samą nazwą.')
        if p.get('dest') and not Path(p['dest']).is_relative_to(Path(p['prefix'])):
            msg += t('\nPliki poza prefiksem zachowano: ') + p['dest'] + t('. Jeśli katalog nie jest pusty, wybierz inny lub uprzątnij go ręcznie.')
        self.status.setText(msg); self.write(msg); self.update_controls()

    def cleanup_blocked(self, reason):
        self.write(reason); self.operation = None
        self.status.setText(reason); self.update_controls()
        QMessageBox.warning(self, t('Sprzątanie wstrzymane'), reason + t('\nMożesz ponowić usuwanie lub zachować pozostałe pliki.'))

    def last_dir(self, key, fallback):
        if not app_settings()['remember_dirs']: return str(fallback)
        value = Path(str(self.settings.value(key, str(fallback)))).expanduser()
        return str(value if value.is_dir() else fallback)

    def remember_dir(self,key,value):
        if app_settings()['remember_dirs']: self.settings.setValue(key,value)

    def remember_runner(self, combo):
        if combo.currentData():
            self.settings.setValue('last_runner', combo.currentText())

    def write(self, text):
        self.log.appendPlainText(str(text).rstrip())
        if getattr(self,'wizard_active',False): self.live_log.appendPlainText(str(text).rstrip())

    def save_log(self):
        path, _ = QFileDialog.getSaveFileName(self, t('Zapisz log'), str(HOME / 'lgi-log.txt'), t('Tekst (*.txt)'))
        if path:
            try: Path(path).write_text(self.log.toPlainText(), encoding='utf-8')
            except OSError as e: QMessageBox.warning(self, t('Błąd'), str(e))

    def build_page(self, mode):
        source=QWidget(); sl=QVBoxLayout(source)
        sl.addWidget(self.heading([t('Wybierz istniejącą grę'),t('Wybierz plik instalacyjny'),t('Wybierz nośnik i instalator')][mode],19))
        hint=QLabel([t('Pliki pozostają na dotychczasowym dysku.'),t('Wskaż instalator EXE lub MSI.'),t('Wykryj płytę lub zamontuj ISO, a następnie wybierz instalator.')][mode]); hint.setWordWrap(True); sl.addWidget(hint)
        f={'source_container':source}; sf=QFormLayout(); sl.addLayout(sf)
        f['name']=QLineEdit(); f['name'].setPlaceholderText(t('np. Medal of Honor')); sf.addRow(t('Nazwa gry:'),f['name'])
        if mode==2:
            f['media']=QLineEdit(); f['media'].setReadOnly(True); self.path_row(sf,t('Nośnik:'),f['media'],lambda: self.choose_disc(f))
        f['file']=QLineEdit(); self.path_row(sf,t('Plik gry EXE:') if mode==0 else t('Instalator EXE/MSI:'),f['file'],lambda: self.choose_file(f,mode))
        f['work']=QLineEdit()
        f['file'].editingFinished.connect(lambda: self.manual_source(f,mode,f['file'].text()) if f['file'].isModified() else None)
        sl.addStretch(); self.source_stack.addWidget(self.wrap_scroll(source))
        container=QWidget(); f['container']=container; layout=QVBoxLayout(container)
        layout.addWidget(self.heading(t('Ustawienia gry'),19)); form=QFormLayout(); layout.addLayout(form)
        f['profile_name']=QComboBox(); f['profile_name'].addItems([t('Ręczny wybór'),t('Nowoczesna gra – Proton'),t('Klasyczna gra – Wine-GE'),t('Klasyczny instalator – system Wine'),t('Medal of Honor – Wine-GE + Mesa 2002')]); form.addRow(t('Gotowy profil:'),f['profile_name'])
        f['runner']=QComboBox(); refresh=QPushButton(t('Odśwież')); refresh.clicked.connect(lambda: self.refresh_form_runners(f)); row=QHBoxLayout(); row.addWidget(f['runner'],1); row.addWidget(refresh); download=QPushButton(t('Pobierz wersję…')); download.clicked.connect(lambda: self.open_runner_manager(f)); row.addWidget(download); form.addRow('Wine / Proton:',row); self.fill_runners(f['runner']); f['runner'].currentIndexChanged.connect(lambda *_: self.remember_runner(f['runner']))
        f['options']=dict(app_settings()['options']); f['env']={}
        if mode:
            f['disk']=QComboBox(); self.fill_libraries(f['disk'],True); form.addRow(t('Biblioteka plików gry:'),f['disk'])
            f['dest']=QLineEdit(); self.path_row(form,t('Katalog gry:'),f['dest'],lambda: self.pick_dest(f))
            f['win_dest']=QLineEdit(); f['win_dest'].setReadOnly(True); row=QHBoxLayout(); row.addWidget(f['win_dest']); btn=QPushButton(t('Kopiuj')); btn.clicked.connect(lambda: QApplication.clipboard().setText(f['win_dest'].text())); row.addWidget(btn); form.addRow(t('Wklej w instalatorze:'),row)
            note=QLabel(t('Dodaj kolejne foldery przyciskiem Biblioteki gier u góry. W instalatorze Windows wybierz powyższą ścieżkę. Program nie może wymusić katalogu w każdym instalatorze.')); note.setWordWrap(True); layout.addWidget(note)
            f['disk'].currentIndexChanged.connect(lambda *_: self.update_paths(f)); f['dest'].textChanged.connect(lambda *_: self.update_windows_dest(f))
            if mode==2:
                f['map_d']=QCheckBox(t('Pokaż płytę w Windows jako napęd D:')); f['map_d'].setChecked(True); form.addRow('',f['map_d'])
                f['multi']=QCheckBox(t('Gra wymaga wymiany płyt podczas instalacji')); f['multi'].setToolTip(t('Start poza płytą ułatwia jej wysunięcie. Odznacz, jeśli instalator wymaga własnego katalogu.')); form.addRow('',f['multi']); f['map_d'].toggled.connect(f['multi'].setEnabled)
                f['auto_disc']=QCheckBox(t('Automatycznie wykrywaj kolejne płyty')); f['auto_disc'].setChecked(app_settings()['auto_disc']); form.addRow('',f['auto_disc']); f['map_d'].toggled.connect(f['auto_disc'].setEnabled)
        advanced=QGroupBox(t('Ustawienia zaawansowane')); af=QFormLayout(advanced)
        self.path_row(af,t('Katalog roboczy:'),f['work'],lambda: self.choose_dir(f['work']))
        f['prefix']=QLineEdit(); self.path_row(af,t('Środowisko gry (prefiks):'),f['prefix'],lambda: self.choose_prefix(f))
        f['auto']=QCheckBox(t('Automatycznie wybierz folder środowiska')); f['auto'].setChecked(True); af.addRow('',f['auto'])
        if mode:
            f['setup_runner']=QComboBox(); f['setup_runner'].addItem(t('Taki sam jak gra'),None); self.fill_setup_runners(f,True); af.addRow(t('Wine / Proton instalatora:'),f['setup_runner'])
        profile=QPushButton(t('Ustaw profil gry / zmienne…')); profile.clicked.connect(lambda: self.new_profile(f)); af.addRow(t('Kompatybilność:'),profile)
        f['mango']=QCheckBox('MangoHud'); f['mode']=QCheckBox('GameMode'); row=QHBoxLayout(); row.addWidget(f['mango']); row.addWidget(f['mode']); row.addStretch(); af.addRow(t('Opcje gry:'),row)
        toggle=QPushButton(t('Pokaż ustawienia zaawansowane')); toggle.setCheckable(True); toggle.toggled.connect(advanced.setVisible); toggle.toggled.connect(lambda v: toggle.setText(t('Ukryj ustawienia zaawansowane') if v else t('Pokaż ustawienia zaawansowane'))); advanced.hide(); layout.addWidget(toggle); layout.addWidget(advanced)
        f['name'].textChanged.connect(lambda *_: self.update_paths(f)); f['auto'].toggled.connect(lambda *_: self.update_paths(f)); f['prefix'].textChanged.connect(lambda *_: self.update_windows_dest(f)); f['profile_name'].currentIndexChanged.connect(lambda *_: self.quick_profile(f))
        self.update_paths(f); layout.addStretch(); self.settings_stack.addWidget(self.wrap_scroll(container)); return f

    def manual_source(self,f,mode,text):
        f['file'].setModified(False)
        if not text.strip():
            f['work'].clear()
            if mode==2: f['media'].clear()
            return
        try:
            p=path_from(text); f['work'].setText(str(p.parent))
            if mode==2:
                root=infer_media(p) if p.is_file() else None
                f['media'].setText(str(root) if root else '')
        except (OSError,ValueError):
            f['work'].clear()
            if mode==2: f['media'].clear()

    def path_row(self, form, label, field, action):
        row = QHBoxLayout(); row.addWidget(field, 1); btn = QPushButton(t('Wybierz…')); btn.clicked.connect(action); row.addWidget(btn); form.addRow(label, row)

    def open_app_settings(self):
        if self.operation or self.pending or self.selecting_exe or self.games_page.busy(): return
        previous_language=app_settings()['language']
        dialog=AppSettingsDialog(self)
        result=dialog.exec()
        if dialog.uninstall_requested:
            if self.operation or self.pending or self.selecting_exe or self.games_page.busy() or self.disc_context:
                QMessageBox.information(self, t('Operacja w toku'), t('Najpierw zakończ bieżący proces.')); return
            self.uninstall_requested=dialog.uninstall_requested
            if not self.close(): self.uninstall_requested=False
            return
        if result!=QDialog.DialogCode.Accepted: return
        cfg=app_settings();
        if cfg['language']!=previous_language:
            QMessageBox.information(self,t('Język'),t('Uruchom ponownie aplikację, aby zmienić język.'))
        app_state.PREFIXES=Path(cfg['prefix_root'])
        for f in self.pages: self.apply_defaults(f)
        self.dlc_auto.setChecked(cfg['auto_disc']); self.games_page.load()
    def apply_defaults(self,f):
        cfg=app_settings(); self.fill_runners(f['runner'],True); f['profile_name'].setCurrentIndex(0); f['options']=dict(cfg['options']); f['env']={}
        if 'setup_runner' in f: self.fill_setup_runners(f,True)
        if 'disk' in f: self.fill_libraries(f['disk'],True)
        if 'auto_disc' in f: f['auto_disc'].setChecked(cfg['auto_disc'])
        self.update_paths(f)

    def open_runner_manager(self,f=None):
        if self.operation or self.pending or self.selecting_exe or self.games_page.busy(): return
        dialog=RunnerDialog(self); dialog.exec()
        if dialog.changed:
            for form in self.pages: self.refresh_form_runners(form)
            if f is not None:
                index=f['runner'].findText(dialog.installed_name)
                if index>=0: f['runner'].setCurrentIndex(index)
            self.write(t('Menedżer runnerów: lista zmieniona ')+dialog.installed_name)
            self.status.setText(t('Lista runnerów odświeżona. Lutris może wymagać ponownego uruchomienia.'))

    def fill_runners(self, combo, defaults=False):
        previous = '' if defaults else combo.currentText()
        blocked = combo.blockSignals(True)
        try:
            combo.clear()
            for r in runners():
                combo.addItem(r['name'], r); combo.setItemData(combo.count()-1, ('Proton / UMU' if r['kind']=='proton' else t('Wine / bez UMU'))+' — '+r['path'], Qt.ItemDataRole.ToolTipRole)
            for desired in (previous, app_settings()['game_runner'], self.settings.value('last_runner', '')):
                idx = combo.findText(str(desired))
                if idx >= 0: combo.setCurrentIndex(idx); break
        finally:
            combo.blockSignals(blocked)

    def fill_setup_runners(self,f,defaults=False):
        box=f['setup_runner']; selected=(app_settings()['setup_runner'] if defaults or not box.currentData() and box.count()==0 else box.currentText()); box.clear(); box.addItem(t('Taki sam jak gra'),None)
        for rr in runners():
            box.addItem(rr['name'],rr); box.setItemData(box.count()-1, ('Proton / UMU' if rr['kind']=='proton' else t('Wine / bez UMU'))+' — '+rr['path'],Qt.ItemDataRole.ToolTipRole)
        index=box.findText(selected); box.setCurrentIndex(max(0,index))

    def refresh_form_runners(self,f):
        self.fill_runners(f['runner'])
        if 'setup_runner' in f: self.fill_setup_runners(f)

    def choose_dir(self, field):
        path = QFileDialog.getExistingDirectory(self, t('Wybierz katalog'), field.text() or str(HOME))
        if path: field.setText(path)

    def choose_prefix(self, f):
        path = QFileDialog.getExistingDirectory(self, t('Wybierz pusty podkatalog prefiksu'), str(app_state.PREFIXES))
        if path: f['auto'].setChecked(False); f['prefix'].setText(path)

    def choose_file(self, f, mode, start=None):
        filters = t('Plik gry (*.exe *.EXE)') if mode == 0 else t('Instalatory (*.exe *.EXE *.msi *.MSI)')
        path, _ = QFileDialog.getOpenFileName(self, t('Wybierz plik'), start or self.last_dir('last_source_' + str(mode), HOME), filters + t(';;Wszystkie pliki (*)'))
        if path:
            p = Path(path); f['file'].setText(str(p)); f['work'].setText(str(p.parent)); self.remember_dir('last_source_' + str(mode), str(p.parent))
            if mode == 2:
                root = infer_media(p); f['media'].setText(str(root) if root else '')
            if not f['name'].text() and (mode == 0 or p.stem.lower() not in ('setup', 'install', 'autorun')): f['name'].setText(p.stem)

    def candidate_dialog(self, paths, title, root, installer=False):
        dialog = QDialog(self); dialog.setWindowTitle(title); dialog.resize(850, 490)
        layout = QVBoxLayout(dialog)
        label = QLabel(t('Wybierz właściwy plik. Lista to sugestie, nie automatyczna decyzja.')); label.setWordWrap(True); layout.addWidget(label)
        listing = QListWidget(); layout.addWidget(listing, 1)
        for path in paths:
            listing.addItem(path)
        if listing.count(): listing.setCurrentRow(0)
        result = {'path': ''}
        row = QHBoxLayout(); use = QPushButton(t('Wybierz zaznaczony')); use.setEnabled(bool(paths)); manual = QPushButton(t('Wskaż ręcznie…')); cancel = QPushButton(t('Anuluj'))
        def selected():
            if listing.currentItem(): result['path'] = listing.currentItem().text(); dialog.accept()
        def browse():
            path, _ = QFileDialog.getOpenFileName(dialog, title, str(root), t('Instalatory (*.exe *.EXE *.msi *.MSI)') if installer else t('Gry (*.exe *.EXE)'))
            if path: result['path'] = path; dialog.accept()
        use.clicked.connect(selected); listing.itemDoubleClicked.connect(lambda *_: selected()); manual.clicked.connect(browse); cancel.clicked.connect(dialog.reject)
        for button in (use, manual, cancel): row.addWidget(button)
        layout.addLayout(row); dialog.exec()
        return result['path']

    def media_dialog(self):
        dialog = QDialog(self); dialog.setWindowTitle(t('Nośniki CD / DVD / ISO')); dialog.resize(760, 390)
        layout = QVBoxLayout(dialog); label = QLabel(t('Wybierz napęd lub obraz ISO. Montujemy tylko do odczytu.')); label.setWordWrap(True); layout.addWidget(label)
        listing = QListWidget(); layout.addWidget(listing, 1); result = {'path': None}; rows = []
        def refresh():
            listing.clear(); rows.clear()
            try: rows.extend(media_devices())
            except Exception as e: label.setText(str(e)); return
            for r in rows: listing.addItem(f"{r['device']}  |  {r['label'] or t('brak etykiety')}  |  {r['mount'] or t('niezamontowany')}")
            if rows: listing.setCurrentRow(0)
        def select():
            idx = listing.currentRow()
            if idx < 0: return
            try: result['path'] = mounted_root(mount_device(rows[idx]['device'])); dialog.accept()
            except Exception as e: QMessageBox.warning(dialog, t('Nośnik'), str(e))
        def iso():
            path, _ = QFileDialog.getOpenFileName(dialog, t('Wybierz ISO'), self.last_dir('last_iso', HOME), t('Obrazy ISO (*.iso *.ISO)'))
            if not path: return
            self.remember_dir('last_iso', str(Path(path).parent))
            try: result['path'] = mounted_root(mount_iso(path)); dialog.accept()
            except Exception as e: QMessageBox.warning(dialog, 'ISO', str(e)); refresh()
        def manual():
            path = QFileDialog.getExistingDirectory(dialog, t('Wybierz katalog zamontowanego nośnika'), self.last_dir('last_disc', Path('/run/media') / HOME.name))
            if path:
                try: result['path'] = mounted_root(path); dialog.accept()
                except Exception as e: QMessageBox.warning(dialog, t('Nośnik'), str(e))
        def unmount():
            idx = listing.currentRow()
            if idx < 0 or not rows[idx]['mount']: return
            dev = rows[idx]['device']
            if QMessageBox.question(dialog, t('Odmontować?'), tf('Odmontować {1}? Zamknij pliki na nośniku. Nie wymuszamy odmontowania.', {1: f'{dev}'})) != QMessageBox.StandardButton.Yes: return
            try: udisks('unmount', '-b', dev); refresh()
            except Exception as e: QMessageBox.warning(dialog, t('Odmontowanie'), str(e)+t('\nProcesy blokujące:\n')+optical_blockers(dev,rows[idx]['mount']))
        row = QHBoxLayout()
        for text, fn in [(t('Odśwież'),refresh),(t('Zamontuj / wybierz'),select),(t('Odmontuj'),unmount),(t('Otwórz ISO…'),iso),(t('Katalog…'),manual)]:
            button = QPushButton(text); button.clicked.connect(fn); row.addWidget(button)
        layout.addLayout(row); cancel = QPushButton(t('Anuluj')); cancel.clicked.connect(dialog.reject); layout.addWidget(cancel)
        refresh(); dialog.exec()
        if result['path']: self.remember_dir('last_disc', str(result['path']))
        return result['path']

    def choose_disc(self, f):
        root = self.media_dialog()
        if not root: return
        f['media'].setText(str(root))
        f['file'].clear(); f['work'].clear()
        self.status.setText(t('Szukam instalatorów na nośniku…'))
        path = self.candidate_dialog(scan_candidates([root], True, f['name'].text()), t('Instalatory na nośniku'), root, True)
        if path:
            p = Path(path); f['file'].setText(str(p)); f['work'].setText(str(p.parent)); self.remember_dir('last_source_2', str(p.parent))
        self.status.setText(t('Gotowy — sprawdź ustawienia instalacji.'))

    def disc_session(self):
        if self.operation=='setup' and self.pending: return self.pending
        if self.operation=='tool' and self.addon_session and self.tool_job.get('addon') and self.tool_job.get('phase')!='map': return self.addon_session
        return None

    def swap_disc(self):
        pending=self.disc_session()
        if not pending: return
        p=pending['payload']
        if self.disc_process.state()!=QProcess.ProcessState.NotRunning:
            QMessageBox.information(self, t('Nośnik'), t('Poczekaj na zakończenie bieżącej operacji nośnika.')); return
        self.disc_dialog=True
        try: root = self.media_dialog()
        finally: self.disc_dialog=False
        if not root or self.disc_session() is not pending: return
        try:
            map_disc(p['prefix'], root); p['media'] = str(root)
            row=next((d for d in media_devices() if d['type']=='rom' and d['mount']==str(root)),None)
            p['media_device']=row['device'] if row else None
            if p.get('auto_disc_enabled') and row:
                p['auto_device']=row['device']; p['disc_label']=row['label']
            else: p.pop('auto_device',None)
            p['disc_paused']=False; self.disc_retry=0; self.update_controls()
            self.write(t('Zmieniono mapowanie D: na ') + str(root)); self.status.setText(t('Zmieniono D: — wróć do instalatora i potwierdź zmianę płyty.'))
        except Exception as e: QMessageBox.warning(self, t('Zmiana nośnika'), str(e))

    def eject_disc(self):
        session=self.disc_session()
        if not session: return
        p=session['payload']; device=p.get('media_device')
        if not device: return
        # Pause immediately; any ongoing scan will not launch a mount.
        p['disc_paused']=True; self.update_controls()
        if self.disc_process.state()!=QProcess.ProcessState.NotRunning:
            self.status.setText(t('Montowanie wstrzymane. Po zakończeniu bieżącej operacji kliknij Wysuń ponownie.')); return
        if QMessageBox.question(self, t('Wymiana płyty'), t('Wysunąć ')+device+t('? Instalator powinien już prosić o następną płytę. Nie wymuszamy odmontowania ani nie zamykamy procesów.')) != QMessageBox.StandardButton.Yes:
            p['disc_paused']=False; self.update_controls(); return
        if self.disc_session() is not session: return
        self.disc_context=(session,device,'eject'); self.update_controls()
        self.status.setText(t('Odmontowywanie i wysuwanie ')+device+'…')
        self.disc_process.setProcessEnvironment(QProcessEnvironment.systemEnvironment())
        self.disc_process.start(sys.executable,[str(ENTRYPOINT),'--eject-optical',device]); self.disc_watchdog.start(75000)

    def resume_disc(self):
        session=self.disc_session()
        if not session or self.disc_process.state()!=QProcess.ProcessState.NotRunning: return
        p=session['payload']
        if not p.get('disc_paused'): return
        p['disc_paused']=False; self.disc_retry=0; self.update_controls()
        if p.get('auto_device'):
            self.status.setText(t('Szukam włożonej płyty — po zamontowaniu potwierdź w instalatorze Windows.'))
            self.poll_disc()
        else:
            self.swap_disc()

    def new_profile(self,f):
        dialog=CompatibilityDialog(self,f['options'],f['env'],f['runner'].currentData())
        if dialog.exec()==QDialog.DialogCode.Accepted:
            f['options']=dialog.result_options; f['env']=dialog.result_env

    def quick_profile(self,f):
        index=f['profile_name'].currentIndex()
        if not index: return
        all_r=runners()
        target=next((r for r in all_r if r['kind']=='proton'),None) if index==1 else next((r for r in all_r if r['kind']=='wine' and '8-26' in r['name']),None)
        if index==3: target=next((r for r in all_r if r['name']=='system'),None)
        if not target:
            QMessageBox.warning(self,t('Profil'),t('Brak wymaganej wersji Wine / Proton. Użyj przycisku Pobierz wersję… lub wybierz ręcznie.')); return
        i=f['runner'].findText(target['name']); f['runner'].setCurrentIndex(i) if i>=0 else None
        prof=PROFILES[list(PROFILES)[1 if index==1 else 4 if index==4 else 2]]
        f['options']={k:v for k,v in prof.items() if k!='env'}; f['env']=dict(prof.get('env',{}))
        if 'setup_runner' in f:
            f['setup_runner'].setCurrentIndex(0)

    def poll_disc(self):
        session=self.disc_session()
        if not session or self.disc_process.state()!=QProcess.ProcessState.NotRunning: return
        p=session['payload']; device=p.get('auto_device')
        if not device or p.get('disc_paused') or self.disc_dialog or time.monotonic()<self.disc_retry: return
        self.disc_context=(session,device,'scan')
        self.disc_process.setProcessEnvironment(QProcessEnvironment.systemEnvironment())
        self.disc_process.start('lsblk',['-J','-p','-o','NAME,TYPE,FSTYPE,LABEL,MOUNTPOINTS',device]); self.disc_watchdog.start(8000)

    def disc_timeout(self):
        self.disc_failed(); self.disc_process.kill()

    def disc_failed(self):
        self.disc_watchdog.stop()
        context=self.disc_context; self.disc_context=None; self.disc_retry=time.monotonic()+10
        if context and context[2]=='eject':
            self.write(t('Wysuwanie: błąd uruchomienia lub przekroczony limit czasu. Sprawdź napęd.'))
            self.status.setText(t('Wysuwanie niepotwierdzone — automatyka wstrzymana. Sprawdź napęd.')); self.update_controls()

    def disc_finished(self,code,status):
        self.disc_watchdog.stop()
        context=self.disc_context; self.disc_context=None
        out=bytes(self.disc_process.readAllStandardOutput()).decode(errors='replace')
        err=bytes(self.disc_process.readAllStandardError()).decode(errors='replace')
        if not context: return
        if context[2]=='eject':
            self.write((out+'\n'+err).strip())
            if self.disc_session() is context[0]:
                if code==0 and status==QProcess.ExitStatus.NormalExit:
                    self.status.setText(t('Płyta wysunięta. Włóż kolejną i kliknij Włożono następną płytę.'))
                else:
                    self.status.setText(t('Nie udało się wysunąć — automatyka wstrzymana. Sprawdź blokujące procesy.'))
                    QMessageBox.warning(self,t('Nie można wysunąć płyty'),(err or out or t('Błąd wysuwania'))+t('\nNie zamykamy instalatora ani nie wymuszamy odmontowania.'))
            self.update_controls(); return
        session=self.disc_session()
        if session is not context[0]: return
        p=session['payload']; device=context[1]
        if p.get('auto_device')!=device or p.get('disc_paused') or self.disc_dialog: return
        if context[2]=='mount':
            if code!=0: self.write(t('Automatyczne montowanie: ')+err.strip()); self.disc_retry=time.monotonic()+15
            else: self.disc_retry=0
            return
        if code!=0: return
        try:
            row=next((r for r in json.loads(out).get('blockdevices',[]) if r['name']==device and r['type']=='rom'),None)
            if not row or (row.get('fstype') or '').lower() not in ('iso9660','udf'): return
            root=next((x for x in row.get('mountpoints') or [] if x),'')
            if not root:
                self.disc_context=(session,device,'mount'); env=QProcessEnvironment.systemEnvironment(); env.insert('LC_ALL','C'); self.disc_process.setProcessEnvironment(env)
                self.disc_process.start('udisksctl',['mount','-b',device,'--options','ro','--no-user-interaction']); self.disc_watchdog.start(35000); return
            label=row.get('label') or ''
            if root!=p['media'] or label!=p.get('disc_label'):
                map_disc(p['prefix'],root); p['media']=root; p['disc_label']=label
                self.write(t('Automatycznie wykryto płytę: ')+label+' → D: '+root); self.status.setText(t('Nowa płyta zamontowana — potwierdź w instalatorze Windows.'))
        except Exception as e:
            self.write(t('Automatyczna obsługa nośnika: ')+str(e)); self.disc_retry=time.monotonic()+10

    def compat_call(self,flag,payload):
        proc=subprocess.run([sys.executable,str(ENTRYPOINT),flag],input=json.dumps(payload),text=True,capture_output=True,timeout=20)
        if proc.returncode: raise RuntimeError(proc.stderr[-3000:] or proc.stdout[-3000:])
        return proc.stdout

    def edit_compat(self,game):
        if not game or self.operation or self.pending or self.selecting_exe: return False
        try:
            if game.get('error'): raise ValueError(game['error'])
            result=self.compat_call('--compat-read',{'id':game['id']}); data=json.loads(next(l[len('GAMEBOX_COMPAT:'):] for l in result.splitlines() if l.startswith('GAMEBOX_COMPAT:')))
            if int(data['id']) != int(game['id']):
                raise ValueError(t('Lutris zwrócił inny identyfikator gry. Odśwież listę gier.'))
            # Nazwa z bazy i nazwa z obiektu Lutris nie muszą być identyczne.
            # Zamiast nazwy porównujemy tożsamość pliku konfiguracji.
            if not game.get('config') or data['config'] != str(Path(game['config']).resolve()):
                raise ValueError(t('Ścieżka konfiguracji gry zmieniła się. Odśwież listę gier.'))
            if data['digest'] != game.get('config_digest'):
                raise ValueError(t('Zawartość konfiguracji gry zmieniła się. Odśwież listę gier.'))
            dialog=CompatibilityDialog(self,data['options'],data['env'])
            dialog.setWindowTitle(t('Profil zgodności — ')+game['name'])
            if dialog.exec()!=QDialog.DialogCode.Accepted: return False
            if lutris_running(): raise ValueError(t('Zamknij Lutris i spróbuj ponownie.'))
            if QMessageBox.question(self,t('Zapisz profil'),t('Zapisz zmiany tylko dla ')+game['name']+t('? Powstanie kopia YAML.'))!=QMessageBox.StandardButton.Yes: return False
            result=self.compat_call('--compat-save',{'id':int(game['id']),'config':data['config'],'digest':data['digest'],'options':dialog.result_options,'env':dialog.result_env}); self.write(result); QMessageBox.information(self,t('Gotowe'),t('Zapisano profil. Uruchom Lutris i przetestuj grę.'))
            return True
        except Exception as e: QMessageBox.warning(self,t('Kompatybilność'),str(e)); return False

    def fill_libraries(self, combo, defaults=False):
        prev=(app_settings()['library'] or None) if defaults else combo.currentData(); blocked=combo.blockSignals(True)
        combo.clear(); combo.addItem(t('Wewnątrz środowiska Wine'),None)
        for r in library_records():
            ok=library_available(r); label=library_display_name(r)+' — '+r['path']
            if ok:
                try: label+=tf(' ({1} GiB wolne)', {1: f"{shutil.disk_usage(r['path']).free / 1024 ** 3:.1f}"})
                except OSError: pass
            else: label+=t(' — niedostępna')
            combo.addItem(label,r['path'])
        index=combo.findData(prev); combo.setCurrentIndex(max(0,index)); combo.blockSignals(blocked)

    def refresh_library_choices(self):
        for f in self.pages:
            if 'disk' in f: self.fill_libraries(f['disk']); self.update_paths(f)

    def pick_dest(self, f):
        before={r['path'] for r in library_records()}
        self.open_storage_manager()
        added=[r['path'] for r in library_records() if r['path'] not in before]
        if len(added)==1: f['disk'].setCurrentIndex(f['disk'].findData(added[0]))

    def update_paths(self, f):
        slug = slugify(f['name'].text())
        if f['auto'].isChecked(): f['prefix'].setText(str(app_state.PREFIXES / slug) if slug else '')
        if 'disk' in f:
            root=f['disk'].currentData()
            if root: f['dest'].setText(str(Path(root)/slug) if slug else '')
            else: f['dest'].setText(str(Path(f['prefix'].text())/'drive_c/Games'/slug) if slug and f['prefix'].text() else '')
            f['dest'].setReadOnly(True); self.update_windows_dest(f)

    def open_storage_manager(self):
        if self.operation or self.pending or self.selecting_exe or (hasattr(self,'games_page') and self.games_page.busy()): return
        StorageDialog(self).exec(); self.refresh_library_choices()

    def update_windows_dest(self, f):
        if 'win_dest' not in f: return
        if f['disk'].currentIndex() == 0:
            slug = slugify(f['name'].text()); pre = f['prefix'].text()
            if slug and pre:
                target = str(Path(pre) / 'drive_c/Games' / slug)
                if f['dest'].text() != target: f['dest'].setText(target)
            f['win_dest'].setText('C:\\Games\\' + slug if slug else '')
        else:
            f['win_dest'].setText('Z:' + f['dest'].text().replace('/', '\\') if f['dest'].text().startswith('/') else '')

    def validate(self, f, mode):
        name = f['name'].text().strip(); slug = slugify(name)
        if not slug: raise ValueError(t('Wpisz nazwę gry.'))
        runner = f['runner'].currentData()
        if not runner or runner not in runners(): raise ValueError(t('Brak Wine / Proton. Odśwież listę lub pobierz wersję.'))
        src = path_from(f['file'].text()); work = path_from(f['work'].text() or str(src.parent)); prefix = new_prefix(path_from(f['prefix'].text()))
        if not src.is_file() or src.suffix.lower() not in (('.exe', '.msi') if mode else ('.exe',)): raise ValueError(t('Wskaż poprawny plik źródłowy.'))
        if not work.is_dir(): raise ValueError(t('Katalog roboczy nie istnieje.'))
        if src.is_relative_to(prefix) or prefix.is_relative_to(src.parent) or work.is_relative_to(prefix): raise ValueError(t('Prefiks musi być oddzielony od plików źródłowych.'))
        if not shutil.which('lutris'): raise ValueError(t('Nie znaleziono natywnego Lutris.'))
        p = {'name': name, 'slug': slug, 'prefix': str(prefix), 'runner': runner['name'], 'runner_info': runner,
             'mango': f['mango'].isChecked(), 'mode': f['mode'].isChecked(), 'work': str(work), 'exe': str(src), 'options':f['options'], 'env':f['env']}
        if mode:
            sr=f['setup_runner'].currentData() or runner
            if sr not in runners(): raise ValueError(t('Runner instalatora nie jest dostępny.'))
            p['setup_info']=sr
            dest = path_from(f['dest'].text());
            if not dest.is_relative_to(prefix):
                row=require_library_destination(dest)
                if row['path']!=f['disk'].currentData(): raise ValueError(t('Wybór biblioteki lub ścieżka zmieniły się. Wybierz ponownie.'))
            if dest == prefix or dest == HOME or dest == Path('/') or dest == src.parent or src.is_relative_to(dest) or (any(dest.is_relative_to(r) for r in known_prefix_roots()) and not dest.is_relative_to(prefix)): raise ValueError(t('Wybierz osobny katalog docelowy gry.'))
            if dest.exists() and (not dest.is_dir() or any(dest.iterdir())): raise ValueError(t('Katalog docelowy nie jest pusty. Wybierz osobny katalog.'))
            p.update(dest=str(dest), win_dest=f['win_dest'].text(), installer=str(src))
            if mode == 2 and f['map_d'].isChecked():
                root = mounted_root(f['media'].text()) if f['media'].text() else infer_media(src)
                if not root or not src.is_relative_to(root): raise ValueError(t('Wybierz nośnik zawierający instalator albo odznacz mapowanie D:.'))
                p['media'] = str(root)
                p['multi'] = f['multi'].isChecked()
                row=next((d for d in media_devices() if d['type']=='rom' and d['mount']==str(root)),None)
                p['auto_disc_enabled']=f['auto_disc'].isChecked()
                if row:
                    p['media_device']=row['device']; p['disc_label']=row['label']
                    if p['auto_disc_enabled']: p['auto_device']=row['device']
        return p

    def start(self, f, mode):
        if self.operation or self.pending:
            QMessageBox.information(self, t('Operacja w toku'), t('Najpierw dokończ bieżące dodawanie lub odrzuć oczekujące dodawanie.')); return
        try:
            p = self.validate(f, mode); prefix = Path(p['prefix']); src = Path(p['exe'])
            if mode:
                info = tf('Instalator: {1}\nPrefiks: {3}\nRunner: {5}\n\nW instalatorze wybierz:\n{7}\n\nPo instalacji wskażesz plik EXE gry.', {1: f'{src}', 3: f'{prefix}', 5: f"{p['runner']}", 7: f"{p['win_dest']}"})
            else:
                info = tf('Gra: {1}\nPrefiks: {3}\nRunner: {5}\n\nNie przenosimy plików gry.', {1: f'{src}', 3: f'{prefix}', 5: f"{p['runner']}"})
            if mode:
                info += t('\nRunner instalatora: ')+p['setup_info']['name']+' ('+p['setup_info']['kind']+')'
                if p['setup_info']['name'] != p['runner']: info += t('\nUWAGA: zmiana runnera może zmigrować prefiks; nie jest gwarantowana kompatybilność.')
            if p.get('media'): info += t('\nNośnik D: ') + p['media'] + (t('\nTryb wielopłytowy: uruchomienie z katalogu prefiksu.') if p.get('multi') else '')
            if QMessageBox.question(self, t('Potwierdź operację'), info) != QMessageBox.StandardButton.Yes: return
            self.remember_runner(f['runner'])
            # Reserve a new directory exclusively; never adopt an existing prefix.
            new_prefix(prefix)
            prefix.mkdir(parents=False, exist_ok=False)
            self.pending = {'payload': p, 'mode': mode, 'ready': False, 'owned_prefix': owned_prefix_identity(prefix)}
            if mode:
                dest = Path(p['dest'])
                # C: zostanie utworzony przez Wine; nie tworzymy drive_c przed inicjalizacją.
                if not dest.is_relative_to(prefix):
                    require_library_destination(dest); dest.mkdir(exist_ok=True)
            self.disc_retry=0
            self.write('\n' + info)
            if mode:
                if p.get('media'):
                    command, env = runner_command(p['setup_info'], prefix, 'wineboot', ['-u'])
                    self.launch('media_init', command, env, str(prefix))
                else: self.launch_setup(p)
            else:
                command, env = runner_command(p['runner_info'], prefix, 'wineboot', ['-u'])
                self.launch('init', command, env, str(prefix))
        except (OSError, ValueError) as e:
            if self.pending: self.begin_cleanup(t('Nie udało się rozpocząć: ') + str(e))
            else: self.status.setText(t('Nie rozpoczęto operacji.')); self.update_controls()
            QMessageBox.warning(self, t('Nie można rozpocząć'), str(e))

    def launch_setup(self, p):
        src = Path(p['installer']); prefix = Path(p['prefix'])
        if src.suffix.lower() == '.msi':
            executable = 'msiexec'
            args = ['/i', ('D:\\' + str(src.relative_to(Path(p['media']))).replace('/', '\\')) if p.get('media') else 'Z:' + str(src).replace('/', '\\')]
        else: executable = str(src); args = []
        command, env = runner_command(p['setup_info'], prefix, executable, args)
        self.launch('setup', command, env, str(prefix) if p.get('multi') else p['work'])

    def launch(self, operation, command, env=None, cwd=None, stdin=None):
        self.operation = operation
        self.wizard_started(operation)
        if operation in ('media_init','media_reg','setup') or (operation=='tool' and getattr(self,'tool_job',{}).get('installer')):
            env=installer_env(env or os.environ)
        self.status.setText({'media_init':t('Przygotowanie prefiksu dla nośnika…'), 'media_reg':t('Konfigurowanie D: jako CD-ROM…'), 'tool':t('Narzędzie Wine / Proton w trakcie pracy…'), 'init':t('Etap 1/2 — tworzenie prefiksu Wine…'), 'setup':t('Etap 1/3 — instalator Windows. Zakończ instalację w jego oknie.'), 'register':(t('Etap 3/3') if self.pending and self.pending['mode'] else t('Etap 2/2')) + t(' — zapis gry w Lutris…')}[operation])
        if operation=='tool' and self.tool_job.get('addon'):
            self.status.setText(t('Przygotowanie napędu D:…') if self.tool_job.get('phase')=='map' else t('Instalator dodatku uruchomiony — zakończ instalację w jego oknie.'))
        self.update_controls()
        self.write(t('Polecenie: ') + repr(command))
        self.process.setWorkingDirectory(cwd or str(HOME))
        qenv = QProcessEnvironment()
        for k,v in (env or os.environ).items(): qenv.insert(k, str(v))
        tracking = operation == 'setup' or (operation == 'tool' and self.tool_job.get('addon') and self.tool_job.get('phase') != 'map')
        self.process.setStandardOutputFile('')
        if tracking:
            token = uuid.uuid4().hex
            env = dict(env or os.environ); env[INSTALL_SESSION_ENV] = token
            qenv.insert(INSTALL_SESSION_ENV, token)
            self.install_monitor = {'operation':operation,'prefix':env['WINEPREFIX'],'token':token,
                                    'known':{},'result':None,'quiet_since':None,
                                    'wait_command':installation_wait_command(command,env),'env':env,
                                    'waiter':None,'last_names':None,'manual':False,'log_path':None,'log_offset':0}
            # Child installers may keep writing after the first EXE exits.
            # A regular file avoids losing the pipe when QProcess closes it.
            try:
                APPDATA.mkdir(parents=True, exist_ok=True)
                fd, log_path = tempfile.mkstemp(prefix='setup-',suffix='.log',dir=APPDATA)
                os.close(fd); self.install_monitor['log_path'] = Path(log_path)
                self.process.setStandardOutputFile(log_path)
            except OSError as e:
                self.write(t('Nie można utworzyć logu sesji; używam standardowego wyjścia: ')+str(e))
            self.install_timer.start()
        self.process.setProcessEnvironment(qenv)
        self.process.start(command[0], command[1:])
        if stdin is not None:
            self.process.write(stdin); self.process.closeWriteChannel()

    def read_log(self):
        data = bytes(self.process.readAllStandardOutput()).decode('utf-8', 'replace')
        if data: self.write(data)

    def read_installation_output(self, state, final=False):
        path = state.get('log_path')
        if not path: return
        try:
            with path.open('rb') as f:
                f.seek(state['log_offset']); data = f.read(512*1024 if final else 64*1024)
                state['log_offset'] = f.tell()
                if data: self.write(data.decode('utf-8','replace'))
                if final and f.read(1): self.write(t('Log był bardzo obszerny; pominięto końcową nadmiarową część.'))
        except OSError as e:
            if not state.get('log_error'):
                state['log_error'] = True; self.write(t('Odczyt logu sesji: ')+str(e))

    def stop_installation_monitor(self):
        self.install_timer.stop()
        state = self.install_monitor; self.install_monitor = None
        if state:
            self.read_installation_output(state, final=True)
            if state.get('log_path'):
                try: state['log_path'].unlink(missing_ok=True)
                except OSError as e: self.write(t('Nie można usunąć tymczasowego logu: ')+str(e))
            waiter = state.get('waiter')
            if waiter and waiter.poll() is None:
                # Only our own `wineserver -w` waiting client. Never kill the
                # server itself or any game/installer process.
                try: waiter.terminate()
                except OSError: pass
                QTimer.singleShot(1000, lambda w=waiter: self.reap_installation_waiter(w))
        return state

    def reap_installation_waiter(self, waiter):
        if waiter.poll() is None:
            try: waiter.kill()  # only the private waiting client
            except OSError: pass
            QTimer.singleShot(1000, lambda: self.reap_installation_waiter(waiter))

    def installation_snapshot(self, state):
        waiter = state.get('waiter')
        excluded = (waiter.pid,) if waiter and waiter.poll() is None else ()
        pid = int(self.process.processId()) if state['result'] is None else 0
        live = installation_processes(state['prefix'], state['token'], state['known'],
                                      pid, excluded)
        state['known'] = {p: info[0] for p, info in live.items()}
        return live

    def poll_installation(self):
        state = self.install_monitor
        if not state: return
        self.read_installation_output(state)
        live = self.installation_snapshot(state)
        if state['result'] is None: return  # initial launcher is still running
        if state.get('manual'): return  # modal confirmation in progress
        waiter = state.get('waiter')
        waiting_server = bool(waiter and waiter.poll() is None)
        if waiter and not waiting_server and waiter.returncode and not state.get('wait_error_logged'):
            state['wait_error_logged'] = True
            self.write(t('wineserver -w: kod ')+str(waiter.returncode)+t('; kontynuuję obserwację procesów prefiksu.'))
        names = ', '.join(sorted({x[1] for x in live.values()}))
        if names != state['last_names']:
            self.write(t('Procesy sesji instalacji: ')+(names or t('brak wykrytych'))+'.')
            state['last_names'] = names
        # Never bring a result dialog over a disc selection or other modal dialog.
        modal = QApplication.activeModalWidget() is not None or self.disc_dialog
        disc_busy = bool(self.disc_context and self.disc_context[2] in ('eject','mount'))
        session = self.disc_session()
        disc_paused = bool(session and session['payload'].get('disc_paused'))
        if not (modal or disc_busy or disc_paused):
            if live or waiting_server:
                self.status.setText(t('Instalacja nadal trwa — czekam na zakończenie wszystkich okien instalatora (także menu płyty).'))
            else:
                self.status.setText(t('Nie wykryto dalszej instalacji — sprawdzam przez kilka sekund, czy nie wystartuje następny etap…'))
        self.finish_wait_button.setVisible(time.monotonic()-state['ended_at'] >= 20)
        self.finish_wait_button.setEnabled(not modal and not disc_busy)
        if installation_quiet(state, time.monotonic(), bool(live or waiting_server or modal or disc_busy)):
            self.complete_installation_tracking()

    def manual_installation_end(self):
        state = self.install_monitor
        if not state or state['result'] is None or self.disc_dialog or self.disc_context and self.disc_context[2] in ('eject','mount'): return
        state['manual'] = True
        try:
            live = self.installation_snapshot(state)
            names = '\n'.join(f'{info[1]} (PID {pid})' for pid,info in sorted(live.items()))
            answer = QMessageBox.question(self, t('Zakończyć oczekiwanie?'),
                t('Użyj tej opcji tylko wtedy, gdy instalacja na pewno została zakończona, a wszystkie okna instalatora i menu płyty są zamknięte.\nWine może nadal pracować w tle. Nie zatrzymamy żadnego procesu.\n\n')+
                (t('Nadal wykryte procesy:\n')+names[:1500]+'\n\n' if names else '')+
                t('Przejść do potwierdzenia wyniku?'), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        finally:
            state['manual'] = False; state['quiet_since'] = None
        if answer == QMessageBox.StandardButton.Yes and self.install_monitor is state:
            self.write(t('Użytkownik świadomie zakończył oczekiwanie; nie zatrzymano Wine ani instalatora.'))
            self.complete_installation_tracking()

    def complete_installation_tracking(self):
        state = self.stop_installation_monitor()
        if not state or state['result'] is None: return
        self.finish_wait_button.hide()
        code, status = state['result']
        self.write(t('Zakończono obserwację sesji instalacji. Kod pierwszego procesu: ')+str(code))
        self.finish_operation(code, status, tracked=True)

    def process_error(self, err):
        self.write(self.process.errorString())
        if err == QProcess.ProcessError.FailedToStart:
            self.stop_installation_monitor(); self.finish_wait_button.hide()
            op = self.operation; self.operation = None
            if op=='tool': self.addon_session=None; self.tool_job={}
            error = self.process.errorString()
            if op not in ('register', 'tool') and self.pending:
                self.begin_cleanup(t('Nie udało się uruchomić procesu: ') + error)
            else:
                if op == 'register' and self.pending:
                    # QProcess confirms the child never started: registration can be retried.
                    self.pending.pop('registration_attempted', None)
                self.status.setText(t('Nie udało się uruchomić procesu.')); self.update_controls()
            QMessageBox.warning(self, t('Błąd'), error)

    def finished(self, code, status):
        self.read_log()
        state = self.install_monitor
        if state and state['operation'] == self.operation:
            if state['result'] is not None: return
            state['result'] = (code, status); state['ended_at'] = time.monotonic()
            self.write(tf('Pierwszy proces instalatora zakończył się: kod {1}. Sprawdzam dalsze procesy.', {1: f'{code}'}))
            if state['wait_command']:
                try:
                    # -w waits, it does not start or kill the existing server.
                    state['waiter'] = subprocess.Popen(state['wait_command'], env=state['env'], cwd=str(HOME),
                                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError as e: self.write(t('Nie można uruchomić obserwatora Wine: ')+str(e))
            self.poll_installation(); return
        self.finish_operation(code, status)

    def finish_operation(self, code, status, tracked=False):
        op = self.operation; self.operation = None
        self.write(tf('Koniec operacji {1}: kod {3}, status {5}.', {1: f'{op}', 3: f'{code}', 5: f'{status}'}))
        if op == 'tool':
            self.finish_tool(code, status, tracked); return
        if not self.pending or op is None:
            self.update_controls(); return
        if op == 'register':
            if code == 0 and status == QProcess.ExitStatus.NormalExit:
                name = self.pending['payload']['name']; self.pending = None
                self.status.setText(t('Gotowe — dodano do Lutris: ') + name)
                self.wizard_done(t('Gra została dodana!'), name + t('\nGotowa do uruchomienia z biblioteki Lutris.'))
                self.update_controls()
                if self.open_after.isChecked():
                    started, _ = QProcess.startDetached('lutris', [])
                    if not started: self.write(t('Nie udało się otworzyć Lutris. Otwórz go ręcznie.'))
                QMessageBox.information(self, t('Gotowe'), t('Dodano grę do biblioteki Lutris: ') + name)
            else:
                self.status.setText(t('Zapis niepotwierdzony. Sprawdź log oraz bibliotekę Lutris.')); self.nav.setCurrentRow(2)
                # Nie ponawiamy zapisu automatycznie: zapis mógł już nastąpić.
                self.pending = None; self.update_controls(); QMessageBox.warning(self, t('Zapis niepotwierdzony'), t('Sprawdź log. Jeśli wpis nie powstał, dodaj grę ręcznie w Lutris, używając utworzonego prefiksu. Dane pozostają na dysku.'))
            return
        if (code != 0 or status != QProcess.ExitStatus.NormalExit) and not (tracked and op == 'setup'):
            self.nav.setCurrentRow(2)
            self.begin_cleanup(t('Proces zakończył się błędem: ') + str(code))
            QMessageBox.warning(self, t('Błąd procesu'), t('Sprawdź log. Program sprząta wyłącznie nowy prefiks tej operacji.')); return
        if op in ('media_init', 'init'):
            # wineboot can return 0 before the registry has been flushed.
            # Keep the UI responsive and prevent starting another operation.
            self.operation = 'prefix_wait'
            self.status.setText(t('Czekam na pełną inicjalizację prefiksu Wine…'))
            self.update_controls()
            self.write(t('wineboot zakończony; oczekiwanie na rejestr i katalogi prefiksu (maks. 60 s).'))
            self.wait_prefix(self.pending, op, time.monotonic() + 60, None)
            return
        if op == 'media_reg':
            try:
                self.launch_setup(self.pending['payload'])
            except Exception as e:
                self.prefix_failure(t('Nie udało się uruchomić instalatora: ') + str(e))
            return
        if op == 'setup':
            # Some Windows installers return zero even after cancellation.
            self.pending['confirm_setup_result'] = True
            if code != 0 or status != QProcess.ExitStatus.NormalExit:
                self.pending['setup_exit_note'] = t('Pierwszy proces zwrócił kod ')+str(code)+t('. Nie przesądza to o wyniku całej instalacji. Sprawdź wynik i log.')
        self.pending['ready'] = True
        self.status.setText(t('Prefiks gotowy — przygotowanie wpisu gry.')); self.update_controls(); self.resume_registration()

    def prefix_failure(self, message):
        self.nav.setCurrentRow(2)
        self.begin_cleanup(message)
        QMessageBox.warning(self, t('Prefiks / nośnik'), message + t('\nProgram sprząta wyłącznie nowy prefiks tej operacji.'))

    def wait_prefix(self, pending, original_op, deadline, ready_since):
        if self.operation != 'prefix_wait' or self.pending is not pending:
            return
        p = pending['payload']; now = time.monotonic()
        if prefix_ready(p['prefix']):
            if ready_since is None:
                ready_since = now
            if now - ready_since >= 1.0:
                self.write(t('Prefiks gotowy: drive_c, dosdevices i trzy pliki rejestru.'))
                self.operation = None
                try:
                    if original_op == 'media_init':
                        map_disc(p['prefix'], p['media'])
                        command, env = runner_command(p['setup_info'], Path(p['prefix']), 'reg', ['add', r'HKLM\Software\Wine\Drives', '/v', 'd:', '/t', 'REG_SZ', '/d', 'cdrom', '/f'])
                        self.launch('media_reg', command, env, p['prefix'])
                    else:
                        pending['ready'] = True
                        self.status.setText(t('Prefiks gotowy — przygotowanie wpisu gry.'))
                        self.update_controls(); self.resume_registration()
                except Exception as e:
                    self.prefix_failure(t('Nie udało się przygotować prefiksu / D:: ') + str(e))
                return
        else:
            ready_since = None
        if now >= deadline:
            self.prefix_failure(t('Wine nie przygotował pełnego prefiksu w ciągu 60 sekund: ') + p['prefix'])
            return
        QTimer.singleShot(250, lambda: self.wait_prefix(pending, original_op, deadline, ready_since))

    def confirm_setup_result(self):
        """Return success only after explicit confirmation; closing preserves data."""
        self.selecting_exe = True; self.update_controls()
        try:
            dialog = QMessageBox(self)
            dialog.setWindowTitle(t('Wynik instalacji'))
            dialog.setIcon(QMessageBox.Icon.Question)
            dialog.setText(t('Czy gra została poprawnie zainstalowana?'))
            dialog.setInformativeText(t('Jeżeli tak, przejdziesz do wyboru pliku EXE gry.\nJeżeli instalacja nie powiodła się lub została anulowana, możesz usunąć nowy prefiks i jego zawartość. Pliki poza prefiksem pozostaną na dysku.') + ('\n\n'+self.pending['setup_exit_note'] if self.pending.get('setup_exit_note') else ''))
            yes = dialog.addButton(t('Tak — kontynuuj'), QMessageBox.ButtonRole.YesRole)
            no = dialog.addButton(t('Nie — usuń prefiks'), QMessageBox.ButtonRole.DestructiveRole)
            later = dialog.addButton(t('Zdecyduj później'), QMessageBox.ButtonRole.RejectRole)
            dialog.setDefaultButton(later if self.pending.get('setup_exit_note') else yes)
            dialog.setEscapeButton(later)
            dialog.exec()
            clicked = dialog.clickedButton()
        finally:
            self.selecting_exe = False
        if clicked == yes:
            self.pending.pop('confirm_setup_result', None)
            return True
        if clicked == no:
            self.begin_cleanup(t('Użytkownik potwierdził anulowanie lub nieudaną instalację.'))
        else:
            self.status.setText(t('Wynik instalacji niepotwierdzony — pliki zachowano. Wybierz Dokończ dodawanie do Lutris.'))
            self.update_controls()
        return False

    def resume_registration(self):
        if self.operation or self.selecting_exe: QMessageBox.information(self, t('Trwa operacja'), t('Zakończ instalator Windows.')); return
        if not self.pending or not self.pending['ready']: QMessageBox.information(self, t('Brak operacji'), t('Nie ma zakończonej instalacji do dodania.')); return
        if self.pending.get('cleanup_only'):
            self.begin_cleanup(t('Ponowiono sprzątanie prefiksu.')); return
        if self.pending.get('confirm_setup_result') and not self.confirm_setup_result(): return
        p = self.pending['payload']; prefix = Path(p['prefix'])
        if self.pending['mode'] and not self.pending.get('chosen'):
            start = p['dest'] if Path(p['dest']).is_dir() else str(prefix / 'drive_c')
            self.status.setText(t('Etap 2/3 — wybierz główny plik EXE zainstalowanej gry.'))
            self.selecting_exe = True; self.update_controls()
            try:
                roots = [Path(p['dest'])]
                for folder in ('Games', 'Program Files', 'Program Files (x86)'):
                    root = prefix / 'drive_c' / folder
                    if not Path(p['dest']).is_relative_to(root): roots.append(root)
                    elif root != Path(p['dest']): roots.append(root)
                paths = scan_candidates(roots, False, p['name'])
                path = self.candidate_dialog(paths, t('Wskaż główny EXE gry'), start)
            finally:
                self.selecting_exe = False; self.update_controls()
            if not path:
                if QMessageBox.question(self, t('Nie wybrano EXE'), self.cleanup_question(t('Porzucić instalację i dodawanie gry?')), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                    self.begin_cleanup(t('Anulowano wybór EXE i porzucono dodawanie.'))
                else: self.status.setText(t('Wybór EXE wstrzymany. Kliknij Dokończ dodawanie do Lutris.'))
                self.update_controls()
                return
            try:
                exe = exe_path(path)
                if exe == Path(p['installer']) or exe.name.lower() in ('setup.exe','install.exe','uninstall.exe','cleanup.exe','autorun.exe'): raise ValueError(t('Wybierz właściwy plik gry, nie instalator.'))
                p['exe'] = str(exe); p['work'] = str(exe.parent); self.pending['chosen'] = True
            except ValueError as e: QMessageBox.warning(self, t('Plik gry'), str(e)); return
        if not (prefix / 'drive_c').is_dir() or not (prefix / 'system.reg').is_file():
            self.prefix_failure(t('Brak pełnego prefiksu Wine. Sprawdź log.')); return
        if lutris_running():
            self.status.setText(t('Wstrzymano zapis — zamknij Lutris i kliknij Dokończ dodawanie.'))
            self.update_controls()
            QMessageBox.information(self, t('Zamknij Lutris'), t('Zamknij Lutris całkowicie (także zasobnik) i zakończ uruchomione gry. Następnie kliknij Dokończ dodawanie do Lutris. Nie zamykamy go automatycznie.')); return
        self.pending['registration_attempted'] = True
        self.launch('register', [sys.executable, str(ENTRYPOINT), '--register'], stdin=json.dumps(p).encode('utf-8'))

    def build_tools_page(self):
        self.tools_page = QWidget(); lay = QVBoxLayout(self.tools_page)
        title = QLabel(t('Biblioteki potrzebne do działania gry')); title.setStyleSheet('font-size: 21px; font-weight: bold;'); lay.addWidget(title)
        hint = QLabel(t('Tu instalujesz brakujące biblioteki, np. DirectX lub Visual C++. Mody i dodatki instaluj w osobnym menu. Współdzielone środowisko oznacza, że zmiana obejmie również inne gry.')); hint.setWordWrap(True); lay.addWidget(hint)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        lay.addLayout(form)
        self.tool_games = QComboBox(); self.tool_games.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.tool_games.setMinimumContentsLength(20)
        self.tool_games.currentIndexChanged.connect(self.tool_game_changed)
        row = QHBoxLayout(); row.addWidget(self.tool_games, 1); refresh = QPushButton(t('Odśwież gry')); refresh.clicked.connect(self.refresh_library); row.addWidget(refresh); form.addRow(t('Gra / launcher:'), row)
        # Single-line, expandable fields avoid wrapped/clipped paths in Qt forms.
        self.tool_info = QLineEdit(); self.tool_info.setReadOnly(True); form.addRow(t('Prefiks:'), self.tool_info)
        self.tool_runner_info = QLineEdit(); self.tool_runner_info.setReadOnly(True); form.addRow('Runner:', self.tool_runner_info)
        self.tool_details = QLabel(); self.tool_details.setTextFormat(Qt.TextFormat.PlainText)
        self.tool_details.setWordWrap(True); self.tool_details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.tool_details.hide(); lay.addWidget(self.tool_details)
        row = QHBoxLayout(); self.tool_search = QLineEdit(); self.tool_search.setPlaceholderText(t('Szukaj: vcrun, DirectX, czcionki…')); row.addWidget(self.tool_search, 1)
        self.tool_category = QComboBox()
        for category in ['Wszystkie', 'Visual C++', 'DirectX', 'Multimedia', '.NET', 'Czcionki']: self.tool_category.addItem(t(category),category)
        row.addWidget(self.tool_category); lay.addLayout(row)
        self.tool_table = QTreeWidget(); self.tool_table.setRootIsDecorated(False); self.tool_table.setHeaderLabels([t('Komponent'), t('Opis'), t('Stan wg Winetricks')]); self.tool_table.setColumnWidth(0, 140); self.tool_table.setColumnWidth(1, 300); self.tool_table.setColumnWidth(2, 190); self.tool_table.setAlternatingRowColors(True); lay.addWidget(self.tool_table, 1)
        self.tool_search.textChanged.connect(self.filter_tools); self.tool_category.currentTextChanged.connect(self.filter_tools)
        self.tool_table.itemChanged.connect(self.tool_selection_changed)
        self.tool_notes = QLabel(t('„Brak wpisu” nie oznacza, że biblioteki brakuje. Wine i Proton mają własne komponenty. Instaluj tylko to, czego wymaga gra.')); self.tool_notes.setWordWrap(True); lay.addWidget(self.tool_notes)
        self.tool_install = QPushButton(t('Zainstaluj zaznaczone')); self.tool_install.setMinimumHeight(40); self.tool_install.clicked.connect(self.install_tools); lay.addWidget(self.tool_install)
        technical=QGroupBox(t('Narzędzia zaawansowane')); technical.hide(); row = QHBoxLayout(technical); self.tool_buttons = []
        for label, action in [(t('Ustawienia Wine'), lambda: self.run_tool('winecfg')), (t('Rejestr Windows'), lambda: self.run_tool('regedit')), (t('Folder środowiska'), self.open_tool_prefix), (t('Podłącz płytę D:…'), self.tool_map_disc)]:
            b = QPushButton(label); b.clicked.connect(action); row.addWidget(b); self.tool_buttons.append(b)
        toggle=QPushButton(t('Pokaż narzędzia zaawansowane')); toggle.setCheckable(True); toggle.toggled.connect(technical.setVisible); toggle.toggled.connect(lambda v: toggle.setText(t('Ukryj narzędzia zaawansowane') if v else t('Pokaż narzędzia zaawansowane'))); lay.addWidget(toggle); lay.addWidget(technical)
        self.tool_rows = []
        self.tool_catalog = {}
        for category, verb, desc in COMPONENTS:
            item = QTreeWidgetItem([verb, desc, '—']); item.setToolTip(1, desc); item.setData(0, Qt.ItemDataRole.UserRole, verb); item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable); item.setCheckState(0, Qt.CheckState.Unchecked); self.tool_table.addTopLevelItem(item); self.tool_rows.append((category, verb, desc, item)); self.tool_catalog[verb] = category
        self.stack.addWidget(self.tools_page)
        self.tool_game_changed()

    def read_library(self):
        result = subprocess.run([sys.executable, str(ENTRYPOINT), '--list-games'], capture_output=True, text=True, timeout=12)
        if result.returncode: raise RuntimeError(result.stderr[-3000:] or result.stdout[-3000:])
        data = next((line[len('GAMEBOX_GAMES:'):] for line in reversed(result.stdout.splitlines()) if line.startswith('GAMEBOX_GAMES:')), None)
        if data is None: raise RuntimeError(t('Nie udało się odczytać odpowiedzi Lutris.'))
        return json.loads(data)

    def refresh_library(self):
        if self.operation or self.pending: return
        old = self.tool_games.currentData() or {}; self.tool_games.blockSignals(True)
        try:
            games = self.read_library(); self.tool_games.clear(); self.tool_library = games
            for game in games:
                self.tool_games.addItem(game['name'] + (t(' [niedostępna]') if game['error'] else ''), game)
                if game['id'] == old.get('id'): self.tool_games.setCurrentIndex(self.tool_games.count()-1)
            self.write(tf('Odczytano {1} zainstalowanych gier Wine z Lutris.', {1: f'{len(games)}'}))
        except Exception as e:
            self.tool_games.clear(); self.tool_library = []; self.write(str(e)); QMessageBox.warning(self, t('Odczyt Lutris'), str(e))
        finally:
            self.tool_games.blockSignals(False); self.tool_game_changed()

    def tool_game_changed(self, *_):
        if not hasattr(self, 'tool_rows'): return
        game = self.tool_games.currentData() or {}; error = game.get('error', ''); prefix = game.get('prefix', '')
        details = []
        if game:
            text = prefix or t('Brak prefiksu')
            if error: details.append(error)
            shared = [g['name'] for g in getattr(self, 'tool_library', []) if prefix and g['prefix'] == prefix and g['id'] != game['id']]
            if shared: details.append(t('\nWspółdzielony również przez: ').lstrip('\n') + ', '.join(shared))
        else:
            text = '—'
            details.append(t('Brak wybranej gry. Kliknij Odśwież gry.'))
        runner_text = (game.get('version') or t('nieustalony')) + ' · ' + game.get('arch', '') if game else '—'
        from html import escape
        for field, value in ((self.tool_info, text), (self.tool_runner_info, runner_text)):
            field.setText(value)
            field.setCursorPosition(0)
            field.setToolTip('<qt>' + escape(value) + '</qt>')
        self.tool_details.setText('\n'.join(details)); self.tool_details.setVisible(bool(details))
        self.refresh_tool_status(clear=True)
        self.tool_selection_changed()

    def refresh_tool_status(self, clear=False):
        game = self.tool_games.currentData() or {}; valid = bool(game and not game.get('error'))
        try: installed = installed_verbs(game['prefix']) if valid else set()
        except OSError as e: installed = set(); self.write(str(e))
        self.tool_table.blockSignals(True)
        for _, verb, _, item in self.tool_rows:
            item.setText(2, (t('Zainstalowany przez Winetricks') if verb in installed else t('Brak wpisu')) if valid else '—')
            if clear or verb in installed: item.setCheckState(0, Qt.CheckState.Unchecked)
        self.tool_table.blockSignals(False)
        self.tool_selection_changed()

    def filter_tools(self, *_):
        query = self.tool_search.text().casefold(); category = self.tool_category.currentData()
        for group, verb, desc, item in self.tool_rows:
            item.setHidden((category != 'Wszystkie' and group != category) or query not in (verb + ' ' + desc + ' ' + group).casefold())

    def tool_selection_changed(self, *_):
        if not hasattr(self, 'tool_rows'): return
        valid = bool(self.tool_games.currentData() and not self.tool_games.currentData().get('error'))
        count = sum(item.checkState(0) == Qt.CheckState.Checked for _, _, _, item in self.tool_rows)
        self.tool_install.setText(tf('Zainstaluj zaznaczone ({1})', {1: f'{count}'})); self.tool_install.setEnabled(valid and count > 0)
        for button in self.tool_buttons: button.setEnabled(valid)

    def install_tools(self):
        verbs = [verb for _, verb, _, item in self.tool_rows if item.checkState(0) == Qt.CheckState.Checked]
        if not verbs: return
        if len([v for v in verbs if v.startswith('dotnet')]) > 1:
            QMessageBox.warning(self, t('Wersje .NET'), t('Instaluj jedną wersję .NET naraz, tylko jeśli wymaga jej gra.')); return
        self.run_tool('winetricks', verbs)

    def open_tool_prefix(self):
        game = self.tool_games.currentData() or {}
        if game and not game.get('error'):
            QProcess.startDetached('xdg-open', [game['prefix']])

    def tool_map_disc(self):
        if self.operation or self.pending: return
        game = self.tool_games.currentData() or {}
        if not game or game.get('error'): return
        try:
            if lutris_running() or active_prefix(game['prefix']): raise ValueError(t('Zamknij Lutris i gry korzystające z tego prefiksu.'))
            root = self.media_dialog()
            if not root: return
            if QMessageBox.question(self, t('Przypisz D:'), tf('Gra: {1}\nPrefiks: {3}\nNośnik: {5}\n\nZmieniamy mapowanie D: i typ napędu w rejestrze. Inne gry współdzielące prefiks także zobaczą ten napęd. Kontynuować?', {1: f"{game['name']}", 3: f"{game['prefix']}", 5: f'{root}'})) != QMessageBox.StandardButton.Yes: return
            latest = next((g for g in self.read_library() if g['id'] == game['id']), None)
            if latest != game or lutris_running() or active_prefix(game['prefix']): raise ValueError(t('Konfiguracja się zmieniła lub prefiks jest używany. Odśwież gry.'))
            command, env = tool_command(game, 'reg', ['add', r'HKLM\Software\Wine\Drives', '/v','d:', '/t','REG_SZ','/d','cdrom','/f'])
            map_disc(game['prefix'], root)
            self.tool_job = {'tool':'map_disc', 'verbs':[], 'prefix':game['prefix']}
            self.write(t('Przypisano D: ') + str(root)); self.launch('tool', command, env, game['prefix'])
        except Exception as e: QMessageBox.warning(self, t('Przypisanie D:'), str(e))

    def run_tool(self, tool, args=None, cwd=None):
        if self.operation or self.pending: return
        game = self.tool_games.currentData() or {}; args = args or []
        if not game or game.get('error'): return
        try:
            if lutris_running(): raise ValueError(t('Zamknij Lutris całkowicie i zakończ wszystkie gry przed zmianą prefiksu.'))
            if active_prefix(game['prefix']): raise ValueError(t('Prefiks jest używany przez inny proces. Zakończ grę / launcher i spróbuj ponownie.'))
            current = self.read_library()
            latest = next((g for g in current if g['id'] == game['id']), None)
            if not latest or latest.get('error') or any(latest.get(k) != game.get(k) for k in ('prefix', 'version', 'arch', 'runner')):
                raise ValueError(t('Konfiguracja gry zmieniła się. Kliknij Odśwież gry i sprawdź prefiks oraz runner.'))
            command, env = tool_command(game, tool, args)
            detail = tf('Gra: {1}\nPrefiks: {3}\nRunner: {5}\nNarzędzie: {7}\nArgumenty: {9}\n\nOperacja może zmienić biblioteki i rejestr prefiksu. Zamknij gry korzystające z niego. Nie wykonujemy automatycznej kopii prefiksu. Kontynuować?', {1: f"{game['name']}", 3: f"{game['prefix']}", 5: f"{game['version']}", 7: f'{tool}', 9: f"{' '.join(args)}"})
            if QMessageBox.question(self, t('Potwierdź operację'), detail) != QMessageBox.StandardButton.Yes: return
            if lutris_running() or active_prefix(game['prefix']): raise ValueError(t('Lutris lub prefiks został ponownie uruchomiony. Zamknij go i spróbuj ponownie.'))
            self.tool_job = {'tool': tool, 'verbs': args if tool == 'winetricks' else [], 'prefix': game['prefix'], 'installer':tool=='msiexec' or Path(tool).suffix.lower()=='.exe'}
            self.write('\n' + detail); self.launch('tool', command, env, cwd or game['prefix'])
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e: QMessageBox.warning(self, t('Nie można uruchomić'), str(e))

    def finish_tool(self, code, status, tracked=False):
        job = getattr(self, 'tool_job', {})
        ok = code == 0 and status == QProcess.ExitStatus.NormalExit
        if job.get('addon'):
            if ok and job.get('phase')=='map':
                job['phase']='install'
                self.launch('tool',job.pop('next_command'),job.pop('next_env'),job.pop('next_cwd')); return
            self.tool_job={}; self.addon_session=None
            self.selecting_exe=True; self.update_controls()
            try:
                confirmed=False
                if ok or tracked:
                    dialog=QMessageBox(self); dialog.setWindowTitle(t('Wynik instalacji dodatku')); dialog.setText(t('Czy mod, dodatek lub patch został poprawnie zainstalowany?'))
                    dialog.setInformativeText(t('Niezależnie od odpowiedzi zachowamy istniejącą grę i jej pliki.')+(t('\nPierwszy proces zwrócił kod ')+str(code)+t('. Sprawdź wynik instalacji i log.') if not ok else ''))
                    yes=dialog.addButton(t('Tak — zakończ'),QMessageBox.ButtonRole.YesRole); no=dialog.addButton(t('Nie — wróć do ustawień'),QMessageBox.ButtonRole.NoRole)
                    dialog.setDefaultButton(yes if ok else no); dialog.setEscapeButton(no); dialog.exec(); confirmed=dialog.clickedButton()==yes
                if confirmed:
                    self.status.setText(t('Dodatek zainstalowany — przetestuj grę.'))
                    self.wizard_done(t('Dodatek zainstalowany!'),job['name']+t('\nUruchom grę w Lutris. Jeżeli dodatek ma osobny EXE, przejdź do Moje gry, wybierz grę podstawową i kliknij Dodaj kafelek z istniejącego środowiska.'))
                else:
                    self.status.setText(t('Instalacja dodatku niepotwierdzona. Pliki istniejącej gry zachowano.'))
                    if not ok and not tracked: QMessageBox.warning(self,t('Instalacja dodatku nieudana'),t('Kod zakończenia: ')+str(code)+t('\nSprawdź log. Nie usuwamy ani nie cofamy zmian istniejącej gry.'))
            finally:
                self.selecting_exe=False; self.update_controls()
            return
        self.tool_job = {}; self.refresh_tool_status()
        try: missing = set(job.get('verbs', [])) - installed_verbs(job['prefix']) if job.get('verbs') else set()
        except (OSError, KeyError): missing = set(job.get('verbs', []))
        if ok and not missing:
            self.status.setText(t('Narzędzie zakończyło pracę; odświeżono status komponentów.'))
            QMessageBox.information(self, t('Zakończono'), t('Proces zakończony. Sprawdź status komponentów i przetestuj grę.'))
        else:
            self.status.setText(t('Operacja niepotwierdzona — sprawdź log.')); self.nav.setCurrentRow(2)
            QMessageBox.warning(self, t('Sprawdź log'), t('Kod zakończenia: ') + str(code) + (t('\nBrak wpisu: ') + ', '.join(sorted(missing)) if missing else '') + t('\nNie cofamy zmian w prefiksie automatycznie.'))
        self.update_controls()

    def closeEvent(self, event):
        if self.games_page.busy():
            QMessageBox.information(self, t('Operacja w toku'), t('Najpierw zakończ operację w Moje gry.')); event.ignore(); return
        if self.operation or self.selecting_exe or (self.disc_context and self.disc_context[2]=='eject'):
            QMessageBox.information(self, t('Operacja w toku'), t('Najpierw zakończ bieżący proces.')); event.ignore(); return
        if self.pending:
            if self.pending.get('cleanup_only'):
                if QMessageBox.question(self, t('Zamknąć?'), t('Sprzątanie jest wstrzymane. Zamknąć program i zachować pozostałe pliki?'), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    event.ignore(); return
            else:
                if QMessageBox.question(self, t('Zamknąć?'), self.cleanup_question(t('Porzucić oczekujące dodawanie i zamknąć program?')), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    event.ignore(); return
                self.begin_cleanup(t('Zamknięto program z niedokończonym dodawaniem.'))
                if self.pending:
                    event.ignore(); return
        event.accept()
