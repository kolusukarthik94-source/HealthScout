"""Run the isolated regression suite; never import the live application database."""
import subprocess
import sys
from pathlib import Path
if __name__ == '__main__':
    raise SystemExit(subprocess.call([sys.executable, '-m', 'pytest', 'tests/', '-q'],
                                    cwd=Path(__file__).resolve().parents[1]))
