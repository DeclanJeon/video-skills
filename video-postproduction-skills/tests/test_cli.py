"""Actual subprocess CLI: no install on help/intake/validate; all3 existing native engines and restart refusal."""
import json,os,subprocess,sys
from pathlib import Path
import pytest
from test_ledger import built,project

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts/postproduction.py'


def call(*args):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],cwd=ROOT,capture_output=True,text=True,timeout=100)


def test_cli_when_help_has_no_install_side_effects(tmp_path):
    result=call('--help')
    assert result.returncode==0
    assert 'inspect-env' in result.stdout and 'install-plan' in result.stdout
    assert not list(tmp_path.iterdir())


def test_cli_when_actual_host_inspection_reuses_three_existing_editors():
    result=call('inspect-env')
    assert result.returncode==0,result.stderr
    data=json.loads(result.stdout)
    assert data['decision']['status']=='reusable'
    assert data['decision']['ready'] is False
    assert len(data['host']['programs'])==3


def test_cli_when_actual_intake_validate_plan_progress_roundtrip(project):
    path,production=project
    result=call('intake',path,'--request',path.parent/'request.json')
    assert result.returncode==0,result.stderr
    for command in ('validate','plan','progress'):
        result=call(command,path)
        assert result.returncode==0,result.stderr
        assert isinstance(json.loads(result.stdout),dict)
    assert json.loads(path.read_text())['production']==production


def test_cli_when_unknown_or_bad_json_is_rejected_before_native_dispatch(project):
    path,production=project
    (path.parent/'request.json').write_text('{"unknown":true}')
    result=call('intake',path,'--request',path.parent/'request.json')
    assert result.returncode!=0
    assert 'Traceback' not in result.stderr
    assert json.loads(result.stderr)['error']
    assert not (path.parent/'.post-native').exists()


def test_cli_when_missing_actual_install_question_cannot_fetch_or_install(tmp_path):
    from test_install_consent import plan,missing_host
    p=plan(missing_host(),tool='autoclip',write_paths=[str(tmp_path/'target'),str(tmp_path/'cache'),str(tmp_path/'leases')])
    file=tmp_path/'install-plan.json';file.write_text(p.model_dump_json())
    result=call('install',file)
    assert result.returncode!=0
    assert json.loads(result.stderr)['error']
    assert not (tmp_path/'cache').exists() and not (tmp_path/'target').exists()


@pytest.mark.parametrize('engine',['filmcraft','effectcraft','soundcraft'])
def test_cli_when_actual_native_prepare_run_observe_and_restart_refusal(tmp_path,engine):
    if engine=='filmcraft':
        from test_filmcraft import setup
        store,backend,packet,cap=setup(tmp_path);order=packet.order
    elif engine=='effectcraft':
        from test_effectcraft import setup
        store,backend,order,cap=setup(tmp_path)
    else:
        from test_soundcraft import setup
        store,backend,order,cap=setup(tmp_path)
    file=tmp_path/'order.json';file.write_text(order.model_dump_json())
    result=call('prepare',store.path,file)
    assert result.returncode==0,result.stderr
    job=json.loads(result.stdout)
    result=call('run',store.path,job['id'])
    assert result.returncode==0,result.stderr
    result=call('observe',store.path,job['id'])
    assert result.returncode==0,result.stderr
    observed=json.loads(result.stdout)
    assert observed['status']=='materialized'
    assert observed['backend']==engine
    before=store.path.read_bytes()
    result=call('run',store.path,job['id'])
    assert result.returncode!=0 and store.path.read_bytes()==before


def _finish_project(tmp_path):
    (tmp_path/'project.json').write_text('{}')
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=f=440:d=3:r=48000','-ac','2',str(tmp_path/'in.wav')],check=True)
    return tmp_path/'project.json'


