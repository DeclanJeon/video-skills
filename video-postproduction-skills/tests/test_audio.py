"""Actual sample count/layout/decode and missing/fake-stem boundary; no meter-only or listening claim."""
import json
import math
import pytest
from conftest import require
from audio_support import tone,stem
from support import fixture,update_request,modify_authority


def test_audio_when_real_pcm_is_independently_decoded_and_measured(tmp_path):
    source=tone(tmp_path)
    pin=require("models","Pin").model_validate_json(source.model_dump_json())
    facts=require("audio","probe_audio")(tmp_path,pin)
    assert (facts.sample_rate,facts.channels,facts.sample_count)==(48000,2,24000)
    assert abs(facts.rms-0.2/math.sqrt(2))<0.00002
    assert len(facts.samples)==48000


@pytest.mark.parametrize("changes",[{"sample_count":23999},{"channels":1},{"sample_rate":44100},
    {"origin":"derived_from_mixed","role":"DX"}])
def test_stem_when_header_or_independent_origin_is_not_actual(tmp_path,changes):
    raw=stem(tmp_path)
    raw.update(changes)  # Keep physical stereo bytes fixed; mutate only the untrusted declaration.
    parsed=require("audio_models","StemAsset").model_validate_json(json.dumps(raw))
    with pytest.raises(require("errors","ContractError")):
        require("audio","verify_stem")(tmp_path,parsed)


def test_stem_when_actual_supplied_mono_is_not_mislabeled_as_stereo(tmp_path):
    raw=stem(tmp_path,channels=1)
    parsed=require("audio_models","StemAsset").model_validate_json(json.dumps(raw))
    actual=require("audio","verify_stem")(tmp_path,parsed)
    assert actual.channels==1 and actual.sample_count==24000


def test_intake_when_required_actual_separate_stem_is_supplied_can_be_adopted(tmp_path):
    request,production,handoff=fixture(tmp_path)
    provided=stem(tmp_path)
    request["stems"]=[provided]
    brief=json.loads((tmp_path/"brief.json").read_text());brief["required_stems"]=[provided["id"]]
    update_request(tmp_path,request,"brief","brief.json",brief)
    modify_authority(tmp_path,request,brief_digest=request["brief"]["sha256"],allowed_changes=["audio"],
                     assets=[provided["asset"],provided["independence_evidence"]])
    (tmp_path/"request.json").write_text(json.dumps(request))
    result=require("intake","load_intake")(tmp_path,tmp_path/"request.json")
    assert result.request.stems[0].id=="toneA"
    assert result.request.stems[0].sample_count==24000


