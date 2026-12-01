"""Real native sample-offset/gain/stereo mix and independent waveform comparison; not listening QA."""
import json
import pytest
from conftest import require
from support import fixture,json_pin,update_request,modify_authority
from audio_support import stem


def setup(root,mono=False,**recipe_changes):
    request,production,handoff=fixture(root)
    stems=[stem(root,"toneA",channels=1 if mono else 2),stem(root,"toneB",frequency=880)]
    request["stems"]=stems
    brief=json.loads((root/"brief.json").read_text());brief["required_stems"]=[s["id"] for s in stems]
    update_request(root,request,"brief","brief.json",brief)
    assets=[p for s in stems for p in (s["asset"],s["independence_evidence"])]
    modify_authority(root,request,brief_digest=request["brief"]["sha256"],allowed_changes=["audio"],assets=assets)
    (root/"request.json").write_text(json.dumps(request))
    path=root/"project.json";path.write_text(json.dumps({"production":production.model_dump(mode="json")}))
    intake=require("intake","load_intake")(root,root/"request.json",path)
    timeline=require("timeline","build_timeline")(intake)
    state=require("state_models","PostState")(intake=intake,timelines=(timeline,))
    store=require("ledger","PostStore")(path);store.initialize(state)
    picture=production.selections[0].take.asset
    recipe={"format":"post-sound/1","sample_rate":48000,"channels":2,"sample_count":96000,
        "picture":picture.model_dump(),"picture_fps":{"num":24,"den":1},
        "cues":[{"id":"CUE-A","stem_id":"toneA","at_sample":0,"gain_db":-6},
                {"id":"CUE-B","stem_id":"toneB","at_sample":24000,"gain_db":-12}],**recipe_changes}
    rp=json_pin(root,"sound-recipe.json",recipe)
    order=require("work_models","WorkOrder").model_validate_json(json.dumps({"id":"NATIVE-SOUND","domain":"sound","branch":"main","backend":"soundcraft","source_refs":[intake.sources[0].source.model_dump()],"recipe":rp.model_dump(),"dependencies":[*assets,picture.model_dump()],"output":"mixes/current.wav"}))
    backend=require("backends.soundcraft","SoundCraftBackend")(store,root/"sound-native")
    cap=backend.inspect()
    return store,backend,order,cap


def rendered(root,mono=False):
    store,backend,order,cap=setup(root,mono=mono)
    packet=backend.prepare(order,cap,store.read_recorded().intake.authority)
    with store.transaction(0) as tx:tx.state=require("jobs","reserve_work")(tx.state,packet)
    result=backend.execute(packet);assert result.phase=="succeeded"
    return store,backend,packet,backend.observe(store.read_recorded().jobs[0])


@pytest.mark.parametrize("mono",[False,True])
def test_soundcraft_when_actual_layout_sample_offsets_and_gain_match_independent_audio(tmp_path,mono):
    store,backend,packet,value=rendered(tmp_path,mono)
    assert value.media_kind=="audio"
    assert (value.sample_count,value.sample_rate,value.channels)==(96000,48000,2)
    assert value.technical_verified is True
    assert len(value.audio_mapping)==2
    assert value.audio_mapping[1].mix_samples.start==24000
    assert value.audio_mapping[0].native_track!=value.audio_mapping[1].native_track
    assert not store.read_recorded().artifacts  # A native mix is not a human-listened approved master.


@pytest.mark.parametrize("changes",[{"channels":6},{"sample_rate":44100},{"sample_count":95000},{"format":"AAF"}])
def test_soundcraft_when_unsupported_or_mismatched_format_clock_length_is_not_guessed(tmp_path,changes):
    store,backend,order,cap=setup(tmp_path,**changes)
    with pytest.raises(require("errors","ContractError")):
        backend.prepare(order,cap,store.read_recorded().intake.authority)


def test_soundcraft_when_actual_bounce_replaced_with_silence_is_not_adopted(tmp_path):
    store,backend,packet,value=rendered(tmp_path)
    from audio_support import tone
    tone(tmp_path,"not-the-mix.wav",frames=96000,frequency=0)
    (tmp_path/value.artifact.path).write_bytes((tmp_path/"not-the-mix.wav").read_bytes())
    with pytest.raises(require("errors","ContractError")):
        backend.observe(store.read_recorded().jobs[0])


