"""Actual FilmCraft full-picture + per-frame RGBA plate/text + SoundCraft WAV reintegration, not final human QA."""
import subprocess
import json
import pytest
from conftest import require
from finishing_support import build


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    return build(tmp_path_factory.mktemp("actual-three-craft-finishing"))


def rgb(path,frame):
    data=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-vf",f"select=eq(n\\,{frame})","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True,check=True,timeout=15).stdout
    return data


def test_finishing_when_actual_native_inputs_rejoin_and_independent_video_audio_are_present(finished):
    store,backend,packet,value=finished
    assert value.technical_verified and value.frame_count==144
    assert len(value.artifact_mapping)==38  # base movie +12 motion PNGs +24 literal text PNGs +one real mix
    facts=require("media","probe_video")(store.path.parent,value.artifact)
    assert facts.has_audio is True
    frame=rgb(store.path.parent/value.artifact.path,54)
    center=(45*160+80)*3;corner=(5*160+5)*3
    assert frame[center]>200 and frame[center+1]<40
    assert frame[corner+1]>80 and frame[corner]<40
    text=rgb(store.path.parent/value.artifact.path,30)
    assert sum(all(text[(y*160+x)*3+c]>200 for c in range(3)) for y in range(45,65) for x in range(55,105))>10
    assert not any(a.adopted for a in store.read_recorded().artifacts)


def test_finishing_when_actual_final_native_projection_can_be_registered_without_human_adoption(finished):
    store,backend,packet,value=finished
    state=store.read_recorded()
    artifact=store.record_materialization(state.jobs[-1].id,state.revision)
    assert artifact.pin==value.artifact and artifact.kind=="video"
    assert artifact.adopted is False


def test_finishing_when_consumed_plate_frame_is_lost_cannot_adopt_unchanged_final_file(finished):
    store,backend,packet,value=finished
    frame=next(p for p in value.related_assets if p.path.endswith(".png"))
    path=store.path.parent/frame.path;before=path.read_bytes();path.unlink()
    try:
        with pytest.raises(require("errors","ContractError")):
            backend.observe(store.read_recorded().jobs[-1])
    finally:path.write_bytes(before)


@pytest.mark.parametrize("diagnostic",["offlineMedia","warnings","result_path"])
def test_finishing_when_actual_export_diagnostic_is_not_clean_cannot_materialize(finished,diagnostic):
    store,backend,packet,value=finished
    plan=require("finishing_models","FinishingPlan").model_validate_json(packet.payload)
    path=plan.workspace/"stage3.stdout";before=path.read_bytes()
    raw=json.loads(before)
    if diagnostic=="result_path":raw["result"]["path"]="unrelated-output.mp4"
    else:raw[diagnostic]=["injected diagnostic, not actual vendor warning"]
    path.write_text(json.dumps(raw))
    try:
        with pytest.raises(require("errors","ContractError")):
            backend.observe(store.read_recorded().jobs[-1])
    finally:path.write_bytes(before)


def test_finishing_when_native_manual_projection_changes_requires_reimport(finished):
    store,backend,packet,value=finished
    path=store.path.parent/value.native_project.path;before=path.read_bytes();path.write_bytes(before+b"\n")
    try:
        with pytest.raises(require("errors","ContractError"),match="readback"):
            backend.observe(store.read_recorded().jobs[-1])
    finally:path.write_bytes(before)


