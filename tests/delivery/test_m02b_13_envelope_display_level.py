# tests/delivery/test_m02b_13_envelope_display_level.py — M02B-13 (D4).
#
# EMIT-SCHEMA-2 §9: the closed display vocabulary is `off < banner < render <
# envelope`; §15 D4: `envelope` is the fourth level and its config schema row
# must exist so `gen_config.py --check` is green. The level is operator-only
# (N1, never in the carrier); the E5 renderer is out of scope here.
from __future__ import annotations

import os
import subprocess
import sys

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))  # tests/delivery -> repo root
if os.path.dirname(PKG_ROOT) not in sys.path:
    sys.path.insert(0, os.path.dirname(PKG_ROOT))

from hermes_router import pre_render
from hermes_router.core import schema as S


def test_enum_is_the_ordered_four_level_vocabulary():
    assert pre_render.DISPLAY_LEVELS == ("off", "banner", "render", "envelope")
    assert pre_render.RENDER_DISPLAY_MODES is pre_render.DISPLAY_LEVELS
    for mode in ("off", "banner", "render", "envelope"):
        assert pre_render.DISPLAY_LEVELS.count(mode) == 1
    for retired in ("pointer", "parallel"):
        assert retired not in pre_render.DISPLAY_LEVELS


def test_every_level_is_accepted_by_the_reader(monkeypatch):
    for mode in pre_render.DISPLAY_LEVELS:
        monkeypatch.setattr(pre_render, "_section",
                            lambda m=mode: {"render_display": m})
        assert pre_render.render_display() == mode
        assert pre_render.lane_level("uncensored") == mode
    monkeypatch.setattr(pre_render, "_section",
                        lambda: {"render_display": "bogus"})
    assert pre_render.render_display() == "off"


def test_level_int_round_trip():
    for n, level in enumerate(("off", "banner", "render", "envelope")):
        assert pre_render.display_level_to_int(level) == n
        assert pre_render.display_level_from_int(n) == level
    assert pre_render.display_level_to_int("BANNER") == 1
    assert pre_render.display_level_to_int("unknown") == 0
    assert pre_render.display_level_to_int(None) == 0
    assert pre_render.display_level_from_int(4) == "off"
    assert pre_render.display_level_from_int(-1) == "off"
    assert pre_render.display_level_from_int("junk") == "off"


def test_schema_row_exists_with_str_off_default():
    rows = {k.path: k for k in S.SCHEMA}
    row = rows["render_display"]
    assert row.type is str
    assert row.default == "off"
    # the other three lane display knobs share the row shape
    for path in ("decision_advisory_display", "frontier_consult_display",
                 "audit_anticipate_display"):
        assert rows[path].type is str
        assert rows[path].default == "off"


def test_generated_config_example_has_render_display_row():
    example = os.path.join(PKG_ROOT, "config.example.yaml")
    with open(example, encoding="utf-8") as fh:
        text = fh.read()
    assert "render_display:" in text


def test_gen_config_check_is_green():
    """The check `gen_config.py --check` runs is rc 0 in-repo (in-process:
    tests/conftest.py blocks subprocess.run in tests)."""
    import importlib.util
    gen_path = os.path.join(PKG_ROOT, "scripts", "gen_config.py")
    spec = importlib.util.spec_from_file_location("gen_config_under_test_m02b13",
                                                  gen_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.check(mod.load_schema()) == 0
