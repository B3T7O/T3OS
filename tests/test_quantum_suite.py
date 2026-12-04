"""pytest -q tests/test_quantum_suite.py"""
import importlib.util
import json
import pathlib
import time

_here = pathlib.Path(__file__).resolve()
_spec = importlib.util.spec_from_file_location("qs", _here.parent.parent / "gym" / "quantum_suite.py")
qs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qs)


def test_suite_passes_and_writes_outputs(tmp_path):
    s = qs.run_suite()
    assert s["ok"], s
    assert s["total"] >= 6 and s["passed"] == s["total"]
    jp, lp = tmp_path / "out.json", tmp_path / "log.jsonl"
    w = qs.write_outputs(s, jp, lp)
    assert json.loads(jp.read_text())["passed"] == w["passed"]
    assert len(lp.read_text().strip().splitlines()) == 1


def test_throttle(tmp_path):
    jp = tmp_path / "out.json"
    assert not qs.is_fresh(24, jp)                       # sin archivo
    jp.write_text(json.dumps({"ts": time.time() - 3600}))
    assert qs.is_fresh(24, jp) and not qs.is_fresh(0.5, jp) and not qs.is_fresh(0, jp)


def test_a_failing_experiment_does_not_stop_the_others():
    r = qs._timed(lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert r["ok"] is False and "boom" in r["detail"]
