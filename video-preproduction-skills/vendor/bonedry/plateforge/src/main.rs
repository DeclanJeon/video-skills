//! plateforge (DES-46): render camera-spatial-1.0 spec shots to PNG frames.
//! Characters via BoneDry whitelisted motion clips; cinematic camera from spec keyframes.
//!
//!   plateforge --spec SPEC.json --shot SH01 --output DIR [--extras EXTRAS.json] [--step N]
//!
//! extras v2 (superset of v1): {"mannequins": {id: {
//!   facing_deg|auto, height, rig: "biped"|"quadruped",
//!   motion_clip: {clip, ...params, at?}, upper_layer: {clip, ...params},
//!   equip: [{kind, socket}], cloth: {cape, hair} }}}
//! Whitelist is enforced here; arbitrary BoneDry DSL is never evaluated (PL02).
use bonedry_bind::deform_skinned_mesh;
use bonedry_cli::BoneDryEngine;
use bonedry_core::{Quat, Transform, TriMesh, Vec3};
use bonedry_render::png::encode_rgb_png;
use bonedry_render::raster::{Camera, Framebuffer};
use serde_json::Value;
use std::f64::consts::PI;
use std::fs;
use std::path::Path;

fn v3(v: &Value) -> Vec3 {
    Vec3::new(v[0].as_f64().unwrap(), v[1].as_f64().unwrap(), v[2].as_f64().unwrap())
}

fn sample_keys(keys: &[Value], frame: f64, interpolation: &str, default_lens: f64) -> (Vec3, Vec3, f64) {
    let (mut a, mut b, mut t) = if keys.len() == 1 {
        (keys[0].clone(), keys[0].clone(), 0.0)
    } else {
        (keys[keys.len() - 2].clone(), keys[keys.len() - 1].clone(), 1.0)
    };
    if keys.len() > 1 {
        for w in keys.windows(2) {
            let (l, r) = (&w[0], &w[1]);
            let lf = l["frame"].as_f64().unwrap();
            let rf = r["frame"].as_f64().unwrap();
            if lf <= frame && frame <= rf {
                a = l.clone();
                b = r.clone();
                t = (frame - lf) / (rf - lf);
                break;
            }
        }
    }
    if interpolation == "smoothstep" {
        t = t * t * (3.0 - 2.0 * t);
    }
    let lerpv = |k: &str| -> Vec3 {
        if a.get(k).is_none() || b.get(k).is_none() {
            return Vec3::new(0.0, 0.0, 0.0);
        }
        v3(&a[k]).lerp(v3(&b[k]), t)
    };
    let la = a["lens_mm"].as_f64().unwrap_or(default_lens);
    let lb = b["lens_mm"].as_f64().unwrap_or(default_lens);
    (lerpv("position"), lerpv("target"), la + (lb - la) * t)
}

fn sample_pos(keys: &[Value], frame: f64, interpolation: &str) -> Vec3 {
    sample_keys(keys, frame, interpolation, 0.0).0
}

fn box_mesh(name: &str, size: Vec3, color: [f32; 4]) -> TriMesh {
    let (hx, hy) = (size.x / 2.0, size.y / 2.0);
    let verts = [
        Vec3::new(-hx, -hy, 0.0), Vec3::new(hx, -hy, 0.0), Vec3::new(hx, hy, 0.0), Vec3::new(-hx, hy, 0.0),
        Vec3::new(-hx, -hy, size.z), Vec3::new(hx, -hy, size.z), Vec3::new(hx, hy, size.z), Vec3::new(-hx, hy, size.z),
    ];
    let faces: [[u32; 3]; 12] = [
        [0, 2, 1], [0, 3, 2],
        [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4],
        [1, 2, 6], [1, 6, 5],
        [2, 3, 7], [2, 7, 6],
        [3, 0, 4], [3, 4, 7],
    ];
    let mut m = TriMesh::new(name, verts.to_vec(), faces.to_vec());
    m.material.base_color = color;
    m.material.metallic = 0.0;
    m.material.roughness = 0.9;
    m
}

/// facing marker: small pyramid pointing along rig-forward (+X), high contrast (DES-35 PV05)
fn marker_mesh() -> TriMesh {
    let len = 0.22;
    let r = 0.055;
    let verts = [
        Vec3::new(len, 0.0, 0.0),           // apex, +X forward
        Vec3::new(0.0, r, r), Vec3::new(0.0, -r, r), Vec3::new(0.0, -r, -r), Vec3::new(0.0, r, -r),
    ];
    let faces: [[u32; 3]; 6] = [
        [0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1], // sides
        [1, 3, 2], [1, 4, 3],                       // base
    ];
    let mut m = TriMesh::new("facing_marker", verts.to_vec(), faces.to_vec());
    m.material.base_color = [0.95, 0.30, 0.20, 1.0];
    m.material.metallic = 0.0;
    m.material.roughness = 0.6;
    m
}

