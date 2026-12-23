"""M29 · F9 — profile identity has an explicit source.

The old profile-name derivation string-split a path; on a shared install no
path contains `profiles/<name>`. `HERMES_PROFILE` is the explicit source; the
old derivation stays as the fallback so fleet behaviour is unchanged when it
is unset. The per-agent spend cap that once keyed on this identity was retired
in 6.33.0; the identity itself is still used by the lane frame/material
resolution (`instinct_frame._profile_name`).
"""
import pytest

from hermes_router import instinct_frame


@pytest.fixture()
def home(monkeypatch):
    """Pin the resolved Hermes home for the fallback path."""
    def _set(path):
        monkeypatch.setenv("HERMES_HOME", path)
        return path
    return _set


def test_explicit_identity_wins_over_path(monkeypatch, home):
    home("/srv/shared/.hermes")          # path names the home, not the agent
    monkeypatch.setenv("HERMES_PROFILE", "shared-agent")
    assert instinct_frame._profile_name() == "shared-agent"


def test_path_derivation_still_answers_when_unset(monkeypatch, home):
    home("/srv/profiles/alpha")
    monkeypatch.delenv("HERMES_PROFILE", raising=False)
    assert instinct_frame._profile_name() == "alpha"


def test_separator_value_is_not_a_profile_name(monkeypatch, home):
    home("/srv/profiles/alpha")
    monkeypatch.setenv("HERMES_PROFILE", "srv/profiles/beta")
    assert instinct_frame._profile_name() == "alpha", \
        "a path fragment was accepted as the profile name"
