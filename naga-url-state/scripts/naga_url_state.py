# -*- coding: utf-8 -*-
# Compatibility package shim. Canonical implementation lives in C:/Users/walki/projects/naga-url-state/naga-url-state/src/naga_url_state.
from pathlib import Path
import sys

_SRC_PKG = Path(r"C:/Users/walki/projects/naga-url-state/naga-url-state/src/naga_url_state")
_SRC_ROOT = _SRC_PKG.parent
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

# Make this legacy single-file module behave like the canonical package so
# imports such as `from naga_url_state.tenhou_parser import ...` resolve.
__path__ = [str(_SRC_PKG)]
__package__ = __name__

_init = _SRC_PKG / "__init__.py"
exec(compile(_init.read_text(encoding="utf-8"), str(_init), "exec"), globals())

if __name__ == "__main__":
    raise SystemExit(main())
