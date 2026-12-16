"""Keep dependency wheels, install locally, and optionally launch the GUI."""
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
if sys.version_info < (3, 10):
    raise SystemExit('Python 3.10 or newer required.')
try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    archive = BASE / 'dependencies'
    archive.mkdir(exist_ok=True)
    folder = tempfile.mkdtemp(prefix='wheels_', dir=archive)
    print(f'Retaining downloaded wheels in: {folder}', flush=True)
    subprocess.check_call([sys.executable, '-m', 'pip', 'download', '--only-binary=:all:', '--dest', folder, 'PySide6-Essentials>=6.5,<7'])
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--no-index', '--find-links', folder, 'PySide6-Essentials>=6.5,<7'])
    from PySide6.QtWidgets import QApplication
print('LinkDrop dependencies ready.')
if '--launch' in sys.argv:
    exe = Path(sys.executable)
    gui = exe.with_name('pythonw.exe')
    subprocess.Popen([str(gui if gui.is_file() else exe), str(BASE/'linkdrop.py')], cwd=BASE, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
