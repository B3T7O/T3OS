"""pytest -q tests/test_nonce_entropy_lab.py"""
import importlib.util
import json
import pathlib
import random

import numpy as np

_here = pathlib.Path(__file__).resolve()
for rel in ("nonce_entropy_lab.py", "../tools/nonce_entropy_lab.py"):
    p = _here.parent / rel
    if p.exists():
        spec = importlib.util.spec_from_file_location("nel", p)
        nel = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nel)
        break

N = 10026


def _rep(values):
    return nel.report(np.array(values, dtype=np.uint64), 0, "test")


def test_uniform_random_is_consistent():
    rng = random.Random(1234)
    rep = _rep([rng.getrandbits(32) for _ in range(N)])
    assert rep["flagged"] == [], rep["flagged"]
    assert abs(rep["predictor_mean_bit_accuracy"] - 0.5) < 0.02   # control negativo


def test_partitioned_space_is_detected():
    rng = random.Random(1)                       # p. ej. un chip que solo cubre media gama
    rep = _rep([rng.getrandbits(31) for _ in range(N)])
    assert rep["flagged"], "debe detectar el bit alto siempre en 0"


def test_sorted_sequence_is_detected_even_if_distribution_is_uniform():
    rng = random.Random(2)
    rep = _rep(sorted(rng.getrandbits(32) for _ in range(N)))
    names = " ".join(rep["flagged"])
    assert "rachas" in names or "correlacion" in names
    assert not any("ks_uniforme" in f for f in rep["flagged"])    # el KS solo no basta


def test_loader_formats(tmp_path):
    vals = [5, 0xDEADBEEF, 4294967295, 0]
    (tmp_path / "a.jsonl").write_text("\n".join(json.dumps({"nonce": v}) for v in vals))
    (tmp_path / "b.txt").write_text("\n".join(f"{v:08x}" if v > 9 else f"0x{v:x}" for v in vals))
    (tmp_path / "c.csv").write_text("height,nonce\n" + "\n".join(f"1,{v}" for v in vals))
    for f, base in (("a.jsonl", None), ("b.txt", 16), ("c.csv", None)):
        got, skipped = nel.load_nonces(str(tmp_path / f), None, base)
        assert sorted(got.tolist()) == sorted(vals) and skipped == 0, f


def test_pvalue_fallback_matches_known_critical_value():
    # chi2 con 255 g.l.: valor critico 5% ~ 293.25
    assert abs(nel.chi2_sf_approx(293.25, 255) - 0.05) < 0.005
    assert abs(nel.chi2_sf(293.25, 255) - 0.05) < 0.005