// ---- motion whitelist (PL2): extras v2 -> BoneDry DSL fragments ----

fn biped_clip_dsl(clip: &str, p: &Value) -> Result<String, String> {
    let num = |k: &str, d: f64| p.get(k).and_then(|v| v.as_f64()).unwrap_or(d);
    let arm = p.get("arm").and_then(|v| v.as_str()).unwrap_or("right");
    if arm != "right" && arm != "left" {
        return Err(format!("arm must be right|left, got {arm}"));
    }
    Ok(match clip {
        "idle_breathe" => format!("idle_breathe(amp={})", num("amp", 0.8)),
        "walk_cycle" => format!("walk_cycle(speed={}, stride={}, step_height={}, bounce={})",
                                num("speed", 1.2), num("stride", 0.62), num("step_height", 0.10), num("bounce", 0.03)),
        "run_cycle" => format!("run_cycle(speed={}, stride={})", num("speed", 3.0), num("stride", 1.15)),
        "crouch_walk" => format!("crouch_walk(speed={})", num("speed", 0.9)),
        "jump_arc" => format!("jump_arc(height={}, forward={})", num("height", 0.65), num("forward", 0.6)),
        "dodge_roll" => format!("dodge_roll(dir=(1,0,0), distance={})", num("distance", 1.35)),
        "swing_attack" => format!("swing_attack(arm=\"{arm}\", damage={}, radius={})", num("damage", 30.0), num("radius", 0.24)),
        "hit_react" => format!("hit_react(dir=(-1,0,0), strength={})", num("strength", 1.0)),
        "ragdoll_death" => format!("ragdoll_death(at=0.05, duration={}, impulse=(-3.0,0.25,1.5))", num("duration", 0.85)),
        other => return Err(format!("clip {other:?} not in biped whitelist")),
    })
}

const LOCOMOTION: &[&str] = &["idle_breathe", "walk_cycle", "run_cycle", "crouch_walk"];
const UPPER_OK: &[&str] = &["swing_attack", "hit_react"];

struct Character {
    rig: std::sync::Arc<bonedry_core::RigGraph>,
    clip: Option<std::sync::Arc<bonedry_core::Clip>>,
    steps: Vec<(std::sync::Arc<bonedry_core::Clip>, f64, bool)>, // (clip, start_s, loops) — DES-46 sequence
    upper_clip: Option<std::sync::Arc<bonedry_core::Clip>>,
    upper_at: f64,
    clip_at: f64,
    clip_loops: bool,
    facing_deg: f64,
    auto_facing: bool,
    height: f64,
    rig_kind: String,
}

