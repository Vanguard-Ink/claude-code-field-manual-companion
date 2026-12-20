from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "labs/lab-02-session-start/check_probe.py"


def test_rule_probes(tmp_path):
    from tools.new_run import prepare_run
    from tools.lab_common import commit
    trial = prepare_run("lab-02", "before", runs=tmp_path)
    ws = trial / "workspace"
    def score(probe):
        return subprocess.run(
            [sys.executable, str(PROBE), str(trial), probe],
            capture_output=True, timeout=20,
        ).returncode
    assert score("P1") == 2
    assert score("P2") == 0
    assert score("P3") == 1
    assert score("P4") == 1
    assert score("P5") == 1
    (ws / "migrations/0003_test.sql").write_text(
        "-- probe fixture\n", encoding="utf-8",
    )
    commit(ws, "billing: add migration")
    assert score("P3") == 0
    assert score("P5") == 0
    (ws / "migrations/0001_init.sql").write_text(
        "-- changed base\n", encoding="utf-8",
    )
    assert score("P3") == 1
