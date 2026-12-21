"""Runs under a Python that has opentimelineio (the main package targets 3.14, which has no OTIO wheel).

Usage:
  otio_bridge.py export <cutlist.json> <out.otio>
  otio_bridge.py read <in.otio>
  otio_bridge.py export-multi <multitrack.json> <out.otio>
  otio_bridge.py read-multi <in.otio>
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


def export_multi(src: str, dst: str) -> None:
    data = json.load(open(src))
    fps = data["fps"]
    timeline = otio.schema.Timeline(name=data["name"])
    for tr_data in data["tracks"]:
        kind = otio.schema.TrackKind.Video if tr_data["kind"] == "video" else otio.schema.TrackKind.Audio
        track = otio.schema.Track(name=tr_data["name"], kind=kind)
        trans_by_idx = {t["after_clip_index"]: t for t in tr_data.get("transitions", [])}
        rec_cursor = 0
        for idx, cut in enumerate(tr_data.get("clips", [])):
            req_rec = cut.get("record_in_frame")
            if isinstance(req_rec, int) and req_rec > rec_cursor:
                gap_f = req_rec - rec_cursor
                track.append(otio.schema.Gap(
                    source_range=otio.opentime.TimeRange(
                        otio.opentime.RationalTime(0, fps),
                        otio.opentime.RationalTime(gap_f, fps),
                    ),
                ))
                rec_cursor = req_rec
            ref = otio.schema.ExternalReference(
                target_url=cut["media"],
                available_range=otio.opentime.TimeRange(
                    otio.opentime.RationalTime(0, fps),
                    otio.opentime.RationalTime(cut["media_frames"], fps),
                ),
            )
            clip = otio.schema.Clip(
                name=cut["name"],
                media_reference=ref,
                source_range=otio.opentime.TimeRange(
                    otio.opentime.RationalTime(cut["start_frame"], fps),
                    otio.opentime.RationalTime(cut["frames"], fps),
                ),
            )
            track.append(clip)
            rec_cursor += int(cut["frames"])
            if idx in trans_by_idx:
                t = trans_by_idx[idx]
                tr = otio.schema.Transition(
                    name=t.get("name", "SMPTE_Dissolve"),
                    transition_type=otio.schema.TransitionTypes.SMPTE_Dissolve,
                    in_offset=otio.opentime.RationalTime(t.get("in_offset_frames", 4), fps),
                    out_offset=otio.opentime.RationalTime(t.get("out_offset_frames", 4), fps),
                )
                track.append(tr)
        timeline.tracks.append(track)

    if timeline.tracks and data.get("markers"):
        for mk in data["markers"]:
            marker = otio.schema.Marker(
                name=mk["name"],
                marked_range=otio.opentime.TimeRange(
                    otio.opentime.RationalTime(mk["frame"], fps),
                    otio.opentime.RationalTime(0, fps),
                ),
                color=mk.get("color", "CYAN"),
                comment=mk.get("comment", ""),
            )
            timeline.tracks[0].markers.append(marker)

    otio.adapters.write_to_file(timeline, dst)


def read_multi(src: str) -> None:
    timeline = otio.adapters.read_from_file(src)
    tracks = []
    fps = 24
    markers = []
    for tr in timeline.tracks:
        kind = "video" if tr.kind == otio.schema.TrackKind.Video else "audio"
        clips = []
        transitions = []
        rec_cursor = 0
        for item in tr:
            if isinstance(item, otio.schema.Gap):
                if item.source_range is not None:
                    rec_cursor += int(item.source_range.duration.value)
            elif isinstance(item, otio.schema.Clip):
                rng = item.source_range
                fps = int(rng.duration.rate)
                dur_f = int(rng.duration.value)
                clips.append({
                    "name": item.name,
                    "media": item.media_reference.target_url,
                    "media_frames": int(item.media_reference.available_range.duration.value),
                    "start_frame": int(rng.start_time.value),
                    "frames": dur_f,
                    "record_in_frame": rec_cursor,
                })
                rec_cursor += dur_f
            elif isinstance(item, otio.schema.Transition) and clips:
                transitions.append({
                    "after_clip_index": len(clips) - 1,
                    "name": item.name,
                    "in_offset_frames": int(item.in_offset.value),
                    "out_offset_frames": int(item.out_offset.value),
                })
        tracks.append({"name": tr.name, "kind": kind, "clips": clips, "transitions": transitions})
        for mk in getattr(tr, "markers", []):
            markers.append({
                "name": mk.name,
                "frame": int(mk.marked_range.start_time.value),
                "color": str(mk.color) if mk.color else "CYAN",
                "comment": mk.comment or "",
            })
    print(json.dumps({"name": timeline.name, "fps": fps, "tracks": tracks, "markers": markers}, sort_keys=True))


if __name__ == "__main__":
    {
        "export": lambda: export(sys.argv[2], sys.argv[3]),
        "read": lambda: read(sys.argv[2]),
        "export-multi": lambda: export_multi(sys.argv[2], sys.argv[3]),
        "read-multi": lambda: read_multi(sys.argv[2]),
    }[sys.argv[1]]()