def _setup_finishing_picture_store(root, *, with_audio: bool, allow_audio: bool):
    from support import fixture, json_pin, modify_authority, pin

    request, production, _handoff = fixture(root, with_audio=with_audio)
    modify_authority(
        root,
        request,
        allowed_changes=["composite", *(["audio"] if allow_audio else [])],
    )
    path = root / "project.json"
    path.write_text(json.dumps({"production": production.model_dump(mode="json")}))
    intake = require("intake", "load_intake")(root, root / "request.json", path)
    timeline = require("timeline", "build_timeline")(intake)
    store = require("ledger", "PostStore")(path)
    init_state = require("state_models", "PostState")(intake=intake, timelines=(timeline,))
    store.initialize(init_state)

    cap = require("backends.filmcraft", "FilmCraftBackend")(store, root / "pic-native").inspect()
    film_plan = require("backends.film_models", "FilmPlan")(
        workspace=(root / "pic-native" / "run-pic").absolute(),
        owner="pic",
        capability=cap,
        timeline=timeline,
        sources=intake.sources,
        profile=intake.profile,
        clip_audio_paths=intake.request.clip_audio_paths,
    )
    order = require("work_models", "WorkOrder").model_validate_json(
        json.dumps(
            {
                "id": "PIC",
                "domain": "picture",
                "branch": "main",
                "backend": "filmcraft",
                "source_refs": [s.source.model_dump() for s in intake.sources],
                "recipe": None,
                "dependencies": [s.asset.model_dump() for s in intake.sources],
                "output": "artifacts/PIC",
            }
        )
    )
    packet = require("backends.filmcraft", "FilmCraftBackend")(store, root / "pic-native").prepare(
        order, cap, store.read_recorded().intake.authority
    )
    film_plan = require("backends.film_models", "FilmPlan").model_validate_json(packet.payload)
    film_plan.workspace.mkdir(parents=True, exist_ok=True)
    pic_path = film_plan.workspace / "result.mp4"
    ff_args = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=160x90:r=24:d=6"]
    if with_audio:
        ff_args += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6", "-c:a", "aac", "-ac", "2", "-ar", "48000"]
    else:
        ff_args += ["-an"]
    subprocess.run([*ff_args, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(pic_path)], check=True, capture_output=True, timeout=30)

    film_clock = require("timeline_map", "FILM_CLOCK")
    map_frame = require("clock", "map_frame")
    fc_items = {}
    fc_clips = []
    for idx_s, seg in enumerate(timeline.segments, 1):
        src = next(s for s in intake.sources if s.source == seg.source)
        fc_items[str(idx_s)] = {
            "id": idx_s,
            "kind": {
                "Media": {
                    "offline": False,
                    "media": {"File": {"path": str((root / src.asset.path).absolute())}},
                    "info": {
                        "duration": map_frame(src.frame_count, src.rate, film_clock, rounding="exact"),
                        "video": {"has_alpha": False, "width": 160, "height": 90, "frame_rate": {"num": 24, "den": 1}},
                        "audio_streams": [{"channels": 2, "sample_rate": 48000}] if src.has_audio else [],
                    },
                }
            },
        }
        fc_clips.append(
            {
                "id": 100 + idx_s,
                "item": idx_s,
                "start": seg.timeline_range.start,
                "duration": seg.timeline_range.length,
                "source_in": map_frame(seg.source_range.start, src.rate, film_clock, rounding="exact"),
                "speed": 1.0,
                "reverse": False,
                "enabled": True,
            }
        )
    fc_items["99"] = {
        "id": 99,
        "kind": {
            "Sequence": {
                "settings": {"width": 160, "height": 90, "frame_rate": {"num": 24, "den": 1}, "sample_rate": 48000},
                "video_tracks": [{"items": fc_clips}],
                "audio_tracks": [],
            }
        },
    }
    (film_plan.workspace / "native.fcproj").write_text(
        json.dumps({"format": "filmcraft.project", "schema_version": 17, "project": {"items": fc_items}})
    )
    (film_plan.workspace / "stage3.stdout").write_text(
        json.dumps(
            {
                "job": 1,
                "path": str(pic_path),
                "offlineMedia": [],
                "warnings": [],
                "result": {"path": str(pic_path), "frames": 144, "bytes": pic_path.stat().st_size},
            }
        )
    )
    import hashlib
    job = store.record_reservation(packet, store.read_recorded().revision)
    ev = require("backends.film_models", "StageEvidence")(
        stage=3,
        pid=101,
        returncode=0,
        timed_out=False,
        stdout_sha256=hashlib.sha256((film_plan.workspace / "stage3.stdout").read_bytes()).hexdigest(),
        stderr_sha256="b" * 64,
        project_sha256=hashlib.sha256((film_plan.workspace / "native.fcproj").read_bytes()).hexdigest(),
        output_sha256=hashlib.sha256(pic_path.read_bytes()).hexdigest(),
    )
    receipt = require("job_models", "JobReceipt")(
        phase=require("job_models", "JobPhase").SUCCEEDED,
        request_hash=job.request_hash,
        job_id=f"filmcraft-{film_plan.owner}",
        evidence=ev.model_dump_json(),
    )
    store.record_observation(job.id, receipt, store.read_recorded().revision)
    pic_art = store.record_materialization(job.id, store.read_recorded().revision)
    return store, pic_art


