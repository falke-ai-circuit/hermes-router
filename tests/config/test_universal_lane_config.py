"""UNIVERSAL LANE CONFIG — one config shape must work on BOTH venues.

THE REQUIREMENT (owner intent, verbatim in substance)
----------------------------------------------------
One config shape must work behind the OVH shim AND against api.typesafe.ai
directly — on virgin Hermes and on OVH shadow — triggering every lane and
rendering properly. Today that holds only BY ACCIDENT, because the two venues
carry DIFFERENT VALUES:

    shim   : jev_native_model="decision"   + shim endpoint + SHIM_API_KEY
    direct : jev_native_model="jev-latest" + (no endpoint, no key env)

Nothing is proven by "it works on both" when the two configs are different
shapes. This module pins the invariant so the accident becomes a fact, and a
regression is caught here instead of discovered in production.

MEASURED WIRE FACTS (probed independently for this file, 2026-12-01, HEAD
c5a01b3 — not taken on trust from the brief; the plugin's own payload, with
`questions` as a dict):

    DIRECT api.typesafe.ai  model="jev-latest" -> 200  answers.choice=opt-1
    DIRECT api.typesafe.ai  model="decision"   -> 400  Unknown model: decision
    SHIM   127.0.0.1:8680   model="decision"   -> 200  (routes to typesafe)
    SHIM   127.0.0.1:8680   model="jev-latest" -> 404  path_not_allowed

So the portable model id — the one /opt/data/state/models.env declares as
DECISION_MODEL, and the one the VENDOR accepts — is the one the SHIM refuses.
That asymmetry is the RED case this file exists to hold open.

THE UNIVERSALITY INVARIANT (what "universal config" means, precisely)
----------------------------------------------------------------------
    same declared jev_native_model + same (or absent) declared key env
    => the resolved PAYLOAD is identical on both venues,
       and the ONLY thing that differs is the ENDPOINT URL.

Nothing about the payload may encode "shim vs direct". Assertion E is that
statement at the resolved-payload level; the live pair is the same statement
pushed to the wire, and THAT is the part which is RED today.

RED-FIRST DISCIPLINE (binding on whoever picks this up)
-------------------------------------------------------
* This file edits no lane source, and none may be edited to make it green.
  The shim's role table lives in /opt/data/shim-proxy/shim.py and belongs to
  another lane.
* At HEAD the resolver matrix (A–E) is GREEN: the plugin already resolves both
  venues correctly, which is exactly why the defect stayed invisible. The RED
  is test_live_shim_accepts_the_portable_model_id.
* If a test here passes for a reason other than the venue config (ambient
  config, a leaked cache, an inherited API key), that is a BROKEN TEST: say so
  and fix the test, never the assertion.

WHY A SUBPROCESS PER VENUE (this bit the author twice)
------------------------------------------------------
config_access caches its section per db/path (`_cache`) and keeps a last-good
section; `_lane_choice` consults `_declared_cfg` -> config_access.get ->
router_section, i.e. ambient process state. An in-process loop over several
config roots therefore reads ONE config several times and reports one venue
under four names — a probe that goes green for the wrong reason. A
cfg-dict-only probe is worse: it never touches a config file at all.

So each venue is a REAL config.yaml written into a disposable profile root
(`<root>/config.yaml` + `<root>/plugins/hermes_router -> this repo`), probed in
a FRESH interpreter with HERMES_HOME pinned to that root. `_coLocatedPath`
walks up to the directory NAMED "plugins", so its parent is exactly the root
that was written — the config under test is the only config in reach.
Provider key env vars are scrubbed from the child, because this harness shell
exports TYPESAFE_API_KEY (measured, len 108) and an inherited credential
silently satisfies rows that declare no key env at all.

MARKERS
-------
`local_exec` — lifts the suite's blanket subprocess ban for the local,
network-free per-venue probes (same mechanism as
tests/config/test_m38_05_fleet_golden_table.py).
`live`       — the wire tests make one real POST each. Deselected by default
(`addopts = -m "not live"`); run with `-m live`. They run in a subprocess
because tests/conftest.py's `_zero_network_guard` blocks socket connect inside
the pytest process by directive.

WHAT THIS FILE DOES NOT PROVE
-----------------------------
* That the FULL turn (arming, envelope build, rendering, delivery) works end
  to end on both venues — this pins resolution and the wire, not the trigger
  path or the banner.
* Anything about a real virgin-Hermes install: these roots are synthetic, and
  hermes_cli's tier-1 config resolution is only exercised when /opt/hermes
  imports. Fresh-install coverage is the m57/m58 canary's job.
* That the shim's routing table is otherwise correct: one role, one path.
* Anything about other platforms' path semantics (win32 in particular).
"""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HERMES_RUNTIME = Path("/opt/hermes")

