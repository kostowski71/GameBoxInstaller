"""Headless test of sidebar state, with minimal stand-ins for Qt widgets."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent.parent
source = ast.parse((ROOT / 'ui/main_window.py').read_text())
window = next(x for x in source.body if isinstance(x, ast.ClassDef) and x.name == 'Window')
methods = [x for x in window.body if isinstance(x, ast.FunctionDef) and x.name in ('toggle_sidebar', 'set_sidebar_collapsed')]
ns = {'t': lambda s: s, 'Qt': SimpleNamespace(
    ArrowType=SimpleNamespace(RightArrow='right', LeftArrow='left'),
    ToolButtonStyle=SimpleNamespace(ToolButtonIconOnly='icon', ToolButtonTextBesideIcon='text'))}
exec(compile(ast.Module(body=methods, type_ignores=[]), '<sidebar>', 'exec'), ns)

class SidebarTests(unittest.TestCase):
    def test_toggle_preserves_items_and_persists_state(self):
        labels = ['Add game', 'Libraries', 'Logs', 'My games']
        items = [Mock() for _ in labels]
        owner = SimpleNamespace(sidebar=Mock(), sidebar_toggle=Mock(), nav_labels=labels,
                                nav=Mock(), settings=Mock())
        owner.nav.item.side_effect = items.__getitem__
        owner.set_sidebar_collapsed = lambda value: ns['set_sidebar_collapsed'](owner, value)
        owner.set_sidebar_collapsed(False)
        owner.sidebar.setFixedWidth.assert_called_with(226)
        for item, label in zip(items, labels): item.setText.assert_called_with(label)
        ns['toggle_sidebar'](owner)
        self.assertTrue(owner.sidebar_collapsed)
        owner.sidebar.setFixedWidth.assert_called_with(58)
        owner.sidebar_toggle.setArrowType.assert_called_with('right')
        for item in items: item.setText.assert_called_with('')
        owner.settings.setValue.assert_called_with('sidebar_collapsed', True)
        owner.settings.sync.assert_called_once()
        ns['toggle_sidebar'](owner)
        self.assertFalse(owner.sidebar_collapsed)
        owner.sidebar.setFixedWidth.assert_called_with(226)
        owner.sidebar_toggle.setArrowType.assert_called_with('left')
        for item, label in zip(items, labels): item.setText.assert_called_with(label)
        owner.settings.setValue.assert_called_with('sidebar_collapsed', False)
        owner.nav.setCurrentRow.assert_not_called()
        owner.nav.clear.assert_not_called()

if __name__ == '__main__': unittest.main(verbosity=2)