def test_finishing_and_pg5_support_native_picture_audio_and_silent_master(tmp_path):
    from pydantic import ValidationError
    from quality_support import submission
    from support import json_pin

    finishing_models = require("finishing_models", "FinishingRecipe")
    with pytest.raises(ValidationError):
        finishing_models.model_validate_json(
            json.dumps({"format": "post-finishing/1", "id": "BAD1", "branch": "main", "picture": "A-PIC", "plates": []})
        )
    with pytest.raises(ValidationError):
        finishing_models.model_validate_json(
            json.dumps(
                {
                    "format": "post-finishing/1",
                    "id": "BAD2",
                    "branch": "main",
                    "picture": "A-PIC",
                    "plates": [],
                    "mix": "A-MIX",
                    "mix_mode": "silent_master",
                }
            )
        )

    for idx, (mode, with_audio, allow_audio) in enumerate(
        [("native_picture_audio", True, True), ("silent_master", False, False)]
    ):
        case_dir = tmp_path / f"case-{idx}-{mode}"
        case_dir.mkdir()
        store, pic_art = _setup_finishing_picture_store(case_dir, with_audio=with_audio, allow_audio=allow_audio)

        recipe_obj = finishing_models.model_validate_json(
            json.dumps(
                {
                    "format": "post-finishing/1",
                    "id": f"FIN-{idx}",
                    "branch": "main",
                    "picture": pic_art.id,
                    "plates": [],
                    "mix_mode": mode,
                }
            )
        )
        recipe_pin = require("admission", "local_pin")(json_pin(case_dir, "finishing.json", json.loads(recipe_obj.model_dump_json())))
        order = require("finishing", "prepare_finishing")(store.read_recorded(), recipe_pin, case_dir)
        assert order.dependencies == (pic_art.pin,)

        backend = require("backends.finishing", "FinishingBackend")(store, case_dir / "finishing-native")
        cap = backend.inspect()
        packet = backend.prepare(order, cap, store.read_recorded().intake.authority)
        plan = require("finishing_models", "FinishingPlan").model_validate_json(packet.payload)
        assert plan.inputs.mix is None and plan.inputs.mix_mode == mode

        imp_lines = [json.loads(line) for line in require("backends.finishing_native", "imports")(plan, case_dir).decode().splitlines()]
        seq_step = next(s for s in imp_lines if s["id"] == "file.newSequence")
        assert seq_step["params"]["audio"] == (1 if with_audio else 0)
        rows = require("backends.finishing_native", "expected_placements")(plan)
        assert all(r.track != "A1" for r in rows)

        master_rel = "renders/master.mp4"
        (case_dir / "renders").mkdir(exist_ok=True)
        ff_master = ["ffmpeg", "-v", "error", "-i", str(case_dir / pic_art.pin.path), "-c:v", "copy"]
        if with_audio:
            ff_master += ["-c:a", "copy"]
        else:
            ff_master += ["-an"]
        import hashlib
        subprocess.run([*ff_master, str(case_dir / master_rel)], check=True, capture_output=True, timeout=30)
        master_sha = hashlib.sha256((case_dir / master_rel).read_bytes()).hexdigest()
        master_pin = require("common", "Pin")(id=f"FIN-{idx}", version="1", path=master_rel, sha256=master_sha)

        require("backends.finishing_audio", "verify_mix")(plan, master_pin, case_dir)

        plan.workspace.mkdir(parents=True, exist_ok=True)
        run_master = plan.workspace / "master.mp4"
        run_master.write_bytes((case_dir / master_rel).read_bytes())
        total_ticks = require("clock", "map_frame")(144, plan.inputs.profile.fps, require("timeline_map", "FILM_CLOCK"), rounding="exact")
        fc_item = {
            "id": 1,
            "kind": {
                "Media": {
                    "offline": False,
                    "media": {"File": {"path": str((case_dir / pic_art.pin.path).absolute())}},
                    "info": {
                        "duration": total_ticks,
                        "video": {"has_alpha": False, "width": 160, "height": 90, "frame_rate": {"num": 24, "den": 1}},
                        "audio_streams": [{"channels": 2, "sample_rate": 48000}] if with_audio else [],
                    },
                }
            },
        }
        seq_item = {
            "id": 2,
            "kind": {
                "Sequence": {
                    "settings": {
                        "width": 160,
                        "height": 90,
                        "frame_rate": {"num": 24, "den": 1},
                        "sample_rate": 48000,
                    },
                    "video_tracks": [
                        {
                            "items": [
                                {
                                    "id": 10,
                                    "item": 1,
                                    "start": 0,
                                    "duration": total_ticks,
                                    "source_in": 0,
                                    "speed": 1.0,
                                    "reverse": False,
                                    "enabled": True,
                                }
                            ]
                        }
                    ],
                    "audio_tracks": [],
                }
            },
        }
        fc_proj = {
            "format": "filmcraft.project",
            "schema_version": 17,
            "project": {"items": {"1": fc_item, "2": seq_item}},
        }
        (plan.workspace / "native.fcproj").write_text(json.dumps(fc_proj))
        run_pin = require("common", "Pin")(
            id=order.id,
            version="1",
            path=run_master.relative_to(case_dir).as_posix(),
            sha256=master_sha,
        )
        export_doc = {
            "job": 1,
            "path": str(run_master),
            "offlineMedia": [],
            "warnings": [],
            "result": {"path": str(run_master), "frames": 144, "bytes": run_master.stat().st_size},
        }
        (plan.workspace / "stage3.stdout").write_text(json.dumps(export_doc))
        fin_job = store.record_reservation(packet, store.read_recorded().revision)
        stage_ev = require("backends.film_models", "StageEvidence")(
            stage=3,
            pid=202,
            returncode=0,
            timed_out=False,
            stdout_sha256=hashlib.sha256((plan.workspace / "stage3.stdout").read_bytes()).hexdigest(),
            stderr_sha256="c" * 64,
            project_sha256=hashlib.sha256((plan.workspace / "native.fcproj").read_bytes()).hexdigest(),
            output_sha256=master_sha,
        )
        fin_receipt = require("job_models", "JobReceipt")(
            phase=require("job_models", "JobPhase").SUCCEEDED,
            request_hash=fin_job.request_hash,
            job_id=f"finishing-{plan.owner}",
            evidence=stage_ev.model_dump_json(),
        )
        store.record_observation(fin_job.id, fin_receipt, store.read_recorded().revision)
        obs = backend.observe(store.read_recorded().jobs[-1])
        assert obs.technical_verified is True and obs.artifact.sha256 == master_sha and obs.artifact.path == run_pin.path
        fin_art = store.record_materialization(fin_job.id, store.read_recorded().revision)

        qa_sub = submission(store, fin_art, id=f"QA-{mode}")
        if with_audio:
            qa_sub = qa_sub.model_copy(
                update={"coverage": tuple(c.model_copy(update={"audio_observed": True}) for c in qa_sub.coverage)}
            )
        qa_rep = require("quality", "evaluate_submission")(store.read_recorded(), qa_sub, store.path)
        assert qa_rep.scope_passed is True and next(g for g in qa_rep.gates if g.id == "PG5").status.value == "pass"

        if mode == "native_picture_audio":
            bad_sub = qa_sub.model_copy(update={"id": "QA-BAD-SILENT"})
            # Replace run_master bytes with silent video -> PG5 must fail!
            silent_bad = case_dir / "bad-silent.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(case_dir / pic_art.pin.path), "-c:v", "copy", "-an", str(silent_bad)], check=True, capture_output=True, timeout=30)
            bad_bytes = silent_bad.read_bytes()
            orig_bytes = run_master.read_bytes()
            try:
                run_master.write_bytes(bad_bytes)
                bad_pin = fin_art.pin.model_copy(update={"sha256": hashlib.sha256(bad_bytes).hexdigest()})
                bad_art = fin_art.model_copy(update={"pin": bad_pin})
                cur = store.read_recorded()
                bad_state = cur.model_copy(update={"artifacts": (*cur.artifacts[:-1], bad_art)})
                bad_qa = require("quality", "evaluate_submission")(
                    bad_state,
                    bad_sub.model_copy(update={"artifact": bad_pin, "checks": tuple(c.model_copy(update={"artifact": bad_pin}) for c in bad_sub.checks)}),
                    store.path,
                )
                assert next(g for g in bad_qa.gates if g.id == "PG5").status.value == "fail"
            finally:
                run_master.write_bytes(orig_bytes)

        # Delivery with mix=None (even when include_mix=True) must handle mix is None cleanly
        from test_delivery import contract
        reviewed_state = require("quality", "review_artifact")(store.read_recorded(), qa_sub, store.path)
        c = contract(store, fin_art, id=f"DEL-{idx}", output=f"deliveries/{mode}", include_mix=True)
        bundle = require("delivery", "build_delivery")(reviewed_state, c, store.path)
        assert not (case_dir / bundle.path / "audio/mix.wav").exists()