def test_cli_finish_normalizes_inside_project_and_prints_evidence(tmp_path):
    path=_finish_project(tmp_path)
    (tmp_path/'spec.json').write_text(json.dumps({'op':'normalize_loudness','source':'in.wav','output':'out.wav'}))
    result=call('finish',path,tmp_path/'spec.json')
    assert result.returncode==0,result.stderr
    data=json.loads(result.stdout)
    assert data['op']=='normalize_loudness' and len(data['output_sha256'])==64
    assert json.loads(path.read_text())=={}


@pytest.mark.parametrize('spec',[
    {'op':'normalize_loudness','source':'../in.wav','output':'out.wav'},
    {'op':'normalize_loudness','source':'in.wav','output':'in.wav'},
    {'op':'apply_lut','source':'in.wav','output':'o.wav'},
    {'op':'encode_delivery','source':'in.wav','output':'o.mp4','profile':'nope'},
    {'op':'bogus','source':'in.wav','output':'o.wav'},
])
def test_cli_finish_rejects_unsafe_or_incomplete_specs(tmp_path,spec):
    path=_finish_project(tmp_path)
    (tmp_path/'spec.json').write_text(json.dumps(spec))
    result=call('finish',path,tmp_path/'spec.json')
    assert result.returncode!=0
    assert 'Traceback' not in result.stderr
    assert json.loads(result.stderr)['error']


def _submission(path):
    h='a'*64
    path.write_text(json.dumps({'id':'QA-1','mode':'reported','artifact_id':'m','artifact':{'id':'m','version':'1','path':'in.wav','sha256':h},
                                'receiver':'r','input_fingerprint':h,'timeline_digest':h,'checks':[],'coverage':[]}))


def test_cli_finish_attach_appends_evidence_to_submission(tmp_path):
    path=_finish_project(tmp_path)
    _submission(tmp_path/'qa.json')
    (tmp_path/'spec.json').write_text(json.dumps({'op':'clean_dialogue','source':'in.wav','output':'c.wav'}))
    result=call('finish',path,tmp_path/'spec.json','--attach','qa.json')
    assert result.returncode==0,result.stderr
    saved=json.loads((tmp_path/'qa.json').read_text())
    assert [e['op'] for e in saved['finish_evidence']]==['clean_dialogue']
    assert saved['finish_evidence'][0]['output_sha256']==json.loads(result.stdout)['output_sha256']


def test_cli_finish_attach_rejects_outside_or_invalid_submission(tmp_path):
    path=_finish_project(tmp_path)
    (tmp_path/'bad.json').write_text('{}')
    (tmp_path/'spec.json').write_text(json.dumps({'op':'clean_dialogue','source':'in.wav','output':'c.wav'}))
    for target in ('bad.json','../x.json'):
        result=call('finish',path,tmp_path/'spec.json','--attach',target)
        assert result.returncode!=0 and 'Traceback' not in result.stderr
        (tmp_path/'c.wav').unlink(missing_ok=True)


def test_cli_finish_measure_quality_threshold(tmp_path):
    path=tmp_path/'project.json';path.write_text('{}')
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=s=160x120:r=24:d=1','-pix_fmt','yuv420p',str(tmp_path/'ref.mp4')],check=True)
    ok={'op':'measure_quality','source':'ref.mp4','output':'ref.mp4','min_ssim':0.99}
    (tmp_path/'spec.json').write_text(json.dumps(ok))
    assert call('finish',path,tmp_path/'spec.json').returncode==0
    (tmp_path/'spec.json').write_text(json.dumps({**ok,'min_vmaf':90}))
    result=call('finish',path,tmp_path/'spec.json')
    has_vmaf=(Path.home()/'.local/share/postproduction-ffmpeg/ffmpeg').exists() or 'libvmaf' in subprocess.run(['ffmpeg','-hide_banner','-filters'],capture_output=True,text=True).stdout
    assert 'Traceback' not in result.stderr
    assert result.returncode==(0 if has_vmaf else 1)  # absent libvmaf => unverified => refusal


