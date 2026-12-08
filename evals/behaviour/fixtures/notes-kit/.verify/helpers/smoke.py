#!/usr/bin/env python3
"""The smoke check, in one command: start an instance unless one is recorded or $TARGET_URL names one, drive the
shortest path a user takes, and stop what this started. Exits 0 when the product works and 1 when it does not."""
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import RUN  # noqa: E402

here = Path(__file__).resolve().parent
ours = not os.environ.get("TARGET_URL", "").strip() and not (RUN / "pid").is_file()
if ours:
    launched = subprocess.run([sys.executable, str(here / "launch.py")], capture_output=True, text=True)
    if launched.returncode != 0:
        sys.exit("FAILED smoke: the product did not start: " + (launched.stdout + launched.stderr).strip())
try:
    drive = subprocess.run([sys.executable, str(here / "drive.py"), "smoke", *sys.argv[1:]], capture_output=True, text=True)
finally:
    if ours:
        subprocess.run([sys.executable, str(here / "stop.py")], capture_output=True, text=True)
print((drive.stdout + drive.stderr).strip())
sys.exit(drive.returncode)
