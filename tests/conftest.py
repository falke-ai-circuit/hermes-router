"""conftest — importable plugin package for tests (package has __init__.py).

Tests import the plugin as a PACKAGE (`import hermes_router`) so all
modules share one namespace (Trap 5: bare `import state` vs
`from hermes_router import state` would create two module objects with
diverging mutable state). PLUGIN_DIR alone is NOT enough for the package
import — the PARENT dir (plugins/) must be on sys.path too.

v3.0.0: the Hermes runtime (/opt/hermes — hermes_cli, hermes_constants,
agent.*) is added to sys.path GUARDED (only when resolvable on disk and not
already importable) so monkeypatch targets like `hermes_cli.config.load_config`
resolve in dev-container test runs. Outside a Hermes checkout the insert is
skipped silently — the suite stays green wherever the plugin is deployed.
"""
import os
import sys

import pytest

PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PARENT_DIR = os.path.dirname(PLUGIN_DIR)
for _p in (PARENT_DIR, PLUGIN_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:  # hermes_cli needed only by tests that monkeypatch config loading
    import hermes_cli  # noqa: F401
except ImportError:
    _HERMES_RUNTIME = "/opt/hermes"
    if os.path.isdir(os.path.join(_HERMES_RUNTIME, "hermes_cli")) and _HERMES_RUNTIME not in sys.path:
        sys.path.insert(0, _HERMES_RUNTIME)


@pytest.fixture(autouse=True)
def _isolate_banner_turn_records():
    """Per-(session, turn) banner records are TURN state.

    Tests reuse the same session ids and never advance the live turn counter,
    so a record emitted by one test would suppress the banner in the next one
    (the failure set passes in isolation and reds in sequence — order, not
    product). Clearing the record per test restores the isolation the park
    store already gets from its own fixtures.
    """
    try:
        from hermes_router.features.banners import turn_record

        turn_record.reset()
    except Exception:  # noqa: BLE001 — a missing module must not break the suite
        pass
    yield
    try:
        from hermes_router.features.banners import turn_record

        turn_record.reset()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture(autouse=True)
def _isolate_pending_turns():
    """M35-04: the provenance registry arms a turn at PRE and closes it at the
    delivery edge / deadline sweeper. A test that drives `on_llm_request`
    without a POST edge would leave an armed turn behind, and the sweeper would
    write its `skipped` row INTO A LATER TEST's patched ledger (or, worse, into
    the live one once the patch is undone). Clear it per test."""
    try:
        from hermes_router.core import turn_provenance as _tp

        _tp.reset_pending_for_tests()
    except Exception:  # noqa: BLE001 — a missing module must not break the suite
        pass
    yield
    try:
        from hermes_router.core import turn_provenance as _tp

        _tp.reset_pending_for_tests()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture(autouse=True)
def _drain_deferred_intent_workers(_hermes_aux_no_network, _aux_hermes_adapter,
                                   _zero_network_guard):
    """M41-11: the POST judgement runs on a worker that may outlive its turn.

    That is the design in production; in a test PROCESS a late worker's aux call
    lands in the NEXT test's patched transport — measured as a cross-test red in
    the routing suite (test_aux_raw_call_retry_then_breaker saw 3 transport
    calls instead of 2) and, once, as a real socket connect recorded by
    `_zero_network_guard` (a worker that reached the transport after the test's
    monkeypatch had been undone).

    The three fixtures in the signature are NOT decoration: declaring them makes
    this fixture set up AFTER them and therefore tear down BEFORE them, so the
    drain happens while the no-egress stubs are still installed. Without that
    ordering the drain itself is what lets the worker reach the real endpoint.
    """
    yield
    try:
        from hermes_router.features.detection import deferred_intent as _di

        _di.drain(10.0)
        _di.clear()
    except Exception:  # noqa: BLE001 — hygiene must never fail a test
        pass


@pytest.fixture(autouse=True)
def _isolate_daily_spend(monkeypatch, tmp_path):
    """The suite must not depend on how much this profile has ACTUALLY spent
    today. `cap_check` reads the live spend ledger, so once the real number
    crosses `daily_cap_usd` every consult returns ("cap_blocked", …) and ~42
    envelope/consult tests go red for a reason that has nothing to do with the
    code under test (live 2026-10-21: conductor at $2.0009 of $2.00, 42 red).
    Tests that exercise the cap patch `today_spend` themselves and win."""
    from hermes_router import anchor_chain
    from hermes_router.core import routing_caps
    # Redirect the STORAGE, never the arithmetic: capping tests must still be
    # able to record spend and assert a denial, while an unrelated envelope test
    # must not inherit whatever this profile has really spent today.
    lp = str(tmp_path / "anchor-spend-test.json")
    monkeypatch.setattr(anchor_chain, "_LEDGER_PATH_OVERRIDE", lp)
    cp = str(tmp_path / "routing-caps-test.json")
    monkeypatch.setattr(routing_caps, "_STATE_PATH_OVERRIDE", cp)


@pytest.fixture(autouse=True)
def _reset_decision_lane_caches():
    """DECISION-1(e): `decision._OPTION_SETS` is a process-level TTL cache
    (option-set signature -> fire time) sitting beside `_RESCAN_SIGS`. Without
    a per-test reset, a test that fires the same PRE option set twice in one
    session is suppressed by a PREVIOUS test's fire — order-dependent reds that
    look like regressions. Production keeps the cache warm; tests start cold.
    """
    try:
        from hermes_router import decision as _d

        _d._OPTION_SETS.clear()
    except Exception:  # noqa: BLE001 — fixture must never fail a test
        pass
    yield


@pytest.fixture(autouse=True)
def _isolate_pending_audit_verdicts():
    """R37-1: the folded POST stashes its verdict whenever the consult could
    not deliver a text revision (`revised_response: null`) — that is the
    designed next-turn ride. `eligible()` then reports
    `audit_verdict_pending` for the same session, so a test that drives
    `audit_gate` on a shared SID would silently stop consulting in the NEXT
    test. Clear the pending slot around every case: the behaviour is correct,
    the leak between cases is not."""
    try:
        from hermes_router import completion_audit as _ca

        with _ca._PENDING_LOCK:
            _ca._PENDING.clear()
        yield
        with _ca._PENDING_LOCK:
            _ca._PENDING.clear()
    except Exception:  # noqa: BLE001 — isolation must never fail a test
        yield


@pytest.fixture(autouse=True)
def _two_vote_gate_bypass():
    """R33-D5: the two-vote confirm gate is DELETED — nothing to bypass.
    Kept as a no-op autouse fixture so legacy batteries that assumed the
    gate keep running unchanged."""
    return


@pytest.fixture(autouse=True)
def _pre_impact_gate_open(monkeypatch, request):
    """R42 Unit 2 made PRE impact-gated: `route_complex` alone no longer fires
    the orientation consult — the ask must also carry consequence signals or
    be explicitly multi-step. Most routing/decision-lane tests are about
    cooldown, precedence and one-consult-per-turn mechanics, and their fixture
    asks are deliberately plain; without this they would all go red for a
    reason unrelated to the code under test.

    The gate itself is pinned by tests/higher_self/test_r42_decouple_post_from_pre.py
    and any test named for it, which opt out here.
    """
    nodeid = request.node.nodeid
    if "r42" in nodeid or "impact_gate" in nodeid:
        yield
        return
    try:
        from hermes_router import complexity as _cx

        monkeypatch.setattr(_cx, "pre_impact_gate",
                            lambda text, signals=None: (True, "fixture"),
                            raising=False)
    except Exception:  # noqa: BLE001 — fixture must never fail a test
        pass
    yield


@pytest.fixture(autouse=True)
def _zero_network_guard(monkeypatch, request):
    """v3.6.0 zero-network suite guard (Goran-direct stress phase, 2026-09-07):
    NO test may make an outbound network call. Two layers:

    1. Model-provider credential env vars are REMOVED for the duration of each
       test — the plugin's key-resolution seams (router._read_key,
       semantic_classifier._resolve_key, anchor_exec._resolve_key) then fail
       closed to "" and every un-mocked LLM path fail-opens to pass-through
       without paying a 25s timeout. Root-caused 2026-09-07: the gateway env
       exports NOUS_API_KEY; pytest children inherited it, so un-mocked POST
       paths fired REAL aux calls to the nous inference API (live-caught:
       test_loop_guard flake + 541s suite runtime from 25s curl timeouts).
    2. outbound socket connects + curl subprocess spawns raise immediately —
       a hard tripwire: any future test that regresses into network I/O fails
       LOUDLY at the call site instead of silently burning provider tokens.

    Test-infra only — production key resolution and egress are untouched.
    Scoped to model-provider keys: BROWSERBASE/TELEGRAM/DISCORD/etc. are NOT
    LLM lanes and stay alone.
    """
    _MODEL_KEY_ENV_VARS = (
        "MINIMAX_API_KEY", "VENICE_API_KEY", "OPENROUTER_API_KEY",
        "NOUS_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
        # M56 (2026-12-02): the decision lane now resolves its bearer through
        # `decision._lane_key`, which reads the profile `.env` beside the
        # resolved config — not just os.environ. That made a key this guard had
        # never had to strip reachable: measured `_lane_key("D3_KEY_MISSING",
        # "TYPESAFE_API_KEY")` returned a REAL 108-char live credential from
        # /opt/data/.env during `test_jev_native_missing_key_fail_open`, so the
        # turn took the native branch and the socket tripwire fired on
        # api.typesafe.ai:443. Strip it (and the shim-local alias) here: a test
        # asking for the missing-key path must not be handed ambient profile
        # state. Production key resolution is untouched — this is test-infra.
        "TYPESAFE_API_KEY", "SHIM_API_KEY",
    )
    for _var in _MODEL_KEY_ENV_VARS:
        monkeypatch.delenv(_var, raising=False)

    import socket as _socket
    import subprocess as _subprocess

    _calls: list = []

    def _blocked_socket(*args, **kwargs):  # noqa: ANN002, ANN003
        _calls.append(("socket", args))
        raise AssertionError(
            "TEST EGRESS BLOCKED: outbound socket.connect attempted during a "
            "test (%r) — the suite is zero-network by directive; mock the "
            "provider seam instead (see conftest._zero_network_guard)" % (args,))

    def _blocked_subprocess_run(*args, **kwargs):  # noqa: ANN002, ANN003
        argv = args[0] if args else kwargs.get("args", ())
        _calls.append(("subprocess", argv))
        raise AssertionError(
            "TEST EGRESS BLOCKED: subprocess.run attempted during a test "
            "(argv head: %r) — curl-backed provider lanes must be mocked in "
            "tests (see conftest._zero_network_guard)" % (list(argv)[:3] if argv else (),))

    monkeypatch.setattr(_socket.socket, "connect", _blocked_socket, raising=True)
    monkeypatch.setattr(_socket, "create_connection", _blocked_socket, raising=True)
    if request.node.get_closest_marker("local_exec") is not None:
        # local_exec: the test runs a LOCAL, network-free process (e.g.
        # scripts/install.sh — file copy only). The guard's subject is EGRESS,
        # so sockets stay blocked above; only the blanket subprocess ban is
        # lifted, and only for tests that say so explicitly.
        pass
    else:
        monkeypatch.setattr(_subprocess, "run", _blocked_subprocess_run, raising=True)

    # R10/R10b: the provider-catalog seam (provider_prices
    # .provider_catalog_entries — the lane-scoped single fetch path) is a
    # curl-backed provider lane — default tests to an empty catalog
    # (fail-open) so declared-path flows never reach live egress. Tests of
    # catalog resolution override this seam explicitly.
    try:
        import hermes_router.provider_prices as _pp

        monkeypatch.setattr(_pp, "provider_catalog_entries",
                            lambda lane: (), raising=True)
        monkeypatch.setattr(_pp, "provider_catalog_ids",
                            lambda lane="uncensored": (), raising=True)
    except ImportError:
        pass

    yield
    # introspection hook for the zero-network proof test
    assert not _calls, "egress attempts recorded: %r" % (_calls[:5],)


@pytest.fixture(autouse=True)
def _isolate_canonical_ledger(tmp_path, monkeypatch):
    """v3.1.0: point the canonical-event ledger, its state.db seam, and the
    render inbox at test-scoped paths so suite runs never read/write the live
    profile hermes home (hermes-router-canonical.jsonl,
    uncensored-router-renders.jsonl) or the real state.db. Path-function
    patches only — no sys.modules injection (a fake hermes_constants leaks
    into hermes_cli.config / persona_card import chains)."""
    try:
        import hermes_router.core.canonical as _canon
    except ImportError:
        yield
        return
    sidecar = tmp_path / "v310-canonical-home" / "hermes-router-canonical.jsonl"
    inbox = tmp_path / "v310-canonical-home" / "uncensored-router-renders.jsonl"
    recon = tmp_path / "v310-canonical-home" / "hermes-router-reconciled.json"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    _canon.clear_for_tests()
    monkeypatch.setattr(_canon, "_store_path", lambda: str(sidecar))
    from hermes_router import render_inbox as _rinbox
    monkeypatch.setattr(_rinbox, "_inbox_path", lambda: str(inbox))
    # v3.2.3: the persistent reconcile-consume sidecar is test-isolated too,
    # and both consume layers reset per test (no cross-test marker bleed).
    monkeypatch.setattr(_rinbox, "_reconciled_path", lambda: str(recon))
    _rinbox.clear_consumed_for_tests()
    db = tmp_path / "v310-canonical-state.db"
    import sqlite3 as _sqlite3
    conn = _sqlite3.connect(str(db))
    conn.execute(
        "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " session_id TEXT, role TEXT, content TEXT, timestamp REAL,"
        " api_content TEXT)")
    conn.commit()
    conn.close()
    monkeypatch.setattr(_canon, "_state_db_path", lambda: str(db))
    yield
    _canon.clear_for_tests()
    _rinbox.clear_consumed_for_tests()

@pytest.fixture(autouse=True)
def _flinch_reason_no_aux(monkeypatch):
    """Goran ruling 2026-09-08 gate: default tests to fail-open (route).
    The reason classifier is an AUX lane - tests that exercise the POST
    route path must not pay aux latency or egress. Tests of the gate itself
    override this patch explicitly (see test_flinch_reason_gate.py)."""
    try:
        import hermes_router.flinch_reason as _fr

        monkeypatch.setattr(_fr, "classify_flinch_reason",
                            lambda ask, ref: None)
    except ImportError:
        pass
    yield


@pytest.fixture(autouse=True)
def _hermes_aux_no_network(monkeypatch):
    """aux_source=hermes (live configs since 2026-09-08) resolves through
    agent.auxiliary_client — which reads the REAL profile config and would
    dial the real provider. Default tests to a no-client stub (fail-open);
    tests of the hermes path override explicitly."""
    try:
        import agent.auxiliary_client as _ac

        monkeypatch.setattr(_ac, "get_text_auxiliary_client",
                            lambda task="": (None, None), raising=False)
    except ImportError:
        pass
    # cfg-less aux reads default to legacy in tests (live config may say
    # aux_source: hermes) - legacy-seam tests then behave as authored.
    try:
        import hermes_router.semantic_classifier as _sc

        monkeypatch.setattr(_sc, "_classification_cfg",
                            lambda cfg=None: cfg if cfg is not None else {"aux_source": "legacy"},
                            raising=False)
    except ImportError:
        pass
    yield


@pytest.fixture(autouse=True)
def _aux_hermes_adapter(monkeypatch):
    """2026-09-08: the aux lane is Hermes-only (no legacy curl seam). Tests
    that patch sc._post_chat / sc.subprocess.run to simulate the aux
    transport keep working: route the Hermes dispatch through _post_chat so
    existing test doubles stay authoritative."""
    import hermes_router.semantic_classifier as _sc

    if not hasattr(_sc, "_original_hermes_aux"):
        _sc._original_hermes_aux = _sc._hermes_aux_call
    _prod_post_chat = _sc._post_chat

    def _dispatch(payload_json, timeout):
        # Only route through _post_chat when the TEST has overridden the
        # transport seam (sc._post_chat). Otherwise fail-open, no egress.
        if _sc._post_chat is _prod_post_chat:
            return None
        return _sc._post_chat("", "", payload_json, timeout)

    monkeypatch.setattr(_sc, "_hermes_aux_call", _dispatch, raising=True)
    yield

@pytest.fixture(autouse=True)
def _isolate_router_config(monkeypatch, request):
    """Pin router config knobs to defaults (banner OFF, higher-self OFF,
    empty complexity) unless the test requests live-config via the
    `live_router_config` marker. Root cause fixed (2026-09-09): fleet config
    (debug_banner:2, pre_mode/audit_mode enabled) leaked into unit tests via
    _banner_section()/load_config + the _LAST_GOOD_SECTION cache."""
    from hermes_router import debug_banner as _dbg
    from hermes_router import provenance_footer as _pf
    from hermes_router import frames as _frames  # R8h: rule injection lives here
    from hermes_router import router_core as _rc
    from hermes_router import persona_card as _pcard

    marker = request.node.get_closest_marker("live_router_config")
    if marker:
        yield
        return

    def _empty_section():
        # R8c (2026-09-13): the CODE default for debug_banner is now L1, so
        # an empty section no longer means OFF. Suite isolation still wants
        # the banner silent unless a test opts in — pin the explicit 0.
        return {"debug_banner": 0}

    monkeypatch.setattr(_dbg, "_banner_section", _empty_section, raising=True)
    # R34-12: `decision.frame` crosses from the canonical reader as a
    # single-key overlay. Pin it EMPTY in isolation so the live profile
    # config (decision.frame: execution) does not leak into unit tests.
    try:
        from hermes_router import decision_midturn as _dmt

        monkeypatch.setattr(_dmt, "_frame_overlay", lambda: "", raising=True)
    except Exception:  # noqa: BLE001 — isolation must never break collection
        pass
    monkeypatch.setattr(_dbg, "_LAST_GOOD_SECTION", {}, raising=False)
    monkeypatch.setattr(_rc, "_complexity_cfg", lambda: {}, raising=True)
    monkeypatch.setattr(_pf, "higher_self_rule_enabled", lambda: False, raising=True)
    # R8h: injection now dispatches through frames.py — pin BOTH bindings so
    # the legacy pf re-export and the live frames import are both silenced.
    monkeypatch.setattr(_frames, "higher_self_rule_enabled", lambda: False, raising=True)
    # 2026-09-09 leak fix: fleet config sets provenance_footer: true, which
    # appended live footers to every exact-delivery assertion (45 failures).
    # Same isolation class as the debug_banner/higher-self pins above.
    monkeypatch.setattr(_pf, "provenance_footer_enabled", lambda: False, raising=True)
    # 2026-09-09 router-tuning knobs: pin to legacy behavior unless the test
    # enables them explicitly (same isolation class as the pins above).
    monkeypatch.setattr(_pcard, "persona_card_chars_budget", lambda: 0, raising=True)
    monkeypatch.setattr(_rc, "pre_cooldown_seconds", lambda: 0, raising=True)
    monkeypatch.setattr(_rc, "post_audit_min_turns", lambda: 1, raising=True)
    # M41-11: the POST judgement's async lane is pinned OFF for the suite.
    # Budget 0 = the pre-M41-11 INLINE read (documented kill switch), so no
    # worker thread exists to outlive a test — a deferred worker's aux call
    # otherwise lands in the NEXT test's transport (measured: two cross-test reds
    # and one real socket connect the zero-network guard caught). Tests of the
    # async lane set their own budget (tests/features/test_m41_11_async_intent.py).
    try:
        from hermes_router.features.detection import deferred_intent as _di

        monkeypatch.setattr(_di, "budget_ms", lambda: 0, raising=True)
    except Exception:  # noqa: BLE001 — isolation must never break collection
        pass
    # R16 (2026-09-22): consult cooldown pinned to legacy behavior (0=off)
    # suite-wide unless a test enables it (same isolation class as above).
    monkeypatch.setattr(_rc, "consult_cooldown_turns", lambda: 0, raising=True)
    # R34-19: the PRE->POST pairing store is module-level and TTL'd at 300s,
    # while the suite runs in ~4 minutes — so a PRE recorded by one test was
    # still live for every test after it, handing later POSTs a PRE they never
    # had (41 order-dependent failures, each passing in isolation). Same
    # isolation class as the pins above: every test starts with no pairing.
    # §2a self-declaration recall is the SAME class: keyed on
    # (session_id, stripped-body hash), so a declaration stored by one test is
    # recalled by an unrelated later test that reuses a session id and an
    # identical body string — and that turn routes when it must not.
    try:
        from hermes_router.core import state as _st
        _st._PRE_ADVISORY.clear()
    except Exception:  # noqa: BLE001 — store absent => nothing to isolate
        pass
    try:
        from hermes_router.gate import orchestration as _orch
        _orch._reset_declaration_state()
    except Exception:  # noqa: BLE001 — cache absent => nothing to isolate
        pass
    yield
    _dbg._LAST_GOOD_SECTION.clear()
    try:
        from hermes_router.gate import orchestration as _orch
        _orch._reset_declaration_state()
    except Exception:  # noqa: BLE001
        pass
    try:
        _st._PRE_ADVISORY.clear()
    except Exception:  # noqa: BLE001
        pass

@pytest.fixture(autouse=True)
def _legacy_lane_not_superseded(monkeypatch, request):
    """The fleet's live config is not part of a test.

    Arming the decision reflex on the real profiles turned 24 legacy-lane tests red, because
    the midturn lane asks the live profile config whether the reflex has superseded it. A
    test that asserts legacy behaviour must not depend on which shape production happens to
    be running today. Tests that DO want supersession opt in with @pytest.mark.reflex_armed.
    """
    if request.node.get_closest_marker("reflex_armed"):
        return
    try:
        from hermes_router import decision_midturn as _dm
        monkeypatch.setattr(_dm, "_superseded_by_reflex", lambda cfg=None: False,
                            raising=False)
    except Exception:  # noqa: BLE001 - isolation must never fail a test
        pass