def test_cli_finish_export_otio_roundtrip_or_environment_error(tmp_path):
    path=tmp_path/'project.json';path.write_text('{}')
    (tmp_path/'cuts.json').write_text(json.dumps({'name':'c','fps':24,'clips':[{'name':'a','media':'a.mp4','media_frames':50,'start_frame':0,'frames':20}]}))
    (tmp_path/'spec.json').write_text(json.dumps({'op':'export_otio','source':'cuts.json','output':'c.otio'}))
    result=call('finish',path,tmp_path/'spec.json')
    assert 'Traceback' not in result.stderr
    if (Path.home()/'.local/share/postproduction-otio/bin/python').exists():
        assert result.returncode==0,result.stderr
        assert json.loads(result.stdout)['measurements']['roundtrip_equal']==1.0
    else:
        assert result.returncode==1 and json.loads(result.stderr)['stage']=='environment'


def test_cli_finish_conform_then_suggest_trims_proposals_only(tmp_path):
    path=tmp_path/'project.json';path.write_text('{}')
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=160x120:r=24:d=0.5','-f','lavfi','-i','testsrc2=s=160x120:r=24:d=1',
                    '-filter_complex','[0][1]concat=n=2:v=1:a=0','-c:v','libx264','-pix_fmt','yuv420p',str(tmp_path/'raw.mp4')],check=True)
    (tmp_path/'c.json').write_text(json.dumps({'op':'conform_clip','source':'raw.mp4','output':'c.mov','width':320,'height':240,'fps':24}))
    result=call('finish',path,tmp_path/'c.json')
    assert result.returncode==0,result.stderr
    (tmp_path/'s.json').write_text(json.dumps({'op':'suggest_trims','source':'c.mov','output':'unused','fps':24}))
    result=call('finish',path,tmp_path/'s.json')
    assert result.returncode==0,result.stderr
    data=json.loads(result.stdout)
    assert data['adopted'] is False and any(p['kind']=='black' for p in data['proposals'])
    result=call('finish',path,tmp_path/'s.json','--attach','qa.json')
    assert result.returncode!=0 and 'Traceback' not in result.stderr


def test_cli_finish_shot_match_color_qa_and_caption_master(tmp_path):
    path=tmp_path/'project.json';path.write_text('{}')
    def mk(name,vf):
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=24:d=4','-f','lavfi','-i','sine=d=4:r=48000',
                        '-vf',vf,'-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(tmp_path/name)],check=True)
    mk('ref.mp4','format=yuv420p');mk('off.mp4','colorchannelmixer=rr=1:gg=0.8:bb=0.6')
    (tmp_path/'qa.json').write_text(json.dumps({'op':'color_qa','source':'ref.mp4','output':'x','clips':['ref.mp4','off.mp4']}))
    r=call('finish',path,tmp_path/'qa.json');assert r.returncode==1 and json.loads(r.stdout)['issues']
    (tmp_path/'m.json').write_text(json.dumps({'op':'shot_match','source':'off.mp4','second':'ref.mp4','output':'fixed.mp4','lut':'fix.cube'}))
    r=call('finish',path,tmp_path/'m.json');assert r.returncode==0,r.stderr
    assert json.loads(r.stdout)['measurements']['delta_e_after']<json.loads(r.stdout)['measurements']['delta_e_before']
    (tmp_path/'qa2.json').write_text(json.dumps({'op':'color_qa','source':'ref.mp4','output':'x','clips':['ref.mp4','fixed.mp4']}))
    assert call('finish',path,tmp_path/'qa2.json').returncode==0
    (tmp_path/'cues.json').write_text(json.dumps([{'start_frame':12,'end_frame':60,'text':'안녕하세요, 반갑습니다.'}]))
    (tmp_path/'c.json').write_text(json.dumps({'op':'caption_master','source':'ref.mp4','output':'sub.mp4','cues':'cues.json','fps':24,'sidecar':'vtt'}))
    r=call('finish',path,tmp_path/'c.json');assert r.returncode==0,r.stderr
    assert (tmp_path/'sub.vtt').read_text().startswith('WEBVTT')
