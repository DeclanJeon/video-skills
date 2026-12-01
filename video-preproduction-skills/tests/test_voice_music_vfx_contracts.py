import csv, pathlib, re
PRE = pathlib.Path(__file__).resolve().parent.parent
ROOT = PRE.parent
POST = ROOT / "video-postproduction-skills"

def read(p): return pathlib.Path(p).read_text(encoding="utf-8")

def links(md_path):
    for m in re.finditer(r"\]\(([^)#]+)(?:#[^)]*)?\)", read(md_path)):
        t = m.group(1)
        if t.startswith(("http", "/")): continue
        yield (md_path.parent / t).resolve()

NEW_DOCS = [
    PRE / "sound-designer/references/voice-design.md",
    PRE / "sound-designer/references/music-design.md",
    PRE / "vfx-supervisor/references/vfx-design-and-sourcing.md",
    PRE / "docs/design/22-voice-music-vfx-design-contract.md",
    POST / "sound-editor-mixer/references/loudness-targets.md",
]

def test_new_docs_exist_and_relative_links_resolve():
    for d in NEW_DOCS:
        assert d.exists(), d
        for target in links(d):
            assert target.exists(), (d, target)

def test_entry_points_link_new_docs():
    assert "voice-design.md" in read(PRE / "sound-designer/SKILL.md")
    assert "music-design.md" in read(PRE / "sound-designer/SKILL.md")
    assert "vfx-design-and-sourcing.md" in read(PRE / "vfx-supervisor/SKILL.md")
    assert "voice-design.md" in read(PRE / "character-designer/SKILL.md")
    assert "loudness-targets.md" in read(POST / "sound-editor-mixer/SKILL.md")
    assert "22-voice-music-vfx-design-contract.md" in read(PRE / "production-qa/SKILL.md")

def test_music_stays_post_only_and_voice_needs_approval():
    music = read(PRE / "sound-designer/references/music-design.md")
    assert 'use_stage="post_only"' in music and "APR" in music
    voice = read(PRE / "sound-designer/references/voice-design.md")
    assert "AP-AUD" in voice and "rights" in voice

def test_vfx_manifest_template_columns():
    hdr = next(csv.reader(open(PRE / "vfx-supervisor/assets/vfx-source-manifest-template.csv", encoding="utf-8")))
    for c in ("candidate_id", "vfx_id", "license_url", "rights_status", "sha256", "has_alpha", "preview_status", "selection_status"):
        assert c in hdr

def test_loudness_has_sources_and_unverified_section():
    t = read(POST / "sound-editor-mixer/references/loudness-targets.md")
    assert "−23 LUFS" in t and "https://tech.ebu.ch/docs/r/r128.pdf" in t
    assert "−14 dB LUFS" in t and "support.spotify.com" in t
    assert "미확인" in t
    # unverified platforms must not carry numeric targets in their table rows
    sec = t.split("## 미확인", 1)[1].split("## 사용 규칙", 1)[0]
    assert not re.search(r"-?\d+\s?(LUFS|LKFS|dBTP)", sec.replace("−14 LUFS가 흔히", ""))

def test_snd_template_has_new_sections():
    s = read(PRE / "sound-designer/assets/SND-template.md")
    assert "## 보이스 바이블" in s and "## 음악 설계" in s and "media-source-registry.csv" in s
