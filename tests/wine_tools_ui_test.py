"""Headless tests for selected-game Wine tools and the Winetricks route."""
import ast
from pathlib import Path
from types import SimpleNamespace
import subprocess
import unittest
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parent.parent

def method(path, cls, name, namespace):
    node=next(n for n in ast.parse((ROOT/path).read_text()).body if isinstance(n,ast.ClassDef) and n.name==cls)
    fn=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),namespace)
    return namespace[name]

class WineToolsUITests(unittest.TestCase):
    def setUp(self):
        self.game=dict(id=7,name='Game B',prefix='/tmp/prefix-b',version='wine-b',arch='win64',runner={'name':'wine-b'},error='')
        self.other=dict(self.game,id=9,name='Game A',prefix='/tmp/prefix-a')
        self.selected=dict(self.game,id='7',installed=True,runner_type='wine',prefix_state='OK')
        self.owner=SimpleNamespace(operation=None,pending=None,selecting_exe=False,games_page=Mock(),tool_games=Mock(),read_library=Mock(return_value=[self.other,self.game]),launch=Mock(),write=Mock())
        self.owner.games_page.busy.return_value=False
        self.owner.tool_games.currentData.return_value=self.other
        self.box=Mock(); self.box.StandardButton.Yes=1; self.box.question.return_value=1
        self.ns=dict(t=lambda s:s,tf=lambda s,fields:s,Path=Path,subprocess=subprocess,QMessageBox=self.box,lutris_running=Mock(return_value=False),active_prefix=Mock(return_value=False),tool_command=Mock(return_value=(['wine','winecfg'],{})))
        self.run_tool=method(Path('ui/main_window.py'),'Window','run_tool',self.ns)
    def test_selected_game_not_winetricks_selection(self):
        for tool in ('winecfg','regedit'):
            self.run_tool(self.owner,tool,selected_entry=self.selected)
            self.ns['tool_command'].assert_called_with(self.game,tool,[])
            self.owner.launch.assert_called_with('tool',['wine','winecfg'],{},self.game['prefix'])
        self.owner.tool_games.currentData.assert_not_called()
    def test_changed_prefix_rejected(self):
        self.run_tool(self.owner,'regedit',selected_entry=dict(self.selected,prefix='/tmp/old'))
        self.owner.launch.assert_not_called(); self.box.warning.assert_called_once()
    def test_changed_config_after_confirm(self):
        self.owner.read_library.side_effect=[[self.game],[self.game],[dict(self.game,version='other')]]
        self.run_tool(self.owner,'winecfg',selected_entry=self.selected)
        self.owner.launch.assert_not_called(); self.box.warning.assert_called_once()
    def test_running_prefix_rejected(self):
        self.ns['active_prefix'].return_value=True
        self.run_tool(self.owner,'winecfg',selected_entry=self.selected)
        self.owner.launch.assert_not_called(); self.box.warning.assert_called_once()
    def test_cancel(self):
        self.box.question.return_value=0
        self.run_tool(self.owner,'regedit',selected_entry=self.selected)
        self.owner.launch.assert_not_called()
    def test_winetricks_still_uses_own_selection(self):
        self.run_tool(self.owner,'winetricks',['vcrun2005'])
        self.ns['tool_command'].assert_called_once_with(self.other,'winetricks',['vcrun2005'])
    def test_games_page_passes_entry(self):
        call=method(Path('ui/games.py'),'GamesPage','open_wine_tool',{})
        page=SimpleNamespace(entry=lambda:self.selected,busy=lambda:False,owner=Mock())
        call(page,'regedit'); page.owner.run_tool.assert_called_once_with('regedit',selected_entry=self.selected)

if __name__=='__main__': unittest.main(verbosity=2)
