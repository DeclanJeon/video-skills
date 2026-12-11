//! plateforge spike (DES-46 B1): render camera-spatial-1.0 spec shots to PNG frames
//! with BoneDry characters + procedural box sets, cinematic camera from spec keyframes.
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

/// spec keyframe sampling: linear/smoothstep, exact port of spatial_spec.py `sample`
fn sample_keys(keys: &[Value], frame: f64, interpolation: &str, default_lens: f64) -> (Vec3, Vec3, f64) {
    let (mut a, mut b, mut t) = (keys[keys.len() - 2].clone(), keys[keys.len() - 1].clone(), 1.0);
    if keys.len() == 1 {
        a = keys[0].clone();
        b = keys[0].clone();
        t = 0.0;
    } else {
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
        if a.get(k).is_none() || b.get(k).is_none() { return Vec3::new(0.0, 0.0, 0.0); }
        let (pa, pb) = (v3(&a[k]), v3(&b[k]));
        pa.lerp(pb, t)
    };
    let la = a["lens_mm"].as_f64().unwrap_or(default_lens);
    let lb = b["lens_mm"].as_f64().unwrap_or(default_lens);
    (lerpv("position"), lerpv("target"), la + (lb - la) * t)
}

fn sample_pos(keys: &[Value], frame: f64, interpolation: &str) -> Vec3 {
    let (p, _, _) = sample_keys(keys, frame, interpolation, 0.0);
    p
}

/// axis-aligned box mesh, origin at base center (matching spatial_spec corners: z from pos to pos+size)
fn box_mesh(name: &str, size: Vec3, color: [f32; 4]) -> TriMesh {
    let (hx, hy) = (size.x / 2.0, size.y / 2.0);
    let verts = [
        // bottom z=0, top z=size.z
        Vec3::new(-hx, -hy, 0.0), Vec3::new(hx, -hy, 0.0), Vec3::new(hx, hy, 0.0), Vec3::new(-hx, hy, 0.0),
        Vec3::new(-hx, -hy, size.z), Vec3::new(hx, -hy, size.z), Vec3::new(hx, hy, size.z), Vec3::new(-hx, hy, size.z),
    ];
    let quads = [
        (0, 1, 2, 3), // bottom
        (4, 6, 5, 4 + 3), // top (fixed below)
    ];
    let _ = quads;
    let faces: [[u32; 3]; 12] = [
        [0, 2, 1], [0, 3, 2], // bottom (down)
        [4, 5, 6], [4, 6, 7], // top (up)
        [0, 1, 5], [0, 5, 4], // -y
        [1, 2, 6], [1, 6, 5], // +x
        [2, 3, 7], [2, 7, 6], // +y
        [3, 0, 4], [3, 4, 7], // -x
    ];
    let mut m = TriMesh::new(name, verts.to_vec(), faces.to_vec());
    m.material.base_color = color;
    m.material.metallic = 0.0;
    m.material.roughness = 0.9;
    m
}

struct Character {
    rig: std::sync::Arc<bonedry_core::RigGraph>,
    clip: Option<std::sync::Arc<bonedry_core::Clip>>,
    facing_deg: f64,
    auto_facing: bool,
    height: f64,
}

