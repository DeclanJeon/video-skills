from pathlib import Path
import subprocess
from caption_design.models import AnalysisRequest
from caption_design.analysis import analyze

def test_audio_tail_does_not_extend_the_video_frame_extent(tmp_path):
    path=tmp_path/'audio-tail.mp4'
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=black:s=320x240:r=30:d=1','-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','2','-c:v','libx264','-c:a','aac',str(path)],check=True)
    report=analyze(AnalysisRequest(video=path,sample_count=3))
    assert report.duration_frames==30
    assert report.samples[-1].frame==29
