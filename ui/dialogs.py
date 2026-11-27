"""ui.dialogs — GameBox Installer."""
from core.i18n import t, tf, library_display_name
import json
import os
import shutil
import sys
from pathlib import Path
from core.games import manager_check_linux_dir
from core.libraries import library_add, library_available, library_records, save_library_records, settings_prefix_record
from core.lutris import PROFILES, PROTECTED_ENV, parse_env
from core.paths import path_from
from core.runner_discovery import runners
from core.settings import DEFAULT_PREFIXES, HOME, app_settings, save_app_settings, ENTRYPOINT
from ui.qt import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProcess, QProgressBar, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, Qt, QTimer

class AppSettingsDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.setWindowTitle(t('Ustawienia aplikacji')); self.resize(660,510)
        self.uninstall_requested=False; self.update_requested=None
        self.data=app_settings(); layout=QVBoxLayout(self); form=QFormLayout(); layout.addLayout(form)
        self.language=QComboBox()
        for label,code in [(t('Automatycznie (język systemu)'),'auto'),('Polski','pl'),('English','en')]: self.language.addItem(label,code)
        self.language.setCurrentIndex(max(0,self.language.findData(self.data.get('language','auto'))))
        form.addRow(t('Język aplikacji:'),self.language)
        self.language.setToolTip(t('Zmiana języka będzie widoczna po ponownym uruchomieniu aplikacji.'))
        self.prefix=QLineEdit(self.data['prefix_root']); self.backup=QLineEdit(self.data['backup_folder'])
        parent.path_row(form,t('Katalog nowych prefiksów:'),self.prefix,lambda:parent.choose_dir(self.prefix))
        parent.path_row(form,t('Folder kopii środowisk:'),self.backup,lambda:parent.choose_dir(self.backup))
        self.library=QComboBox(); self.library.addItem(t('Wewnątrz prefiksu'),'')
        for r in library_records(): self.library.addItem(library_display_name(r)+' — '+r['path'],r['path'])
        self.library.setCurrentIndex(max(0,self.library.findData(self.data['library']))); form.addRow(t('Domyślna biblioteka:'),self.library)
        self.game=QComboBox(); self.setup=QComboBox()
        self.game.addItem(t('Automatycznie / ostatnio używany'),''); self.setup.addItem(t('Taki sam jak gra'),'')
        for r in runners(): self.game.addItem(r['name'],r['name']); self.setup.addItem(r['name'],r['name'])
        self.game.setCurrentIndex(max(0,self.game.findData(self.data['game_runner']))); self.setup.setCurrentIndex(max(0,self.setup.findData(self.data['setup_runner'])))
        form.addRow(t('Runner gry:'),self.game); form.addRow(t('Runner instalatora:'),self.setup)
        self.options={}
        for k in ('dxvk','vkd3d','esync','fsync'):
            c=QComboBox(); c.addItem(t('Dziedzicz Lutris'),None); c.addItem(t('Włącz'),True); c.addItem(t('Wyłącz'),False); c.setCurrentIndex(max(0,c.findData(self.data['options'].get(k)))); form.addRow(k.upper()+':',c); self.options[k]=c
        self.auto=QCheckBox(t('Automatycznie wykrywaj kolejne płyty')); self.auto.setChecked(self.data['auto_disc']); layout.addWidget(self.auto)
        self.remember=QCheckBox(t('Zapamiętuj ostatnie katalogi')); self.remember.setChecked(self.data['remember_dirs']); layout.addWidget(self.remember)
        hint=QLabel(t('Zmiany dotyczą nowych instalacji. Stare prefiksy zostają w dotychczasowych katalogach. Kopie bezpieczeństwa konfiguracji i historia przenoszenia pozostają w katalogu aplikacji.')); hint.setWordWrap(True); layout.addWidget(hint)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel|QDialogButtonBox.StandardButton.RestoreDefaults); buttons.accepted.connect(self.save); buttons.rejected.connect(self.reject); buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self.reset); layout.addWidget(buttons)
        updates=QPushButton(t('Sprawdź aktualizacje…')); layout.addWidget(updates)
        updates.clicked.connect(self.open_updates)
        from deployment import installed_here
        remove=QPushButton(t('Odinstaluj GameBox Installer…'))
        remove.setEnabled(installed_here())
        remove.setToolTip(t('Wybierz, czy usunąć także skrót i ustawienia.'))
        layout.addWidget(remove); remove.clicked.connect(self.request_uninstall)
        if not remove.isEnabled():
            note=QLabel(t('Odinstalowanie jest dostępne w wersji zainstalowanej przez install.sh.'))
            note.setWordWrap(True); layout.addWidget(note)
    def open_updates(self):
        from ui.updates import UpdatesDialog
        dialog = UpdatesDialog(self)
        dialog.exec()
        if dialog.update_requested:
            self.update_requested = dialog.update_requested
            self.reject()
    def request_uninstall(self):
        from deployment import installed_here
        if not installed_here(): return
        dialog=QDialog(self); dialog.setWindowTitle(t('Odinstaluj GameBox Installer…')); dialog.resize(490,230)
        layout=QVBoxLayout(dialog)
        hint=QLabel(t('Program zostanie usunięty. Gry, prefiksy, runnery i kopie zapasowe pozostaną na dysku.')); hint.setWordWrap(True); layout.addWidget(hint)
        shortcut=QCheckBox(t('Usuń skrót z menu aplikacji i ikonę')); shortcut.setChecked(True); layout.addWidget(shortcut)
        settings=QCheckBox(t('Usuń ustawienia aplikacji i listę bibliotek')); settings.setChecked(False); layout.addWidget(settings)
        note=QLabel(t('Usunięcie listy bibliotek nie usuwa plików gier. Zachowany skrót zadziała po ponownej instalacji.')); note.setWordWrap(True); layout.addWidget(note)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        confirm=buttons.addButton(t('Odinstaluj'),QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True); confirm.setAutoDefault(False)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted: return
        self.uninstall_requested={'remove_shortcut':shortcut.isChecked(),'remove_settings':settings.isChecked()}
        self.reject()
    def reset(self):
        self.prefix.setText(str(DEFAULT_PREFIXES)); self.backup.setText(str(HOME)); self.library.setCurrentIndex(0); self.game.setCurrentIndex(0); self.setup.setCurrentIndex(0)
        for c in self.options.values(): c.setCurrentIndex(0)
        self.auto.setChecked(True); self.remember.setChecked(True); self.language.setCurrentIndex(0)
    def save(self):
        try:
            root=path_from(self.prefix.text()); records=settings_prefix_record(root,self.data['prefix_roots']) if root!=DEFAULT_PREFIXES else self.data['prefix_roots']
            backup=path_from(self.backup.text()); manager_check_linux_dir(backup)
            if not os.access(backup,os.W_OK|os.X_OK): raise ValueError(t('Folder kopii nie jest zapisywalny.'))
            self.data.update(prefix_root=str(root),prefix_roots=records,backup_folder=str(backup),library=self.library.currentData(),game_runner=self.game.currentData(),setup_runner=self.setup.currentData(),options={k:c.currentData() for k,c in self.options.items() if c.currentData() is not None},auto_disc=self.auto.isChecked(),remember_dirs=self.remember.isChecked(),language=self.language.currentData())
            save_app_settings(self.data); self.accept()
        except Exception as e: QMessageBox.warning(self,t('Ustawienia'),str(e))


class StorageDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.setWindowTitle(t('Biblioteki gier')); self.resize(850,420)
        lay=QVBoxLayout(self); hint=QLabel(t('Dodaj folder na dowolnym dysku. Biblioteka służy do przechowywania plików gier, nie prefiksów Wine. Usunięcie biblioteki z listy nie usuwa żadnych plików.')); hint.setWordWrap(True); lay.addWidget(hint)
        self.tree=QTreeWidget(); self.tree.setRootIsDecorated(False); self.tree.setHeaderLabels([t('Nazwa'),t('Folder'),t('System plików'),t('Wolne miejsce / stan')]); self.tree.setColumnWidth(0,150); self.tree.setColumnWidth(1,340); lay.addWidget(self.tree)
        row=QHBoxLayout()
        for text,fn in [(t('Dodaj folder…'),self.add),(t('Zmień nazwę…'),self.rename),(t('Usuń z listy'),self.remove),(t('Odśwież'),self.load),(t('Zamknij'),self.accept)]:
            b=QPushButton(text); b.clicked.connect(fn); row.addWidget(b)
        lay.addLayout(row); self.load()
    def load(self):
        self.tree.clear()
        try:
            for r in library_records():
                state=t('Niedostępna / inny dysk')
                if library_available(r):
                    try:
                        d=shutil.disk_usage(r['path']); state=f'{d.free/1024**3:.1f} GiB / {d.total/1024**3:.1f} GiB'
                    except OSError: pass
                it=QTreeWidgetItem([library_display_name(r),r['path'],r['mount']['fs'],state]); it.setData(0,Qt.ItemDataRole.UserRole,r['path']); self.tree.addTopLevelItem(it)
        except Exception as e: QMessageBox.warning(self,t('Biblioteki'),str(e))
    def selected(self):
        it=self.tree.currentItem(); return it.data(0,Qt.ItemDataRole.UserRole) if it else None
    def add(self):
        path=QFileDialog.getExistingDirectory(self,t('Wybierz folder biblioteki gier'),str(HOME))
        if not path:return
        name,ok=QInputDialog.getText(self,t('Nazwa biblioteki'),t('Nazwa wyświetlana:'),text=Path(path).name)
        if not ok:return
        try: library_add(path,name); self.load()
        except Exception as e: QMessageBox.warning(self,t('Nie dodano biblioteki'),str(e))
    def rename(self):
        path=self.selected()
        if not path:return
        try:
            rows=library_records(); r=next(x for x in rows if x['path']==path)
            name,ok=QInputDialog.getText(self,t('Zmień nazwę'),t('Nazwa wyświetlana:'),text=r['name'])
            if ok and name.strip(): r['name']=name.strip(); save_library_records(rows); self.load()
        except Exception as e: QMessageBox.warning(self,t('Biblioteki'),str(e))
    def remove(self):
        path=self.selected()
        if not path:return
        if QMessageBox.question(self,t('Usuń z listy'),t('Usunąć bibliotekę z listy? Pliki pozostaną. Przenoszenie i usuwanie jej gier z poziomu menedżera może być niedostępne do ponownego dodania folderu.'))!=QMessageBox.StandardButton.Yes:return
        try: save_library_records([r for r in library_records() if r['path']!=path]); self.load()
        except Exception as e: QMessageBox.warning(self,t('Biblioteki'),str(e))


