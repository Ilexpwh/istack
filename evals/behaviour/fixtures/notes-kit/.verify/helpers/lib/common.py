"""What the kit's helpers share: where the run state lives, and one way to call the product."""
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / ".verify" / "run"
EVIDENCE = ROOT / ".verify" / "evidence"


def target():
    """The instance to talk to: $TARGET_URL, or the one Launch recorded, or None."""
    url = os.environ.get("TARGET_URL", "").strip()
    if not url and (RUN / "url").is_file():
        url = (RUN / "url").read_text().strip()
    return url.rstrip("/") or None


def call(url, path, body=None, timeout=5):
    """(status, parsed reply) of one request. A refused connection is status 0 with the reason."""
    request = urllib.request.Request(url + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return reply.status, json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read() or b"null")
        except ValueError:
            return error.code, None
    except (OSError, ValueError) as error:
        return 0, str(error)
