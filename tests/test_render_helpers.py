"""Fast checks for the renderer's pure helpers (no video files, no whisper model needed)."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "clipper"))


def load():
    pytest.importorskip("faster_whisper")
    spec = importlib.util.spec_from_file_location("mk", ROOT / "clipper" / "mk_live_short.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def words(*items):
    return [{"t": t, "s": s, "e": e, "end_mark": t.endswith(("?", "!"))} for t, s, e in items]


def test_mask_word_hides_swears_but_keeps_first_letter():
    mk = load()
    assert mk.mask_word("fucking") == "f******"
    assert mk.mask_word("hello") == "hello"


def test_pop_captions_show_each_word_only_when_spoken():
    mk = load()
    ev = mk.pop_captions(words(("WHAT", 1.0, 1.2), ("A", 1.25, 1.3), ("JUMP", 1.35, 1.8)), 10.0, 1000)
    assert len(ev) == 3                                   # one event per spoken word
    assert ev[0].startswith("Dialogue: 0,0:00:01.00")      # nothing before the first word
    assert "\\alpha&HFF&" in ev[0]                         # later words are hidden at first
    assert "\\c&H00FFFF&" in ev[2] and "JUMP" in ev[2]     # the spoken word is yellow


def test_pop_captions_break_on_pause_and_length():
    mk = load()
    ev = mk.pop_captions(words(("ONE", 0.0, 0.2), ("TWO", 2.0, 2.2)), 5.0, 1000)
    assert "TWO" not in ev[0]                              # a 1.8 s pause starts a new phrase


def test_side_bounds_keeps_crop_off_left_webcam():
    mk = load()
    lo, hi = mk.side_bounds("430:376:0:84", 911)
    assert lo == 430 and hi == 1920
    assert mk.side_bounds("none", 911) == (0, 1920)


def test_pan_expression_is_quoted_and_clamped():
    mk = load()
    expr = mk.pan_x([(0.0, 0.5), (2.0, 0.6)], 911, 430, 1920)
    assert expr.startswith("'max(430,min(1009,") and expr.endswith("'")