def test_soundcraft_when_native_track_or_sample_offset_changes_requires_reimport(tmp_path):
    store,backend,packet,value=rendered(tmp_path)
    project=tmp_path/value.native_project.path
    raw=project.read_text();project.write_text(raw+"\n ")  # Exact native bytes are pinned even if semantic JSON is similar.
    with pytest.raises(require("errors","ContractError"),match="readback"):
        backend.observe(store.read_recorded().jobs[0])


def test_soundcraft_rejects_unapproved_picture_audio_by_default(tmp_path):
    request, production, _ = fixture(tmp_path, with_audio=True)
    stems = [stem(tmp_path, "toneA"), stem(tmp_path, "toneB", frequency=880)]
    request["stems"] = stems
    brief = json.loads((tmp_path / "brief.json").read_text())
    brief["required_stems"] = [s["id"] for s in stems]
    update_request(tmp_path, request, "brief", "brief.json", brief)
    assets = [p for s in stems for p in (s["asset"], s["independence_evidence"])]
    modify_authority(tmp_path, request, brief_digest=request["brief"]["sha256"], allowed_changes=["audio"], assets=assets)
    (tmp_path / "request.json").write_text(json.dumps(request))
    path = tmp_path / "project.json"
    path.write_text(json.dumps({"production": production.model_dump(mode="json")}))
    intake = require("intake", "load_intake")(tmp_path, tmp_path / "request.json", path)
    timeline = require("timeline", "build_timeline")(intake)
    state = require("state_models", "PostState")(intake=intake, timelines=(timeline,))
    store = require("ledger", "PostStore")(path)
    store.initialize(state)
    picture = production.selections[0].take.asset
    recipe = {
        "format": "post-sound/1",
        "sample_rate": 48000,
        "channels": 2,
        "sample_count": 96000,
        "picture": picture.model_dump(),
        "picture_fps": {"num": 24, "den": 1},
        "cues": [{"id": "CUE-A", "stem_id": "toneA", "at_sample": 0, "gain_db": -6}],
    }
    rp = json_pin(tmp_path, "sound-recipe.json", recipe)
    order = require("work_models", "WorkOrder").model_validate_json(json.dumps({
        "id": "NATIVE-SOUND-REJECT",
        "domain": "sound",
        "branch": "main",
        "backend": "soundcraft",
        "source_refs": [intake.sources[0].source.model_dump()],
        "recipe": rp.model_dump(),
        "dependencies": [*assets, picture.model_dump()],
        "output": "mixes/rejected.wav",
    }))
    backend = require("backends.soundcraft", "SoundCraftBackend")(store, tmp_path / "sound-native")
    cap = backend.inspect()
    with pytest.raises(require("errors", "ContractError"), match="silent"):
        backend.prepare(order, cap, store.read_recorded().intake.authority)


