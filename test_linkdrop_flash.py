"""Test actual flash methods with a deterministic GUI/timer double (no Qt needed)."""
import ast
import unittest
from pathlib import Path

# Extract just the methods to execute their production code without importing Qt.
source = ast.parse(Path(__file__).with_name('linkdrop.py').read_text(encoding='utf-8'))
box = next(n for n in source.body if isinstance(n, ast.ClassDef) and n.name == 'DropBox')
methods = [n for n in box.body if isinstance(n, ast.FunctionDef) and n.name in ('start_flash','advance_flash','end_flash')]
ns = {}
exec(compile(ast.Module(body=methods, type_ignores=[]), 'linkdrop.py:flash', 'exec'),ns)

class FakeTimer:
    def __init__(self, events): self.events=events; self.delay=None
    def stop(self): self.delay=None; self.events.append('stop')
    def start(self, ms): self.delay=ms; self.events.append(('timer',ms))

class FakeBox:
    start_flash=ns['start_flash']; advance_flash=ns['advance_flash']; end_flash=ns['end_flash']
    def __init__(self):
        self.events=[]; self.flash_timer=FakeTimer(self.events); self.flash_phase=-1
        self.flash=False; self.settings={'opacity':45}; self.opacity=.45
    def setWindowOpacity(self,v): self.opacity=v; self.events.append(('opacity',v))
    def repaint(self): self.events.append(('paint',self.flash))

class FlashTests(unittest.TestCase):
    def test_deferred_start_and_two_pulses(self):
        b=FakeBox(); b.start_flash(); self.assertEqual(b.flash_timer.delay,0)
        self.assertFalse(b.flash)
        for state,delay in [(True,450),(False,180),(True,750)]:
            b.advance_flash(); self.assertEqual(b.flash,state); self.assertEqual(b.flash_timer.delay,delay)
            self.assertEqual(b.events[-2:],[('paint',state),('timer',delay)])
            self.assertEqual(b.opacity,1)
        b.advance_flash(); self.assertFalse(b.flash); self.assertEqual(b.flash_phase,-1)
        self.assertEqual(b.opacity,.45); self.assertIsNone(b.flash_timer.delay)
    def test_repeat_restarts(self):
        b=FakeBox(); b.start_flash(); b.advance_flash(); b.advance_flash()
        b.start_flash(); self.assertEqual(b.flash_timer.delay,0)
        b.advance_flash(); self.assertTrue(b.flash); self.assertEqual(b.flash_timer.delay,450)
    def test_cancel_restores_latest_opacity(self):
        b=FakeBox(); b.start_flash(); b.advance_flash(); b.settings['opacity']=80
        b.end_flash(); self.assertFalse(b.flash); self.assertEqual(b.opacity,.8)
        self.assertIsNone(b.flash_timer.delay)

if __name__=='__main__': unittest.main()
