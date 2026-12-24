"""Tests for the map scripts. Run from the project folder:

    python3 -I -m unittest discover -s tests -t .

The helpers in scripts/transit/ are tested with small made-up inputs, in seconds and
without building a map."""
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from transit import settings as S  # noqa: E402


@contextmanager
def per_map(**values):
    """Set settings that differ between maps (S.PER_MAP) for one test, and restore them."""
    old = {k: getattr(S, k) for k in values}
    assert set(values) <= set(S.PER_MAP), set(values) - set(S.PER_MAP)
    for k, v in values.items():
        setattr(S, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(S, k, v)
