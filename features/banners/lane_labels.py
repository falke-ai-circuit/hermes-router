"""features/banners/lane_labels.py — ONE display label table (M03-11, C1b).

Every display label a banner or the envelope level renders comes from here:
debug_banner (registry id -> label), turn_record (label -> lane key), and the
E5 envelope object's lane label all read these rows. Keep rows as tuples: the
test-isolation guard sweeps module-level dicts as per-session state.
Row = (registered lane id, display lane key, banner label, turn-record label).
"""
from __future__ import annotations

#: One table, banner + envelope. Order is load-bearing for substring matching.
LANE_LABEL_ROWS = (
    ("decision", "decision", "impulse (decision)", "impulse (decision)"),
    ("higher-pre", "frontier", "higher", "higher-self (frontier)"),
    ("higher-post", "frontier", "higher", "higher-self (frontier)"),
    ("shadow", "uncensored", "shadow-self (uncensored)",
     "shadow-self (uncensored)"),
)

#: tab shape 1: (registry id, banner label) for debug_banner.lane_label
LANE_LABEL_ROWS_BY_ID = tuple((r[0], r[2]) for r in LANE_LABEL_ROWS)
#: tab shape 2: (turn-record label, display lane key) for turn_record
LANE_LABEL_ROWS_BY_TEXT = tuple((r[3], r[1]) for r in LANE_LABEL_ROWS)
#: display lane key -> banner label (envelope level uses the same label)
LANE_LABEL_BY_KEY = tuple((r[1], r[2]) for r in LANE_LABEL_ROWS)
