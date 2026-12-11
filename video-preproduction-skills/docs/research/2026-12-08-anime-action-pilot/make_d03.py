import json
spec = {"schema_version": "camera-spatial-1.0", "version": "1.0", "artifact_id": "CAM-D03", "project_id": "anime-pilot",
        "fps": 24, "resolution": [1280, 720],
        "subjects": [{"id": "ATK", "size_m": [0.5, 0.35, 1.75], "position": [-3.6, 0.8, 0]},
                     {"id": "DEF", "size_m": [0.5, 0.35, 1.75], "position": [1.8, 0.8, 0]}],
        "obstacles": [{"id": "PIL1", "size_m": [0.4, 0.4, 3.0], "position": [-2.5, 3.5, 0]},
                      {"id": "PIL2", "size_m": [0.4, 0.4, 3.0], "position": [2.5, 3.5, 0]}],
        "shots": [{"id": "D03", "scene_id": "S01", "purpose": "attack-vs-dodge pair choreography",
                   "motion_reason": "timed slash and dodge roll", "duration_frames": 96, "subject_ids": ["ATK", "DEF"],
                   "subject_tracks": [
                     {"subject_id": "ATK", "interpolation": "linear",
                      "keyframes": [{"frame": 0, "position": [-3.6, 0.8, 0]}, {"frame": 80, "position": [0.9, 0.8, 0]}, {"frame": 95, "position": [0.9, 0.8, 0]}]},
                     {"subject_id": "DEF", "interpolation": "linear",
                      "keyframes": [{"frame": 0, "position": [1.8, 0.8, 0]}, {"frame": 95, "position": [1.8, 0.8, 0]}]}],
                   "camera": {"sensor_width_mm": 36, "lens_mm": 30, "clip_start_m": 0.1, "clip_end_m": 100, "roll_deg": 0,
                     "clearance_radius_m": 0.2, "interpolation": "linear",
                     "keyframes": [
                       {"frame": 0, "position": [0.0, -3.2, 0.6], "target": [-2.5, 0.8, 1.3], "lens_mm": 30},
                       {"frame": 48, "position": [0.0, -3.0, 0.6], "target": [0.2, 0.8, 1.2], "lens_mm": 30},
                       {"frame": 95, "position": [0.0, -3.0, 0.6], "target": [1.8, 0.8, 1.1], "lens_mm": 30}]}}]}
json.dump(spec, open("spec_D03.json", "w"), indent=1)
print("spec written")
