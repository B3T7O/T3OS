"""pytest -q tests/test_pq_tx_report.py"""
import importlib.util
import pathlib

_here = pathlib.Path(__file__).resolve()


def _load(name, rel_candidates):
    for rel in rel_candidates:
        p = _here.parent / rel
        if p.exists():
            spec = importlib.util.spec_from_file_location(name, p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise FileNotFoundError(rel_candidates)


rep = _load("pq_tx_report", ["pq_tx_report.py", "../tools/pq_tx_report.py"])


def test_known_bitcoin_sizes():
    assert rep.vsize(rep.SCHEMES[0], 1, 2) == 141   # P2WPKH 1-in 2-out
    assert rep.vsize(rep.SCHEMES[1], 1, 2) == 154   # P2TR 1-in 2-out


def test_pq_bigger_and_block_capacity_shrinks():
    r = rep.build(1, 2)
    base = r["rows"][0]
    for row in r["rows"]:
        if row["pq_safe"]:
            assert row["vsize"] > base["vsize"] and row["tx_per_block"] < base["tx_per_block"]


def test_more_inputs_cost_more():
    for s in rep.SCHEMES:
        assert rep.vsize(s, 3, 2) > rep.vsize(s, 1, 2)


def test_xmss_formula_matches_real_implementation():
    qc = _load("qc4", ["quantum_colibri_router_v4.py", "../gym/quantum_colibri_router_v4.py"])
    x = qc.XMSS(height=4)
    assert qc.XMSS.sig_size(x.sign(b"m")) == rep.xmss_sig_bytes(4)