SHIM_ENDPOINT = "http://127.0.0.1:8680/v1/systemone"
DIRECT_ENDPOINT = "https://api.typesafe.ai/v1/systemone"
HOST_MODEL = "host-main-model"

ROLE_NAME = "decision"        # what the shim routes on
PORTABLE_ID = "jev-latest"    # DECISION_MODEL in models.env; what the vendor accepts

SHIM_KEY_ENV = "SHIM_API_KEY"
VENDOR_KEY_ENV = "TYPESAFE_API_KEY"
SHIM_KEY_VALUE = "declared-shim-key"
VENDOR_KEY_VALUE = "vendor-direct-key"

OPTION_IDS = ("opt-1", "opt-2")

# ---------------------------------------------------------------------------
# the matrix — real config.yaml files, one disposable profile root each
# ---------------------------------------------------------------------------
# `endpoint` / `key_env` / `model` are what the row must RESOLVE.
VENUES = {
    # 1. shim venue: the shape OVH shadow actually runs today.
    "shim": {
        "declares": {"jev_native_model": ROLE_NAME,
                     "typesafe_endpoint": SHIM_ENDPOINT,
                     "typesafe_api_key_env": SHIM_KEY_ENV},
        "endpoint": SHIM_ENDPOINT,
        "key_env": SHIM_KEY_ENV,
        "model": ROLE_NAME,
    },
    # 2. direct venue: a virgin host that pins the vendor model, nothing else.
    "direct": {
        "declares": {"jev_native_model": PORTABLE_ID},
        "endpoint": DIRECT_ENDPOINT,      # DEFAULTS
        "key_env": VENDOR_KEY_ENV,        # DEFAULTS
        "model": PORTABLE_ID,
    },
    # 3. minimal venue: a decision: block and nothing else declared.
    "minimal": {
        "declares": {},
        "endpoint": DIRECT_ENDPOINT,
        "key_env": VENDOR_KEY_ENV,
        "model": None,                    # nothing declared => host fallback
    },
    # 4. UNIVERSALITY CASE (RED at HEAD, on the wire): shim endpoint plus the
    #    PORTABLE model id. Resolver-level it already looks right; the shim
    #    refuses the id with 404 path_not_allowed.
    "shim_model": {
        "declares": {"jev_native_model": PORTABLE_ID,
                     "typesafe_endpoint": SHIM_ENDPOINT,
                     "typesafe_api_key_env": SHIM_KEY_ENV},
        "endpoint": SHIM_ENDPOINT,
        "key_env": SHIM_KEY_ENV,
        "model": PORTABLE_ID,
    },
    # 5. same model AND same key ENV NAME as `direct`; only the endpoint
    #    differs. This is assertion E's literal pair. (A declared key env equal
    #    to the shipped default resolves to that default — equality is not a
    #    choice, per _lane_choice's contract — so the two venues genuinely
    #    differ in exactly one field of config.)
    "shim_vendorkey": {
        "declares": {"jev_native_model": PORTABLE_ID,
                     "typesafe_endpoint": SHIM_ENDPOINT,
                     "typesafe_api_key_env": VENDOR_KEY_ENV},
        "endpoint": SHIM_ENDPOINT,
        "key_env": VENDOR_KEY_ENV,
        "model": PORTABLE_ID,
    },
}

# Rows that actually reach the jev_native path (backend declared), so the
# dispatch-model / payload assertions are meaningful. `minimal` does NOT: it
# declares no backend, so DEFAULTS.backend=nous applies and no native payload
# would ever be built from it. Grading D there would grade a dead combination.
NATIVE_ROWS = ("shim", "direct", "shim_model", "shim_vendorkey")
DECLARING_ROWS = NATIVE_ROWS

