# -*- coding: utf-8 -*-
# Compatibility module alias. Canonical implementation lives in src/naga_url_state/naga_report_parser.py.
from pathlib import Path
import importlib
import sys

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_impl = importlib.import_module("naga_url_state.naga_report_parser")
sys.modules[__name__] = _impl
