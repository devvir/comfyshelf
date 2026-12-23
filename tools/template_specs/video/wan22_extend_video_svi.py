from .._svi import MODELS, OVERLAP, PART, svi_wan  # noqa: F401 - MODELS: where its files come from
from .._parts import continue_colours, video_part

SPEC = {
    "title": "Extend a video, same person (Wan 2.2 + SVI, 4 steps)",
    "purpose": "Five more seconds after the end of a video, keeping who it shows.",
    "description": "Wan 2.2 makes about five seconds that continue the motion at the end of the video, following the "
                   "prompt. The new part keeps to the video's first frame, so faces and clothes stay the same even when "
                   "they are not in view at the end. Stable Video Infinity 2.0 Pro LoRAs on both Wan models are made for "
                   "this. Start the video on a frame that shows the person well. The new part is joined to the end and "
                   "saved as a new video. The video's own frames are copied as they are, never encoded again, so a video "
                   "extended many times keeps its quality. Wan draws what it makes with a little more contrast and colour "
                   "than what it is given, which would show as a jump where the new part begins. The new part draws the "
                   "video's last frames again, so that step is measured on them and taken out of the whole new part. The "
                   "video's sound is kept; the new part is silent.",
    "tags": ["Video", "Image to Video", "Long video", "Wan 2.2"],
    "applies_to": "videos", "menu": "Extend, same person",  # the Extend menu of a video
    "keeps_source": True,  # the video before becomes an artifact of the longer one (Undo extension puts it back)
    "vram": 24,
    "tips": {  # what each setting of the window does, shown on its name
        "Prompt": "What happens in the new part. It starts as the video's latest prompt.",
        "Wan high-noise model": "The Wan 2.2 model that lays out the motion of the new part.",
        "Wan low-noise model": "The Wan 2.2 model that draws the detail. It follows the high-noise model you pick when that model has a pair.",
        "colour strength": "How closely the new part's colours follow the colours the video ends on. 1 takes the jump at the seam out fully, and 0 leaves the new part as Wan made it.",
    },
}


def build(b):
    w = svi_wan(b, "She turns toward the window and smiles. The camera slowly pushes in.")
    with b.stage("Video"):
        video = b.add("LoadVideo", title="Video", file="example.mp4")[0]
        # the first frame and the last few are all that is needed: never the whole video decoded
        start = video_part(b, video, 0.0, 1.0, "The video's first second")
        first = b.add("ImageFromBatch", title="First frame: who the video shows", image=start, batch_index=0, length=1)[0]
        end = video_part(b, video, -4.0, 0.0, "The video's last seconds")
        tail = b.add("ImageFromBatch", title="Last frames: how things move", image=end, batch_index=-OVERLAP, length=OVERLAP)[0]
    with b.stage("Next part"):
        anchor = b.add("VAEEncode", title="Anchor: the picture the new part keeps to", pixels=first, vae=w.vae)[0]
        before = b.add("VAEEncode", title="The end of the video", pixels=tail, vae=w.vae)[0]
        c = b.add("ShelfWanContinue", title="Next part: continues the video", positive=w.pos, negative=w.neg, anchor=anchor,
                  length=PART, motion_latents=1, previous=before)
        part = b.add("VAEDecodeTiled", samples=w.denoise(b, c[0], c[1], c[2]), vae=w.vae, tile_size=512, overlap=64,
                     temporal_size=4096, temporal_overlap=8)[0]
        # the part draws the video's last four frames again (its frames 1 to 4, after the anchor), in Wan's own look:
        # the same moments in both, so the step in colour between them is measured exactly, and taken out of the part
        same = b.add("ImageFromBatch", title="The video's last four frames", image=end, batch_index=-(OVERLAP - 1), length=OVERLAP - 1)[0]
        part = continue_colours(b, part, same, "Next part: the colours the video ends on", first=1, frames=OVERLAP - 1)
        rest = b.add("ImageFromBatch", title="Next part without the frames the video has", image=part, batch_index=OVERLAP, length=4096)[0]
    with b.stage("Save"):
        # the video as it was, every packet copied, then the new part encoded like it: an ffmpeg merge, never the
        # video encoded again (a video extended many times keeps every earlier part exactly)
        joined = b.add("ShelfAppendVideo", title="The video and the next part", video=video, part=rest)[0]
        b.add("SaveVideo", video=joined, filename_prefix="video/ComfyShelf", format="auto", **{"format.codec": "auto"})
