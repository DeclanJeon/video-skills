"""DES-35: previs_v2v cuts are standalone clips, never inside GEN packets."""
from cp2.prompt_batch import check_batch


def _packet(gen, offset, dur, cuts):
    return {
        "gen": gen, "global_offset_s": str(offset), "duration_s": str(dur),
        "screenplay": "SCR@v1", "fixed_block_baseline": "GEN-01@v1",
        "shots": [{"cut": c, "t": [str(a), str(b)], "segments": [{"t": [str(a), str(b)], "dialogue": []}]}
                  for c, a, b in cuts],
    }


BOARD = [
    {"cut": "S01-C01", "t_start": "0", "t_end": "3", "dialogue": "none", "render_mode": "i2v"},
    {"cut": "S01-C02", "t_start": "3", "t_end": "5", "dialogue": "none", "render_mode": "previs_v2v"},
    {"cut": "S01-C03", "t_start": "5", "t_end": "8", "dialogue": "none", "render_mode": "i2v"},
]


def test_previs_and_i2v_partition_covers_runtime():
    packets = [_packet("GEN-01", 0, 3, [("S01-C01", 0, 3)]), _packet("GEN-02", 5, 3, [("S01-C03", 0, 3)])]
    assert check_batch(BOARD, packets, "8") == []


def test_previs_v2v_cut_in_packet_is_rejected():
    packets = [_packet("GEN-01", 0, 3, [("S01-C01", 0, 3)]),
               _packet("GEN-02", 3, 5, [("S01-C02", 0, 2), ("S01-C03", 2, 5)])]
    findings = check_batch(BOARD, packets, "8")
    assert any(f["code"] == "PBG02" and "previs_v2v cut must not appear in GEN packet" in f["message"] for f in findings)


def test_board_with_only_previs_v2v_and_no_packets_passes():
    board = [{"cut": "S01-C01", "t_start": "0", "t_end": "5", "dialogue": "none", "render_mode": "previs_v2v"}]
    assert check_batch(board, [], "5") == []


def test_still_motion_message_unchanged():
    board = [
        {"cut": "S01-C01", "t_start": "0", "t_end": "3", "dialogue": "none", "render_mode": "i2v"},
        {"cut": "S01-C02", "t_start": "3", "t_end": "5", "dialogue": "none", "render_mode": "still_motion"},
    ]
    packets = [_packet("GEN-01", 0, 5, [("S01-C01", 0, 3), ("S01-C02", 3, 5)])]
    assert any("still_motion cut must not appear in GEN packet" in f["message"] for f in check_batch(board, packets, "5"))