# Per-venue child probe: resolves only, no network. Prints ONE json object.
_PROBE = r"""
import json, os, sys

root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "plugins"))
if os.path.isdir("/opt/hermes") and "/opt/hermes" not in sys.path:
    sys.path.insert(0, "/opt/hermes")

from hermes_router import decision as D
from hermes_router.core import config_access as CA

ENVELOPE = {
    "agent_frame": "frame-under-test",
    "final_objective": "objective-under-test",
    "scope": {"risk_class": "normal"},
    "causal_context": "causal-context-under-test",
    "question": {"text": "which option"},
    "options": [{"id": "opt-1", "label": "Option one"},
                {"id": "opt-2", "label": "Option two"}],
}

cfg = D._cfg()
payload = D._systemone_native_payload(ENVELOPE, cfg)
key_env = D._lane_choice(cfg, "typesafe_api_key_env")
default_key_env = D._provider_key_env("typesafe", D.DEFAULTS["typesafe_api_key_env"])
questions = payload.get("questions") if isinstance(payload, dict) else None
choice = questions.get("choice") if isinstance(questions, dict) else None

print(json.dumps({
    "config_path": CA.config_path(),
    "endpoint": D._lane_choice(cfg, "typesafe_endpoint"),
    "key_env": key_env,
    "declared_model": D._declared_cfg("jev_native_model"),
    "lane_model": D._lane_choice(cfg, "jev_native_model"),
    "dispatch_model": D._jev_dispatch_model(cfg),
    # THE LIVE-GATEWAY SHAPE: in production the merged cfg ALSO carries a
    # generic `model` key (the host model). A venue probe that only ever
    # passes an empty `model` cannot see a precedence bug, which is exactly
    # how the 2026-12-01 canary defect survived a green matrix. Resolve the
    # same config with that key populated.
    "dispatch_model_with_host": D._jev_dispatch_model(
        dict(cfg, model=str(CA.agent_model() or ""))),
    "lane_key": D._lane_key(key_env, default_key_env),
    "backend": cfg.get("backend"),
    "payload": payload,
    "questions_type": type(questions).__name__,
    "choice_type": type(choice).__name__,
    "criteria": sorted((choice or {}).get("criteria", {}).keys())
                if isinstance(choice, dict) else [],
}))
"""

# One real POST of the plugin's OWN payload. Used only by the `live` tests.
_WIRE = r"""
import json, os, sys, urllib.error, urllib.request

root, endpoint, key = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.join(root, "plugins"))
if os.path.isdir("/opt/hermes") and "/opt/hermes" not in sys.path:
    sys.path.insert(0, "/opt/hermes")

from hermes_router import decision as D

ENVELOPE = {
    "agent_frame": "frame-under-test",
    "final_objective": "objective-under-test",
    "scope": {"risk_class": "normal"},
    "causal_context": "causal-context-under-test",
    "question": {"text": "which option"},
    "options": [{"id": "opt-1", "label": "Option one"},
                {"id": "opt-2", "label": "Option two"}],
}

payload = D._systemone_native_payload(ENVELOPE, D._cfg())
req = urllib.request.Request(
    endpoint, data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json",
             "Authorization": "Bearer %s" % key}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        print(json.dumps({"code": resp.status,
                          "body": resp.read()[:400].decode("utf-8", "replace"),
                          "model_on_wire": payload.get("model")}))
except urllib.error.HTTPError as e:
    print(json.dumps({"code": int(e.code),
                      "body": e.read()[:400].decode("utf-8", "replace"),
                      "model_on_wire": payload.get("model")}))
"""

_MATRIX = {}


def _child_env(root: Path) -> dict:
    """Environment for a venue probe: the venue root is the ONLY home, and no
    inherited provider credential may answer for it."""
    stripped = {"TYPESAFE_API_KEY", SHIM_KEY_ENV, "NOUS_API_KEY",
                "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
                "VENICE_API_KEY", "HERMES_HOME", "HERMES_PROFILE", "PYTHONPATH"}
    env = {k: v for k, v in os.environ.items() if k not in stripped}
    env["HERMES_HOME"] = str(root)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    path = [str(root / "plugins")]
    if HERMES_RUNTIME.is_dir():
        path.append(str(HERMES_RUNTIME))
    env["PYTHONPATH"] = os.pathsep.join(path)
    return env


