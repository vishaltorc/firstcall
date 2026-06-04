import json

import pytest

from firstcall_engine import tracker


def test_save_and_load_round_trip(tmp_path):
    p = tmp_path / "backup.json"
    leads = {"lead-9812300011": {"status": "connected", "notes": "keen"}}
    deleted = {"lead-9812300099": {"reason": "fake", "at": "2026-06-01T00:00:00"}}
    payload = tracker.save_tracker(p, leads, deleted)
    assert payload["schema"] == "firstcall_tracker_v1"
    loaded = tracker.load_tracker(p)
    assert loaded["leads"] == leads
    assert loaded["deleted"] == deleted


def test_load_rejects_wrong_schema(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"schema": "some_other_tool_v1", "leads": {}}))
    with pytest.raises(ValueError):
        tracker.load_tracker(p)


def test_delete_lead_is_soft():
    state = tracker.new_state()
    state["leads"]["lead-1"] = {"status": "new"}
    tracker.delete_lead(state, "lead-1", reason="duplicate")
    assert "lead-1" in state["leads"]               # record retained
    assert state["deleted"]["lead-1"]["reason"] == "duplicate"
    tracker.restore_lead(state, "lead-1")
    assert "lead-1" not in state["deleted"]


def test_tracker_phone_keys_from_ids():
    state = {"leads": {"lead-9812300011": {}, "lead-xabc123": {}, "lead-123": {}}}
    assert tracker.tracker_phone_keys(state) == {"9812300011"}
