import json
# D05: 3-person melee — hero rolls+runs+slashes enemy1 (who hit-reacts) while enemy2 charges in from the right
spec = {"schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM-D05", "project_id": "anime-pilot",
        "fps": 24, "resolution": [1280, 720],
        "subjects": [{"id": "HERO", "size_m": [0.5, 0.35, 1.75], "position": [-3.0, 0.8, 0]},
                     {"id": "EN1", "size_m": [0.5, 0.35, 1.75], "position": [1.2, 0.8, 0]},
                     {"id": "EN2", "size_m": [0.5, 0.35, 1.75], "position": [5.5, 1.5, 0]}],
        "obstacles": [{"id": "PIL1", "size_m": [0.4, 0.4, 3.0], "position": [-4.5, 4.5, 0]},
                      {"id": "PIL2", "size_m": [0.4, 0.4, 3.0], "position": [4.8, 4.5, 0]}],
        "shots": [{"id": "D05", "scene_id": "S01", "purpose": "3-person melee validation",
                   "motion_reason": "hero combo vs two enemies", "duration_frames": 120, "subject_ids": ["HERO", "EN1", "EN2"],
                   "subject_tracks": [
                     {"subject_id": "HERO", "interpolation": "linear",
                      "keyframes": [{"frame": 0, "position": [-3.0, 0.8, 0]}, {"frame": 24, "position": [-3.0, 0.8, 0]},
                                    {"frame": 100, "position": [0.3, 0.8, 0]}, {"frame": 119, "position": [0.3, 0.8, 0]}]},
                     {"subject_id": "EN1", "interpolation": "linear",
                      "keyframes": [{"frame": 0, "position": [1.2, 0.8, 0]}, {"frame": 119, "position": [1.2, 0.8, 0]}]},
                     {"subject_id": "EN2", "interpolation": "linear",
                      "keyframes": [{"frame": 0, "position": [5.5, 1.5, 0]}, {"frame": 60, "position": [5.5, 1.5, 0]},
                                    {"frame": 119, "position": [2.6, 0.9, 0]}]}],
                   "camera": {"sensor_width_mm": 36, "lens_mm": 28, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0,
                     "clearance_radius_m": 0.2, "interpolation": "linear",
                     "keyframes": [
                       {"frame": 0, "position": [0.5, -3.6, 0.6], "target": [-2.6, 0.9, 1.25], "lens_mm": 28},
                       {"frame": 70, "position": [0.5, -3.4, 0.6], "target": [0.3, 0.9, 1.2], "lens_mm": 28},
                       {"frame": 119, "position": [0.5, -3.4, 0.6], "target": [1.6, 0.9, 1.1], "lens_mm": 28}]}}]}
json.dump(spec, open("spec_D05.json", "w"), indent=1)
json.dump({"mannequins": {
    "HERO": {"facing_deg": "auto", "height": 1.75,
             "motion_clip": {"sequence": [
                 {"clip": "idle_breathe", "duration": 0.8},
                 {"clip": "dodge_roll"},
                 {"clip": "run_cycle", "duration": 1.8},
                 {"clip": "idle_breathe", "duration": 1.2}]},
             "upper_layer": {"clip": "swing_attack", "arm": "right", "at": 3.2},
             "equip": [{"kind": "sword", "socket": "weapon_R"}]},
    "EN1": {"facing_deg": -90, "height": 1.78,
            "motion_clip": {"sequence": [
                {"clip": "idle_breathe", "duration": 3.4},
                {"clip": "hit_react"},
                {"clip": "idle_breathe", "duration": 1.0}]}},
    "EN2": {"facing_deg": "auto", "height": 1.72,
            "motion_clip": {"sequence": [
                {"clip": "idle_breathe", "duration": 2.5},
                {"clip": "run_cycle", "duration": 2.5}]}}
}}, open("extras_D05.json", "w"), indent=1)
print("D05 written")
