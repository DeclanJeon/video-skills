"""Prepare offline request packets; never upload, submit, or invent native IDs."""
from pathlib import Path

from production.contracts import clip_for, fingerprint, ready_clips, selection_for, usable
from production.models import Authority, Binding, Capability, ContractError, Prepared, State
from production.files import verified_file, packet_hash


def prepare_request(state: State, clip_id: str, capability: Capability, authority: Authority,
                    bindings: tuple[Binding, ...], root: Path) -> Prepared:
    from production.adapters import verify_scope
    verify_scope(state, root)
    clip = clip_for(state, clip_id)
    if clip.id not in ready_clips(state):
        raise ContractError("dependency", f"{clip_id} is not ready")
    from production.approval import validate_approval
    validate_approval(state, clip_id, capability, authority, root)
    from production.gmf import enforce_prepare
    enforce_prepare(state, clip, bindings, root)
    from production.resolution_policy import enforce_production_resolution
    _ = enforce_production_resolution(capability, clip)
    from production.frame_lock import enforce_frame_lock
    _ = enforce_frame_lock(clip, capability, bindings, root)
    # Double-lock mandatory preproduction prompt fidelity QA (>=95%) before any generation submission
    if (root / "06_prompt" / "prompt-qa-report-v1.json").is_file() or (
        (root / "production-source-map-v1.json").is_file()
        and (root / "06_prompt").is_dir()
        and any((root / "06_prompt").glob("VPR-*.map.json"))
    ):
        import sys as _sys  # noqa: PLC0415
        _pre_scripts = str(Path(__file__).resolve().parents[2] / "video-preproduction-skills" / "scripts")
        if _pre_scripts not in _sys.path:
            _sys.path.insert(0, _pre_scripts)
        import prompt_fidelity_qa as _pqa_bind  # noqa: PLC0415
        _pqa_res = _pqa_bind.verify_gate(root, min_score=95.0)
        if _pqa_res.get("required") and not _pqa_res.get("ok"):
            first_blk = (_pqa_res.get("blockers") or [{}])[0]
            raise ContractError(
                "prompt_fidelity_qa",
                f"{first_blk.get('code', 'PQA03')}: {first_blk.get('message', 'prompt QA >=95% required before production')}",
            )
    if not authority.upload:
        raise ContractError("authority", "missing execution/transfer scope")
    if capability.observed_mode != capability.mode:
        raise ContractError("mode", "observed submit mode does not match approval")
    provider_params = clip.provider_params
    # "generic" is the DES-47 no-model compile target: the host-agnostic shape means the production-time
    # capability is the model decision, so it is not a specific compiled model that can mismatch.
    if (provider_params.get("target_model") and provider_params["target_model"] != "generic"
            and provider_params["target_model"] != capability.model):
        raise ContractError("target_model", "compiled target_model differs from the approved capability model")
    if provider_params.get("host") and provider_params["host"] != capability.transport:
        raise ContractError("host", "compiled host differs from the approved capability transport")
    if provider_params.get("generation_mode") and provider_params["generation_mode"] != capability.mode:
        raise ContractError("generation_mode", "compiled generation_mode differs from the approved capability mode")
    if provider_params.get("previs_usage") and not provider_params.get("generation_mode"):
        raise ContractError("generation_mode", "previs_usage requires an explicit compiled generation_mode")
    binding_evidence = provider_params.get("model_binding")
    if binding_evidence is not None:
        if not isinstance(binding_evidence, dict):
            raise ContractError("model_binding", "model_binding evidence must be an object")
        for key in ("prompt_card", "host", "target_model"):
            if not binding_evidence.get(key):
                raise ContractError(key, f"model_binding evidence missing {key}")
        if binding_evidence["target_model"] != capability.model:
            raise ContractError("target_model", "model_binding target_model differs from the approved capability model")
        if binding_evidence["host"] != capability.transport:
            raise ContractError("host", "model_binding host differs from the approved capability transport")
        if provider_params.get("prompt_card") != binding_evidence["prompt_card"]:
            raise ContractError("prompt_card", "model_binding prompt_card differs from provider_params.prompt_card")
        if binding_evidence.get("status") == "unsupported":
            raise ContractError("model_binding", "model binding is marked unsupported")
    if clip.provider_params.get("previs_bundle") and clip.provider_params.get("generation_mode") != capability.mode:
        raise ContractError("mode", "previs clip is a motion-transfer request; capability.mode must equal its generation_mode")
    from production.approval import requested_audio
    needs_audio = requested_audio(state, clip.id)
    if clip.duration_s not in capability.durations or (needs_audio and not capability.audio):
        raise ContractError("capability", "duration/audio unsupported")
    if len(bindings) > capability.max_references:
        raise ContractError("limit", "required refs exceed live contract")
    if clip.audio_path in ("native", "hybrid") and clip.cut_audio_path not in ("separate", "silent"):
        for vref in clip.character_voice_refs:
            if vref.kind == "voice_sample" and not capability.voice_reference:
                raise ContractError("voice_ref", "capability lacks voice_reference support")
            if vref.kind == "speech_video" and not capability.speech_video_reference:
                raise ContractError("voice_ref", "capability lacks speech_video_reference support")
    vref_kinds = {v.pin.id: v.kind for v in clip.character_voice_refs}
    for binding in bindings:
        if binding.role in ("voice_sample", "speech_video"):
            declared_kind = vref_kinds.get(binding.pin.id)
            if (binding.role == "voice_sample" or declared_kind == "voice_sample") and binding.modality == "video":
                raise ContractError("voice_ref", "still-image MP4 audio wrapping forbidden without explicit speech_video approval")
    if capability.mode_reference_caps is not None:
        cap_attr = capability.mode_reference_caps
        mode_map = {
            "i2v": cap_attr.i2v,
            "flf2v": cap_attr.flf2v,
            "keyframe_multi": cap_attr.keyframe_multi,
            "r2v": cap_attr.r2v,
            "video_edit": cap_attr.video_edit,
            "video_extend": cap_attr.video_extend,
        }
        mode_cap = mode_map.get(capability.mode)
        if mode_cap is not None:
            if capability.mode == "i2v" and bindings and not mode_cap.entities and mode_cap.images == 0:
                raise ContractError("slot_cap", "i2v mode rejects entity/reference bindings")
            img_cnt = sum(1 for b in bindings if b.modality == "image")
            vid_cnt = sum(1 for b in bindings if b.modality == "video")
            aud_cnt = sum(1 for b in bindings if b.modality == "audio")
            if capability.mode == "flf2v":
                flf_img_cap = max(2, mode_cap.images) if mode_cap.images else 2
                if img_cnt < 1 or img_cnt > flf_img_cap:
                    raise ContractError("slot_cap", f"flf2v mode requires 1..{flf_img_cap} image frame binding(s), got {img_cnt}")
            elif img_cnt > mode_cap.images or vid_cnt > mode_cap.videos or aud_cnt > mode_cap.audio:
                raise ContractError("slot_cap", "bindings exceed mode_reference_caps priority budget")
            if capability.mode == "flf2v" and (vid_cnt > mode_cap.videos or aud_cnt > mode_cap.audio):
                raise ContractError("slot_cap", "flf2v bindings exceed video/audio mode_reference_caps budget")
            speech_vid_cnt = sum(1 for b in bindings if b.role == "speech_video")
            if mode_cap.videos <= 1 and speech_vid_cnt > 1:
                raise ContractError("slot_cap", "multiple speech_video refs exceed single video slot; use cut_level fallback")
    _ = verified_file(root, capability.evidence)
    prompt = verified_file(root, clip.prompt).read_text()
    if clip.prompt.sha256 not in authority.allowed_hashes:
        raise ContractError("authority", "prompt transfer not approved")
    if len({b.native_reference_id for b in bindings}) != len(bindings):
        raise ContractError("binding", "duplicate native selected reference")
    expected_assets = {pin.id: pin for pin in clip.assets}
    if clip.provider_params.get("previs_bundle") or clip.provider_params.get("previs_usage"):
        expected_order = tuple(pin.id for pin in clip.assets)
        design_order = tuple(binding.pin.id for binding in bindings if binding.source_clip is None)
        if design_order != expected_order:
            raise ContractError("binding", "previs design asset order differs from the frozen reference plan")
    consumed_assets: set[str] = set()
    consumed_sources: set[tuple[str,str,str]] = set()
    for binding in bindings:
        if not binding.ready:
            raise ContractError("ready", binding.native_reference_id)
        if binding.role not in capability.roles:
            raise ContractError("role", binding.role)
        if binding.modality not in capability.modalities:
            raise ContractError("modality", binding.modality)
        _ = verified_file(root, binding.pin)
        if binding.pin.sha256 not in authority.allowed_hashes:
            raise ContractError("authority", f"unapproved ref {binding.pin.id}")
        if binding.source_clip is None:
            if expected_assets.get(binding.pin.id) != binding.pin:
                raise ContractError("binding", "unexpected identity/design asset")
            consumed_assets.add(binding.pin.id)
        else:
            refs = [ref for ref in clip.references if ref.source_clip == binding.source_clip and ref.role == binding.role and ref.modality == binding.modality]
            source = selection_for(state, binding.source_clip)
            if len(refs) != 1 or source is None or not usable(source, refs[0].imports):
                raise ContractError("binding", "source is not accepted for this role")
            ref = refs[0]
            _ = verified_file(root, source.approval.evidence)
            derived_ok = (
                binding.derived_from is not None
                and binding.derived_from.source_asset_sha256 == source.take.asset.sha256
                and binding.derived_from.source_range == source.take.source_range
                and binding.derived_from.output_sha256 == binding.pin.sha256
                and (
                    (binding.modality == "image" and binding.derived_from.transform == "extract_tail_frame")
                    or (binding.modality == "video" and binding.derived_from.transform == "extract_tail_slice")
                )
            )
            if ((not derived_ok and binding.pin != source.take.asset) or binding.source_range != source.take.source_range
                or binding.range_revision != source.take.range_revision
                or binding.acceptance_revision != source.acceptance_revision
                or binding.imports != ref.imports or binding.excludes != ref.excludes):
                raise ContractError("binding", "source/range/revision/attributes mismatch")
            consumed_sources.add((ref.source_clip,ref.role,ref.modality))
    if consumed_assets != set(expected_assets):
        raise ContractError("binding", "missing design asset")
    for ref in clip.references:
        key = (ref.source_clip,ref.role,ref.modality)
        if key not in consumed_sources and (ref.required or not ref.omission_evidence):
            raise ContractError("binding", "missing required predecessor role")
    packet = Prepared(clip_id=clip.id, fingerprint=fingerprint(state, clip.id),
        capability=capability, authority=authority, bindings=bindings, prompt=clip.prompt,
        prompt_text=prompt, audio_requested=needs_audio, audio_path=clip.audio_path, duration_s=clip.duration_s,
        request_hash="0" * 64, seed=clip.seed, palette_lock=clip.palette_lock,
        negative_prompt=clip.negative_prompt, provider_params=clip.provider_params)
    return packet.model_copy(update={"request_hash": packet_hash(packet)})
