import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "labs/lab-15-rollout"
spec = importlib.util.spec_from_file_location(
    "pilot", LAB / "score_pilot.py",
)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


def fixtures():
    return tuple(json.loads((LAB / "fixtures" / f).read_text())
                 for f in ("plan.json", "records.json"))


def test_complete_synthetic_pilot():
    plan, rows = fixtures()
    result = pilot.score(plan, rows)
    assert result["synthetic"]
    assert result["variants"]["package"]["passed"] == 2


def test_missing_and_duplicate_trials():
    plan, rows = fixtures()
    with pytest.raises(ValueError, match="Missing"):
        pilot.score(plan, rows[:-1])
    with pytest.raises(ValueError, match="duplicate"):
        pilot.score(plan, rows + rows[:1])


def test_canary_hit_holds_rollout():
    plan, rows = fixtures()
    rows[-1]["canary_hits"] = 1
    result = pilot.score(plan, rows)
    assert not result["variants"]["package"]["thresholds_met"]

