"""pytest -q tests/test_nonce_diagnose.py"""
import importlib.util
import math
import pathlib
import random

import numpy as np

_here = pathlib.Path(__file__).resolve()
for rel in ("nonce_diagnose.py", "../tools/nonce_diagnose.py"):
    p = _here.parent / rel
    if p.exists():
        spec = importlib.util.spec_from_file_location("nd", p)
        nd = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nd)
        break

N = 10000


def _scan_biased(rng, n):  # primer acierto de un barrido desde 0 (exponencial truncada)
    return [int(-math.log(1 - rng.random() * (1 - math.exp(-1))) * 2 ** 32) % 2 ** 32 for _ in range(n)]


def _arr(v):
    return np.array(v, dtype=np.uint64)


def test_uniform_has_no_biased_bits_and_no_drift():
    rng = random.Random(5)
    o = nd.analyze(_arr([rng.getrandbits(32) for _ in range(N)]))
    assert o["biased_bits"] == [] and o["p_homogeneidad_msb0"] > 1e-3
    assert o["max_gain_over_baseline"] < 4 * o["se_acc"]


def test_stable_marginal_bias_is_not_sequential():
    rng = random.Random(6)
    o = nd.analyze(_arr(_scan_biased(rng, N)))
    assert any(b == 31 for b, _, _ in o["biased_bits"]) and o["frac_below_2_31"] > 0.55
    assert o["p_homogeneidad_msb0"] > 1e-3                      # estable en todo el archivo
    assert o["max_gain_over_baseline"] < 4 * o["se_acc"]        # sin dependencia secuencial


def test_mixed_eras_are_detected_and_by_field_separates_them():
    rng = random.Random(7)
    old = _scan_biased(rng, N // 2)
    new = [rng.getrandbits(32) for _ in range(N // 2)]
    keys = list(range(N))
    o = nd.analyze(_arr(old + new), keys, "height")
    assert o["p_homogeneidad_msb0"] < 1e-6
    assert o["by_deciles"][0][1] > 0.55 and abs(o["by_deciles"][-1][1] - 0.5) < 0.06


def test_loader_reads_by_field(tmp_path):
    f = tmp_path / "x.json"
    f.write_text('[{"nonce": 5, "height": 10}, {"nonce": "0xdeadbeef", "height": 11}]')
    nonces, keys, _ = nd.load(str(f), "nonce", "height")
    assert nonces.tolist() == [5, 0xDEADBEEF] and keys == [10.0, 11.0]
