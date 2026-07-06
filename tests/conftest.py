"""Test configuration.

``pyproject.toml`` sets ``pythonpath = ["src"]`` so ``import ableton_ai`` works
without an install. This file adds it defensively for direct ``python`` runs of
individual test files, and keeps a home for shared fixtures.
"""

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
