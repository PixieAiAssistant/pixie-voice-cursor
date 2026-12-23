"""Common test setup: agent/ on sys.path, config.json redirected to a temp file.

Every test module imports this FIRST. Nothing here touches the real agent/config.json or the network.
"""

from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent.parent
if str(AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_DIR))

TMP_ROOT = Path(tempfile.mkdtemp(prefix="pixie_tests_"))
atexit.register(shutil.rmtree, TMP_ROOT, ignore_errors=True)

os.environ.pop("GEMINI_API_KEY", None)
os.environ["PIXIE_MEMORY_DIR"] = str(TMP_ROOT / "memory")

import config_loader  # noqa: E402

config_loader.CONFIG_PATH = TMP_ROOT / "config.json"


def tmpdir(name: str) -> Path:
    path = Path(tempfile.mkdtemp(prefix=name + "_", dir=TMP_ROOT))
    return path
