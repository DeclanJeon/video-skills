"""A synthetic 30-second, 4-cut scene built in the real tools' input formats, for the full-chain rehearsal.

The scene (two bakery partners arguing over a sale) is invented for this repository. Model facts are SYNTHETIC
values marked as such: nothing here queries or calls a provider. DES-36's pre_complete gate (QA reports) is not
exercised: the rehearsal covers prompt -> refplan -> freeze -> compile -> production prepare.
"""
import csv, datetime, hashlib, json, shutil, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'video-preproduction-skills/scripts'), str(REPO / 'scripts'), str(REPO / 'video-production-skills')]

from cp2.ledger import Ledger  # noqa: E402
from cp2.prompt_parse import normalized_hash  # noqa: E402
from cp2.references import render_reference_statements  # noqa: E402

TODAY = datetime.date.today().isoformat()

# ---------------------------------------------------------------- the scene (synthetic, not the reference)
DIALOGUE = {
    'D001': "I signed the papers last night, and I didn't tell you.",
    'D002': "You sold it without asking me? It is half mine!",
    'D003': "I was up at four every morning for twenty winters, and you decided alone.",
    'D004': "What did you think I would do, smile and pack my things?",
    'D005': "You could have given me one day. One day to say goodbye to this room.",
    'D006': "Now it is just a room with an oven.",
}
CUTS = [  # cut, t0, t1, [(segment id, t0, t1, dialogue, speaker, onscreen, intensity)]
    ('S01-C01', 0.0, 5.0, [('b1', 0.0, 5.0, 'D001', 'CHR-01', True, 3)]),
    ('S01-C02', 5.0, 20.0, [('b1', 5.0, 10.0, 'D002', 'CHR-02', True, 4), ('b2', 10.0, 15.0, 'D003', 'CHR-02', True, 3),
                            ('b3', 15.0, 20.0, 'D004', 'CHR-02', True, 5)]),
    ('S01-C03', 20.0, 26.0, [('b1', 20.0, 26.0, 'D005', 'CHR-02', False, 3)]),
    ('S01-C04', 26.0, 30.0, [('b1', 26.0, 30.0, 'D006', 'CHR-02', True, 2)]),
]
AXIS = 'Axis: the man stands on screen left and the woman on screen right, eye lines always meet.'
LIGHT = {'S01-C01': 'Light: cool window light from screen right, warm oven lamp from deep screen left on his cheek.',
         'S01-C02': 'Light: cool window light from screen left on her face, warm oven lamp rim from deep screen right.',
         'S01-C03': 'Light: cool window light from screen right, warm oven lamp from deep screen left on his cheek.',
         'S01-C04': 'Light: cool window light from screen left on her face, warm oven lamp rim from deep screen right.'}
ANCHOR = {'CHR-01': 'A man in his early fifties, broad shoulders, tired eyes, short grey stubble, flour on his forearms.',
          'CHR-02': 'A woman in her late forties, hair tied back in a cloth, strong hands, direct dark eyes, no makeup.'}
WARDROBE = {'WRD-01a': 'The man wears a worn white baker\'s shirt with the sleeves rolled to the elbow and a faded blue apron.',
            'WRD-02a': 'The woman wears a grey knit cardigan over a plain cream blouse and a dark apron.'}


