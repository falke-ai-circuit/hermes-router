"""M03-12 B8 — reask never re-composes delivered bytes (§4.6 R3)."""
from hermes_router import reask


def test_reask_does_not_recompose_or_project_delivered_bytes():
    import inspect
    src = inspect.getsource(reask)
    for bad in ("project_block", "compose_blocks", "ef.compose(", "emit_fields.compose"):
        assert bad not in src, bad
    # None means "ship today's body untouched"
    assert reask.reask_main("ask", "draft", "render", session_id="") is None


def test_banner_in_body_knob_kept_for_display_selection():
    import inspect
    from hermes_router.features.banners import turn_record
    src = inspect.getsource(turn_record)
    assert "_KNOB = \"banner_in_body\"" in src
