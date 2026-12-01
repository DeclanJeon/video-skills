"""Runs under a Python that has opentimelineio (the main package targets 3.14, which has no OTIO wheel).

Usage: otio_bridge.py export <cutlist.json> <out.otio> | otio_bridge.py read <in.otio>
`read` prints the normalized cut list so the caller can compare it with what it exported.
"""
import json
import sys

import opentimelineio as otio


def export(src: str, dst: str) -> None:
    data = json.load(open(src))
    fps = data["fps"]
    track = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    for cut in data["clips"]:
        ref = otio.schema.ExternalReference(
            target_url=cut["media"],
            available_range=otio.opentime.TimeRange(otio.opentime.RationalTime(0, fps),
                                                    otio.opentime.RationalTime(cut["media_frames"], fps)))
        clip = otio.schema.Clip(
            name=cut["name"], media_reference=ref,
            source_range=otio.opentime.TimeRange(otio.opentime.RationalTime(cut["start_frame"], fps),
                                                 otio.opentime.RationalTime(cut["frames"], fps)))
        track.append(clip)
    timeline = otio.schema.Timeline(name=data["name"])
    timeline.tracks.append(track)
    otio.adapters.write_to_file(timeline, dst)


def read(src: str) -> None:
    timeline = otio.adapters.read_from_file(src)
    clips = []
    fps = None
    for clip in timeline.find_clips():
        rng = clip.source_range
        fps = rng.duration.rate
        clips.append({"name": clip.name, "media": clip.media_reference.target_url,
                      "media_frames": int(clip.media_reference.available_range.duration.value),
                      "start_frame": int(rng.start_time.value), "frames": int(rng.duration.value)})
    print(json.dumps({"name": timeline.name, "fps": int(fps or 0), "clips": clips}, sort_keys=True))


if __name__ == "__main__":
    {"export": lambda: export(sys.argv[2], sys.argv[3]), "read": lambda: read(sys.argv[2])}[sys.argv[1]]()
