"""Smoke tests with an isolated HOME and a simulated Lutris database.
Run: python3 tests/smoke_test.py
No installed games or actual Lutris settings are modified.
"""
import ast,pathlib,sys,subprocess,tempfile,os,json,sqlite3,types,importlib,symtable
from unittest.mock import patch
root=pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0,str(root))
# Isolate settings loaded at module import time.
_isolation=tempfile.TemporaryDirectory()
os.environ['HOME']=_isolation.name
os.environ['XDG_DATA_HOME']=str(pathlib.Path(_isolation.name)/'.local/share')
# Ensure global references exist in all modules, even with Qt placeholders.
import builtins
for p in [*root.glob('core/*.py'),*root.glob('ui/*.py')]:
 st=symtable.symtable(p.read_text(),str(p),'exec'); available={s.get_name() for s in st.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__file__','__name__','__package__'}
 def check(t):
  for s in t.get_symbols():
   if s.is_global() and s.is_referenced(): assert s.get_name() in available, (p.name,t.get_name(),s.get_name())
  for c in t.get_children(): check(c)
 check(st)
print('Global name checks passed')
# Qt placeholders check class definition/imports, not GUI behavior.
for mod in ['PySide6','PySide6.QtCore','PySide6.QtWidgets','PySide6.QtGui']:
 sys.modules[mod]=types.ModuleType(mod)
for node in ast.parse((root/'ui/qt.py').read_text()).body:
 if isinstance(node,ast.ImportFrom):
  for a in node.names:setattr(sys.modules[node.module],a.name,type(a.name,(),{}))
import ui.main_window,ui.games,ui.dialogs
from core import settings,libraries,cli
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t); home=p/'home'; home.mkdir(); data=home/'.local/share'; app=data/'gamebox-installer'; app.mkdir(parents=True); oldpre=home/'Games/Lutris/Prefixes'; oldpre.mkdir(parents=True); newpre=home/'CustomWine'; newpre.mkdir(); local=home/'Games/Lutris/Standalone'; local.mkdir(); m={'target':str(home),'source':'fake','fs':'ext4','uuid':'abc'}
 # actual workers using an empty test Lutris database and stand-in imports
 mock=p/'mock'; (mock/'lutris').mkdir(parents=True); (mock/'lutris/__init__.py').touch(); (mock/'gi.py').write_text('versions = {}\ndef require_version(name, version): versions[name] = version\n'); db=p/'lutris.db'; sqlite3.connect(db).execute('CREATE TABLE games (id INTEGER,name TEXT,runner TEXT,installed INTEGER,directory TEXT)').connection.commit(); (mock/'lutris/settings.py').write_text(f'DB_PATH={str(db)!r}\n'); (mock/'lutris/game.py').write_text('import gi\nassert gi.versions == {"Gtk": "3.0", "Gdk": "3.0"}\nclass Game: pass\n'); env={**os.environ,'HOME':str(home),'XDG_DATA_HOME':str(data),'PYTHONPATH':str(mock)}
 for launcher in ['main.py','gamebox_installer.py']:
  for flag,input_,prefix in [('--manage-worker',{'action':'inventory'},'GAMEBOX_MANAGE:'),('--list-games',None,'GAMEBOX_GAMES:')]:
   r=subprocess.run([sys.executable,str(root/launcher),flag],cwd=p,env=env,input=json.dumps(input_) if input_ else '',text=True,capture_output=True); assert r.returncode==0,r.stderr; assert r.stdout.startswith(prefix),r.stdout; json.loads(r.stdout[len(prefix):]); print('Subprocess:',launcher,flag,'OK')
  r=subprocess.run([sys.executable,str(root/launcher),'--runner-worker','invalid','vanilla',''],cwd=p,env=env,text=True,capture_output=True); assert r.returncode==1 and 'GAMEBOX_RUNNER:' in r.stdout
 # validate mutable state across modules after settings update
 with patch.multiple(settings,APPDATA=app,SETTINGS_FILE=app/'settings.json',PREFIXES=newpre,DEFAULT_SETTINGS={**settings.DEFAULT_SETTINGS,'prefix_root':str(newpre),'prefix_roots':[{'path':str(newpre),'mount':m}]}),patch.multiple(libraries,DEFAULT_PREFIXES=oldpre,library_mount=lambda _:m):
  assert libraries.new_prefix(newpre/'new')==newpre/'new'
  settings.PREFIXES=oldpre
  assert libraries.new_prefix(oldpre/'new')==oldpre/'new'
 print('Shared mutable prefix root: OK')
 # workers dispatch with mocked side effects, including other operations
 import io,contextlib
 for args,func,payload in [(['--compat-read'],'compatibility_read',{'id':1}),(['--compat-save'],'compatibility_save',{'id':1}),(['--register'],'register',{}),(['--eject-optical','/dev/fake'],'eject_optical',None),(['--runner-worker','list','vanilla',''],'runner_catalog',None),(['--runner-worker','install','vanilla','1'],'runner_install',None),(['--runner-worker','remove','wine','1'],'runner_remove',None)]:
  with patch.object(cli,func,return_value={}) as f,patch.object(sys,'argv',['lgi',*args]),patch.object(sys,'stdin',io.StringIO(json.dumps(payload))),contextlib.redirect_stdout(io.StringIO()):
   try:cli.run_worker()
   except SystemExit as e: assert e.code==0
   else:raise AssertionError(args)
   f.assert_called_once()
 print('Seven additional worker routes: OK')

_isolation.cleanup()
