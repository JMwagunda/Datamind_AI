from pathlib import Path
import os
import runpy
import sys


ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"

if __name__ == "__main__":
    os.chdir(BACKEND_DIR)
    sys.path.insert(0, str(BACKEND_DIR))
    runpy.run_path(str(BACKEND_DIR / "main.py"), run_name="__main__")
