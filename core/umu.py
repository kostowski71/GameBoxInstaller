"""Find native UMU without modifying PATH or Lutris files."""
import os
import shutil
from pathlib import Path


def find_umu():
    system = shutil.which('umu-run')
    if system:
        return os.path.abspath(system)
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    candidate = data / 'lutris/runtime/umu/umu-run'
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return str(candidate.absolute())
    return None
