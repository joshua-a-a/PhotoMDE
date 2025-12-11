from __future__ import annotations

import os
import sys

os.environ.setdefault("PYTHONWAPP", "1")
os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = sys.stdout

from photomde import run_app


def main() -> None:
    print("=" * 80)
    print("PHOTOMDE v2.0")
    print("=" * 80)
    print("=" * 80)
    run_app()


if __name__ == "__main__":
    main()
