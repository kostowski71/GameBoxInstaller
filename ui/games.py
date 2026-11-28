"""ui.games — GameBox Installer."""
from core.i18n import t, tf, library_display_name
import json
import shutil
import subprocess
import sys
from pathlib import Path
from core.games import manager_check_linux_dir, manager_folder_identity, manager_game_folder, manager_move_roots, manager_old_copies, manager_old_prefix_copies, manager_overlap
from core.libraries import library_for
from core.lutris import lutris_running
from core.paths import exe_path, path_from, slugify
from core.settings import HOME, app_settings, ENTRYPOINT
from ui.qt import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProcess, QProgressBar, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, Qt

class GamesPage(QWidget):
    def __init__(self, owner):
        super().__init__(); self.owner=owner; self.data={'games':[],'orphans':[],'unknown':[]}; self.action=''; self.buf=''; self.error=''; self.selected_id=None
        lay=QVBoxLayout(self); lay.addWidget(owner.heading(t('Moje gry')))
        hint=QLabel(t('Zarządzaj grami z biblioteki Lutris. Kopie środowisk Wine obejmują pliki wewnątrz prefiksu, a nie zewnętrzne katalogi gier.')); hint.setWordWrap(True); lay.addWidget(hint)
        row=QHBoxLayout(); self.search=QLineEdit(); self.search.setPlaceholderText(t('Szukaj gry lub launchera…')); row.addWidget(self.search,1)
        self.only=QCheckBox(t('Tylko zainstalowane')); self.only.setChecked(True); row.addWidget(self.only)
        self.refresh=QPushButton(t('Odśwież')); row.addWidget(self.refresh); lay.addLayout(row)
        self.tree=QTreeWidget(); self.tree.setRootIsDecorated(False); self.tree.setAlternatingRowColors(True); self.tree.setHeaderLabels([t('Gra'),t('Wine / runner'),t('Stan')]); self.tree.setColumnWidth(0,250); self.tree.setColumnWidth(1,200); lay.addWidget(self.tree,2)
        self.detail=QPlainTextEdit(); self.detail.setReadOnly(True); self.detail.setMaximumHeight(165); lay.addWidget(self.detail)
        self.buttons={}; grid=QGridLayout(); lay.addLayout(grid)
        for i,(key,label,action) in enumerate([('play',t('Uruchom grę'),self.play),('folder',t('Otwórz folder gry'),lambda:self.open_folder(False)),('prefix',t('Otwórz środowisko Wine'),lambda:self.open_folder(True)),('size',t('Oblicz zajęte miejsce'),self.measure_game_size),('addon',t('Zainstaluj dodatek…'),self.open_addon),('add_shared',t('Dodaj kafelek z istniejącego środowiska…'),self.add_shared),('compat',t('Ustawienia zgodności…'),self.edit_profile),('backup',t('Kopia środowiska…'),self.backup),('export',t('Eksport konfiguracji…'),self.export),('uninstall',t('Odinstaluj / usuń…'),self.uninstall),('move',t('Przenieś pliki gry…'),self.move_game),('old_copy',t('Usuń starą kopię gry…'),self.old_copy),('move_prefix',t('Przenieś środowisko Wine…'),self.move_prefix),('old_prefix',t('Usuń starą kopię prefiksu…'),self.old_prefix),('winecfg',t('Ustawienia Wine'),lambda:self.open_wine_tool('winecfg')),('regedit',t('Rejestr Windows'),lambda:self.open_wine_tool('regedit'))]):
            b=QPushButton(label); b.clicked.connect(action); grid.addWidget(b,i//3,i%3); self.buttons[key]=b
        row=QHBoxLayout(); self.restore_button=QPushButton(t('Odzyskaj prefiks z kopii…')); self.restore_button.clicked.connect(self.restore); row.addWidget(self.restore_button)
        self.orphan_button=QPushButton(t('Niepowiązane katalogi…')); self.orphan_button.clicked.connect(self.show_orphans); row.addWidget(self.orphan_button); lay.addLayout(row)
        self.state=QLabel(t('Kliknij Odśwież, aby odczytać bibliotekę.')); self.state.setWordWrap(True); lay.addWidget(self.state)
        self.bar=QProgressBar(); self.bar.setRange(0,0); self.bar.setTextVisible(False); self.bar.setFixedHeight(7); self.bar.hide(); lay.addWidget(self.bar)
        self.worker=QProcess(self); self.worker.readyReadStandardOutput.connect(self.read_output); self.worker.readyReadStandardError.connect(self.read_error); self.worker.finished.connect(self.finished); self.worker.errorOccurred.connect(self.failed)
        self.search.textChanged.connect(self.render_game_list); self.only.toggled.connect(self.render_game_list); self.refresh.clicked.connect(self.load); self.tree.currentItemChanged.connect(self.selection); self.selection()

    def busy(self): return bool(self.action)
    def entry(self):
        item=self.tree.currentItem(); return item.data(0,Qt.ItemDataRole.UserRole) if item else None
    def load(self): self.start('inventory',{},t('Odczytuję bibliotekę Lutris…'))
    def start(self,action,payload,text):
        if self.busy() or self.owner.operation or self.owner.pending or self.owner.selecting_exe: return
        self.action=action; self.buf=''; self.error=''; self.state.setText(text); self.bar.show(); self.owner.nav.setEnabled(False); self.owner.runner_manager_button.setEnabled(False); self.owner.storage_button.setEnabled(False); self.owner.app_settings_button.setEnabled(False); self.selection()
        self.worker.start(sys.executable,[str(ENTRYPOINT),'--manage-worker'])
        self.worker.write(json.dumps(dict(payload,action=action)).encode()); self.worker.closeWriteChannel()
    def read_output(self): self.buf+=bytes(self.worker.readAllStandardOutput()).decode(errors='replace')
    def read_error(self): self.error+=bytes(self.worker.readAllStandardError()).decode(errors='replace')
    def failed(self,err):
        if err==QProcess.ProcessError.FailedToStart and self.busy(): self.finish_error(self.worker.errorString())
    def unlock(self):
        self.action=''; self.bar.hide(); self.owner.nav.setEnabled(True); self.owner.update_controls(); self.selection()
    def finish_error(self,error):
        self.unlock(); self.state.setText(t('Operacja nieudana.')); QMessageBox.warning(self,t('Moje gry'),error[-4000:])
    def finished(self,code,status):
        if not self.busy(): return
        self.read_output(); self.read_error(); action=self.action
        if code or status!=QProcess.ExitStatus.NormalExit:
            self.finish_error(self.error or self.buf or t('Proces zakończył się błędem.')); return
        try: result=json.loads(next(line[len('GAMEBOX_MANAGE:'):] for line in reversed(self.buf.splitlines()) if line.startswith('GAMEBOX_MANAGE:')))
        except (StopIteration,ValueError): self.finish_error(t('Nieprawidłowa odpowiedź procesu.')); return
        self.unlock()
        if action=='inventory':
            self.data=result; self.render_game_list(); self.state.setText(tf('Biblioteka: {1} wpisów · niepowiązane katalogi: {3}.', {1: f"{len(result['games'])}", 3: f"{len(result['orphans'])}"}))
        elif action=='size':
            lines=[]
            for key,name in [('prefix',t('Środowisko Wine')),('exe_folder',t('Folder pliku EXE'))]:
                val=result.get(key,{})
                if val.get('included'): lines.append(name+t(': uwzględniony w środowisku Wine'))
                elif 'bytes' in val: lines.append(f"{name}: {val['bytes']/1024**3:.2f} GiB\n{val['path']}")
                elif val.get('error'): lines.append(name+': '+val['error'])
            self.state.setText(t('Pomiar zakończony.')); QMessageBox.information(self,t('Zajęte miejsce'),'\n\n'.join(lines or [t('Brak ścieżek do pomiaru.')])+t('\n\nRozmiar zajęty wg du. Folder EXE może nie obejmować wszystkich plików gry; współdzielone dane mogą być liczone dla kilku wpisów.'))
        elif action in ('uninstall','orphan_trash','move_game','old_copy_trash','move_prefix','old_prefix_trash','add_shared_tile'):
            message=result['message']; self.state.setText(t('Sprawdź wynik operacji.') if result.get('partial') else t('Operacja zakończona.')); self.owner.write(action+': '+message)
            if result.get('partial'): QMessageBox.warning(self,t('Częściowy wynik'),message)
            else: QMessageBox.information(self,t('Gotowe'),message)
            self.load()
        else:
            self.state.setText(t('Operacja zakończona: ')+result['path']); self.owner.write(action+': '+result['path'])
            msg=result['path']
            if action=='restore': msg+=t('\n\nOdzyskano pliki do nowego folderu. Nie nadpisano gry i nie dodano wpisu w Lutris. Konfigurację należy odtworzyć osobno.')
            QMessageBox.information(self,t('Gotowe'),msg)
            if action=='restore': self.load()
    def render_game_list(self,*_):
        old=self.entry(); gid=old['id'] if old else self.selected_id; query=self.search.text().casefold().strip(); self.tree.clear()
        for e in self.data['games']:
            if self.only.isChecked() and not e['installed']: continue
            if query and query not in e['name'].casefold(): continue
            status=t('Niezainstalowana') if not e['installed'] else (t('Sprawdź ścieżki') if e['error'] or e['exe_state'].startswith('brak') or e['prefix_state'].startswith('brak') else t('Zainstalowana'))
            if e['shared']: status+=t(' · wspólne środ.')
            item=QTreeWidgetItem([e['name'],e['version'] or e['runner_type'] or '—',status]); item.setData(0,Qt.ItemDataRole.UserRole,e); self.tree.addTopLevelItem(item)
            if e['id']==gid: self.tree.setCurrentItem(item)
        if not self.tree.currentItem() and self.tree.topLevelItemCount(): self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.selection()
    def selection(self,*_):
        e=self.entry(); busy=self.busy(); valid=bool(e and e['installed']); wine=bool(valid and e['runner_type']=='wine' and e['prefix_state']=='OK')
        if e:
            self.selected_id=e['id']; text=[e['name'], t('Plik gry: ')+(e['exe'] or t('nieustalony'))+' ('+t(e['exe_state'])+')',t('Środowisko: ')+(e['prefix'] or '—')+' ('+t(e['prefix_state'])+')',t('Katalog Lutris: ')+(e['directory'] or '—')]
            if e['shared']: text.append(t('Współdzielone z: ')+', '.join(e['shared']))
            if e['error']: text.append(t('Uwaga: ')+e['error'])
            self.detail.setPlainText('\n'.join(text))
        else: self.detail.setPlainText(t('Wybierz grę z listy.'))
        flags={'play':valid,'folder':valid and bool(e['exe'] or e['directory']),'prefix':wine,'winecfg':wine and not e['error'],'regedit':wine and not e['error'],'size':valid,'addon':wine,'add_shared':wine and bool(e['config']) and not e['error'],'compat':wine and bool(e['config']) and not e['error'],'backup':wine and bool(e['config']),'export':bool(e and e['config']),'uninstall':valid,'move':wine and not e['shared'] and bool(e['config']),'old_copy':wine and not e['shared'] and bool(e['config']),'move_prefix':wine and not e['shared'] and bool(e['identity'] and e['config']),'old_prefix':wine and not e['shared'] and bool(e['identity'] and e['config'])}
        for key,b in self.buttons.items(): b.setEnabled(not busy and flags[key])
        for widget in (self.refresh,self.search,self.only,self.tree,self.restore_button,self.orphan_button): widget.setEnabled(not busy)
    def open_wine_tool(self, tool):
        e=self.entry()
        if not e or self.busy(): return
        self.owner.run_tool(tool, selected_entry=e)

    def play(self):
        e=self.entry()
        if e and e['installed']:
            try: subprocess.Popen(['lutris','lutris:rungameid/'+str(int(e['id']))],start_new_session=True)
            except OSError as ex: QMessageBox.warning(self,t('Uruchom'),str(ex))
    def open_folder(self,prefix):
        e=self.entry()
        if not e: return
        path=e['prefix'] if prefix else (str(Path(e['exe']).parent) if e['exe'] else e['directory'])
        if not path or not Path(path).is_dir(): QMessageBox.warning(self,t('Folder'),t('Katalog nie istnieje lub dysk jest odłączony.')); return
        try: subprocess.Popen(['xdg-open',path],start_new_session=True)
        except OSError as ex: QMessageBox.warning(self,t('Folder'),str(ex))
    def open_addon(self):
        e=self.entry()
        if not e or self.busy() or self.owner.operation or self.owner.pending or self.owner.selecting_exe: return
        self.owner.select_method(3)
        combo=self.owner.dlc_games
        for i in range(combo.count()):
            if (combo.itemData(i) or {}).get('id')==e['id']:
                combo.setCurrentIndex(i); return
        combo.setCurrentIndex(-1); self.owner.addon_game_changed()
        QMessageBox.warning(self,t('Gra'),t('Nie znaleziono zgodnego środowiska dla wybranej gry.'))
    def edit_profile(self):
        e=self.entry()
        if not e or self.busy(): return
        if self.owner.edit_compat(e): self.load()
    def measure_game_size(self):
        e=self.entry()
        if e: self.start('size',{'id':e['id']},t('Obliczam zajęte miejsce — na HDD może to potrwać…'))
    def backup(self):
        e=self.entry()
        if not e: return
        if lutris_running(): QMessageBox.warning(self,t('Kopia'),t('Zamknij Lutris i wszystkie procesy gry.')); return
        text=t('Kopia obejmie całe środowisko Wine, konfigurację wybranej gry i pliki w prefiksie. Nie obejmie zewnętrznych plików, do których prowadzą ścieżki lub dowiązania. Może zawierać dane logowania. Wybierz prywatny katalog na Btrfs/ext4.')
        if e['shared']: text+=t('\n\nWspółdzielone środowisko: ')+', '.join(e['shared'])+t('. Konfiguracja pozostałych kafelków nie jest kopiowana.')
        if QMessageBox.question(self,t('Kopia środowiska'),text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        path=QFileDialog.getExistingDirectory(self,t('Folder na kopię'),app_settings()['backup_folder'])
        if path: self.start('backup',{'id':e['id'],'folder':path},t('Tworzę kopię środowiska. Nie uruchamiaj w tym czasie Lutris…'))
    def restore(self):
        if lutris_running(): QMessageBox.warning(self,t('Odzyskiwanie'),t('Zamknij Lutris.')); return
        folder=QFileDialog.getExistingDirectory(self,t('Wybierz folder kopii GameBox (z manifest.json)'),app_settings()['backup_folder'])
        if not folder: return
        dialog=QDialog(self); dialog.setWindowTitle(t('Odzyskaj do nowego katalogu')); lay=QVBoxLayout(dialog); hint=QLabel(t('Podaj nową nazwę środowiska. Nie nadpisujemy istniejących gier i nie rejestrujemy automatycznie kopii w Lutris.')); hint.setWordWrap(True); lay.addWidget(hint); edit=QLineEdit('odzyskana-gra'); lay.addWidget(edit); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); lay.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted: self.start('restore',{'folder':folder,'name':edit.text()},t('Odzyskuję pliki do nowego środowiska…'))
    def export(self):
        e=self.entry()
        if not e: return
        filename,_=QFileDialog.getSaveFileName(self,t('Eksport konfiguracji YAML'),str(HOME/(slugify(e['name'])+'.yml')),'YAML (*.yml *.yaml)')
        if filename: self.start('export',{'id':e['id'],'filename':filename},t('Eksportuję konfigurację…'))
    def add_shared(self):
        e=self.entry()
        if not e or not e['installed'] or e['runner_type']!='wine' or e['prefix_state']!='OK': return
        if lutris_running(): QMessageBox.warning(self,t('Dodaj kafelek'),t('Zamknij Lutris, także ikonę w zasobniku.')); return
        dialog=QDialog(self); dialog.setWindowTitle(t('Dodaj kafelek z istniejącego środowiska')); dialog.resize(730,330)
        lay=QVBoxLayout(dialog)
        hint=QLabel(t('Środowisko gry: ')+e['name']+'\n'+e['prefix']+t('\nWine / Proton: ')+(e['version'] or t('Domyślne ustawienia Lutris'))+t('\nNowy kafelek korzysta z tych samych plików i bibliotek. Nie tworzymy nowego środowiska.')); hint.setWordWrap(True); lay.addWidget(hint)
        form=QFormLayout(); lay.addLayout(form); name=QLineEdit(); exe=QLineEdit(); work=QLineEdit(); args=QLineEdit(); args.setPlaceholderText(t('Opcjonalne — zwykle zostaw puste'))
        form.addRow(t('Nazwa nowego kafelka:'),name)
        def browse():
            start=Path(e['exe']).parent if e['exe'] else Path(e['prefix'])/'drive_c'
            if not start.is_dir(): start=Path(e['prefix'])/'drive_c'
            path,_=QFileDialog.getOpenFileName(dialog,t('Wybierz EXE dodatku lub programu'),str(start),t('Program Windows (*.exe *.EXE)'))
            if path:
                exe.setText(path); work.setText(str(Path(path).parent))
                if not name.text().strip(): name.setText(Path(path).stem)
        row=QHBoxLayout(); row.addWidget(exe,1); pick=QPushButton(t('Wybierz…')); pick.clicked.connect(browse); row.addWidget(pick); form.addRow(t('Plik EXE:'),row)
        row=QHBoxLayout(); row.addWidget(work,1); pickwork=QPushButton(t('Wybierz…')); row.addWidget(pickwork)
        def browse_work():
            path=QFileDialog.getExistingDirectory(dialog,t('Katalog roboczy'),work.text() or e['prefix'])
            if path: work.setText(path)
        pickwork.clicked.connect(browse_work); form.addRow(t('Katalog roboczy:'),row); form.addRow(t('Parametry startowe:'),args)
        warning=QLabel(t('Wspólne pliki: usuwając którykolwiek kafelek, wybierz usunięcie samego wpisu. Nie usuwaj środowiska w Lutris, dopóki korzystają z niego inne gry. Skrypty startowe i identyfikatory sklepowe nie są kopiowane.')); warning.setWordWrap(True); lay.addWidget(warning)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel); add=buttons.addButton(t('Dodaj kafelek'),QDialogButtonBox.ButtonRole.AcceptRole); buttons.rejected.connect(dialog.reject); lay.addWidget(buttons)
        def validate():
            try:
                if not slugify(name.text()): raise ValueError(t('Podaj nazwę nowego kafelka.'))
                p=exe_path(exe.text())
                if not work.text().strip(): work.setText(str(p.parent))
                if not path_from(work.text()).is_dir(): raise ValueError(t('Katalog roboczy nie istnieje.'))
            except (ValueError,OSError) as ex: QMessageBox.warning(dialog,t('Sprawdź dane'),str(ex)); return
            dialog.accept()
        add.clicked.connect(validate)
        if dialog.exec()!=QDialog.DialogCode.Accepted: return
        self.start('add_shared_tile',{'id':e['id'],'expected':e,'name':name.text(),'exe':exe.text(),'work':work.text(),'args':args.text()},t('Dodaję kafelek bez tworzenia nowego środowiska…'))

    def move_game(self):
        e=self.entry()
        if not e: return
        try:
            if lutris_running(): raise ValueError(t('Zamknij Lutris i wszystkie gry.'))
            source=manager_game_folder(e)
            if not source: raise ValueError(t('Nie rozpoznano osobnego folderu gry. Dodaj jego katalog nadrzędny w Biblioteki gier.'))
            identity=manager_folder_identity(source)
            roots=[p for p in manager_move_roots() if not manager_overlap(source,p/source.name)]
            if not roots: raise ValueError(t('Brak innej dostępnej biblioteki. Dodaj folder w Biblioteki gier lub zamontuj dysk.'))
            labels=[tf('{0} — {2} ({4} GiB wolne)', {0: library_display_name(library_for(p)), 2: f'{p}', 4: f'{shutil.disk_usage(p).free / 1024 ** 3:.1f}'}) for p in roots]
            label,ok=QInputDialog.getItem(self,t('Przenieś pliki gry'),t('Wybierz bibliotekę docelową:'),labels,0,False)
            if not ok: return
            parent=str(roots[labels.index(label)]); dest=Path(parent)/source.name
            text=t('Źródło: ')+str(source)+t('\nCel: ')+str(dest)+t('\n\nProgram skopiuje pliki, sprawdzi ich SHA-256 i przełączy grę na nowy katalog. Oryginał pozostanie jako kopia do ręcznego usunięcia po sprawdzeniu gry. Prefiks pozostanie na swoim dysku. Nie uruchamiaj Lutris podczas operacji.')
            if QMessageBox.question(self,t('Potwierdź przeniesienie'),text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            self.start('move_game',{'id':e['id'],'expected':e,'source':str(source),'identity':identity,'parent':parent},t('Kopiuję i weryfikuję pliki gry — nie uruchamiaj Lutris…'))
        except Exception as ex: QMessageBox.warning(self,t('Przenoszenie'),str(ex))

    def old_copy(self):
        e=self.entry()
        if not e: return
        if lutris_running(): QMessageBox.warning(self,t('Stara kopia'),t('Zamknij Lutris i grę.')); return
        copies=manager_old_copies(e)
        if not copies:
            QMessageBox.information(self,t('Stara kopia'),t('Nie znaleziono starej kopii tej gry z historii przenoszenia. Nie usuwamy przypadkowych folderów.')); return
        if len(copies)==1:
            c=copies[0]
        else:
            labels=[c['original']+' ['+c['record']+']' for c in copies]
            label,ok=QInputDialog.getItem(self,t('Usuń starą kopię'),t('Wybierz poprzednią lokalizację gry:'),labels,0,False)
            if not ok: return
            c=copies[labels.index(label)]
        text=t('Do kosza:\n')+c['original']+t('\n\nZachowujemy aktywną grę:\n')+c['destination']+t('\n\nCzy sprawdziłeś już działanie gry i zapisów z nowej lokalizacji? Program porówna pliki obu kopii i wstrzyma usuwanie w razie różnic. Nie wykryje wszystkich odwołań zapisanych w rejestrze Windows ani w innych launcherach.')
        if QMessageBox.question(self,t('Potwierdź usunięcie starej kopii'),text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.start('old_copy_trash',{'id':e['id'],'expected':e,'record':c['record'],'identity':c['identity']},t('Sprawdzam starą i aktywną kopię (SHA-256)…'))

    def move_prefix(self):
        e=self.entry()
        if not e: return
        try:
            if lutris_running(): raise ValueError(t('Zamknij Lutris i wszystkie gry.'))
            source=Path(e['prefix'])
            parent=QFileDialog.getExistingDirectory(self,t('Wybierz folder docelowy dla prefiksów (Btrfs / ext4)'),str(source.parent))
            if not parent: return
            parent=Path(parent).resolve(); manager_check_linux_dir(parent)
            dest=parent/source.name
            if manager_overlap(source,dest) or dest.exists() or dest.is_symlink(): raise ValueError(t('Wybierz inną lokalizację bez istniejącego prefiksu o tej nazwie.'))
            text=t('Źródło: ')+str(source)+t('\nCel: ')+str(dest)+t('\n\nPrzeniesiemy całe środowisko Wine, wraz z grą i zapisami wewnątrz. Zewnętrzne pliki gry pozostaną na swoim dysku. Kopia zostanie sprawdzona (SHA-256), a oryginał zachowany. Nie uruchamiaj Lutris podczas operacji.')
            if QMessageBox.question(self,t('Przenieś środowisko Wine'),text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            self.start('move_prefix',{'id':e['id'],'expected':e,'parent':str(parent)},t('Kopiuję i weryfikuję środowisko Wine — nie uruchamiaj Lutris…'))
        except Exception as ex: QMessageBox.warning(self,t('Przenoszenie środowiska'),str(ex))

    def old_prefix(self):
        e=self.entry()
        if not e: return
        if lutris_running(): QMessageBox.warning(self,t('Stary prefiks'),t('Zamknij Lutris i grę.')); return
        copies=manager_old_prefix_copies(e)
        if not copies: QMessageBox.information(self,t('Stary prefiks'),t('Nie znaleziono starego prefiksu powiązanego z aktywną lokalizacją.')); return
        c=copies[0]
        if len(copies)>1:
            labels=[x['original']+' ['+x['record']+']' for x in copies]
            label,ok=QInputDialog.getItem(self,t('Stary prefiks'),t('Wybierz starą kopię:'),labels,0,False)
            if not ok: return
            c=copies[labels.index(label)]
        text=t('Do kosza: ')+c['original']+t('\nAktywne środowisko: ')+c['destination']+t('\n\nCzy gra i zapisy działają z nowej lokalizacji? Sprawdzimy, czy stara kopia nie zmieniła się od przeniesienia i czy nie ma widocznych odwołań do niej. Nowe środowisko może się różnić po uruchomieniu gry. Nie można wykryć wszystkich ścieżek zapisanych przez Windows.')
        if QMessageBox.question(self,t('Usuń starą kopię prefiksu'),text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.start('old_prefix_trash',{'id':e['id'],'expected':e,'record':c['record']},t('Sprawdzam starą kopię środowiska…'))

    def uninstall(self):
        e=self.entry()
        if not e: return
        if e['runner_type']!='wine' or not e['prefix'] or not e['config'] or e['error']:
            if QMessageBox.question(self,t('Odinstalowanie'),t('Tę pozycję należy odinstalować w Lutris. Otworzyć jego bibliotekę?'))==QMessageBox.StandardButton.Yes:
                try: subprocess.Popen(['lutris'],start_new_session=True)
                except OSError as ex: QMessageBox.warning(self,'Lutris',str(ex))
            return
        if lutris_running(): QMessageBox.warning(self,t('Odinstalowanie'),t('Zamknij Lutris (także ikonę w zasobniku) i grę.')); return
        d=QDialog(self); d.setWindowTitle(t('Odinstalowanie: ')+e['name']); d.resize(680,480); lay=QVBoxLayout(d)
        hint=QLabel(t('Zaznacz dokładnie to, co chcesz usunąć. Domyślnie usuwamy tylko kafelek. Pliki przenosimy do kosza, nigdy nie kasujemy ich trwale.')); hint.setWordWrap(True); lay.addWidget(hint)
        tile=QCheckBox(t('Usuń kafelek z biblioteki Lutris')); tile.setChecked(True); lay.addWidget(tile)
        prefix=QCheckBox(t('Usuń środowisko Wine (prefiks)')); lay.addWidget(prefix)
        ph=QLabel(e['prefix']+t('\nZawiera biblioteki, ustawienia, zapisy i ewentualnie pliki gry.')); ph.setWordWrap(True); lay.addWidget(ph)
        game=QCheckBox(t('Usuń osobny folder plików gry')); lay.addWidget(game)
        folder=manager_game_folder(e); identity=None
        try:
            if folder: identity=manager_folder_identity(folder)
        except (OSError,ValueError): pass
        possible=bool(e.get('identity') and e['prefix_state']=='OK' and not e['shared'] and not self.data['unknown'])
        prefix.setEnabled(possible)
        game_possible=bool(folder and identity and not self.data['unknown'])
        game.setEnabled(game_possible)
        if game_possible:
            for other in self.data['games']:
                if other['id']==e['id']: continue
                if (other['installed'] and (other['error'] or (other['runner_type']=='wine' and (not other['prefix_known'] or not other['exe'])))) or any(other.get(k) and manager_overlap(folder,other[k]) for k in ('prefix','directory','exe','work')):
                    game_possible=False; break
            game.setEnabled(game_possible)
        gh=QLabel(str(folder) if folder else t('Nie rozpoznano osobnego folderu gry w obsługiwanej bibliotece. Jeśli gra jest w prefiksie, usunięcie środowiska obejmuje również grę.')); gh.setWordWrap(True); lay.addWidget(gh)
        mark=QCheckBox(t('Tylko oznacz jako niezainstalowaną (bez usuwania plików)')); lay.addWidget(mark)
        info=QLabel(); info.setWordWrap(True); info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); lay.addWidget(info)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); ok_button=buttons.button(QDialogButtonBox.StandardButton.Ok); ok_button.setText(t('Kontynuuj')); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); lay.addWidget(buttons)
        inside=bool(folder and folder.is_relative_to(Path(e['prefix'])))
        def update(*_):
            if inside and prefix.isChecked(): game.setChecked(False)
            game.setEnabled(game_possible and not (inside and prefix.isChecked()))
            if tile.isChecked() or prefix.isChecked() or game.isChecked(): mark.setChecked(False); mark.setEnabled(False)
            else: mark.setEnabled(True)
            lines=[]
            if not possible: lines.append(t('Usuwanie środowiska niedostępne: współdzielony lub niepewny prefiks.'))
            if folder and not game_possible: lines.append(t('Usuwanie folderu gry zablokowane: nie można potwierdzić jego niezależności.'))
            if tile.isChecked(): lines.append(t('Kafelek zniknie z Lutris.'))
            elif prefix.isChecked() or game.isChecked() or mark.isChecked(): lines.append(t('Kafelek zostanie w bibliotece jako niezainstalowany.'))
            if prefix.isChecked(): lines.append(t('Do kosza trafi całe środowisko Wine, razem z plikami i zapisami wewnątrz.'))
            else: lines.append(t('Środowisko Wine pozostanie na dysku.'))
            if game.isChecked(): lines.append(t('Do kosza trafi dokładnie: ')+str(folder))
            elif not (inside and prefix.isChecked()): lines.append(t('Osobne pliki gry pozostaną na dysku.'))
            if prefix.isChecked() or game.isChecked(): lines.append(t('Miejsce odzyskasz po opróżnieniu kosza.'))
            info.setText('\n'.join(lines)); ok_button.setEnabled(any(x.isChecked() for x in (tile,prefix,game,mark)))
        for box in (tile,prefix,game,mark): box.toggled.connect(update)
        update()
        if d.exec()!=QDialog.DialogCode.Accepted: return
        paths=[]
        if prefix.isChecked(): paths.append(e['prefix'])
        if game.isChecked(): paths.append(str(folder))
        if paths:
            typed,ok=QInputDialog.getText(self,t('Potwierdź przeniesienie do kosza'),t('Foldery do kosza:\n')+'\n'.join(paths)+t('\n\nWpisz nazwę gry: ')+e['name'])
            if not ok or typed!=e['name']: return
        elif QMessageBox.question(self,t('Potwierdzenie'),t('Zmienić wpis gry ')+e['name']+t(' w Lutris? Wszystkie pliki pozostaną na dysku.'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.start('uninstall',{'id':e['id'],'expected':e,'remove_tile':tile.isChecked(),'trash_prefix':prefix.isChecked(),'trash_game':game.isChecked(),'mark_uninstalled':mark.isChecked(),'game_folder':str(folder) if folder else '', 'game_identity':identity},t('Zabezpieczam konfigurację i wykonuję wybrane operacje…'))
    def show_orphans(self):
        d=QDialog(self); d.setWindowTitle(t('Niepowiązane katalogi')); d.resize(800,450); lay=QVBoxLayout(d)
        hint=QLabel(t('Sprawdź zawartość przed przeniesieniem do kosza. To mogą być kopie lub środowiska używane poza Lutris. Program pozwala przenieść tylko rozpoznane, nieużywane środowisko Wine.')); hint.setWordWrap(True); lay.addWidget(hint)
        if self.data['unknown']:
            warn=QLabel(t('Nieustalone środowiska: ')+', '.join(self.data['unknown'])+t('. Sprzątanie zablokowane.')); warn.setWordWrap(True); lay.addWidget(warn)
        tree=QTreeWidget(); tree.setRootIsDecorated(False); tree.setHeaderLabels([t('Folder'),t('Stan')]); tree.setColumnWidth(0,380); lay.addWidget(tree)
        for entry in self.data['orphans']:
            item=QTreeWidgetItem([entry['path'],entry['state']]); item.setData(0,Qt.ItemDataRole.UserRole,entry); tree.addTopLevelItem(item)
        row=QHBoxLayout(); lay.addLayout(row); b=QPushButton(t('Otwórz wybrany folder')); row.addWidget(b)
        trash=QPushButton(t('Przenieś wybrany do kosza…')); row.addWidget(trash); trash.setEnabled(False)
        def selected():
            item=tree.currentItem(); return item.data(0,Qt.ItemDataRole.UserRole) if item else None
        def update(*_):
            e=selected(); p=Path(e['path']) if e else None
            trash.setEnabled(bool(e and e.get('identity') and not self.data['unknown'] and (p/'system.reg').is_file() and (p/'drive_c').is_dir()))
        def open_selected():
            e=selected()
            if e and Path(e['path']).is_dir():
                try: subprocess.Popen(['xdg-open',e['path']],start_new_session=True)
                except OSError as ex: QMessageBox.warning(d,t('Folder'),str(ex))
        def trash_selected():
            e=selected()
            if not e: return
            if lutris_running(): QMessageBox.warning(d,t('Sprzątanie'),t('Zamknij Lutris i gry.')); return
            name=Path(e['path']).name
            typed,ok=QInputDialog.getText(d,t('Potwierdź przeniesienie do kosza'),t('Upewnij się, że katalog nie jest potrzebny poza Lutris. Wpisz nazwę folderu: ')+name)
            if not ok or typed!=name: return
            d.accept(); self.start('orphan_trash',{'path':e['path'],'identity':e['identity']},t('Sprawdzam powiązania i przenoszę do kosza…'))
        tree.currentItemChanged.connect(update); b.clicked.connect(open_selected); trash.clicked.connect(trash_selected)
        close=QPushButton(t('Zamknij')); close.clicked.connect(d.accept); row.addWidget(close); d.exec()