class Rehearsal:
    def __init__(self, root: Path):
        self.P = Path(root)

    def w(self, rel, text, binary=False):
        path = self.P / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text) if binary else path.write_text(text, encoding='utf-8')
        return path

    def sha(self, rel):
        return hashlib.sha256((self.P / rel).read_bytes()).hexdigest()

    def build(self):
        shutil.rmtree(self.P, ignore_errors=True)
        self.P.mkdir(parents=True)
        book = Ledger.load(self.P)

        def reg(artifact, rel, text, version=1):
            self.w(rel, text)
            book.register(artifact, self.P / rel, version, [])

        # --- P0..P2 documents (headings are real locators)
        reg('BRF', '00_brief/BRF.md', '# BRF\n30s native-dialogue short, realistic, 16:9.\n')
        reg('BOR', '00_brief/BOR.md', '# BOR\nNo borrowed expression.\n')
        reg('SYN', '01_story/SYN.md', '# SYN\n\n## logline\nTwo bakery partners fight over a sale made behind one\'s back.\n')
        reg('PLT', '01_story/PLT.md', '# PLT\n\n' + ''.join(f'## B0{i}\nbeat {i}\n\n' for i in range(1, 5)))
        reg('SCR', '01_story/SCR.md', '# SCR\n\n## S01\nBack room of a bakery, before dawn.\n\n' + ''.join(f'- {k}: {v}\n' for k, v in DIALOGUE.items()))
        reg('DNT', '03_conti/DNT.md', '# DNT\n\n## S01\n1. goal: the sale is out in the open\n')
        reg('WLD', '02_bible/WLD.md', '# WLD\n\n## palette\nflour white, brick brown, steel grey, low-saturation blue\n\n## forbidden\nmodern objects, advertising look\n')
        reg('SND', '02_bible/SND.md', '# SND\nNative dialogue and room sound only; no music.\n')
        for cid in ('CHR-01', 'CHR-02'):
            reg(cid, f'02_bible/{cid}.md', f'# {cid}\n\n## anchor\n{ANCHOR[cid]}\n')
        for wid, text in WARDROBE.items():
            reg(wid, f'02_bible/{wid}.md', f'# {wid}\n\n## prompt\n{text}\n')
        reg('LOC-01', '02_bible/LOC-01.md', '# LOC-01\n\n## view-front\nA small bakery back room: steel prep table, cold brick oven, flour sacks, one frosted window.\n')
        reg('ENV-01', '02_bible/ENV-01.md', '# ENV-01\nBefore dawn, early autumn, cold.\n')
        reg('PRP-01', '02_bible/PRP-01.md', '# PRP-01\n\n## state-a\nA closed ledger lies on the prep table.\n')
        reg('RUL-90', '00_brief/RUL-90.md', '# RUL-90\n\nDirector ruling: the ledger is background set dressing that is never handled on screen, so it may stay model_native despite appearing in several cuts.\n')
        reg('VOC-01', '02_bible/VOC-01.md', '# VOC-01\nLow, rough, tired male voice.\n')
        reg('VOC-02', '02_bible/VOC-02.md', '# VOC-02\nWarm, slightly hoarse mature female voice.\n')
        reg('AMB-01', '02_bible/AMB-01.md', '# AMB-01\nRoom tone, a distant street, a ticking oven.\n')
        reg('SFX-01', '02_bible/SFX-01.md', '# SFX-01\nApron cloth, a hand on steel.\n')
        reg('LOOK-01', '03_conti/LOOK-01.md', '# LOOK-01\nRealistic, low saturation, light grain.\n')
        for i in range(1, 5):
            reg(f'CAM-0{i}', f'03_conti/CAM-0{i}.md', f'# CAM-0{i}\n')
        reg('CNT', '03_conti/CNT.md', '# CNT\n\n' + ''.join(f'## {c}.perf\nface-led performance\n\n' for c, *_ in CUTS))
        reg('CTY', '03_conti/CTY.md', '# CTY\n\n## axis-01\n' + AXIS + '\n\n```prompt-evidence\n'
            + json.dumps({'axis_by_cut': {c: AXIS for c, *_ in CUTS}}) + '\n```\n')
        reg('LGT-01', '03_conti/LGT-01.md', '# LGT-01\n\n```prompt-evidence\n' + json.dumps({'light_by_cut': LIGHT}) + '\n```\n')
        self.w('04_board/SHT-01.png', b'PNG-sheet', binary=True)
        book.register('SHT-01', self.P / '04_board/SHT-01.png', 1, [])
        # --- reference files (bytes are placeholders: this rehearsal never calls a provider)
        for ref, data in (('REF-CHR-01-front', b'PNG-man'), ('REF-CHR-02-front', b'PNG-woman'), ('REF-LOC-01-view-front', b'PNG-room')):
            self.w(f'05_refs/{ref}.png', data, binary=True)
            book.register(ref, self.P / f'05_refs/{ref}.png', 1, [])
        for ref in ('REF-CHR-01-voice', 'REF-CHR-02-voice'):
            self.w(f'05_refs/{ref}.wav', b'RIFF-' + ref.encode(), binary=True)
            book.register(ref, self.P / f'05_refs/{ref}.wav', 1, [])

        # --- model facts (SYNTHETIC values for the rehearsal; not a provider check)
        def fact(value):
            return {'value': value, 'source': 'rehearsal-fixture: synthetic value, not a provider check', 'verified_at': TODAY, 'status': 'verified'}
        facts = {'max_duration_s': fact(30), 'aspects': fact(['16:9', '9:16']), 'native_audio': fact(True),
                 'dialogue_languages': fact(['en']),
                 'voice_reference': fact({'supported': True, 'formats': ['wav'], 'max_per_request': 2, 'min_s': 5, 'max_s': 15}),
                 'speech_video_reference': fact({'supported': False}),
                 'mode_reference_caps': fact({'r2v': {'images': 4, 'videos': 1, 'audio': 2, 'entities': False}}),
                 'pricing': fact({'credits_per_clip': 30, 'unit': 'credits'})}
        self.w('06_prompt/model-facts.json', json.dumps({'model': 'rehearsal-model', 'endpoint': 'none', 'facts': facts, 'ttl_days': 30}))

        # --- board
        header = {'BRF': 'BRF@v1', 'BOR': 'BOR@v1', 'SYN': 'SYN@v1', 'PLT': 'PLT@v1', 'SCR': 'SCR@v1', 'DNT': 'DNT@v1', 'WLD': 'WLD@v1',
                  'SND': 'SND@v1', 'LOOK': ['LOOK-01@v1'], 'BMK': [], 'bmk_unknown_reason': 'rehearsal fixture', 'continuity_contract': 2,
                  'runtime_s': 30, 'aspect': '16:9', 'fps': 24, 'audio_path': 'native', 'production_tier': 'studio_full',
                  'model_facts_ref': '06_prompt/model-facts.json'}
        self.w('04_board/index-header.json', json.dumps(header))
        template = (REPO / 'video-preproduction-skills/storyboard-artist/assets/index-template.csv').read_text(encoding='utf-8').splitlines()[0].split(',')
        rows = []
        for n, (cut, t0, t1, segs) in enumerate(CUTS):
            lines = [s[3] for s in segs]
            speakers = {s[4] for s in segs if s[5]}
            off = {s[4] for s in segs if not s[5]}
            voice_ids = sorted({s[4] for s in segs})
            row = dict.fromkeys(template, '')
            row.update(cut=cut, t_start=str(t0), t_end=str(t1), aspect='16:9', beats=f'PLT@v1.B0{n+1}', scene='SCR@v1.S01',
                       dialogue=';'.join(lines), dialogue_text=json.dumps({k: DIALOGUE[k] for k in lines}),
                       speakers_onscreen=';'.join(f'{s}@v1' for s in sorted(speakers)) or 'none(no on-screen speaker)',
                       speakers_offscreen=';'.join(f'{s}@v1' for s in sorted(off)) or 'none(all speakers on screen)',
                       characters_visible='CHR-01@v1;CHR-02@v1' if cut == 'S01-C02' else ('CHR-01@v1' if cut in ('S01-C01', 'S01-C03') else 'CHR-02@v1'),
                       wardrobe='WRD-01a@v1;WRD-02a@v1' if cut == 'S01-C02' else ('WRD-01a@v1' if cut in ('S01-C01', 'S01-C03') else 'WRD-02a@v1'),
                       location='LOC-01@v1;ENV-01@v1', props='PRP-01@v1', camera=f'CAM-0{n+1}@v1', lighting='LGT-01@v1', look='LOOK-01@v1',
                       performance=f'CNT@v1#{cut}.perf', voice=';'.join(f'VOC-0{v[-1]}@v1' for v in voice_ids),
                       voice_ref=';'.join(f'REF-{v}-voice@v1' for v in voice_ids), ambience='AMB-01@v1', sfx='SFX-01@v1',
                       music='none(requested: no background music)', vfx='none(realistic drama)', transition_in='hardcut', transition_out='hardcut',
                       continuity='CTY@v1#axis-01', join_relation='' if n == 0 else 'angle_change', start_source='panel', gen='GEN-01@v1',
                       end_state=json.dumps({'position': 'standing at the prep table', 'posture': 'upright', 'gaze': 'on the other person', 'hands': 'at sides', 'props': 'ledger closed on the table'}),
                       join_exception='' if n == 0 else 'same generation: the cuts are inside one GEN, so there is no earlier take to continue from',
                       panels=f'{cut}-P1', scene_note='DNT@v1#S01', sheet='SHT-01@v1')
            rows.append(row)
        with (self.P / '04_board/index.csv').open('w', newline='', encoding='utf-8') as f:
            wr = csv.DictWriter(f, fieldnames=template)
            wr.writeheader()
            wr.writerows(rows)
        return book



    def prompt_and_sidecar(self, book, *, with_label=True):
        refs = [dict(ref='REF-CHR-01-front', label='the front reference photo of the man', role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background']),
                dict(ref='REF-CHR-02-front', label='the front reference photo of the woman', role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background']),
                dict(ref='REF-LOC-01-view-front', label='the reference photo of the bakery back room', role='location_ref', imports=['background', 'material'], excludes=['face', 'costume'])]
        if not with_label:
            for r in refs:
                r.pop('label')
        statements = render_reference_statements(refs, 'en')
        q = lambda k: f'“{DIALOGUE[k]}”'
        blocks = {
            'B1': '30 seconds, realistic cinematic film look, native synchronized English dialogue. Aspect 16:9, realistic cinematography, 24fps feel, light film grain. '
                  'The story takes place in the back room of a small neighborhood bakery before dawn: a steel prep table, a cold brick oven, flour sacks, one frosted window. '
                  'The palette is restrained: flour white, brick brown, steel grey, low-saturation blue. No modern objects and no advertising look.',
            'B2': 'This is not staged theatre; it is a long-delayed argument between two partners that finally breaks open. The camera stays quiet and the emotion moves through '
                  'faces, breath, eye lines and voices.\n' + '\n'.join(statements),
            'B3': f'The man: {ANCHOR["CHR-01"]} {WARDROBE["WRD-01a"]} His voice is low, rough and tired.\n'
                  f'The woman: {ANCHOR["CHR-02"]} {WARDROBE["WRD-02a"]} Her voice is warm and slightly hoarse.\n'
                  'Both keep the same faces, ages, clothing, hair and positions throughout; no face drift and no clothing change. Neither imitates a real actor or public figure.',
            'B4': 'They stand facing each other across the steel prep table, about one meter apart. Keep the 180-degree axis: the man on screen left, the woman on screen right.',
            'B6': 'Dialogue is generated natively in English with the exact lines given, one speaker at a time, with real breathing and swallowing kept. '
                  'Room sound only: a distant street, a ticking oven, cloth rustle. No background music, no score, no sound-effect enhancement, no narration.',
            'B7': 'No captions, no readable text, no watermark, no logo. No third person, no scene change, no clothing change, no face drift, no beauty retouching, '
                  'no modern objects, no exaggerated stage gestures, no sustained screaming, no slow motion, no orbiting camera, no commercial lighting. '
                  'No odd teeth, no stuck lips, no lip-sync errors, no drifting gaze, no unnatural tears.',
            'B8': 'This is an argument about who lost more when a shared life was sold without asking. Its power comes from faces coming apart in layers, not from camera moves or edits.',
        }
        shots_text = {
            1: f'85mm portrait lens, the man from the chest up, three-quarter profile toward screen right, shallow depth, the room blurred behind. Near-static camera with a very slow push-in.\n'
               f'{AXIS}\n{LIGHT["S01-C01"]}\nBeat 1\nAction: his brow lowers and tightens, jaw clenched, eyes fixed on her; at the end his mouth opens in a short, held-back burst.\n'
               f'Props: nothing in his hands.\nHe speaks quickly and low: {q("D001")}\nHard cut after the last word.',
            2: f'Over-the-shoulder close shot of the woman, the man\'s shoulder a blurred fifth of the frame at lower left, her chest-up, centered right. Almost static camera.\n'
               f'{AXIS}\n{LIGHT["S01-C02"]}\nBeat 1\nAction: she leans in sharply, brows pulled down, eyes wide, nostrils flared; she answers fast and sharp.\n'
               f'Props: nothing in her hands.\nShe says: {q("D002")}\n'
               f'Beat 2\nAction: she does not step back; her gaze turns from attack to proof, brows lift at the inner ends, a shine gathers in her eyes.\n'
               f'Props: one hand touches her apron once.\nShe says: {q("D003")}\n'
               f'Beat 3\nAction: she drops her eyes for less than half a second, then looks up again; her lower lip trembles and her breath quickens.\n'
               f'Props: both hands hang at her sides.\nShe says, the second half softer: {q("D004")}',
            3: f'Hard cut back to the man, same direction, lens and light as the first shot. The woman keeps speaking off screen from the right of the frame.\n'
               f'{AXIS}\n{LIGHT["S01-C03"]}\nBeat 1\nAction: he stays silent; his mouth parts as if to answer, then presses shut; his eyes grow wet and he swallows once, then looks away to upper right. '
               f'Do not make him cry.\nProps: nothing in his hands.\nOn-screen characters keep their mouths closed and do not speak; the voice is heard only from the right of the frame. '
               f'The woman\'s voice continues: {q("D005")}',
            4: f'Hard cut to an extreme close-up of the woman, closer than the earlier shot of her.\n'
               f'{AXIS}\n{LIGHT["S01-C04"]}\nBeat 1\nAction: her face finally gives way; tears run down her right cheek, her lower lip shakes; she speaks low and slowly, then holds the expression for about 0.3 seconds and the film ends without a fade.\n'
               f'Props: nothing in her hands.\nShe says: {q("D006")}',
        }
        blocks['B5'] = '\n'.join(f'Shot {i}\n{text}' for i, text in shots_text.items())
        markers = {b: f'[{b}]' for b in blocks}
        prompt = '\n'.join(f'{markers[b]}\n{blocks[b]}' for b in ('B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8'))
        fixed = {b: normalized_hash(blocks[b]) for b in ('B1', 'B3', 'B4', 'B6', 'B7')}
        self.w('06_prompt/GEN-01.json', json.dumps({'fixed_block_hash': fixed}))
        book.register('GEN-01', self.P / '06_prompt/GEN-01.json', 1, [])
        self.w('06_prompt/VPR-01.md', prompt)
        facts = json.loads((self.P / '06_prompt/model-facts.json').read_text())['facts']
        side = dict(id='VPR-01', version=1, gen='GEN-01', global_offset_s=0.0, duration_s=30.0, aspect='16:9', audio_path='native', hybrid_strategy=None,
                    prompt_language='en', dialogue_language='en', screenplay='SCR@v1', fixed_block_baseline='GEN-01@v1', axis_source='CTY@v1',
                    labels={'CHR-01': 'the man', 'CHR-02': 'the woman'}, block_markers=markers, fixed_block_hash=fixed,
                    model='rehearsal-model', model_facts=facts, references=refs,
                    voice_references={c: dict(kind='voice_sample', ref=f'REF-{c}-voice@v1', sha256=self.sha(f'05_refs/REF-{c}-voice.wav')) for c in ('CHR-01', 'CHR-02')},
                    shots=[dict(cut=c, t=[t0, t1], camera=f'CAM-0{n+1}@v1', lighting='LGT-01@v1', cut_audio_path='native', has_speech=True,
                                segments=[dict(seg=f'{c}.{sid}', t=[a, b], dialogue=[d], speaker=sp, onscreen=on, intensity=i) for sid, a, b, d, sp, on, i in segs])
                           for n, (c, t0, t1, segs) in enumerate(CUTS)])
        self.w('06_prompt/VPR-01.map.json', json.dumps(side))
        self.w('batch.json', json.dumps({'index': '04_board/index.csv', 'runtime_s': 30, 'packets': [{'map': '06_prompt/VPR-01.map.json', 'prompt': '06_prompt/VPR-01.md'}]}))
        return refs



    def refplan(self, **over):
        plan = dict(gen='GEN-01', vpr='VPR-01@v1', model='rehearsal-model', mode='r2v', slot_budget=dict(images=3, videos=0, audio=2), elements=[
            dict(element='man.face', design='CHR-01@v1#anchor', delivery='reference', asset='REF-CHR-01-front@v1', role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background']),
            dict(element='woman.face', design='CHR-02@v1#anchor', delivery='reference', asset='REF-CHR-02-front@v1', role='identity_ref', imports=['identity', 'face'], excludes=['costume', 'background']),
            dict(element='back room', design='LOC-01@v1#view-front', delivery='reference', asset='REF-LOC-01-view-front@v1', role='location_ref', imports=['background', 'material'], excludes=['face', 'costume']),
            dict(element='man.wardrobe', design='WRD-01a@v1#prompt', delivery='text_anchor', text_block='B3', reason='image slots are spent on the two faces and the room'),
            dict(element='woman.wardrobe', design='WRD-02a@v1#prompt', delivery='text_anchor', text_block='B3', reason='image slots are spent on the two faces and the room'),
            dict(element='time of day', design='ENV-01@v1', delivery='model_native', reason='no environment asset; described in B1'),
            dict(element='ledger', design='PRP-01@v1', delivery='model_native', reason='minor prop, not hero; never touched on screen', rul_exception='RUL-90@v1'),
            dict(element='window light', design='LGT-01@v1', delivery='model_native', reason='no light asset; per-shot Light lines in B5'),
            dict(element='man.voice', design='VOC-01@v1', delivery='reference', asset='REF-CHR-01-voice@v1', role='voice_sample', imports=['audio_voice'], excludes=['face']),
            dict(element='woman.voice', design='VOC-02@v1', delivery='reference', asset='REF-CHR-02-voice@v1', role='voice_sample', imports=['audio_voice'], excludes=['face']),
            dict(element='room tone', design='AMB-01@v1', delivery='model_native', reason='native audio; described in B6'),
            dict(element='cloth and steel', design='SFX-01@v1', delivery='model_native', reason='native audio; described in B6'),
        ])
        plan['panel_plan'] = [dict(cut=f'S01-C0{i}', panel=f'S01-C0{i}-P1', decision='not_applicable',
                                   reason='rehearsal: identity references carry the take; no panel is uploaded')
                              for i in range(1, 5)]
        plan.update(over)
        self.w('06_prompt/VPR-01.refplan.json', json.dumps(plan))
        return plan