def test_extract_native_audio_dx_fx_and_decode_ogg_mjpeg_to_48k_stereo(tmp_path):
    import subprocess
    from support import pin as raw_pin
    local_pin = require("admission", "local_pin")
    make_pin = lambda root, name, data=None: local_pin(raw_pin(root, name, data))

    video_path = tmp_path / "native_clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=blue:s=160x90:r=24:d=1",
            "-f", "lavfi", "-i", "sine=frequency=520:sample_rate=44100:duration=1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video_path),
        ],
        check=True, capture_output=True, timeout=30,
    )
    video_pin = make_pin(tmp_path, "native_clip.mp4")
    extracted_path = tmp_path / "dx_fx.wav"
    extracted_facts = require("audio", "extract_native_audio")(video_path, extracted_path)
    assert (extracted_facts.sample_rate, extracted_facts.channels) == (48000, 2)
    dx_pin = make_pin(tmp_path, "dx_fx.wav")
    ev_pin = make_pin(tmp_path, "dx_fx.txt", "extracted from native clip")
    dx_stem = require("audio_models", "StemAsset")(
        id="DX-FX-01",
        role="DX_FX",
        asset=dx_pin,
        sample_rate=48000,
        channels=2,
        sample_count=extracted_facts.sample_count,
        origin="extracted_from_native",
        independence_evidence=ev_pin,
        source_video=video_pin,
    )
    verified_dx = require("audio", "verify_stem")(tmp_path, dx_stem)
    assert verified_dx.sample_count == extracted_facts.sample_count

    bad_dx = dx_stem.model_copy(update={"source_video": None})
    with pytest.raises(require("errors", "ContractError")):
        require("audio", "verify_stem")(tmp_path, bad_dx)

    # .ogg Vorbis 32kHz mono -> 48kHz stereo WAV
    ogg_path = tmp_path / "amb_32k.ogg"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=180:sample_rate=32000:duration=0.5",
            "-ac", "1", "-c:a", "libvorbis", str(ogg_path),
        ],
        check=True, capture_output=True, timeout=30,
    )
    ogg_wav = tmp_path / "amb_48k.wav"
    ogg_facts = require("audio", "decode_to_48k_wav")(ogg_path, ogg_wav)
    assert (ogg_facts.sample_rate, ogg_facts.channels) == (48000, 2)
    ogg_pin = make_pin(tmp_path, "amb_48k.wav")
    assert require("audio", "probe_audio")(tmp_path, ogg_pin).channels == 2

    # MP3 44.1kHz stereo + mjpeg cover stream -> 48kHz stereo WAV (no video/mjpeg stream)
    cover_jpg = tmp_path / "cover.jpg"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=red:s=64x64:d=0.1", "-frames:v", "1", str(cover_jpg),
        ],
        check=True, capture_output=True, timeout=30,
    )
    mp3_path = tmp_path / "bgm_mjpeg.mp3"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100:duration=0.5",
            "-i", str(cover_jpg),
            "-map", "0:a", "-map", "1:v",
            "-c:a", "libmp3lame", "-c:v", "mjpeg", "-disposition:v:0", "attached_pic",
            str(mp3_path),
        ],
        check=True, capture_output=True, timeout=30,
    )
    mp3_wav = tmp_path / "bgm_48k.wav"
    mp3_facts = require("audio", "decode_to_48k_wav")(mp3_path, mp3_wav)
    assert (mp3_facts.sample_rate, mp3_facts.channels) == (48000, 2)
    mp3_pin = make_pin(tmp_path, "bgm_48k.wav")
    assert require("audio", "probe_audio")(tmp_path, mp3_pin).sample_rate == 48000

    # derived_from_cue stem provenance
    derived_pin = make_pin(tmp_path, "derived_bgm.wav", mp3_wav.read_bytes())
    derived_ev = make_pin(tmp_path, "derived_bgm.txt", "trimmed from cue")
    derived_stem = require("audio_models", "StemAsset")(
        id="BGM-CUE-01",
        role="MX",
        asset=derived_pin,
        sample_rate=48000,
        channels=2,
        sample_count=mp3_facts.sample_count,
        origin="derived_from_cue",
        independence_evidence=derived_ev,
        source_stem_pin=mp3_pin,
    )
    assert require("audio", "verify_stem")(tmp_path, derived_stem).sample_count == mp3_facts.sample_count
    with pytest.raises(require("errors", "ContractError")):
        require("audio", "verify_stem")(tmp_path, derived_stem.model_copy(update={"source_stem_pin": None}))


@pytest.mark.parametrize("seconds,rate", [(1, 24), (2, 24), (2, 30)])
def test_extract_native_audio_is_trimmed_or_padded_to_exact_picture_length(tmp_path, seconds, rate):
    import subprocess
    video = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=red:s=160x90:r={rate}:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video)],
                   check=True, capture_output=True, timeout=30)
    facts = require("audio", "extract_native_audio")(video, tmp_path / "dx.wav")
    assert facts.sample_count == seconds * 48000


def test_picture_sample_count_handles_vfr_containers_without_truncation():
    AudioDocument = require("audio", "AudioDocument")
    AudioStream = require("audio", "AudioStream")
    picture_sample_count = require("audio", "picture_sample_count")
    # Simulates CapCut/Dreamina VFR container: r_frame_rate=60/1, avg_frame_rate~=24.04fps, duration=15.016667s
    doc = AudioDocument(streams=(
        AudioStream(codec_type="video", nb_frames="361", r_frame_rate="60/1", avg_frame_rate="21660/901", duration="15.016667"),
        AudioStream(codec_type="audio", sample_rate=44100, channels=2, duration="15.103991"),
    ))
    samples = picture_sample_count(doc, 48000)
    assert samples == round(15.016667 * 48000)


def test_native_seam_crossfade_filter_builds_chain_and_validates():
    build = require("audio", "native_seam_crossfade_filter")
    assert build(2, 0.05) == "[0:a][1:a]acrossfade=d=0.05:c1=tri:c2=tri[a]"
    assert build(3, 0.04) == "[0:a][1:a]acrossfade=d=0.04:c1=tri:c2=tri[a1];[a1][2:a]acrossfade=d=0.04:c1=tri:c2=tri[a]"
    with pytest.raises(require("errors", "ContractError")):
        build(1, 0.05)
    with pytest.raises(require("errors", "ContractError")):
        build(2, 0.5)
