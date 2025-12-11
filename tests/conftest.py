from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is importable when running tests from varied working dirs
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
