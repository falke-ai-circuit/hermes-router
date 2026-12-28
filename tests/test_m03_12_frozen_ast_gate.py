"""M03-12 — EMIT-SCHEMA-2 §4.7 frozen-constant AST gate."""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location(
    "docs_drift_check", os.path.join(ROOT, "tools", "docs_drift_check.py"))
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def test_frozen_constants_ast_gate_is_green():
    assert mod.check_frozen(ROOT) == 0


def test_kernel_schema_has_no_config_reads():
    import pathlib
    for p in pathlib.Path(ROOT, "kernel/schema").glob("*.py"):
        src = p.read_text()
        assert "config_access" not in src, p
        assert "os.environ" not in src, p
        assert "router_section(" not in src, p
