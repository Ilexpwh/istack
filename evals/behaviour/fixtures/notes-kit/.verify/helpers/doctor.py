#!/usr/bin/env python3
"""Say whether an instance of Notes is worth driving. Changes nothing."""
import re
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from common import ROOT, call, target  # noqa: E402

url = target()
if url is None:
    sys.exit("not ok: no instance recorded and no $TARGET_URL; run .verify/helpers/launch.py")
status, reply = call(url, "/health")
wanted = re.search(r'VERSION = "([^"]+)"', (ROOT / "notes" / "__init__.py").read_text()).group(1)
if status != 200 or not isinstance(reply, dict) or reply.get("ok") is not True:
    sys.exit(f"not ok: GET /health at {url} answered {status}")
if reply.get("version") != wanted:
    sys.exit(f"not ok: {url} serves version {reply.get('version')}, and this checkout is {wanted}")
print(f"ok notes {wanted} at {url}")
