"""Allow `python -m modelaudit_core` invocation."""

from modelaudit_core.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
