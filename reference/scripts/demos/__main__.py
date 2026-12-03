"""Reproducible live demos of the platform's behaviors.

    python -m scripts.demos                 # run all
    python -m scripts.demos chaos ratelimit # run selected

Each demo is self-contained and uses the offline (SQLite + MockModel) path, so it
runs with just the core package (no server, no external services).
"""

from __future__ import annotations

import sys

from scripts.demos import chaos, cron, durable, ratelimit, reliability

DEMOS = {
    "durable": durable.run,
    "chaos": chaos.run,
    "ratelimit": ratelimit.run,
    "cron": cron.run,
    "reliability": reliability.run,
}


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    names = args or list(DEMOS)
    unknown = [n for n in names if n not in DEMOS]
    if unknown:
        print(f"unknown demo(s): {', '.join(unknown)}; choices: {', '.join(DEMOS)}",
              file=sys.stderr)
        return 2
    for name in names:
        print(f"\n{'=' * 72}\n# {name}\n{'=' * 72}")
        DEMOS[name]()
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