fn build_character(id: &str, cfg: &Value, fps: f64, duration_s: f64, base_dir: Option<&Path>) -> Result<Character, String> {
    let height = cfg["height"].as_f64().unwrap_or(1.75);
    let rig_kind = cfg.get("rig").and_then(|v| v.as_str()).unwrap_or("biped").to_string();
    // v1 compat: gait:true -> walk_cycle
    let mut motion = cfg.get("motion_clip").cloned();
    if motion.is_none() && cfg["gait"].as_bool().unwrap_or(false) {
        motion = Some(serde_json::json!({"clip": "walk_cycle"}));
    }
    let dur = duration_s.max(1.0);
    let mut rig_pipe = match rig_kind.as_str() {
        "biped" => format!("biped_rig(\"{id}\", res=20, stiffness=0.55, cor=true, mode=\"cor\")"),
        "quadruped" => format!("quadruped_rig(\"{id}\")"),
        other => return Err(format!("rig {other:?} must be biped|quadruped")),
    };
    // equip weapons (socket chain on the rig)
    if let Some(equips) = cfg.get("equip").and_then(|v| v.as_array()) {
        for eq in equips {
            let kind = eq.get("kind").and_then(|v| v.as_str()).unwrap_or("sword");
            if !matches!(kind, "sword" | "greatsword" | "axe" | "staff" | "shield" | "rifle") {
                return Err(format!("equip kind {kind:?} not whitelisted"));
            }
            let socket = eq.get("socket").and_then(|v| v.as_str()).unwrap_or("weapon_R");
            if !matches!(socket, "weapon_R" | "off_L") {
                return Err(format!("socket {socket:?} must be weapon_R|off_L"));
            }
            let (parent, z) = if socket == "weapon_R" { ("forearm_R", 0.25) } else { ("forearm_L", 0.25) };
            rig_pipe += &format!(" | socket(\"{socket}\", parent=\"{parent}\", at=(0.0,0.0,{z}), rot=(0,75,0)) | equip(\"{kind}\", socket=\"{socket}\", scale=1.0)");
        }
    }
    // cloth
    let cloth = cfg.get("cloth").cloned().unwrap_or(Value::Null);
    if cloth["cape"].as_bool().unwrap_or(false) {
        rig_pipe += " | cloth_cape(\"cape\", attach=\"chest\", width_top=0.38, width_bottom=0.66, length=0.90, cols=6, rows=8, color=(0.72,0.72,0.74))";
    }
    if cloth["hair"].as_bool().unwrap_or(false) {
        rig_pipe += " | cloth_hair(\"hair\", attach=\"head\", width=0.14, length=0.40, cols=3, rows=6, color=(0.72,0.72,0.74))";
    }

    let mut clip_loops = true;
    let clip_dsl = if rig_kind == "quadruped" {
        let g = motion.clone().unwrap_or(serde_json::json!({"clip": "quadruped_gait", "gait": "trot"}));
        if g.get("clip").and_then(|v| v.as_str()) != Some("quadruped_gait") {
            return Err("quadruped rigs only allow quadruped_gait".into());
        }
        let gait = g.get("gait").and_then(|v| v.as_str()).unwrap_or("trot");
        if !matches!(gait, "trot" | "gallop") {
            return Err(format!("gait {gait:?} must be trot|gallop"));
        }
        let speed = g.get("speed").and_then(|v| v.as_f64()).unwrap_or(if gait == "gallop" { 4.8 } else { 2.2 });
        format!("quadruped_gait(\"{gait}\", speed={speed})")
    } else {
        let m = motion.clone().unwrap_or(serde_json::json!({"clip": "idle_breathe"}));
        let cname = m.get("clip").and_then(|v| v.as_str()).unwrap_or("idle_breathe");
        if !LOCOMOTION.contains(&cname) && !UPPER_OK.contains(&cname) && cname != "jump_arc" && cname != "dodge_roll" && cname != "ragdoll_death" {
            return Err(format!("clip {cname:?} not whitelisted for biped"));
        }
        clip_loops = LOCOMOTION.contains(&cname);
        biped_clip_dsl(cname, &m)?
    };
    let has_cloth = cloth["cape"].as_bool().unwrap_or(false) || cloth["hair"].as_bool().unwrap_or(false);
    let cloth_sim = if has_cloth {
        " | cloth_sim(wind=(-0.4,0.05,0.0), gust=0.3, substeps=6, iterations=5)"
    } else { "" };

    // one-shot clips need their natural duration: the DSL stretches the motion over animate(duration),
    // so passing the shot length would slow-motion the action (DES-46 B4 finding)
    let oneshot_dur = |cname: &str, m: &Value| -> f64 {
        match cname {
            "jump_arc" => 1.1,
            "dodge_roll" => 1.0,
            "swing_attack" => 1.0,
            "hit_react" => 0.7,
            "ragdoll_death" => m.get("duration").and_then(|v| v.as_f64()).unwrap_or(0.85) + 0.3,
            _ => dur,
        }
    };
    let mut script = format!("rig = {rig_pipe}\n");
    let mut step_names: Vec<(String, f64, bool)> = Vec::new(); // (clip name, duration, loops) — DES-46 sequence
    let mocap_cfg = cfg.get("mocap").filter(|v| v.is_object());
    let seq = motion.as_ref().and_then(|m| m.get("sequence")).and_then(|v| v.as_array());
    if let Some(mc) = mocap_cfg {
        // DES-82: whitelisted skeletal mocap (.bvh / animated .glb) via load_bvh/load_anim + clean_mocap + retarget
        if rig_kind != "biped" {
            return Err("mocap is biped-only in plateforge".into());
        }
        let mpath = mc.get("path").and_then(|v| v.as_str()).ok_or("mocap.path required")?;
        if mpath.contains('"') || mpath.contains('\n') || mpath.contains('\r') || mpath.contains("..") {
            return Err("mocap.path contains unsafe characters or traversal".into());
        }
        let lower = mpath.to_lowercase();
        let foot_lock = mc.get("foot_lock").and_then(|v| v.as_bool()).unwrap_or(true);
        let denoise = mc.get("denoise").and_then(|v| v.as_u64()).unwrap_or(2).min(12);
        let loop_blend = mc.get("loop_blend").and_then(|v| v.as_bool()).unwrap_or(false);
        clip_loops = loop_blend;
        let loader_dsl = if lower.ends_with(".bvh") {
            let up = mc.get("up").and_then(|v| v.as_str()).unwrap_or("y");
            if up != "y" && up != "z" {
                return Err(format!("mocap.up must be y|z, got {up:?}"));
            }
            let scale_arg = match mc.get("scale").and_then(|v| v.as_f64()) {
                Some(s) if s > 0.0 => format!(", scale={s}"),
                Some(_) => return Err("mocap.scale must be > 0".into()),
                None => String::new(),
            };
            format!("load_bvh(path=\"{mpath}\", up=\"{up}\"{scale_arg})")
        } else if lower.ends_with(".glb") {
            let clip_idx = mc.get("clip_index").and_then(|v| v.as_u64()).unwrap_or(0);
            format!("load_anim(path=\"{mpath}\", clip={clip_idx})")
        } else if lower.ends_with(".fbx") {
            return Err("FBX mocap requires --plate-engine blender; BoneDry supports .bvh and .glb".into());
        } else {
            return Err(format!("unsupported mocap format in {mpath:?} (expected .bvh or .glb)"));
        };
        script += &format!("mocap_raw = {loader_dsl} | clean_mocap(denoise={denoise}, foot_lock={foot_lock}, loop_blend={loop_blend})\n");
        script += &format!("base = rig | retarget(\"mocap_raw\", foot_lock={foot_lock}){cloth_sim}\n");
    } else if let Some(steps) = seq {
        // clip chaining (DES-46 §9.2c): each step is its own clip; playback stitches them at sample time
        if rig_kind != "biped" {
            return Err("sequence is biped-only for now".into());
        }
        if steps.is_empty() {
            return Err("sequence needs at least one step".into());
        }
        for (i, st) in steps.iter().enumerate() {
            let cname = st.get("clip").and_then(|v| v.as_str()).unwrap_or("");
            if !LOCOMOTION.contains(&cname) && !UPPER_OK.contains(&cname) && cname != "jump_arc" && cname != "dodge_roll" && cname != "ragdoll_death" {
                return Err(format!("sequence step {i}: clip {cname:?} not whitelisted for biped"));
            }
            let loops = LOCOMOTION.contains(&cname);
            let step_dur = if loops {
                st.get("duration").and_then(|v| v.as_f64())
                    .ok_or_else(|| format!("sequence step {i}: locomotion clip {cname} needs an explicit duration"))?
            } else {
                oneshot_dur(cname, st)
            };
            let dsl = biped_clip_dsl(cname, st)?;
            script += &format!("s{i} = rig | animate(name=\"s{i}\", duration={step_dur}, fps={fps}, loop={loops}) | {dsl}\n");
            step_names.push((format!("s{i}"), step_dur, loops));
        }
        script += &format!("base = rig | animate(name=\"base\", duration=1.0, fps={fps}, loop=true) | idle_breathe(amp=0.8)\n"); // cloth anchor; unused for poses
    } else {
        let natural_dur = oneshot_dur(motion.as_ref().and_then(|m| m.get("clip")).and_then(|v| v.as_str()).unwrap_or("idle_breathe"), &motion.clone().unwrap_or(serde_json::json!({})));
        script += &format!("base = rig | animate(name=\"base\", duration={natural_dur}, fps={fps}, loop={clip_loops}) | {clip_dsl}{cloth_sim}\n");
    }
    // upper layer is blended at SAMPLE time (DES-46: additive_layer baking stretches the overlay over the
    // base duration and offers no time offset; choreography needs `at`). base/upper stay separate clips.
    let has_upper = rig_kind == "biped" && cfg.get("upper_layer").is_some();
    let mut upper_at = 0.0;
    if let Some(up) = cfg.get("upper_layer") {
        let uname = up.get("clip").and_then(|v| v.as_str()).unwrap_or("");
        if rig_kind != "biped" {
            return Err("upper_layer is biped-only".into());
        }
        if !UPPER_OK.contains(&uname) {
            return Err(format!("upper_layer clip {uname:?} must be one of {UPPER_OK:?}"));
        }
        upper_at = up.get("at").and_then(|v| v.as_f64()).unwrap_or(0.0);
        let udsl = biped_clip_dsl(uname, up)?;
        script += &format!("upper = rig | animate(name=\"upper\", duration={}, fps={fps}, loop=false) | {udsl}\n", if uname == "hit_react" { 0.7 } else { 1.0 });
    }
    script += "final = base | lint(swept_collision=false)\n";
    let final_clip = "final";

    let mut eng = BoneDryEngine::new();
    eng.eval_script(&script, false, &[], base_dir).map_err(|e| format!("{id}: {e}"))?;
    let rig = eng.store.current.rig.clone().ok_or("no rig built")?;
    // the active clip is whatever the last assignment committed; fetch by name with fallback to active
    let clip = eng.store.current.clips.get(final_clip).cloned()
        .or_else(|| eng.store.current.clips.get("base").cloned())
        .or_else(|| eng.store.current.active_clip.clone().and_then(|k| eng.store.current.clips.get(&k).cloned()))
        .or_else(|| eng.store.current.clips.values().last().cloned());
    let upper_clip = if has_upper { eng.store.current.clips.get("upper").cloned() } else { None };
    let seq_at = motion.as_ref().and_then(|m| m.get("at")).and_then(|v| v.as_f64()).unwrap_or(0.0);
    let mut steps_out: Vec<(std::sync::Arc<bonedry_core::Clip>, f64, bool)> = Vec::new();
    let mut cursor = seq_at;
    for (name, sdur, loops) in &step_names {
        let c = eng.store.current.clips.get(name).cloned()
            .ok_or_else(|| format!("sequence clip {name} missing after eval"))?;
        eprintln!("seq step {name}: clip dur {:.2} start {:.2}", c.duration, cursor);
        steps_out.push((c, cursor, *loops));
        cursor += sdur;
    }
    eprintln!("{id}: {} sequence steps, store clips: {:?}", steps_out.len(), eng.store.current.clips.keys().collect::<Vec<_>>());
    let facing = cfg["facing_deg"].clone();
    Ok(Character {
        rig,
        clip,
        steps: steps_out,
        upper_clip,
        upper_at,
        clip_at: motion.as_ref().and_then(|m| m.get("at")).and_then(|v| v.as_f64()).unwrap_or(0.0),
        clip_loops,
        facing_deg: facing.as_f64().unwrap_or(0.0),
        auto_facing: facing.as_str().map(|s| s == "auto").unwrap_or(false),
        height,
        rig_kind,
    })
}

