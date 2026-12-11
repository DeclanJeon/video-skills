import json
# D04 capstone: ninja idles -> dodge-rolls forward -> runs in -> slashes (sequence + upper layer + tracking cam)
spec = {"schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM-D04", "project_id": "anime-pilot",
        "fps": 24, "resolution": [1280, 720],
        "subjects": [{"id": "CH01", "size_m": [0.5, 0.35, 1.75], "position": [-2.8, 0.8, 0]}],
        "obstacles": [{"id": "PIL1", "size_m": [0.4, 0.4, 3.0], "position": [-4.5, 4.5, 0]},
                      {"id": "PIL2", "size_m": [0.4, 0.4, 3.0], "position": [4.8, 4.5, 0]}],
        "shots": [{"id": "D04", "scene_id": "S01", "purpose": "chained combo capstone",
                   "motion_reason": "idle dodge run slash chain", "duration_frames": 120, "subject_ids": ["CH01"],
                   "subject_tracks": [{"subject_id": "CH01", "interpolation": "linear",
                     "keyframes": [{"frame": 0, "position": [-2.8, 0.8, 0]},
                                   {"frame": 30, "position": [-2.8, 0.8, 0]},
                                   {"frame": 119, "position": [2.2, 0.8, 0]}]}],
                   "camera": {"sensor_width_mm": 36, "lens_mm": 30, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0,
                     "clearance_radius_m": 0.2, "interpolation": "linear",
                     "keyframes": [
                       {"frame": 0, "position": [0.2, -3.4, 0.6], "target": [-2.6, 0.8, 1.25], "lens_mm": 30},
                       {"frame": 60, "position": [0.2, -3.2, 0.6], "target": [-0.3, 0.8, 1.2], "lens_mm": 30},
                       {"frame": 119, "position": [0.2, -3.2, 0.6], "target": [2.2, 0.8, 1.1], "lens_mm": 30}]}}]}
json.dump(spec, open("spec_D04.json", "w"), indent=1)
# chain: idle 1.0s -> dodge_roll (ends ~2.0) -> run 1.9s (ends ~3.9) ; slash layered at 3.0s near the end of the run ; then 1s idle-out tail
json.dump({"mannequins": {"CH01": {"facing_deg": "auto", "height": 1.72,
    "motion_clip": {"sequence": [
        {"clip": "idle_breathe", "duration": 1.0},
        {"clip": "dodge_roll"},
        {"clip": "run_cycle", "duration": 1.9},
        {"clip": "idle_breathe", "duration": 1.0}]},
    "upper_layer": {"clip": "swing_attack", "arm": "right", "at": 3.1},
    "equip": [{"kind": "sword", "socket": "weapon_R"}]}}}, open("extras_D04.json", "w"), indent=1)
print("D04 written")