def _build_root(base: Path, name: str, declares: dict) -> Path:
    """A disposable PROFILE ROOT the resolver cannot escape from."""
    root = base / name
    (root / "plugins").mkdir(parents=True)
    link = root / "plugins" / "hermes_router"
    if not link.exists():
        link.symlink_to(REPO)

    section = {"decision": {"enabled": True}}
    if name in NATIVE_ROWS:
        section["decision"]["backend"] = "jev_native"
    section.update(declares)

    # Hand-written YAML = a real config file, the shape an operator deploys.
    # model.default is present so "not the host model" is a meaningful
    # assertion instead of an accident of a silent host.
    lines = ["model:", "  default: %s" % HOST_MODEL, "  provider: nous",
             "hermes_router:"]
    for key, value in section.items():
        if isinstance(value, dict):
            lines.append("  %s:" % key)
            for sub, subval in value.items():
                lines.append("    %s: %s" % (sub, subval))
        else:
            lines.append("  %s: %s" % (key, value))
    (root / "config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # The venue's OWN credential store: _lane_key reads env first (scrubbed in
    # the child), then the .env beside HERMES_HOME — which is this root.
    (root / ".env").write_text(
        "%s=%s\n%s=%s\n" % (SHIM_KEY_ENV, SHIM_KEY_VALUE,
                            VENDOR_KEY_ENV, VENDOR_KEY_VALUE),
        encoding="utf-8")
    return root


def _run_probe(root: Path, script: str = _PROBE, extra: tuple = ()) -> dict:
    proc = subprocess.run(
        [sys.executable, "-c", script, str(root), *extra],
        env=_child_env(root), capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, (
        "venue probe failed for %s\nstdout:\n%s\nstderr:\n%s"
        % (root.name, proc.stdout[-2000:], proc.stderr[-2000:]))
    try:
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):  # pragma: no cover - diagnostic path
        raise AssertionError("venue probe printed no json for %s:\n%s\n%s"
                             % (root.name, proc.stdout, proc.stderr))


@pytest.fixture(scope="module")
def matrix(tmp_path_factory) -> dict:
    """{venue: probe result} — one fresh interpreter, one real config each."""
    if _MATRIX:
        return _MATRIX
    base = tmp_path_factory.mktemp("universal-lane-venues")
    _MATRIX["_base"] = base
    for name, row in VENUES.items():
        root = _build_root(base, name, row["declares"])
        _MATRIX[name] = _run_probe(root)
    return _MATRIX


pytestmark = pytest.mark.local_exec


# ---------------------------------------------------------------------------
# the isolation tripwire — the probe artifact that bit twice
# ---------------------------------------------------------------------------
def test_matrix_rows_are_isolated(matrix):
    """Each row must have measured ITS OWN config file, not a neighbour's.

    If the resolver's caches leak between venues, several rows collapse onto
    one reading and every other test here passes for the wrong reason. A single
    leaked config cannot produce the two endpoint groups asserted below.
    """
    for name in VENUES:
        cfg_path = matrix[name]["config_path"]
        assert cfg_path == str(matrix["_base"] / name / "config.yaml"), (
            "venue %r resolved config %r, not its own root" % (name, cfg_path))
    shim_rows = [n for n, row in VENUES.items()
                 if row["endpoint"] == SHIM_ENDPOINT]
    assert len({matrix[n]["endpoint"] for n in shim_rows}) == 1
    assert matrix["direct"]["endpoint"] != matrix["shim"]["endpoint"], (
        "shim and direct rows resolved the same endpoint — venue bleed")
    assert matrix["direct"]["key_env"] != matrix["shim"]["key_env"]
    assert matrix["shim"]["declared_model"] != matrix["direct"]["declared_model"]


# ---------------------------------------------------------------------------
# A — endpoint resolution
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", sorted(VENUES))
def test_A_endpoint_is_declared_value_or_vendor_default(matrix, venue):
    """Declared endpoint wins; a silent venue gets the vendor default."""
    assert matrix[venue]["endpoint"] == VENUES[venue]["endpoint"], (
        "venue %r resolved endpoint %r, expected %r"
        % (venue, matrix[venue]["endpoint"], VENUES[venue]["endpoint"]))


# ---------------------------------------------------------------------------
# B — key env NAME resolution
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", sorted(VENUES))
def test_B_key_env_is_declared_name_or_vendor_default(matrix, venue):
    """A declared name that DIFFERS from the shipped default wins; a venue that
    declares nothing (or declares the default spelling) resolves the default."""
    assert matrix[venue]["key_env"] == VENUES[venue]["key_env"], (
        "venue %r resolved key env %r, expected %r"
        % (venue, matrix[venue]["key_env"], VENUES[venue]["key_env"]))


# ---------------------------------------------------------------------------
# B2 — the bearer comes from the configured name, never an invented value
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", sorted(VENUES))
def test_B2_lane_key_reads_the_configured_name(matrix, venue):
    """The bearer is the value stored under the CONFIGURED name (env or the
    venue's .env) — not a literal, and not the other venue's credential.

    This is the negative that protects portability: an earlier revision
    returned a literal "shim" bearer for local endpoints, hardcoding a
    deployment topology into lane behaviour.
    """
    expected = (SHIM_KEY_VALUE if VENUES[venue]["key_env"] == SHIM_KEY_ENV
                else VENDOR_KEY_VALUE)
    got = matrix[venue]["lane_key"]
    assert got == expected, "venue %r resolved bearer %r, expected %r" % (
        venue, got, expected)
    assert got.strip().lower() not in {"shim", "local", "localhost", "dummy",
                                       "x", "test", "changeme", "none"}


# ---------------------------------------------------------------------------
# C — the declared model wins over the host model
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", DECLARING_ROWS)
def test_C_dispatch_model_is_the_declared_model(matrix, venue):
    """`_jev_dispatch_model` returns what the config NAMES, not the host model.

    Regression pin: the merged-cfg defect dispatched on the host model while
    the config named otherwise (measured on shadow 2026-11-30: decision_armed
    logged model=main while the config carried a jev model id).
    """
    row = matrix[venue]
    assert row["declared_model"] == VENUES[venue]["model"], (
        "venue %r did not surface its declared model: %r"
        % (venue, row["declared_model"]))
    assert row["dispatch_model"] == VENUES[venue]["model"], (
        "venue %r dispatched model %r, expected declared %r"
        % (venue, row["dispatch_model"], VENUES[venue]["model"]))
    assert row["dispatch_model"] != HOST_MODEL, (
        "venue %r fell back to the host model %r while the config named %r"
        % (venue, HOST_MODEL, VENUES[venue]["model"]))


def test_C2_minimal_venue_never_reaches_the_native_path(matrix):
    """Nothing declared => backend stays nous and the host model is the model.

    The companion fact nobody wrote down: on a silent profile
    `_lane_choice("jev_native_model")` still answers the DEFAULTS literal
    "jev-latest" while `_jev_dispatch_model` answers the host model — two
    readings of "the model" that disagree. It is unreachable in production
    because a silent profile also inherits backend=nous, so this test asserts
    only the reachable half; the disagreement is REPORTED here, not graded.
    """
    row = matrix["minimal"]
    assert row["backend"] == "nous", (
        "a minimal venue must not reach the jev_native path: %r"
        % row["backend"])
    assert row["dispatch_model"] == HOST_MODEL
    # The disagreement is asserted, not merely described: on a silent profile
    # the two readings of "the model" answer DIFFERENT values. Whoever later
    # wires a silent venue onto the native path inherits a payload whose model
    # is the DEFAULTS alias while the dispatch model is the host model — they
    # must reconcile the two, not assume they agree.
    assert row["lane_model"] != row["dispatch_model"], (
        "silent venue readings converged (%r) — if that is a real fix, replace "
        "this pin with the reconciliation assert" % row["lane_model"])
    assert row["lane_model"] == "jev-latest"  # DEFAULTS alias, not a choice


# ---------------------------------------------------------------------------
# D — the payload the wire actually receives
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", DECLARING_ROWS)
def test_D_payload_model_and_questions_shape(matrix, venue):
    """payload["model"] == the resolved dispatch model; questions is a DICT.

    Both halves are regression pins:
      * a LIST reached the wire once and every dispatch 422'd;
      * the wire model came from merged cfg, so the declared role name never
        arrived and every dispatch 404'd (6.19.2 / 6.19.3).
    """
    row = matrix[venue]
    payload = row["payload"]
    assert payload, "venue %r produced no payload at all" % venue
    assert payload["model"] == row["dispatch_model"], (
        "venue %r put model %r on the wire while resolving %r"
        % (venue, payload["model"], row["dispatch_model"]))
    assert row["questions_type"] == "dict", (
        "venue %r built questions as %s — a list 422s on the wire"
        % (venue, row["questions_type"]))
    assert row["choice_type"] == "dict", (
        "venue %r built questions['choice'] as %s"
        % (venue, row["choice_type"]))
    assert set(row["criteria"]) == set(OPTION_IDS), (
        "venue %r carried criteria %r, expected the option ids %r"
        % (venue, row["criteria"], list(OPTION_IDS)))


# ---------------------------------------------------------------------------
# E — THE UNIVERSALITY INVARIANT
# ---------------------------------------------------------------------------
def test_E_payload_is_venue_agnostic(matrix):
    """Same model + same key env name, two venues => payloads IDENTICAL.

    `shim_vendorkey` and `direct` declare the same jev_native_model and the
    same key env spelling; they differ in exactly one config field, the
    endpoint. If any part of the payload encoded "am I behind a shim", these
    two would differ — and a lane that behaves differently on OVH than on a
    virgin host would be indistinguishable from a working one.

    This is the assertion that proves the UNIVERSALITY INVARIANT at the
    resolved-payload level. The live pair below is the same statement at the
    wire level, where it is RED today.
    """
    a, b = matrix["shim_vendorkey"], matrix["direct"]
    assert a["endpoint"] != b["endpoint"], "this pair must differ in endpoint"
    assert a["key_env"] == b["key_env"], "this pair must agree on key env name"
    assert a["payload"] == b["payload"], (
        "payload is NOT venue-agnostic; differing keys: %r"
        % sorted(k for k in set(a["payload"]) | set(b["payload"])
                 if a["payload"].get(k) != b["payload"].get(k)))
    blob = json.dumps(a["payload"]).lower()
    for token in ("shim", "localhost", "127.0.0.1", "typesafe_api",
                  SHIM_KEY_ENV.lower(), "endpoint"):
        assert token not in blob, (
            "payload encodes venue topology: %r appears in it" % token)


def test_E2_key_env_name_does_not_reach_the_payload(matrix):
    """The key env NAME is a credential pointer, not wire content.

    `shim_model` (SHIM_API_KEY) and `direct` (vendor default) declare the same
    model and must produce the same payload; only the bearer differs. A payload
    that named its key env would leak deployment topology to the vendor.
    """
    a, b = matrix["shim_model"], matrix["direct"]
    assert a["key_env"] != b["key_env"], "this pair must differ in key env"
    assert a["payload"] == b["payload"], "key-env choice leaked into the payload"


# ---------------------------------------------------------------------------
# F — no topology branching in the resolution path
# ---------------------------------------------------------------------------
RESOLUTION_FILES = ("decision.py", "core/config_access.py")
FORBIDDEN_HOST_TOKENS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")
FORBIDDEN_EXACT = {"shim", "local", "localhost"}


def _code_strings(path: Path):
    """(lineno, value) for every string CONSTANT that is CODE.

    Docstrings are excluded deliberately: this rule concerns values the lane can
    CONSTRUCT or COMPARE, and the module documents the removed "shim" bearer in
    prose. Excluding docstrings must not become a hiding place, so
    test_F_selfcheck_detector_bites... proves prose is skipped while values are
    caught.

    Comments are excluded by construction (ast drops them), which is also
    proven there: a comment cannot construct a bearer, and grading prose would
    force deletion of the record of WHY the literal was removed.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef,
                             ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docstrings.add(id(body[0].value))
    out = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in docstrings):
            out.append((node.lineno, node.value))
    return out


def _violations(path: Path):
    bad = []
    for lineno, value in _code_strings(path):
        low = value.strip().lower()
        if low in FORBIDDEN_EXACT:
            bad.append((lineno, value, "topology literal"))
            continue
        for token in FORBIDDEN_HOST_TOKENS:
            if token in low:
                bad.append((lineno, value, "host token %r" % token))
                break
    return bad


@pytest.mark.parametrize("rel", RESOLUTION_FILES)
def test_F_no_shim_branching_in_the_resolution_path(rel):
    """"shim" must never be a VALUE the lane can branch on.

    An earlier revision returned a literal "shim" bearer for local endpoints.
    That hardcoded deployment topology into lane behaviour: the same config
    would behave differently on OVH and on a virgin host — the exact failure
    this whole file exists to prevent. The detection must be absent from
    source, not merely unreachable at runtime.
    """
    path = REPO / rel
    assert path.is_file(), "resolution file missing: %s" % path
    found = _violations(path)
    assert not found, (
        "%s branches on deployment topology: %s"
        % (rel, "; ".join("line %d: %r (%s)" % (ln, val[:60], why)
                          for ln, val, why in found)))


def test_F_selfcheck_detector_bites_and_ignores_prose(tmp_path):
    """A gate that cannot fail on planted litter is theatre.

    Proves: a literal bearer and host comparisons are caught; the same words
    inside a docstring are not (prose documents the removal); a vendor URL is
    config data, not a topology branch.
    """
    planted = tmp_path / "planted.py"
    planted.write_text(
        '"""Module prose: an earlier revision returned "shim" for localhost."""\n'
        'BEARER = "shim"\n'
        'HOSTS = ("127.0.0.1", "localhost")\n'
        'def f(url):\n'
        '    """Docstring mentioning localhost and 0.0.0.0."""\n'
        '    return "localhost" in url\n'
        'OK = "https://api.typesafe.ai/v1/systemone"\n'
        '# a comment: this used to return "shim" for 127.0.0.1\n',
        encoding="utf-8")
    lines = {ln for ln, _val, _why in _violations(planted)}
    assert 2 in lines, "a literal 'shim' bearer must be caught"
    assert 3 in lines, "a loopback host constant must be caught"
    assert 6 in lines, "a localhost comparison must be caught"
    assert 1 not in lines, "module docstring must not be graded"
    assert 5 not in lines, "function docstring must not be graded"
    assert 7 not in lines, "a vendor URL is config data, not a topology branch"
    assert 8 not in lines, "a comment must not be graded (prose is the record)"


# ---------------------------------------------------------------------------
# LIVE — the same claim, at the wire. This is the RED case at HEAD.
# ---------------------------------------------------------------------------
def _live_post(venue: str, endpoint: str, key: str) -> dict:
    root = _MATRIX["_base"] / venue
    return _run_probe(root, _WIRE, (endpoint, key))


def _real_vendor_key() -> str:
    """The fleet's own typesafe credential, through the PRODUCTION resolver
    (environment, then the profile .env Hermes itself loads). No literal value
    and no hardcoded path here."""
    sys.path.insert(0, str(REPO.parent))
    from hermes_router import decision as D

    return D._lane_key(VENDOR_KEY_ENV, VENDOR_KEY_ENV)


@pytest.mark.live
def test_live_direct_accepts_the_portable_model_id(matrix):
    """api.typesafe.ai routes jev-latest — the baseline half of the asymmetry."""
    key = _real_vendor_key()
    assert key, "no typesafe credential resolvable — cannot state the baseline"
    res = _live_post("direct", DIRECT_ENDPOINT, key)
    assert res["model_on_wire"] == PORTABLE_ID
    assert res["code"] == 200, "direct venue refused %r: %s %s" % (
        PORTABLE_ID, res["code"], res["body"])


@pytest.mark.live
def test_live_shim_routes_the_role_name(matrix):
    """Control: model="decision" IS accepted by the shim today. Without this a
    red below could be a broken network rather than a real asymmetry."""
    res = _live_post("shim", SHIM_ENDPOINT, "probe")
    assert res["model_on_wire"] == ROLE_NAME
    assert res["code"] == 200, "shim refused the role name: %s %s" % (
        res["code"], res["body"])


@pytest.mark.live
def test_live_shim_accepts_the_portable_model_id(matrix):
    """THE RED CASE. One config shape, both venues.

    `shim_model` is the universal row: shim endpoint, shim key env, and the
    model id the VENDOR accepts. Direct answers 200 for exactly this payload;
    the shim answers 404 path_not_allowed, because it routes by ROLE name and
    does not accept the id its own models.env declares as DECISION_MODEL.

    Until the shim accepts jev-latest for the decision role, "one config shape
    works on both venues" is false — and false in a way no resolver-level test
    can see. Do NOT make this green by editing lane source: the fix belongs in
    /opt/data/shim-proxy/shim.py.
    """
    res = _live_post("shim_model", SHIM_ENDPOINT, "probe")
    assert res["model_on_wire"] == PORTABLE_ID
    assert res["code"] == 200, (
        "universality broken: the shim refuses the vendor-accepted model id.\n"
        "  model on wire : %r\n"
        "  shim          : %s %s\n"
        "  direct        : 200 for the same payload (measured)\n"
        "  fix belongs in the shim's role table, not in the lane"
        % (res.get("model_on_wire"), res["code"], res["body"]))


# ---------------------------------------------------------------------------
# G — PRECEDENCE: the declared jev model must outrank the generic `model` key
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("venue", DECLARING_ROWS)
def test_G_declared_model_outranks_the_generic_model_key(matrix, venue):
    """A declared jev model survives even when cfg ALSO carries `model`.

    THE DEFECT THIS PINS (measured on the virgin canary 2026-12-01):

      the canary declared `jev_native_model: jev-latest`, which is byte-identical
      to `DEFAULTS["jev_native_model"]`. The precedence loop skipped every jev
      key whose value EQUALLED the default (its job was to detect "unset" in a
      DEFAULTS-merged cfg), then fell through to the generic `model` key — which
      in a live gateway carries the HOST model. So `decision_armed` logged
      `model=upstage/solar-mini-4-5` while a fresh import of the same config
      resolved `jev-latest`, and the lane dispatched on the host model on both
      venues. A status-code probe cannot see this; only the resolved value can.

    The venue probe passes an empty `model`, so `dispatch_model` alone stayed
    green through the whole defect. `dispatch_model_with_host` is the field that
    bites. Set-vs-unset destroyed by merge: the guard must detect UNSET, never
    overrule a declared value.
    """
    row = matrix[venue]
    assert row["dispatch_model_with_host"] == VENUES[venue]["model"], (
        "venue %r resolved %r with the host model present in cfg, expected the "
        "declared %r — the generic `model` key overruled the declared jev model"
        % (venue, row["dispatch_model_with_host"], VENUES[venue]["model"]))
    assert row["dispatch_model_with_host"] != HOST_MODEL, (
        "venue %r fell back to the host model %r while the config declared %r"
        % (venue, HOST_MODEL, VENUES[venue]["model"]))


def test_G2_declared_value_equal_to_default_is_still_honoured(matrix):
    """The universality value IS the shipped default — that must not disqualify it.

    `jev-latest` is both `DEFAULTS["jev_native_model"]` and the portable model id
    the vendor accepts directly. A precedence rule that treats "equals default"
    as "not chosen" therefore discards precisely the value this whole feature
    exists to make portable.
    """
    from hermes_router import decision as D

    assert VENUES["direct"]["model"] == D.DEFAULTS["jev_native_model"], (
        "fixture drift: the direct venue no longer declares the shipped default "
        "(%r vs %r) — this pin is only meaningful while they are equal"
        % (VENUES["direct"]["model"], D.DEFAULTS["jev_native_model"]))
    row = matrix["direct"]
    assert row["dispatch_model_with_host"] == D.DEFAULTS["jev_native_model"], (
        "a declared value equal to the shipped default was discarded: got %r"
        % (row["dispatch_model_with_host"],))


# ---------------------------------------------------------------------------
# H — WIRING IS PRESENCE, NOT DIFFERENCE
# ---------------------------------------------------------------------------
def test_H_presence_not_difference():
    """A declared VENDOR-DEFAULT key name must still wire `jev_native`.

    THE DEFECT THIS PINS (measured on the virgin canary 2026-12-01):

      For `backend: jev_native`, `_operator_wired` asked "does the declared key
      env DIFFER from DEFAULTS" instead of "did the operator declare one".
      `TYPESAFE_API_KEY` IS the shipped default name and the ONLY correct value
      for the direct vendor, so a profile wiring the direct vendor was read as
      UNWIRED, took the jev_host aux path, and 404'd
      (`midturn_suppressed reason=backend_http_404`) because the host has no
      model called `jev-latest`.

      Net: the direct vendor was UNREACHABLE using its own default key name.
      Only a shim — whose key env is named something else, e.g. SHIM_API_KEY —
      could wire the lane. That is the opposite of portable.

    SCOPED TO jev_native ON PURPOSE. `backend: jev` is the historical openrouter
    adapter and its aux-path contract is pinned by
    test_call_backend_legacy_key_env_contract_unchanged and the r19 pipeline pin;
    a presence-only predicate applied to BOTH backends broke those three pins
    (measured: 3 new reds). The two contracts are not interchangeable.
    """
    import inspect

    from hermes_router import decision as D

    src = inspect.getsource(D.call_backend)

    # The native branch reads DECLARED presence, not difference.
    assert '_declared_cfg("typesafe_api_key_env")' in src, (
        "call_backend no longer reads the DECLARED key env for jev_native — "
        "presence-based wiring was reverted to difference-based")

    # And the legacy `jev` contract is preserved: it must NOT be presence-only.
    assert 'if backend == "jev":' in src, (
        "the jev / jev_native split is gone; the legacy openrouter aux-path "
        "contract and the native vendor contract have been conflated again")

    # The old difference-based expression must not be the native predicate.
    assert ('_lane_choice(cfg, "typesafe_api_key_env") not in (' in src), (
        "expected the difference-based form to survive ONLY in the legacy branch")
