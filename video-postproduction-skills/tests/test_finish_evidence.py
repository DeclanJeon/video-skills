"""finish_evidence is judged by lineage and recorded measurements; absent evidence changes nothing."""
from conftest import require

A, B, C, X = "a" * 64, "b" * 64, "c" * 64, "f" * 64


def op(name, src, dst, **m):
    return require("finish_ops", "OpResult")(op=name, input_sha256=src, output_sha256=dst,
                                              command=("ffmpeg",), measurements=m)


def status(evidence, known=(A,)):
    return require("finish_evidence", "evidence_status")(tuple(evidence), frozenset(known))


def verdict(name):
    return getattr(require("quality_models", "QualityVerdict"), name)


def test_no_evidence_is_not_applicable():
    assert status(()) == verdict("NOT_APPLICABLE")


def test_chained_ops_from_known_source_pass():
    ev = (op("clean_dialogue", A, B),
          op("normalize_loudness", B, C, output_i=-14.2, output_tp=-1.3, target_i=-14.0, target_tp=-1.0))
    assert status(ev) == verdict("PASS")


def test_unknown_input_is_unverified():
    assert status((op("clean_dialogue", X, B),)) == verdict("UNVERIFIED")


def test_loudness_off_target_fails():
    ev = (op("normalize_loudness", A, B, output_i=-18.0, output_tp=-1.2, target_i=-14.0, target_tp=-1.0),)
    assert status(ev) == verdict("FAIL")


def test_true_peak_over_limit_fails():
    ev = (op("normalize_loudness", A, B, output_i=-14.0, output_tp=-0.2, target_i=-14.0, target_tp=-1.0),)
    assert status(ev) == verdict("FAIL")


def test_otio_without_roundtrip_fails():
    assert status((op("export_otio", A, B, roundtrip_equal=0.0),)) == verdict("FAIL")


def test_quality_measure_must_be_verified():
    assert status((op("measure_quality", A, A, ssim=0.99),)) == verdict("UNVERIFIED")
    assert status((op("measure_quality", A, A, ssim=0.99, verified=1.0),)) == verdict("PASS")


def test_combine_never_upgrades_existing_gate():
    combine = require("finish_evidence", "combine")
    V = require("quality_models", "QualityVerdict")
    assert combine(V.PASS, V.NOT_APPLICABLE) == V.PASS
    assert combine(V.PASS, V.FAIL) == V.FAIL
    assert combine(V.PASS, V.UNVERIFIED) == V.UNVERIFIED
    assert combine(V.UNVERIFIED, V.PASS) == V.UNVERIFIED
    assert combine(V.FAIL, V.PASS) == V.FAIL


def test_gate_split_routes_ops_to_pg3_or_pg5():
    split = require("finish_evidence", "for_gate")
    ev = (op("clean_dialogue", A, B), op("encode_delivery", B, C), op("measure_quality", A, C, verified=1.0))
    assert [e.op for e in split(ev, "PG3")] == ["clean_dialogue"]
    assert [e.op for e in split(ev, "PG5")] == ["encode_delivery", "measure_quality"]