def test_filmcraft_handles_mixed_voiced_and_silent_timeline(tmp_path):
    from support import fixture

    request, production, _handoff = fixture(tmp_path, with_audio=True)
    request["clip_audio_paths"] = [
        {"clip_id": "C1", "audio_path": "silent"},
        {"clip_id": "C2", "audio_path": "native"},
        {"clip_id": "C3", "audio_path": "separate"},
    ]
    (tmp_path / "request.json").write_text(json.dumps(request))
    path = tmp_path / "project.json"
    path.write_text(json.dumps({"production": production.model_dump(mode="json")}))
    intake = require("intake", "load_intake")(tmp_path, tmp_path / "request.json", path)
    timeline = require("timeline", "build_timeline")(intake)
    store = require("ledger", "PostStore")(path)
    store.initialize(require("state_models", "PostState")(intake=intake, timelines=(timeline,)))

    backend = require("backends.filmcraft", "FilmCraftBackend")(store, tmp_path / "film-native")
    cap = backend.inspect()
    plan = require("backends.film_models", "FilmPlan")(
        workspace=(tmp_path / "film-native" / "run-mixed").absolute(),
        owner="mixed",
        capability=cap,
        timeline=timeline,
        sources=intake.sources,
        profile=intake.profile,
        clip_audio_paths=intake.request.clip_audio_paths,
    )
    assert require("backends.film_native", "plan_exports_audio")(plan) is True
    assert require("backends.film_native", "segment_uses_audio")(plan, intake.sources[0]) is False
    assert require("backends.film_native", "segment_uses_audio")(plan, intake.sources[1]) is True
    assert require("backends.film_native", "segment_uses_audio")(plan, intake.sources[2]) is False

    all_silent_plan = plan.model_copy(
        update={
            "clip_audio_paths": tuple(
                require("intake_models", "ClipAudioPathEntry")(clip_id=f"C{i}", audio_path="silent") for i in (1, 2, 3)
            )
        }
    )
    assert require("backends.film_native", "plan_exports_audio")(all_silent_plan) is False