def test_soundcraft_mixes_native_picture_audio_with_ducked_bgm_trim_and_post_stems(tmp_path):
    from audio_support import tone
    from support import pin as raw_pin
    local_pin = require("admission", "local_pin")
    make_pin = lambda root, name, data=None: local_pin(raw_pin(root, name, data))

    request, production, _ = fixture(tmp_path, with_audio=True)
    picture = local_pin(production.selections[0].take.asset)
    dx_wav = tmp_path / "native_dx_fx.wav"
    dx_facts = require("audio", "extract_native_audio")(tmp_path / picture.path, dx_wav)
    dx_pin = make_pin(tmp_path, "native_dx_fx.wav")
    dx_ev = make_pin(tmp_path, "native_dx_fx.txt", "extracted from native take")
    dx_stem = require("audio_models", "StemAsset")(
        id="DX-FX-NATIVE",
        role="DX_FX",
        asset=dx_pin,
        sample_rate=48000,
        channels=2,
        sample_count=dx_facts.sample_count,
        origin="extracted_from_native",
        independence_evidence=dx_ev,
        source_video=picture,
    )
    request["stems"] = [dx_stem.model_dump()]
    brief = json.loads((tmp_path / "brief.json").read_text())
    brief["required_stems"] = ["DX-FX-NATIVE"]
    update_request(tmp_path, request, "brief", "brief.json", brief)
    assets = [dx_pin.model_dump(), dx_ev.model_dump()]
    modify_authority(tmp_path, request, brief_digest=request["brief"]["sha256"], allowed_changes=["audio"], assets=assets)
    (tmp_path / "request.json").write_text(json.dumps(request))
    path = tmp_path / "project.json"
    path.write_text(json.dumps({"production": production.model_dump(mode="json")}))
    intake = require("intake", "load_intake")(tmp_path, tmp_path / "request.json", path)
    timeline = require("timeline", "build_timeline")(intake)

    # Register post_stems BGM directly on PostState (not in intake.request.stems)
    bgm_pin = local_pin(tone(tmp_path, "post_bgm.wav", frequency=220, frames=144000, rate=48000, channels=2))
    bgm_ev = make_pin(tmp_path, "post_bgm.txt", "post-sourced BGM cue stem")
    bgm_stem = require("audio_models", "StemAsset")(
        id="POST-BGM-01",
        role="MX",
        asset=bgm_pin,
        sample_rate=48000,
        channels=2,
        sample_count=144000,
        origin="provided_separate",
        independence_evidence=bgm_ev,
    )
    state = require("state_models", "PostState")(
        intake=intake,
        timelines=(timeline,),
        post_stems=(bgm_stem,),
    )
    store = require("ledger", "PostStore")(path)
    store.initialize(state)

    recipe = {
        "format": "post-sound/1",
        "sample_rate": 48000,
        "channels": 2,
        "sample_count": 96000,
        "picture": picture.model_dump(),
        "picture_fps": {"num": 24, "den": 1},
        "allow_picture_audio": True,
        "cues": [
            {
                "id": "CUE-DX",
                "stem_id": "DX-FX-NATIVE",
                "at_sample": 0,
                "length_samples": 96000,
                "gain_db": 0.0,
                "bus": "DX",
            },
            {
                "id": "CUE-BGM",
                "stem_id": "POST-BGM-01",
                "at_sample": 12000,
                "source_in_sample": 24000,
                "length_samples": 72000,
                "bus": "MX",
                "fade_in_samples": 4800,
                "fade_out_samples": 4800,
                "gain_db": -6.0,
                "gain_envelope": [
                    {"at_sample": 12000, "gain_db": -6.0},
                    {"at_sample": 24000, "gain_db": -18.0},
                    {"at_sample": 60000, "gain_db": -18.0},
                    {"at_sample": 84000, "gain_db": -6.0},
                ],
            },
        ],
    }
    rp = json_pin(tmp_path, "sound-recipe-native.json", recipe)
    deps = [*assets, bgm_pin.model_dump(), bgm_ev.model_dump(), picture.model_dump()]
    order = require("work_models", "WorkOrder").model_validate_json(json.dumps({
        "id": "NATIVE-SOUND-DUCK",
        "domain": "sound",
        "branch": "main",
        "backend": "soundcraft",
        "source_refs": [intake.sources[0].source.model_dump()],
        "recipe": rp.model_dump(),
        "dependencies": deps,
        "output": "mixes/native-ducked.wav",
    }))
    backend = require("backends.soundcraft", "SoundCraftBackend")(store, tmp_path / "sound-native")
    cap = backend.inspect()
    packet = backend.prepare(order, cap, store.read_recorded().intake.authority)
    with store.transaction(0) as tx:
        tx.state = require("jobs", "reserve_work")(tx.state, packet)
    receipt = backend.execute(packet)
    assert receipt.phase == "succeeded"
    obs = backend.observe(store.read_recorded().jobs[0])
    assert obs.technical_verified is True
    assert (obs.sample_count, obs.sample_rate, obs.channels) == (96000, 48000, 2)
    assert len(obs.audio_mapping) == 2
    assert obs.audio_mapping[1].source_samples.start == 24000
    assert obs.audio_mapping[1].source_samples.end == 96000
    assert obs.audio_mapping[1].mix_samples.start == 12000
    assert obs.audio_mapping[1].mix_samples.end == 84000
