"""M02B-07 (D1) — kernel/state/skills_index.py unit tests.

EMIT-SCHEMA-2 §3.1: card.procedures = the profile's skill names, sorted, one
per line, capped at 40 names or 1200 chars (whichever binds first); §3 C4: the
context builder never raises — a missing skills dir is an empty result.
"""
from __future__ import annotations

import os
import sys

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PLUGIN_DIR, PARENT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hermes_router.kernel.state import skills_index as si  # noqa: E402


def _write_skill(root, rel_dir, frontmatter=None, body="", filename="SKILL.md"):
    d = root / rel_dir
    d.mkdir(parents=True, exist_ok=True)
    text = body
    if frontmatter is not None:
        text = "---\n" + frontmatter + "\n---\n" + body
    (d / filename).write_text(text, encoding="utf-8")
    return d / filename


def test_sorted_one_per_line_deduped(tmp_path):
    for name in ("zeta-skill", "alpha-skill", "mid-skill", "alpha-skill"):
        _write_skill(tmp_path, "g/%s-%d" % (name, abs(hash(name)) % 1000),
                     "name: %s\ndescription: d" % name)
    out = si.skill_index(tmp_path)
    assert out.splitlines() == ["alpha-skill", "mid-skill", "zeta-skill"]
    assert si.skill_names(tmp_path) == ["alpha-skill", "mid-skill", "zeta-skill"]


def test_frontmatter_name_honoured_else_directory_name(tmp_path):
    _write_skill(tmp_path, "devops/something.disabled",
                 "name: real-name\ndescription: x")
    _write_skill(tmp_path, "general/no-frontmatter", None, body="# body\n")
    _write_skill(tmp_path, "general/no-name-key",
                 "description: only a description")
    _write_skill(tmp_path, "general/quoted-name", 'name: "quoted-skill"')
    assert si.skill_names(tmp_path) == [
        "no-frontmatter", "no-name-key", "quoted-skill", "real-name"]


def test_body_name_line_never_used(tmp_path):
    _write_skill(tmp_path, "general/body-case",
                 "description: d", body="name: body-should-not-win\n")
    assert si.skill_names(tmp_path) == ["body-case"]


def test_missing_dir_is_empty_never_raises(tmp_path):
    missing = tmp_path / "nope" / "skills"
    assert si.skill_names(missing) == []
    assert si.skill_index(missing) == ""
    assert si.skill_names(str(missing)) == []
    assert si.skill_index(None) == ""
    # a file path is not a skills dir either
    f = tmp_path / "file.txt"
    f.write_text("x")
    assert si.skill_index(f) == ""


def test_empty_skills_dir_is_empty(tmp_path):
    assert si.skill_index(tmp_path) == ""
    assert si.skill_names(tmp_path) == []


def test_name_cap_binds_at_40(tmp_path):
    for i in range(45):
        _write_skill(tmp_path, "general/skill-%02d" % i,
                     "name: skill-%02d" % i)
    names = si.skill_names(tmp_path)
    assert len(names) == si.SKILL_NAME_CAP == 40
    assert names == sorted(names)
    assert names[0] == "skill-00" and names[-1] == "skill-39"
    text = si.skill_index(tmp_path)
    assert len(text.splitlines()) == 40
    assert len(text) <= si.SKILL_CHAR_CAP


def test_char_cap_binds_before_40_names(tmp_path):
    # 60-char names: 19 fit (19*60 + 18 = 1158); the 20th would make 1219.
    for i in range(30):
        nm = ("s%02d" % i) + "x" * 57
        _write_skill(tmp_path, "general/d%02d" % i, "name: %s" % nm)
    names = si.skill_names(tmp_path)
    assert len(names) == 19 and len(names) < si.SKILL_NAME_CAP
    assert len("\n".join(names)) == 1158 <= si.SKILL_CHAR_CAP
    assert len("\n".join(names + [names[-1]])) > si.SKILL_CHAR_CAP
    text = si.skill_index(tmp_path)
    assert len(text) == 1158
    assert len(text.splitlines()) == 19


def test_a_single_oversized_name_yields_empty(tmp_path):
    _write_skill(tmp_path, "general/big", "name: " + "y" * 1300)
    assert si.skill_index(tmp_path) == ""
    assert si.skill_names(tmp_path) == []


def test_no_path_leakage(tmp_path):
    _write_skill(tmp_path, "devops/a.disabled",
                 "name: clean-name\ndescription: describes a thing")
    # a hostile frontmatter name carrying a path falls back to the dir name
    _write_skill(tmp_path, "general/fallback-dir", "name: /etc/passwd")
    text = si.skill_index(tmp_path)
    assert text == "clean-name\nfallback-dir"
    assert "/" not in text
    assert os.sep not in text
    assert str(tmp_path) not in text
    assert "SKILL.md" not in text
    assert "describes" not in text
    assert "description" not in text
    for name in si.skill_names(tmp_path):
        assert "/" not in name and "\\" not in name