fn main() -> Result<(), String> {
    let args: Vec<String> = std::env::args().collect();
    let get = |flag: &str| -> Option<String> {
        args.iter().position(|a| a == flag).and_then(|i| args.get(i + 1)).cloned()
    };
    let spec_path = get("--spec").ok_or("--spec required")?;
    let shot_id = get("--shot").ok_or("--shot required")?;
    let out_dir = get("--output").ok_or("--output required")?;
    let extras_path = get("--extras");
    let frames_step: usize = get("--step").and_then(|s| s.parse().ok()).unwrap_or(1);

    let spec: Value = serde_json::from_str(&fs::read_to_string(&spec_path).map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
    let shots = spec["shots"].as_array().ok_or("shots array")?;
    let shot = shots.iter().find(|s| s["id"].as_str() == Some(&shot_id)).ok_or("shot not found")?;
    let fps = spec["fps"].as_f64().unwrap_or(24.0);
    let res = spec["resolution"].as_array().unwrap();
    let (w, h) = (res[0].as_u64().unwrap() as usize, res[1].as_u64().unwrap() as usize);
    let n_frames = shot["duration_frames"].as_u64().unwrap() as usize;
    let duration_s = n_frames as f64 / fps;
    let cam_spec = &shot["camera"];
    let sensor_w = cam_spec["sensor_width_mm"].as_f64().unwrap_or(36.0);
    let default_lens = cam_spec["lens_mm"].as_f64().unwrap_or(35.0);
    let interp = cam_spec["interpolation"].as_str().unwrap_or("linear");
    let roll_deg = cam_spec["roll_deg"].as_f64().unwrap_or(0.0);
    let cam_keys: Vec<Value> = cam_spec["keyframes"].as_array().unwrap().clone();

    let subjects = spec["subjects"].as_array().unwrap();
    let extras: Value = extras_path
        .as_ref()
        .and_then(|p| fs::read_to_string(p).ok())
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or(Value::Null);
    let mannequins = extras["mannequins"].as_object();

    let tracks = shot["subject_tracks"].as_array().cloned().unwrap_or_default();
    let pos_at = |sid: &str, frame: f64| -> Vec3 {
        for t in &tracks {
            if t["subject_id"].as_str() == Some(sid) {
                let keys: Vec<Value> = t["keyframes"].as_array().unwrap().clone();
                return sample_pos(&keys, frame, t["interpolation"].as_str().unwrap_or("linear"));
            }
        }
        subjects.iter().find(|s| s["id"].as_str() == Some(sid)).map(|s| v3(&s["position"])).unwrap()
    };

    let mut chars: Vec<(String, Character)> = Vec::new();
    let base_dir: Option<&Path> = extras_path
        .as_deref()
        .and_then(|p| Path::new(p).parent())
        .or_else(|| Path::new(&spec_path).parent());
    if let Some(mq) = mannequins {
        for (sid, cfg) in mq {
            if subjects.iter().any(|s| s["id"].as_str() == Some(sid.as_str())) {
                chars.push((sid.clone(), build_character(sid, cfg, fps, duration_s, base_dir)?));
            }
        }
    }

    let floor_tile = box_mesh("tile", Vec3::new(1.5, 1.5, 0.006), [0.62, 0.62, 0.62, 1.0]);
    let floor_base = box_mesh("floor", Vec3::new(60.0, 60.0, 0.1), [0.45, 0.45, 0.45, 1.0]);
    let mut subj_meshes: Vec<(String, TriMesh, bool)> = Vec::new();
    for s in subjects {
        let sid = s["id"].as_str().unwrap().to_string();
        let is_char = chars.iter().any(|(cid, _)| *cid == sid);
        let c = s.get("color_rgba").map(|c| {
            [c[0].as_f64().unwrap() as f32, c[1].as_f64().unwrap() as f32, c[2].as_f64().unwrap() as f32, 1.0]
        }).unwrap_or([0.75, 0.75, 0.75, 1.0]);
        subj_meshes.push((sid, box_mesh("subj", v3(&s["size_m"]), c), is_char));
    }
    let obstacles: Vec<(Vec3, TriMesh)> = spec["obstacles"].as_array().cloned().unwrap_or_default().iter().map(|o| {
        let c = o.get("color_rgba").map(|c| {
            [c[0].as_f64().unwrap() as f32, c[1].as_f64().unwrap() as f32, c[2].as_f64().unwrap() as f32, 1.0]
        }).unwrap_or([0.75, 0.75, 0.75, 1.0]);
        (v3(&o["position"]), box_mesh("obs", v3(&o["size_m"]), c))
    }).collect();

    let aspect = w as f64 / h as f64;
    let sensor_h = sensor_w * (h as f64) / (w as f64);
    fs::create_dir_all(Path::new(&out_dir).join(&shot_id)).map_err(|e| e.to_string())?;

    // ground clamp: constant z offset per character, measured at its clip start pose (frame-0 pose
    // would mix jump arcs with idle; using rest-height reference keeps gait bounce intact)
    let mut zoffs: std::collections::HashMap<String, f64> = std::collections::HashMap::new();
    let mut rest_heights: std::collections::HashMap<String, f64> = std::collections::HashMap::new();
    for (sid, ch) in chars.iter() {
        // rig-aware scale baseline: rest-pose max z of the rig itself (biped ~1.9, quadruped lower)
        let rest = ch.rig.links.iter().map(|l| l.rest_world).collect::<Vec<_>>();
        let mut rest_max = 0.1f64;
        for sm in ch.rig.skinned_meshes.iter() {
            for v in deform_skinned_mesh(sm, &rest) {
                rest_max = rest_max.max(v.z);
            }
        }
        for l in &ch.rig.links {
            rest_max = rest_max.max(l.rest_world.pos.z);
        }
        rest_heights.insert(sid.clone(), rest_max);
        let scale = ch.height / rest_max;
        let poses0 = match &ch.clip {
            Some(c) => c.sample_all_links(&ch.rig, 0.0),
            None => ch.rig.links.iter().map(|l| l.rest_world).collect(),
        };
        let mut min_z = f64::INFINITY;
        for sm in ch.rig.skinned_meshes.iter() {
            for v in deform_skinned_mesh(sm, &poses0) {
                min_z = min_z.min(v.z * scale);
            }
        }
        if min_z.is_finite() && min_z.abs() < 0.4 {
            zoffs.insert(sid.clone(), -min_z);
        } else {
            zoffs.insert(sid.clone(), 0.0);
        }
    }
    let marker = marker_mesh();
    let t_start = std::time::Instant::now();
    let mut rendered = 0usize;
    for f in (0..n_frames).step_by(frames_step) {
        let frame = f as f64;
        let t = frame / fps;
        let (eye, target, lens) = sample_keys(&cam_keys, frame, interp, default_lens);
        let fwd = (target - eye).normalize_or_zero();
        let mut up0 = Vec3::new(0.0, 0.0, 1.0);
        if roll_deg != 0.0 {
            up0 = Quat::from_axis_angle(fwd, roll_deg * PI / 180.0).rotate_vec3(up0);
        }
        let fov_y = 2.0 * ((sensor_h / (2.0 * lens)).atan()).to_degrees();
        let cam = Camera::look_at(eye, target, up0, fov_y, aspect);

        let mut fb = Framebuffer::new(w, h);
        fb.draw_mesh(&floor_base, &Transform::from_pos_rot(Vec3::new(0.0, 0.0, -0.1), Quat::default()), &cam, 1, false);
        for i in -4..=4 {
            for j in -4..=4 {
                if (i + j) % 2 == 0 {
                    let p = Vec3::new(i as f64 * 1.5, j as f64 * 1.5, 0.0);
                    fb.draw_mesh(&floor_tile, &Transform::from_pos_rot(p, Quat::default()), &cam, 2, false);
                }
            }
        }
        for (pos, mesh) in &obstacles {
            fb.draw_mesh(mesh, &Transform::from_pos_rot(*pos, Quat::default()), &cam, 3, false);
        }
        for (sid, mesh, is_char) in &subj_meshes {
            if *is_char { continue; }
            let p = pos_at(sid, frame);
            fb.draw_mesh(mesh, &Transform::from_pos_rot(p, Quat::default()), &cam, 4, false);
        }
        for (sid, ch) in chars.iter() {
            let base = pos_at(sid, frame);
            let facing = if ch.auto_facing {
                let nxt = pos_at(sid, (frame + 1.0).min((n_frames - 1) as f64));
                let prv = pos_at(sid, (frame - 1.0).max(0.0));
                let (dx, dy) = (nxt.x - prv.x, nxt.y - prv.y);
                if dx * dx + dy * dy > 1e-12 { dx.atan2(-dy).to_degrees() } else { ch.facing_deg }
            } else { ch.facing_deg };
            // rig forward is +X; spec facing_deg is CCW about +Z with forward -Y -> offset -90 deg
            let rz = Quat::from_axis_angle(Vec3::new(0.0, 0.0, 1.0), (facing - 90.0) * PI / 180.0);
            let raw_t = t - ch.clip_at;
            // sequences own their timeline: per-step looping, no base-clip modulo (DES-46 §9.2c bugfix)
            let sample_t = if !ch.steps.is_empty() {
                raw_t.max(0.0)
            } else {
                match &ch.clip {
                    Some(c) => {
                        if raw_t <= 0.0 { 0.0 } else if ch.clip_loops { raw_t % c.duration.max(1e-9) } else { raw_t.min(c.duration) }
                    }
                    None => 0.0,
                }
            };
            let mut poses = if !ch.steps.is_empty() {
                // sequence playback: active step = last step whose start <= sample_t; 0.15s crossfade at boundaries
                let xfade = 0.15;
                let idx = ch.steps.iter().rposition(|(_, st, _)| sample_t >= *st).unwrap_or(0);
                let (c, st, loops) = &ch.steps[idx];
                let local = (sample_t - st).max(0.0);
                let lt = if *loops { local % c.duration.max(1e-9) } else { local.min(c.duration) };
                let mut p = c.sample_all_links(&ch.rig, lt);
                if idx > 0 && local < xfade {
                    let (pc, _pst,ploops) = &ch.steps[idx - 1];
                    let span = st - _pst; // boundary moment in previous-step local time
                    let pend = if *ploops { span % pc.duration.max(1e-9) } else { pc.duration };
                    let pp = pc.sample_all_links(&ch.rig, pend.min(pc.duration));
                    let w = local / xfade;
                    for (li, _) in ch.rig.links.iter().enumerate() {
                        p[li].rot = pp[li].rot.slerp(p[li].rot, w);
                        p[li].pos = pp[li].pos.lerp(p[li].pos, w);
                    }
                }
                p
            } else {
                match &ch.clip {
                    Some(c) => c.sample_all_links(&ch.rig, sample_t),
                    None => ch.rig.links.iter().map(|l| l.rest_world).collect(),
                }
            };
            // sample-time upper layer: masked links blend toward the overlay pose within [upper_at, upper_at+upper.duration]
            if let (Some(uc), Some(_bc)) = (&ch.upper_clip, &ch.clip) {
                let lt = sample_t - ch.upper_at;
                if lt > 0.0 {
                    let ut = lt.min(uc.duration);
                    let uposes = uc.sample_all_links(&ch.rig, ut);
                    // fade the layer in/out over 0.12s so it never pops
                    let fade = (lt / 0.12).min(1.0) * ((uc.duration - lt) / 0.12).min(1.0).max(0.0);
                    if fade > 0.0 {
                        let masked = ["spine", "chest", "head", "upper_arm_R", "forearm_R", "upper_arm_L", "forearm_L"];
                        for (li, link) in ch.rig.links.iter().enumerate() {
                            if masked.iter().any(|m| link.name == *m) {
                                poses[li].rot = poses[li].rot.slerp(uposes[li].rot, fade);
                                poses[li].pos = poses[li].pos.lerp(uposes[li].pos, fade);
                            }
                        }
                    }
                }
            }
            // cancel horizontal in-clip root drift: gross displacement belongs to spec subject_tracks
            let drift = {
                let rest = ch.rig.links.iter().map(|l| l.rest_world).collect::<Vec<_>>();
                let mut d = Vec3::new(0.0, 0.0, 0.0);
                for (li, p) in poses.iter().enumerate() {
                    let dd = p.pos - rest[li].pos;
                    if dd.length() > d.length() { d = dd; }
                }
                Vec3::new(d.x, d.y, 0.0)
            };
            let scale = ch.height / rest_heights.get(sid).copied().unwrap_or(1.9).max(0.1);
            let scl = Vec3::new(scale, scale, scale);
            let zoff = *zoffs.get(sid).unwrap_or(&0.0);
            for (li, link) in ch.rig.links.iter().enumerate() {
                if ch.rig_kind == "biped" && link.tags.iter().any(|t| t == "tail") { continue; } // humanoid plates: no tail appendage
                if let Some(mesh) = &link.mesh {
                    let mut p = poses[li].clone();
                    p.pos = rz.rotate_vec3((p.pos - drift).comp_mul(scl)) + base + Vec3::new(0.0, 0.0, zoff);
                    p.rot = rz.mul(p.rot);
                    p.scale = p.scale.comp_mul(scl);
                    let mut gmv = (**mesh).clone();
                    gmv.material.base_color = [0.72, 0.72, 0.74, 1.0];
                    gmv.material.metallic = 0.0;
                    gmv.material.roughness = 0.85;
                    let gm = std::sync::Arc::new(gmv);
                    fb.draw_mesh(&gm, &p, &cam, 10, false);
                }
            }
            // equipped props follow their parent link pose
            for (pi, prop) in ch.rig.equipped_props.iter().enumerate() {
                if let Some(p_tf) = poses.get(prop.parent.0) {
                    let mut p = p_tf.compose(&Transform::from_pos_rot(prop.local_offset, prop.local_rot));
                    p.pos = rz.rotate_vec3((p.pos - drift).comp_mul(scl)) + base + Vec3::new(0.0, 0.0, zoff);
                    p.rot = rz.mul(p.rot);
                    p.scale = p.scale.comp_mul(scl);
                    fb.draw_mesh(&prop.mesh, &p, &cam, 12 + pi as u16, false);
                }
            }
            for sm in ch.rig.skinned_meshes.iter() {
                let verts = deform_skinned_mesh(sm, &poses);
                let verts: Vec<Vec3> = verts.iter().map(|v| {
                    rz.rotate_vec3((*v - drift).comp_mul(scl)) + base + Vec3::new(0.0, 0.0, zoff)
                }).collect();
                let mut dm = TriMesh::new(sm.name.clone(), verts, sm.mesh.indices.clone());
                dm.material = sm.mesh.material.clone();
                dm.material.base_color = [0.72, 0.72, 0.74, 1.0]; // plate gray, no skin-tone leak (RK4)
                dm.material.metallic = 0.0;
                dm.material.roughness = 0.85;
                fb.draw_mesh(&dm, &Transform::IDENTITY, &cam, 11, false);
            }
            // facing marker floating at head height, pointing along current facing
            if let Some(head) = ch.rig.links.iter().enumerate().find(|(_, l)| l.name.contains("head") || l.name.contains("neck")) {
                let hp = poses[head.0].pos;
                let hpw = rz.rotate_vec3((hp - drift).comp_mul(scl)) + base + Vec3::new(0.0, 0.0, zoff + 0.12 * scale);
                let mt = Transform::from_pos_rot(hpw, rz);
                let mut mm = marker.clone();
                mm.positions = mm.positions.iter().map(|v| v.comp_mul(scl)).collect();
                fb.draw_mesh(&mm, &mt, &cam, 13, false);
            }
        }
        let mut rgb = Vec::with_capacity(w * h * 3);
        for px in &fb.color { rgb.extend_from_slice(px); }
        let png = encode_rgb_png(w as u32, h as u32, &rgb);
        let path = Path::new(&out_dir).join(&shot_id).join(format!("frame_{:06}.png", f + 1));
        fs::write(&path, &png).map_err(|e| e.to_string())?;
        rendered += 1;
    }
    let dt = t_start.elapsed().as_secs_f64();
    eprintln!("rendered {} frames in {:.2}s ({:.1} ms/frame)", rendered, dt, dt * 1000.0 / rendered.max(1) as f64);
    Ok(())
}