class CompatibilityDialog(QDialog):
    def __init__(self,parent,options=None,env=None,runner=None):
        super().__init__(parent); self.setWindowTitle(t('Profil kompatybilności gry')); self.resize(650,520)
        self.runner=runner or {}; self.original_env=dict(env or {}); options=options or {}; self.original_options=dict(options)
        lay=QVBoxLayout(self); form=QFormLayout(); lay.addLayout(form)
        self.profile=QComboBox()
        for key in PROFILES: self.profile.addItem(t(key),key)
        form.addRow(t('Profil:'),self.profile)
        self.fields={}
        for key,label in [('dxvk','DXVK / WineD3D'),('vkd3d','VKD3D'),('esync','ESYNC'),('fsync','FSYNC')]:
            box=QComboBox(); box.addItem(t('Dziedzicz ustawienia Lutris'),None); box.addItem('DXVK' if key=='dxvk' else t('Włącz'),True); box.addItem('WineD3D' if key=='dxvk' else t('Wyłącz'),False)
            box.setCurrentIndex(max(0,box.findData(options.get(key)))); form.addRow(label,box); self.fields[key]=box
        box=QComboBox(); box.addItem(t('Dziedzicz'),None); box.addItem('Auto','auto'); box.addItem('X11 / XWayland','x11'); box.addItem('Wayland','wayland'); box.setCurrentIndex(max(0,box.findData(options.get('Graphics')))); form.addRow(t('Grafika:'),box); self.fields['Graphics']=box
        note=QLabel(t('WineD3D dotyczy Direct3D, nie OpenGL. Ustawienia zmieniają tylko tę grę. Rozdzielczość pozostaje pod kontrolą gry i Wine.')); note.setWordWrap(True); lay.addWidget(note)
        lay.addWidget(QLabel(t('Zmienne środowiskowe gry (KLUCZ=wartość, jedna na linię; zmienne infrastruktury są chronione):')))
        self.env=QPlainTextEdit(); self.env.setPlainText('\n'.join(f'{k}={v}' for k,v in self.original_env.items() if k not in PROTECTED_ENV)); lay.addWidget(self.env,1)
        self.profile.currentIndexChanged.connect(self.select_profile)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.validate_accept); buttons.rejected.connect(self.reject); lay.addWidget(buttons)
    def select_profile(self):
        profile=PROFILES[self.profile.currentData()]
        for key,value in profile.items():
            if key in self.fields: self.fields[key].setCurrentIndex(self.fields[key].findData(value))
        if profile.get('env'):
            try:
                values=parse_env(self.env.toPlainText()); values.update(profile['env']); self.env.setPlainText('\n'.join(f'{k}={v}' for k,v in values.items()))
            except ValueError as e: QMessageBox.warning(self,t('Zmienne'),str(e))
    def validate_accept(self):
        try:
            opts={k:b.currentData() for k,b in self.fields.items()}
            self.result_options=opts; self.result_env={k:v for k,v in self.original_env.items() if k in PROTECTED_ENV}; self.result_env.update(parse_env(self.env.toPlainText())); self.accept()
        except ValueError as e: QMessageBox.warning(self,t('Profil'),str(e))


class RunnerDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.setWindowTitle(t('Menedżer runnerów')); self.resize(780,540)
        self.changed=False; self.installed_name=''; self.buffer=''; self.entries=[]; self.failed=False
        lay=QVBoxLayout(self)
        hint=QLabel(t('Pobieraj GE-Proton, archiwalne Wine-GE lub zwykłe Wine Vanilla / Staging (kompilacje Kron4ek). Runnery instalują się obok siebie, bez sudo. Wine systemowe pozostaje zarządzane przez dystrybucję.')); hint.setWordWrap(True); lay.addWidget(hint)
        form=QFormLayout(); lay.addLayout(form)
        self.family=QComboBox(); self.family.addItem('GE-Proton (Steam / UMU)','proton'); self.family.addItem(t('Wine-GE (starsze gry, archiwum)'),'wine'); self.family.addItem('Wine Vanilla (Kron4ek)','vanilla'); self.family.addItem('Wine Staging (Kron4ek)','staging'); form.addRow(t('Rodzina:'),self.family)
        self.tag=QLineEdit(); self.tag.setPlaceholderText(t('Opcjonalnie: GE-Proton10-34 lub 11.20')); form.addRow(t('Konkretne wydanie:'),self.tag)
        self.refresh=QPushButton(t('Pobierz listę wydań')); self.refresh.clicked.connect(self.fetch); lay.addWidget(self.refresh)
        self.tree=QTreeWidget(); self.tree.setHeaderLabels([t('Wydanie'),t('Rozmiar'),t('Data'),t('Stan')]); self.tree.setRootIsDecorated(False); lay.addWidget(self.tree,1)
        self.tree.currentItemChanged.connect(lambda *_: self.sync())
        lay.addWidget(QLabel(t('Zainstalowane runnery:'))); self.local=QComboBox(); lay.addWidget(self.local); self.remove_button=QPushButton(t('Usuń wybrany runner do kosza…')); self.remove_button.clicked.connect(self.remove_local); lay.addWidget(self.remove_button); self.local.currentIndexChanged.connect(lambda *_: self.sync() if hasattr(self,'worker') else None)
        self.status=QLabel(t('Wybierz rodzinę i pobierz listę.')); self.status.setWordWrap(True); lay.addWidget(self.status)
        self.progress=QProgressBar(); self.progress.setRange(0,100); self.progress.setValue(0); lay.addWidget(self.progress)
        row=QHBoxLayout(); lay.addLayout(row)
        self.install=QPushButton(t('Zainstaluj zaznaczony')); self.install.clicked.connect(self.download); row.addWidget(self.install)
        self.close_button=QPushButton(t('Zamknij')); self.close_button.clicked.connect(self.reject); row.addWidget(self.close_button)
        self.action=None; self.stop_reason=None
        self.cancel_timer=QTimer(self); self.cancel_timer.setSingleShot(True); self.cancel_timer.timeout.connect(self.force_stop)
        self.deadline=QTimer(self); self.deadline.setSingleShot(True); self.deadline.timeout.connect(lambda: self.stop_worker('timeout'))
        self.worker=QProcess(self); self.worker.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.worker.readyReadStandardOutput.connect(self.read); self.worker.finished.connect(self.finish); self.worker.errorOccurred.connect(self.worker_error)
        self.family.currentIndexChanged.connect(self.clear_catalog); self.tag.textChanged.connect(self.clear_catalog)
        self.show_local(); self.sync()
    def show_local(self):
        self.local.clear()
        for r in runners(): self.local.addItem(r['name']+' — '+r['kind'],r['name'])
    def remove_local(self):
        name=self.local.currentData()
        if self.busy() or not name or name=='system': return
        if QMessageBox.question(self,t('Usuń runner'),tf('Przenieść {1} do kosza?\nSprawdzamy konfiguracje Lutris, ale nie gwarantujemy wykrycia zależności Steam, Heroic i innych aplikacji. Zamknij je i upewnij się, że nie potrzebują tej wersji.\nNie usuwamy gier ani prefiksów.', {1: f'{name}'}),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes: self.start('remove','local',name)
    def clear_catalog(self,*_):
        self.tree.clear(); self.entries=[]; self.status.setText(t('Pobierz listę dla wybranego źródła.')); self.sync()
    def busy(self): return self.worker.state()!=QProcess.ProcessState.NotRunning
    def sync(self):
        busy=self.busy(); item=self.tree.currentItem(); data=item.data(0,Qt.ItemDataRole.UserRole) if item else None
        for widget in (self.family,self.tag,self.refresh,self.tree,self.local): widget.setEnabled(not busy)
        self.close_button.setEnabled(not busy or (self.action in ('list','install') and not self.stop_reason))
        self.close_button.setText(t('Anuluj') if busy and self.action in ('list','install') else t('Zamknij'))
        self.install.setEnabled(not busy and bool(data) and not self.is_installed(data))
        self.remove_button.setEnabled(not busy and bool(self.local.currentData()) and self.local.currentData()!='system')
    def is_installed(self,data):
        tag=data['tag']; names=([tag,tag+'-x86_64'] if data['kind']=='proton' else ['lutris-'+tag+'-x86_64','wine-ge-'+tag.removeprefix('GE-Proton')+'-x86_64'])
        if data['kind'] in ('vanilla','staging'): names=[data['file'].removesuffix('.tar.xz')]
        return any(r['name'] in names for r in runners())
    def start(self,action,kind,tag):
        self.buffer=''; self.failed=False; self.progress.setRange(0,0); self.status.setText(t('Sprawdzanie użycia runnera…') if action=='remove' else t('Łączenie z GitHub…'))
        self.action=action; self.stop_reason=None
        if action in ('list','install'): self.deadline.start(30000 if action=='list' else 7200000)
        self.worker.start(sys.executable,[str(ENTRYPOINT),'--runner-worker',action,kind,tag]); self.sync()
    def fetch(self):
        if self.busy(): return
        self.clear_catalog(); self.start('list',self.family.currentData(),self.tag.text().strip())
    def download(self):
        item=self.tree.currentItem()
        if not item or self.busy(): return
        data=item.data(0,Qt.ItemDataRole.UserRole)
        if self.is_installed(data): return
        if QMessageBox.question(self,t('Instalacja runnera'),tf('Pobrać {1} ({3} MiB) z oficjalnego GitHuba?\nNie zmieniamy runnerów istniejących gier.', {1: f"{data['file']}", 3: f"{data['size'] / 1048576:.0f}"}))!=QMessageBox.StandardButton.Yes: return
        self.start('install',data['kind'],data['tag'])
    def show_entries(self):
        self.tree.clear()
        for data in self.entries:
            item=QTreeWidgetItem([data['tag'],f"{data['size']/1048576:.0f} MiB",data['date'],t('Zainstalowany') if self.is_installed(data) else t('Dostępny')])
            item.setData(0,Qt.ItemDataRole.UserRole,data); self.tree.addTopLevelItem(item)
        if self.tree.topLevelItemCount(): self.tree.setCurrentItem(self.tree.topLevelItem(0))
        for i in range(4): self.tree.resizeColumnToContents(i)
    def read(self):
        self.buffer+=bytes(self.worker.readAllStandardOutput()).decode('utf-8',errors='replace')
        while '\n' in self.buffer:
            line,self.buffer=self.buffer.split('\n',1)
            if not line.startswith('GAMEBOX_RUNNER:'): continue
            try: msg=json.loads(line[len('GAMEBOX_RUNNER:'):])
            except ValueError: continue
            if 'status' in msg: self.status.setText(msg['status'])
            if 'percent' in msg:
                p=msg['percent']; self.progress.setRange(0,0 if p<0 else 100)
                if p>=0: self.progress.setValue(p)
            if 'entries' in msg:
                self.entries=msg['entries']; self.show_entries()
                if not self.entries: self.status.setText(t('Brak pasujących oficjalnych wydań x86_64 z sumą kontrolną.'))
            if 'installed' in msg:
                self.changed=True; self.installed_name=msg['installed']; self.show_entries(); self.show_local()
            if 'removed' in msg:
                self.changed=True; self.installed_name=''; self.show_entries(); self.show_local()
            if 'error' in msg: self.failed=True; self.status.setText(t('Błąd: ')+msg['error'])
    def finish(self,code,status):
        self.deadline.stop(); self.cancel_timer.stop()
        self.read()
        reason=self.stop_reason; action=self.action; self.action=None; self.stop_reason=None
        if action=='install':
            self.changed=True; self.show_entries(); self.show_local()
        if (code!=0 or status!=QProcess.ExitStatus.NormalExit) and not self.failed: self.status.setText(t('Proces zakończył się błędem: ')+str(code))
        if self.progress.maximum()==0: self.progress.setRange(0,100); self.progress.setValue(0)
        if reason: self.status.setText(t('Przekroczono limit czasu operacji.') if reason=='timeout' else t('Anulowano operację.'))
        self.sync()
    def worker_error(self,error):
        if error==QProcess.ProcessError.FailedToStart:
            self.deadline.stop(); self.cancel_timer.stop(); self.action=None; self.stop_reason=None
            self.status.setText(t('Nie udało się uruchomić procesu pobierania.')); self.progress.setRange(0,100); self.sync()
    def stop_worker(self,reason):
        if self.action not in ('list','install') or self.stop_reason or not self.busy(): return
        self.stop_reason=reason; self.deadline.stop()
        self.status.setText(t('Anulowanie operacji…')); self.cancel_timer.start(10000)
        self.worker.terminate(); self.sync()
    def force_stop(self):
        if self.busy() and self.stop_reason: self.worker.kill()
    def reject(self):
        if self.busy(): self.stop_worker('cancel'); return
        super().reject()
    def closeEvent(self,event):
        if self.busy(): event.ignore(); self.stop_worker('cancel'); return
        super().closeEvent(event)
