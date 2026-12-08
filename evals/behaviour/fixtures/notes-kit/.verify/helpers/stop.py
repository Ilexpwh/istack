#!/usr/bin/env python3
"""Stop the one instance Launch recorded, by its process id, and remove its scratch state. Evidence stays."""
import os
import shutil
import signal
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import RUN  # noqa: E402

if not (RUN / "pid").is_file():
    shutil.rmtree(RUN, ignore_errors=True)
    sys.exit("nothing recorded in .verify/run: nothing to stop")
pid = int((RUN / "pid").read_text().strip())
try:
    os.kill(pid, signal.SIGTERM)
    for _ in range(50):
        os.kill(pid, 0)
        time.sleep(0.1)
    os.kill(pid, signal.SIGKILL)
except ProcessLookupError:
    pass
shutil.rmtree(RUN, ignore_errors=True)
print(f"stopped pid {pid}")
