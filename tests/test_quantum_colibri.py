"""Pruebas para gym/quantum_colibri_router_v4.py  ->  pytest -q tests/test_quantum_colibri.py"""
import importlib.util
import os
import pathlib
import pytest

_here = pathlib.Path(__file__).resolve()
_candidates = [_here.parent / "quantum_colibri_router_v4.py",
               _here.parent.parent / "gym" / "quantum_colibri_router_v4.py"]
_path = next(p for p in _candidates if p.exists())
_spec = importlib.util.spec_from_file_location("qc4", _path)
qc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qc)


def test_xmss_roundtrip_and_tamper():
    x = qc.XMSS(height=3)
    pk = x.public_key
    sigs = [(f"m{i}".encode(), None) for i in range(8)]
    sigs = [(m, x.sign(m)) for m, _ in sigs]
    assert all(qc.XMSS.verify(pk, m, s) for m, s in sigs)
    assert not qc.XMSS.verify(pk, b"otro", sigs[0][1])
    assert not qc.XMSS.verify(pk, sigs[1][0], sigs[0][1])
    with pytest.raises(RuntimeError):
        x.sign(b"agotada")


def test_xmss_state_survives_restart(tmp_path):
    st = str(tmp_path / "state")
    seed = os.urandom(32)
    a = qc.XMSS(height=3, seed=seed, state_path=st)
    s0 = a.sign(b"a")
    b = qc.XMSS(height=3, seed=seed, state_path=st)   # "reinicio"
    s1 = b.sign(b"b")
    assert (s0["idx"], s1["idx"]) == (0, 1)           # nunca reutiliza indice


def test_shor_factor():
    for n, expect in ((15, {3, 5}), (21, {3, 7}), (35, {5, 7})):
        p, q = qc.ShorFactorExpert().attack(n)
        assert {p, q} == expect


def test_shor_ecdlp_and_order():
    e = qc.ShorExpert()
    assert qc.mul(e.r, e.G) is None
    assert e.attack(17) == 17


def test_grover_finds_solution():
    assert qc.GroverExpert(n_qubits=10, difficulty=2).attack() is not None


def test_lamport():
    o = qc.LamportOTS()
    s = o.sign(b"x")
    assert qc.LamportOTS.verify(o.pk, b"x", s) and not qc.LamportOTS.verify(o.pk, b"y", s)
