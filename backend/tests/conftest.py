"""Shared test setup: import path and an isolated on-disk store."""

import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Keep test runs out of the developer's real data directory.
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="invenio-tests-")
