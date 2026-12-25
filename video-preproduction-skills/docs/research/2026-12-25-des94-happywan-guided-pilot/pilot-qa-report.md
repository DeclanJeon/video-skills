# DES-94 W25 Newtake HappyWan guided pilot — QA report

Date: 2026-12-25  
Scope: one paid generation only; no retry; synthetic assets; W25 pilot evidence, not a production take acceptance report.

## Execution record

| field | value |
|---|---|
| host | Newtake |
| route | guided `motion_reference` / canvas `intent=reference` |
| prompt card | `happy_wan` |
| exact Newtake model key | `happywan` |
| mode | `mixed2video` |
| generation task | `20261225165703939617229` |
| provider task | `task_030f4674c-81ed-4770-95d9-b07888bfcda8` |
| node | `v-y6zgEQHNVM` |
| artifact | `libtv-task-artifact:1247384` |
| resource | `res_dd189957a8c44e6aa1701ec735d02d26` |
| retries | 0 |
| terminal status | `TERMINAL_READY / SUCCEEDED` |
| exact credit cost | **unknown** — not exposed by `task_status`, `read_node`, `inspect_media`, or `account_user` |
| approval deviation | user directed HappyWan 480P after exact cost could not be confirmed; original W25 target was 720p |

Settings read back before submission: `duration=3`, `resolution=480P`, `ratio=16:9`, `enableSound=off`, `count=1`.

## Evidence files

| file | sha256 |
|---|---|
| `assets/character_reference.png` | `554289a66760d70aae72caa2371ea675ac7ab856942f1b17dbdd4e7275f9b35c` |
| `assets/location_reference.png` | `20c0b6dc4ec3648dbb0ddacd25dd03f9b1e048e276b5943b515102d65a044e15` |
| `output/w25-happywan-480p-pilot.mp4` | `f37402f23f9f4ecf23689586617b7c9a2422204aee329b763e2b7d9ff1405cc4` |
| `plate/plate_camera_motion.mp4` | `5fe1d5acf399f6911dab763cdee092ab8c11ee590be04ad327cf70bfcbb56097` |
| `qa/auxiliary-eval.json` | `6e17c2e0953b31522e0baf8429b8be8a0f058aef40a78184062f909c8350de9a` |
| `qa/output-frame-0000.png` | `c964d352f53111df2eb5b270dfaf77fa6b3dfb92d0c02e1dafc039b71b15d61e` |
| `qa/output-frame-0024.png` | `27ea3b872d304bf0392de34695fdf85b21adb71146ce88e2a2b2d6e9b3329812` |
| `qa/output-frame-0048.png` | `1f0e218759162cdcfa5a98e14ddba7a50a563c3f39b34695e46e66ce34d9ffa1` |
| `qa/output-frame-0072.png` | `81d47ffb43a0498053ce11f4f626ae86600f6a3b1d426a75fea04a72ee587775` |
| `qa/plate-vs-output-contact-sheet.png` | `15d437fd65cda12f4ebdc0d9f3d288a66cf0bafc4c4bf5962cca21bca20805d2` |

## File/probe checks

| item | result |
|---|---|
| output file | `output/w25-happywan-480p-pilot.mp4` |
| output sha256 | `f37402f23f9f4ecf23689586617b7c9a2422204aee329b763e2b7d9ff1405cc4` |
| codec | h264 / yuv420p |
| resolution | 854x480 |
| fps | 24 |
| duration | 3.041667 s |
| audio | absent, matching `enableSound=off` |
| canvas binding | present: one persisted URL and one resource id |

## Visual review evidence

This is agent visual review over inspectable video/frame evidence, not yet a separately recorded human confirmation.

Primary visual evidence:

- `qa/plate-vs-output-contact-sheet.png`
- extracted output frames `qa/output-frame-0000.png`, `0024`, `0048`, `0072`
- auxiliary metrics: `qa/auxiliary-eval.json`

### Camera/motion match — PASS (narrow positive evidence)

Observed in agent visual review (human confirmation is not yet recorded):

- The character begins left of center, moves toward the center/path, then returns slightly left while turning toward camera.
- That reproduces the plate's distinctive left → center → left/turn blocking rhythm rather than a generic walk cycle.
- Static background features drift left over time, consistent with the plate's rightward tracking-camera feel.
- Auxiliary optical-flow check agrees in direction: plate median flow `dx=-8.002 px`; output median flow `dx=-1.751 px` at the same probe width/stride. The output motion is weaker but directionally consistent.

Caveat: this is one synthetic 3-second sample. It supports narrow capability evidence for HappyWan guided camera/motion conditioning; it does not prove robustness across complex plates, longer shots, crowded scenes, or different aspect/resolution settings.

### Identity fidelity — PASS with minor simplification

Visible in output: turquoise rounded body, magenta hood, yellow scarf, yellow star chest mark, large white eyes/toy-like face, and dark legs/boots. Minor deviations: hands/arms are simplified cyan mitten-like shapes rather than exact reference skin-tone hands; proportions are rounder. No real-person identity appears.

### Location fidelity — PASS

Visible in output: blue sky, sun, purple mountains, green meadow, orange path, geometric trees. The blockout world is fully replaced by the stylized location.

### Blockout leakage — PASS

No visible checkerboard floor, grey capsule/mannequin body, red facing dot, blue blockout stripe, frame-number overlay, or flat grey blockout world. Auxiliary color check supports this: mean flat-grey-blockout-like pixels in output ≈ `0.00011`, versus ≈ `0.99` in the plate.

### Artifact/negative-constraint quality — PASS

No visible text, logos, extra people, real-person face, or camera shake in sampled frames. Output is simple/flat but coherent and suitable as previs evidence.

## Reference-ordering caveat

The Newtake `mixedListOrder` stored the two image references before the video reference, while `videoListOrder` and `imageListOrder` were separately correct. The prompt used role descriptions rather than positional `@references`. Despite that caveat, the generated output preserved the intended identity/location substitution and distinctive plate blocking. This suggests the video reference was semantically used in this test, but it does **not** settle host reference-ordering semantics in general.

## Conclusion

**Pilot verdict: PASS as narrow positive local evidence.**

This single paid HappyWan `mixed2video` generation successfully used a synthetic plate video plus character/location references to produce a coherent 3-second 480P silent video with strong identity/location fidelity, no blockout leakage, and clear evidence of plate-derived camera/blocking timing.

Capability consequence: HappyWan on Newtake may be recorded as locally verified **only as narrow W25 evidence** for guided `motion_reference` camera/blocking conditioning. Keep credit cost `unknown`, keep reference ordering semantics `unknown` until separately evidenced, and do not generalize the result to other models, hosts, complex production plates, audio, or longer durations without further pilots.
