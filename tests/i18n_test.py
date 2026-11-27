"""Check catalogs, runtime language selection and unchanged internal identifiers."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import i18n


class LanguageTests(unittest.TestCase):
    def test_auto(self):
        for env, expected in [({'LANG':'pl_PL.UTF-8'},'pl'), ({'LANG':'de_DE.UTF-8'},'en'), ({'LANG':'en_US.UTF-8'},'en'), ({'LC_MESSAGES':'pl_PL','LANG':'en_US'},'pl'), ({'LC_ALL':'C','LANG':'pl_PL'},'en'), ({},'en')]:
            self.assertEqual(i18n.resolve_language('auto', env), expected)
        self.assertEqual(i18n.resolve_language('pl', {'LANG':'en_US'}), 'pl')
        self.assertEqual(i18n.resolve_language('en', {'LANG':'pl_PL'}), 'en')

    def test_catalog_and_placeholders(self):
        catalog = i18n.catalog('en')
        self.assertGreater(len(catalog), 900)
        with patch.object(i18n, 'language', return_value='en'):
            self.assertEqual(i18n.t('Dodaj grę'), 'Add game')
            self.assertEqual(i18n.tf('Zainstaluj zaznaczone ({1})', {1:'4'}), 'Install selected (4)')
            self.assertEqual(i18n.t('an external raw message'), 'an external raw message')
            self.assertEqual(i18n.library_display_name({'name':'Gry lokalne'}), 'Local games')
            self.assertEqual(i18n.library_display_name({'name':'Mój HDD'}), 'Mój HDD')
        with patch.object(i18n, 'language', return_value='pl'):
            self.assertEqual(i18n.t('Dodaj grę'), 'Dodaj grę')
            self.assertEqual(i18n.tf('Zainstaluj zaznaczone ({1})', {1:'4'}), 'Zainstaluj zaznaczone (4)')
        for p in [*ROOT.glob('core/*.py'), *ROOT.glob('ui/*.py')]:
            for node in ast.walk(ast.parse(p.read_text())):
                if not isinstance(node, ast.Call) or not isinstance(node.func,ast.Name) or node.func.id not in ('t','tf') or not node.args or not isinstance(node.args[0],ast.Constant):
                    continue
                source=node.args[0].value
                self.assertIn(source,catalog,(p.name,node.lineno))
                if node.func.id=='tf':
                    fields=lambda text: set(re.findall(r'\{(\d+)\}',text))
                    self.assertEqual(fields(source),fields(catalog[source]),source)
                    self.assertEqual(fields(source),{str(k.value) for k in node.args[1].keys})

    def test_preference_and_worker_inheritance(self):
        with tempfile.TemporaryDirectory() as temp:
            data=Path(temp)/'gamebox-installer'; data.mkdir()
            file=data/'settings.json'
            env={**os.environ,'HOME':temp,'XDG_DATA_HOME':temp,'LANG':'pl_PL.UTF-8','PYTHONPATH':str(ROOT)}
            for k in ('LC_ALL','LC_MESSAGES','LANGUAGE','GAMEBOX_UI_LANGUAGE'):env.pop(k,None)
            for preference,override,expected in [('auto',None,'pl'),('en',None,'en'),('pl',None,'pl'),('en','pl','pl'),('pl','en','en')]:
                file.write_text(json.dumps({'language':preference,'prefix_root':'/tmp/example'}))
                e=env.copy()
                if override:e['GAMEBOX_UI_LANGUAGE']=override
                r=subprocess.run([sys.executable,'-c','from core.i18n import language; print(language())'],env=e,text=True,capture_output=True,check=True)
                self.assertEqual(r.stdout.strip(),expected)
                self.assertEqual(json.loads(file.read_text())['prefix_root'],'/tmp/example')

    def test_stable_core_states(self):
        # Check that translated UI displays do not replace internal status keys.
        src=(ROOT/'core/games.py').read_text()
        self.assertIn("e['exe_state']='nieustalony'",src)
        self.assertIn("e['prefix_state']='nieustalony'",src)
        self.assertIn("'brak / niedostępny dysk'",src)
        self.assertIn("'brak / niepełny'",src)
        self.assertIn("PROFILES[self.profile.currentData()]",(ROOT/'ui/dialogs.py').read_text())
        self.assertIn("category = self.tool_category.currentData()",(ROOT/'ui/main_window.py').read_text())

if __name__=='__main__':unittest.main(verbosity=2)
