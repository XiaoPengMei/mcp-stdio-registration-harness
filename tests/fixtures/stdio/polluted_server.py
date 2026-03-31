from __future__ import annotations

import sys
import time


def main() -> int:
    sys.stdout.write("fixture-noise-before-initialize\n")
    sys.stdout.flush()
    time.sleep(1.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
