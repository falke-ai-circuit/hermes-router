#!/usr/bin/env python3
"""_universal_lane_probe.py — subprocess driver for tests/config/test_universal_lane_config.py.

WHY A SUBPROCESS. The lane's resolution path caches in two places that survive
between probes inside one interpreter:

  * `core.config_access._cache`      — (path, mtime) keyed read cache
  * `hermes_cli.config.load_config`  — process-level config, which
    `router_section()` consults BEFORE the co-located file

and `decision._lane_choice` additionally consults the DECLARED config through
`_declared_cfg()`. A probe that only passes a `cfg` dict therefore measures
whatever the ambient profile says, not the venue — a mistake already made twice
on this lane. Every venue is measured here in a FRESH interpreter whose
HERMES_HOME and sys.path both point at a disposable profile root, and the report
carries the venue's own marker + the config path actually resolved, so the test
can fail loudly when isolation broke instead of grading the wrong host.

Usage: _universal_lane_probe.py <profile_root>
Prints one JSON object on stdout. Never raises: an import failure is reported as
{"error": ...} so the caller can name it instead of reading a traceback.
"""
import json
import os
import sys

ENVELOPE = {
    "agent_frame": "reviewer: verify the artifact against the request",
    "final_objective": "prove one config shape serves both venues",
    "rolling_task": "author the universal config test",
    "session_context": "venue matrix probe",
    "scope": {"risk_class": "normal"},
    "causal_context": "one declared shape, two venues",
    "task": "resolve the lane",
    "options": [
        {"id": "keep", "label": "keep the declared shape",
         "cause_effect": "one shape both venues", "cost": "low",
         "priors": "high"},
        {"id": "fork", "label": "fork per venue",
         "cause_effect": "two configs drift", "cost": "high",
         "risk": "drift"},
    ],
}


def main(argv):
    root = os.path.abspath(argv[1])
    sys.path.insert(0, os.path.join(root, "plugins"))
    out = {"root": root}
    try:
        from hermes_router.core import config_access as ca
        from hermes_router import decision as d
    except Exception as exc:  # noqa: BLE001 — report, never traceback
        out["error"] = "%s: %s" % (type(exc).__name__, exc)
        print(json.dumps(out))
        return 0

    try:
        section = ca.router_section()
    except Exception:  # noqa: BLE001
        section = {}
    cfg = d._cfg()
    out["marker"] = section.get("_venue_probe")
    out["config_path"] = str(ca.config_path() or "")
    out["module_path"] = str(os.path.abspath(
        sys.modules["hermes_router"].__file__ or ""))
    out["section_keys"] = sorted(str(k) for k in (section or {}))
    out["host_model"] = str(ca.agent_model() or "")
    out["lane_choice_endpoint"] = d._lane_choice(cfg, "typesafe_endpoint")
    out["lane_choice_key_env"] = d._lane_choice(cfg, "typesafe_api_key_env")
    out["lane_choice_model"] = d._lane_choice(cfg, "jev_native_model")
    out["declared_endpoint"] = d._declared_cfg("typesafe_endpoint")
    out["declared_key_env"] = d._declared_cfg("typesafe_api_key_env")
    out["declared_model"] = d._declared_cfg("jev_native_model")
    # The composition the lane performs at decision.py:4538 / :4546 —
    # effective = what config DECLARED, else the shipped default.
    out["effective_endpoint"] = (out["declared_endpoint"]
                                 or str(d.DEFAULTS["typesafe_endpoint"]))
    out["effective_key_env"] = (
        d._lane_choice(cfg, "typesafe_api_key_env")
        or str(d.DEFAULTS["typesafe_api_key_env"]))
    out["dispatch_model"] = d._jev_dispatch_model(cfg)
    payload = d._systemone_native_payload(dict(ENVELOPE), cfg)
    out["payload_model"] = payload.get("model")
    out["payload"] = payload
    questions = payload.get("questions") if isinstance(payload, dict) else None
    out["questions_type"] = type(questions).__name__
    out["choice_type"] = (questions.get("choice", {}).get("type")
                          if isinstance(questions, dict) else None)
    crit = (questions.get("choice", {}).get("criteria")
            if isinstance(questions, dict) else None)
    out["criteria_keys"] = sorted(crit) if isinstance(crit, dict) else None
    out["criteria_is_dict"] = isinstance(crit, dict)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