fn build_character(id: &str, cfg: &Value, fps: f64, duration_s: f64) -> Result<Character, String> {
    let height = cfg["height"].as_f64().unwrap_or(1.75);
    let gait = cfg["gait"].as_bool().unwrap_or(false);
    let mut eng = BoneDryEngine::new();
    // biped rig; walk cycle when gait, else a looping idle breathing clip
    let clip_part = if gait {
        format!("clip = rig | animate(name=\"walk\", duration={dur}, fps={fps}, loop=true) | walk_cycle(speed=1.2, stride=0.62, step_height=0.10, bounce=0.03) | lint(swept_collision=false)", dur = duration_s.max(1.0), fps = fps)
    } else {
        format!("clip = rig | animate(name=\"idle\", duration={dur}, fps={fps}, loop=true) | idle_breathe(amp=0.6) | lint(swept_collision=false)", dur = duration_s.max(1.0), fps = fps)
    };
    let script = format!(
        "rig = biped_rig(\"{id}\", res=20, stiffness=0.55, cor=true, mode=\"cor\")\n{clip_part}\n"
    );
    eng.eval_script(&script, false, &[], None).map_err(|e| format!("{id}: {e}"))?;
    let rig = eng.store.current.rig.clone().ok_or("no rig")?;
    let clip = eng.store.current.active_clip.clone()
        .and_then(|k| eng.store.current.clips.get(&k).cloned());
    let facing = cfg["facing_deg"].clone();
    Ok(Character {
        rig,
        clip,
        facing_deg: facing.as_f64().unwrap_or(0.0),
        auto_facing: facing.as_str().map(|s| s == "auto").unwrap_or(false),
        height,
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
    let fps = spec["fps"].as_f64().unwrap();
    let res = spec["resolution"].as_array().unwrap();
    let (w, h) = (res[0].as_u64().unwrap() as usize, res[1].as_u64().unwrap() as usize);
    let n_frames = shot["duration_frames"].as_u64().unwrap() as usize;
    let duration_s = n_frames as f64 / fps;
    let cam_spec = &shot["camera"];
    let sensor_w = cam_spec["sensor_width_mm"].as_f64().unwrap();
    let default_lens = cam_spec["lens_mm"].as_f64().unwrap();
    let interp = cam_spec["interpolation"].as_str().unwrap_or("linear");
    let roll_deg = cam_spec["roll_deg"].as_f64().unwrap_or(0.0);
    let cam_keys: Vec<Value> = cam_spec["keyframes"].as_array().unwrap().clone();

    let subjects = spec["subjects"].as_array().unwrap();
    let extras: Value = extras_path
        .and_then(|p| fs::read_to_string(p).ok())
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or(Value::Null);
    let mannequins = extras["mannequins"].as_object();

    // tracks lookup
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

    // build characters
    let mut chars: Vec<(String, Character)> = Vec::new();
    if let Some(mq) = mannequins {
        for (sid, cfg) in mq {
            if subjects.iter().any(|s| s["id"].as_str() == Some(sid.as_str())) {
                chars.push((sid.clone(), build_character(sid, cfg, fps, duration_s)?));
            }
        }
    }

    // static scene meshes: floor checker + boxes for non-mannequin subjects + obstacles
    let floor_tile = box_mesh("tile", Vec3::new(1.5, 1.5, 0.006), [0.62, 0.62, 0.62, 1.0]);
    let floor_base = box_mesh("floor", Vec3::new(60.0, 60.0, 0.1), [0.45, 0.45, 0.45, 1.0]);
    let mut subj_meshes: Vec<(String, TriMesh, bool)> = Vec::new(); // (id, mesh, is_character)
    for s in subjects {
        let sid = s["id"].as_str().unwrap().to_string();
        let is_char = chars.iter().any(|(id, _)| *id == sid);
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

    let t_start = std::time::Instant::now();
    let mut rendered = 0usize;
    for f in (0..n_frames).step_by(frames_step) {
        let frame = f as f64;
        let t = frame / fps;
        // camera from spec
        let (eye, target, lens) = sample_keys(&cam_keys, frame, interp, default_lens);
        // roll: rotate world-up around forward axis (port of spatial_spec.py project())
        let fwd = (target - eye).normalize_or_zero();
        let mut up0 = Vec3::new(0.0, 0.0, 1.0);
        if roll_deg != 0.0 {
            up0 = Quat::from_axis_angle(fwd, roll_deg * PI / 180.0).rotate_vec3(up0);
        }
        let fov_y = 2.0 * ((sensor_h / (2.0 * lens)).atan()).to_degrees();
        let cam = Camera::look_at(eye, target, up0, fov_y, aspect);

        let mut fb = Framebuffer::new(w, h);
        // floor
        fb.draw_mesh(&floor_base, &Transform::from_pos_rot(Vec3::new(0.0, 0.0, -0.1), Quat::default()), &cam, 1, false);
        for i in -4..=4 {
            for j in -4..=4 {
                if (i + j) % 2 == 0 {
                    let p = Vec3::new(i as f64 * 1.5, j as f64 * 1.5, 0.0);
                    fb.draw_mesh(&floor_tile, &Transform::from_pos_rot(p, Quat::default()), &cam, 2, false);
                }
            }
        }
        // obstacles (static)
        for (pos, mesh) in &obstacles {
            fb.draw_mesh(mesh, &Transform::from_pos_rot(*pos, Quat::default()), &cam, 3, false);
        }
        // box subjects (non-character), animated by tracks
        for (sid, mesh, is_char) in &subj_meshes {
            if *is_char { continue; }
            let p = pos_at(sid, frame);
            fb.draw_mesh(mesh, &Transform::from_pos_rot(p, Quat::default()), &cam, 4, false);
        }
        // characters
        for (sid, ch) in chars.iter() {
            let base = pos_at(sid, frame);
            let facing = if ch.auto_facing {
                let nxt = pos_at(sid, (frame + 1.0).min((n_frames - 1) as f64));
                let prv = pos_at(sid, (frame - 1.0).max(0.0));
                let (dx, dy) = (nxt.x - prv.x, nxt.y - prv.y);
                if dx * dx + dy * dy > 1e-12 { dx.atan2(-dy).to_degrees() } else { ch.facing_deg }
            } else { ch.facing_deg };
            let rz = Quat::from_axis_angle(Vec3::new(0.0, 0.0, 1.0), facing * PI / 180.0);
            let poses = match &ch.clip {
                Some(c) => c.sample_all_links(&ch.rig, t % c.duration.max(1e-9)),
                None => ch.rig.links.iter().map(|l| l.rest_world).collect(),
            };
            // cancel horizontal root drift: character position is owned by the spec track
            let drift = {
                let rest = ch.rig.links.iter().map(|l| l.rest_world).collect::<Vec<_>>();
                let mut d = Vec3::new(0.0, 0.0, 0.0);
                for (li, p) in poses.iter().enumerate() {
                    let dd = p.pos - rest[li].pos;
                    if dd.length() > d.length() { d = dd; }
                }
                Vec3::new(d.x, d.y, 0.0)
            };
            let scale = ch.height / 1.9;
            // rigid link meshes
            for (li, link) in ch.rig.links.iter().enumerate() {
                if let Some(mesh) = &link.mesh {
                    let mut p = poses[li].clone();
                    p.pos = rz.rotate_vec3((p.pos - drift).comp_mul(Vec3::new(scale, scale, scale))) + base;
                    p.rot = rz.mul(p.rot);
                    p.scale = p.scale.comp_mul(Vec3::new(scale, scale, scale));
                    fb.draw_mesh(mesh, &p, &cam, 10, false);
                }
            }
            // skinned organic meshes: deform in rig space then transform verts
            for sm in ch.rig.skinned_meshes.iter() {
                let verts = deform_skinned_mesh(sm, &poses);
                let verts: Vec<Vec3> = verts.iter().map(|v| {
                    rz.rotate_vec3((*v - drift).comp_mul(Vec3::new(scale, scale, scale))) + base
                }).collect();
                let mut dm = TriMesh::new(sm.name.clone(), verts, sm.mesh.indices.clone());
                dm.material = sm.mesh.material.clone();
                // flatten to plate gray so V2V doesn't inherit skin tones (RK4)
                dm.material.base_color = [0.72, 0.72, 0.74, 1.0];
                dm.material.metallic = 0.0;
                dm.material.roughness = 0.85;
                fb.draw_mesh(&dm, &Transform::IDENTITY, &cam, 11, false);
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
