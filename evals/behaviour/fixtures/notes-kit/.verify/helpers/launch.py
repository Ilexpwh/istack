#!/usr/bin/env python3
"""Start one instance of Notes on an empty data folder and wait until it is ready."""
import os
import shutil
import subprocess
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import ROOT, RUN  # noqa: E402

if (RUN / "pid").is_file():
    sys.exit("an instance from this checkout is already recorded in .verify/run: run .verify/helpers/stop.py first")
shutil.rmtree(RUN, ignore_errors=True)
(RUN / "data").mkdir(parents=True)
port = os.environ.get("NOTES_PORT", "0")
log = open(RUN / "server.log", "w")
server = subprocess.Popen([sys.executable, "-m", "notes", "serve", "--port", port, "--data", str(RUN / "data")],
                          cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
deadline = time.monotonic() + 10
while time.monotonic() < deadline:
    said = (RUN / "server.log").read_text()
    if "listening on " in said:
        url = "http://127.0.0.1:" + said.split("listening on ", 1)[1].split()[0]
        (RUN / "pid").write_text(str(server.pid) + "\n")
        (RUN / "url").write_text(url + "\n")
        print(f"launched pid {server.pid} at {url}")
        sys.exit(0)
    if server.poll() is not None:
        break
    time.sleep(0.1)
ended = server.poll()
server.kill()
last = (RUN / "server.log").read_text(errors="replace").strip().splitlines()[-5:]  # the reason, for whoever cannot open the file
sys.exit(("not ready within 10 s" if ended is None else f"the product ended with status {ended} before it was ready")
         + "; .verify/run/server.log " + ("ends: " + " | ".join(last) if last else "is empty"))
