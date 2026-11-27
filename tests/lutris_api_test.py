"""Regression: the GTK version is selected before importing native Lutris."""
import ast
import pathlib
import sys
import types
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.lutris_api import probe_lutris_api

class LutrisApiTests(unittest.TestCase):
    def test_explicit_versions(self):
        calls = []
        gi = types.ModuleType('gi')
        gi.require_version = lambda name, version: calls.append((name, version))
        lutris = types.ModuleType('lutris')
        lutris.__path__ = []
        game = types.ModuleType('lutris.game')
        config = types.ModuleType('lutris.config')
        def get_game(name):
            if name != 'Game': raise AttributeError(name)
            self.assertEqual(calls, [('Gtk', '3.0'), ('Gdk', '3.0')])
            return object
        game.__getattr__ = get_game
        config.LutrisConfig = dict
        with patch.dict(sys.modules, {'gi': gi, 'lutris': lutris, 'lutris.game': game, 'lutris.config': config}):
            self.assertEqual(probe_lutris_api(), (object, dict))

    def test_all_direct_imports_prepared(self):
        for path in (ROOT/'core').glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
                for i, stmt in enumerate(node.body):
                    if isinstance(stmt, ast.ImportFrom) and stmt.module and stmt.module.split('.')[0] == 'lutris':
                        self.assertTrue(any(isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Name) and s.value.func.id == 'prepare_lutris_api' for s in node.body[:i]), (path, node.name))

if __name__ == '__main__': unittest.main()
