import json
# sequence smoke test: idle 1.2s -> dodge_roll -> run 1.6s — visible chained combo
spec = json.load(open("spec_D01.json"))
spec["shots"][0]["id"] = "SEQ1"
shot = spec["shots"][0]
shot["subject_tracks"] = [{"subject_id": "CH01", "interpolation": "linear",
    "keyframes": [{"frame": 0, "position": [-1.5, 0.8, 0]}, {"frame": 95, "position": [2.0, 0.8, 0]}]}]
json.dump(spec, open("spec_SEQ1.json", "w"), indent=1)
json.dump({"mannequins": {"CH01": {"facing_deg": "auto", "height": 1.7,
    "motion_clip": {"sequence": [
        {"clip": "idle_breathe", "duration": 1.2},
        {"clip": "dodge_roll"},
        {"clip": "run_cycle", "duration": 1.6}]},
    "equip": [{"kind": "sword", "socket": "weapon_R"}]}}}, open("extras_SEQ1.json", "w"), indent=1)
print("seq spec written")
